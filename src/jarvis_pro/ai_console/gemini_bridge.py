"""Bridge opcional a Gemini para la vista "Gemini" de la consola IA.

Apartado 4 del plan 2026-12-15 (``PROGRESO.md``). Permite consultar Gemini
desde el frontend web de la consola (``web/js/gemini.js``) a través de dos
endpoints de :mod:`.console_window`:

- ``GET  /api/gemini/status`` → si hay clave de API o CLI disponible.
- ``POST /api/gemini/ask`` (cuerpo ``{"prompt": ..., "path": ...}``) →
  respuesta de Gemini.

Órdenes de respaldo en :func:`ask`:

1. **API** (``generativelanguage.googleapis.com``, header ``x-goog-api-key``
   con :data:`jarvis_pro.config.GEMINI_API_KEY`) si hay clave. La clave nunca
   se registra en logs.
2. **CLI** de Gemini (:data:`jarvis_pro.config.GEMINI_CLI_EXE` o ``gemini``
   en el PATH) como respaldo, incluso si la API falló.
3. Si no hay ninguna de las dos → :class:`GeminiError` con ``status=503``
   ("Gemini no configurado…").

Seguridad de rutas: cualquier ``path`` que el usuario consulte debe residir
dentro de :data:`jarvis_pro.config.GEMINI_ALLOWED_ROOT` (``D:\\Repositorios``);
fuera de ella se responde 403 con un mensaje claro.
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

from ..config import (
    GEMINI_ALLOWED_ROOT,
    GEMINI_API_KEY,
    GEMINI_CLI_EXE,
    GEMINI_MODEL,
)

_LOG = logging.getLogger(__name__)

#: URL de ``generateContent`` para el modelo configurado.
_API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    f"{GEMINI_MODEL}:generateContent"
)

#: Timeout (s) de la llamada HTTP a la API y de la CLI de Gemini.
_API_TIMEOUT_S = 30
_CLI_TIMEOUT_S = 60

#: Nombre del ejecutable de CLI usado si ``GEMINI_CLI_EXE`` está vacío.
_CLI_DEFAULT = "gemini"


class GeminiError(Exception):
    """Error del bridge Gemini con el código HTTP sugerido para responder.

    Attributes:
        status: Código HTTP a devolver en el endpoint (400/403/429/502/503/…).
    """

    def __init__(self, message: str, status: int = 500):
        super().__init__(message)
        self.status = status


# ---------------------------------------------------------------------------
# Configuración / rutas
# ---------------------------------------------------------------------------

def cli_executable() -> str:
    """Ejecutable de CLI a usar (``GEMINI_CLI_EXE`` o ``gemini`` del PATH)."""
    return (GEMINI_CLI_EXE or "").strip() or _CLI_DEFAULT


def is_configured() -> bool:
    """``True`` si hay clave de API o la CLI de Gemini está disponible."""
    if (GEMINI_API_KEY or "").strip():
        return True
    return shutil.which(cli_executable()) is not None


def status() -> dict:
    """Estado de la configuración de Gemini, sin llamadas externas.

    Devuelve un diccionario listo para ``/api/gemini/status`` con:
    ``api_key`` (bool), ``cli`` (bool), ``model`` y ``allowed_root``.
    """
    return {
        "ok": True,
        "api_key": bool((GEMINI_API_KEY or "").strip()),
        "cli": shutil.which(cli_executable()) is not None,
        "model": GEMINI_MODEL,
        "allowed_root": GEMINI_ALLOWED_ROOT,
    }


def validate_path(raw: str) -> str:
    """Valida que la ruta solicitada esté dentro de ``GEMINI_ALLOWED_ROOT``.

    Args:
        raw: Ruta tal y como la envía el usuario (se toleran comillas y
            espacios alrededor).

    Returns:
        La ruta resuelta (``Path.resolve()``) como ``str``.

    Raises:
        GeminiError: 400 si falta la ruta o no se puede resolver; 403 si está
            fuera del directorio permitido; 404 si no existe.
    """
    text = (raw or "").strip().strip('"').strip()
    if not text:
        raise GeminiError("Falta la ruta a inspeccionar.", 400)
    try:
        resolved = Path(text).resolve()
    except (OSError, ValueError):
        raise GeminiError(f"Ruta inválida: {text}", 400)
    allowed = Path(GEMINI_ALLOWED_ROOT).resolve()
    try:
        resolved.relative_to(allowed)
    except ValueError:
        raise GeminiError(
            "Ruta fuera del directorio permitido "
            f"({allowed}): {text}",
            403,
        )
    if not resolved.exists():
        raise GeminiError(f"La ruta no existe: {resolved}", 404)
    return str(resolved)


# ---------------------------------------------------------------------------
# Consulta principal
# ---------------------------------------------------------------------------

def ask(prompt: str, path: Optional[str] = None) -> dict:
    """Envía ``prompt`` (+ ruta opcional) a Gemini y devuelve la respuesta.

    Orden: API (si hay clave) → CLI (si existe) → 503. Un fallo de la API
    (cuota, clave, red) no bloquea: se intenta la CLI como respaldo.

    Args:
        prompt: Pregunta del usuario (obligatoria).
        path: Ruta opcional dentro de ``GEMINI_ALLOWED_ROOT`` a incluir como
            contexto; se valida con :func:`validate_path`.

    Returns:
        ``{"backend": "api"|"cli", "text": "<respuesta>"}``.

    Raises:
        GeminiError: 400 si falta el prompt o la ruta es inválida/fuera de
            rango/no existe; 403/429/502 según el fallo; 503 si Gemini no
            está configurado (ni clave ni CLI).
    """
    prompt = (prompt or "").strip()
    if not prompt:
        raise GeminiError("Falta el prompt.", 400)
    target = validate_path(path) if (path or "").strip() else None
    full_prompt = _build_prompt(prompt, target)

    last_error: Optional[GeminiError] = None
    if (GEMINI_API_KEY or "").strip():
        try:
            return {"backend": "api", "text": _ask_api(full_prompt)}
        except GeminiError as exc:
            _LOG.warning("API de Gemini falló (%s); se intenta la CLI.", exc)
            last_error = exc

    exe = cli_executable()
    if shutil.which(exe):
        try:
            return {"backend": "cli", "text": _ask_cli(exe, full_prompt)}
        except GeminiError as exc:
            last_error = exc

    if last_error is not None:
        raise last_error
    raise GeminiError(
        "Gemini no configurado: define GEMINI_API_KEY (variable de entorno o "
        "archivo .env en la raíz del repo) o instala la CLI de Gemini", 503)


def _build_prompt(prompt: str, target: Optional[str]) -> str:
    """Compone el prompt final; añade la ruta como contexto si se pasó."""
    if not target:
        return prompt
    return (
        "Responde en español. La pregunta se refiere al siguiente "
        f"elemento del proyecto:\nRuta: {target}\n\nPregunta: {prompt}"
    )


# ---------------------------------------------------------------------------
# Backend API
# ---------------------------------------------------------------------------

def _ask_api(prompt: str) -> str:
    """Llama a ``generateContent`` con la clave de API y extrae el texto."""
    body = json.dumps(
        {"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(
        _API_URL,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": GEMINI_API_KEY,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=_API_TIMEOUT_S) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise _api_http_error(exc) from exc
    except urllib.error.URLError as exc:
        raise GeminiError(
            f"Error de red al contactar la API de Gemini: {exc.reason}", 502)
    except (ValueError, OSError) as exc:
        # ValueError: JSON inválido; OSError/TimeoutError: timeout de red.
        raise GeminiError(
            f"Error de red/API al contactar Gemini: {exc}", 502)

    text = _extract_text(payload)
    if not text:
        raise GeminiError("Gemini devolvió una respuesta vacía.", 502)
    return text


def _api_http_error(exc: urllib.error.HTTPError) -> GeminiError:
    """Mapea un ``HTTPError`` de la API a :class:`GeminiError`."""
    if exc.code == 429:
        return GeminiError("Cuota de Gemini agotada (429).", 429)
    if exc.code in (400, 403):
        return GeminiError(
            "Clave API de Gemini inválida o sin permiso (400/403).", 403)
    status = exc.code if 400 <= exc.code < 600 else 502
    return GeminiError(f"La API de Gemini respondió {exc.code}.", status)


def _extract_text(payload: dict) -> str:
    """Extrae y une el texto de ``candidates[].content.parts[].text``."""
    chunks = []
    for candidate in payload.get("candidates") or []:
        for part in (candidate.get("content") or {}).get("parts") or []:
            piece = part.get("text")
            if piece:
                chunks.append(piece)
    return "\n".join(chunks).strip()


# ---------------------------------------------------------------------------
# Backend CLI
# ---------------------------------------------------------------------------

def _ask_cli(exe: str, prompt: str) -> str:
    """Ejecuta la CLI de Gemini en modo no interactivo (``-p``)."""
    try:
        proc = subprocess.run(
            [exe, "-p", prompt],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=_CLI_TIMEOUT_S,
        )
    except subprocess.TimeoutExpired:
        raise GeminiError(
            "La CLI de Gemini tardó demasiado en responder.", 504)
    except OSError as exc:
        raise GeminiError(
            f"No se pudo ejecutar la CLI de Gemini: {exc}", 500)
    if proc.returncode != 0:
        detail = ((proc.stderr or "") + (proc.stdout or "")).strip()
        raise GeminiError(
            f"La CLI de Gemini falló ({proc.returncode}): "
            f"{detail[:400]}",
            500,
        )
    text = (proc.stdout or "").strip()
    if not text:
        raise GeminiError(
            "La CLI de Gemini devolvió una respuesta vacía.", 502)
    return text