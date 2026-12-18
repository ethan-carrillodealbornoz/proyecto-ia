"""Orquestador de servicios de visión e imagen (apartado 10 del plan 2026-12-15).

Enciende y apaga "bajo demanda" el servidor de visión (SmolVLM2, puerto 8082)
y el de ComfyUI (SD1.5, puerto 8188) para no saturar los 16 GB de VRAM: al
activar uno, se detiene ``qwen-rapido`` (el único que contendría memoria con
ellos) y, al restaurar, se relanza. El registro de servicios subyacente es el
registro global (:func:`~jarvis_pro.service_registry.get_default_registry`).

Backend puro (solo stdlib): no lanza procesos por su cuenta, delega en
:class:`~jarvis_pro.service_registry.ServiceRegistry`. Los métodos bloqueantes
pueden llamarse desde hilos de trabajo (la consola lo hace así).
"""

from __future__ import annotations

import base64
import json
import logging
import random
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Optional

from .config import COMFYUI_DIR, VISION_STARTUP_TIMEOUT
from .service_registry import (
    STATE_ERROR,
    STATE_RUNNING,
    STATE_STARTING,
    ServiceError,
    ServiceRegistry,
    get_default_registry,
)

logger = logging.getLogger(__name__)

#: Servicio ligero que se libera de VRAM mientras se usa visión/imagen.
SERVICE_RAPIDO = "qwen-rapido"

#: Servicio de visión (llama-server con SmolVLM2 + mmproj).
SERVICE_VISION = "vision"

#: Servicio de generación de imágenes (ComfyUI con SD1.5).
SERVICE_COMFYUI = "comfyui"

# Intervalo de sondeo del estado durante el arranque (segundos).
_POLL_INTERVAL = 0.4

# URL base del servidor de visión (SmolVLM2 / llama-server).
_VISION_URL = "http://127.0.0.1:8082"

# URL base de ComfyUI.
_COMFYUI_URL = "http://127.0.0.1:8188"

# Timeout de la petición de análisis de imagen (segundos).
_VISION_REQUEST_TIMEOUT = 180.0

# Timeout de readiness de ComfyUI (segundos).
_COMFYUI_STARTUP_TIMEOUT = 120.0

# Timeout máximo de generación de imagen en CPU (segundos).
_COMFYUI_GENERATION_TIMEOUT = 600.0

# Prompt negativo estándar para txt2img.
_NEGATIVE_PROMPT = "blurry, low quality, deformed, watermark"

# Checkpoint por defecto de ComfyUI.
_CKPT_NAME = "v1-5-pruned-emaonly-fp16.safetensors"

# MIME por extensión de fichero para el data URL de la imagen.
_MIME_BY_EXT = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
}


class VisionOrchestrator:
    """Gestiona el ciclo de vida de los servicios temporales de visión/imagen.

    :param registry: registro a gestionar; por defecto, el registro global.
    """

    def __init__(self, registry: Optional[ServiceRegistry] = None) -> None:
        self._registry = registry or get_default_registry()
        self._lock = threading.RLock()

    # ------------------------------------------------------------------ API

    def activate_vision(self, timeout: Optional[float] = None) -> None:
        """Arranca el servicio de visión y espera a que esté listo.

        :param timeout: segundos máximos de espera; por defecto
            :data:`~jarvis_pro.config.VISION_STARTUP_TIMEOUT`.
        :raises ServiceError: si el servicio no existe, no está disponible o
            falla/tarda demasiado en arrancar.
        """
        self._activate(SERVICE_VISION, timeout)

    def activate_image(self, timeout: Optional[float] = None) -> None:
        """Arranca el servicio de ComfyUI y espera a que esté listo.

        Mismos parámetros y excepciones que :meth:`activate_vision`.
        """
        self._activate(SERVICE_COMFYUI, timeout)

    def restore(self, relaunch_rapido: bool = True) -> None:
        """Libera VRAM tras usar visión/imagen: detiene ambos servicios
        temporales y, si ``relaunch_rapido``, relanza ``qwen-rapido``.

        Detener servicios que ya están parados no es error (solo se registra en
        el log). El relanzamiento de ``qwen-rapido`` es best-effort: si falla,
        se registra como warning pero no se propaga la excepción.
        """
        for service_id in (SERVICE_COMFYUI, SERVICE_VISION):
            try:
                self._registry.stop_service(service_id)
            except ServiceError as exc:
                logger.warning(
                    "No se pudo detener '%s' en restore(): %s", service_id, exc)
        if not relaunch_rapido:
            return
        try:
            self._registry.start_service(SERVICE_RAPIDO)
        except ServiceError as exc:
            logger.warning(
                "No se pudo relanzar '%s' tras restore(): %s", SERVICE_RAPIDO, exc)

    def analyze_image(self, image_path: str) -> str:
        """Describe una imagen con el servicio de visión y devuelve el texto.

        Arranca ``vision`` liberando antes ``qwen-rapido``, espera el
        readiness, envía la imagen en data URL y, al terminar, apaga el
        servicio y relanza ``qwen-rapido`` (best-effort).

        :param image_path: ruta a un fichero de imagen (png/jpg/jpeg/gif/
            webp/bmp).
        :raises ValueError: si la ruta no existe, no es un fichero o la
            extensión no está soportada.
        :raises ServiceError: si el servicio no arranca a tiempo.
        :raises RuntimeError: si la petición HTTP falla o la respuesta no
            tiene el formato esperado.
        """
        path = Path(image_path)
        if not path.is_file():
            raise ValueError(
                f"La imagen no existe o no es un fichero: {image_path}")
        mime = _MIME_BY_EXT.get(path.suffix.lower())
        if mime is None:
            raise ValueError(
                f"Extensión no soportada '{path.suffix}' en {image_path} "
                f"(válidas: {', '.join(sorted(_MIME_BY_EXT))})")
        b64 = base64.b64encode(path.read_bytes()).decode("ascii")
        try:
            self._activate(SERVICE_VISION)
            self._wait_until_ready(
                f"{_VISION_URL}/health", VISION_STARTUP_TIMEOUT)
            payload = {
                "model": "vision",
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": (
                            "Describe detalladamente esta imagen en español. "
                            "Señala cualquier texto, error o elemento "
                            "relevante.")},
                        {"type": "image_url", "image_url": {
                            "url": f"data:{mime};base64,{b64}"}},
                    ],
                }],
            }
            logger.info("Enviando imagen a %s (%d bytes)...",
                        path.name, path.stat().st_size)
            data = self._http_json(
                "POST", f"{_VISION_URL}/v1/chat/completions", payload,
                timeout=_VISION_REQUEST_TIMEOUT)
            try:
                content = data["choices"][0]["message"]["content"]
            except (KeyError, IndexError, TypeError) as exc:
                raise RuntimeError(
                    f"Respuesta inesperada del servicio de visión: {exc}"
                ) from exc
            logger.info("Análisis de imagen completado (%d caracteres).",
                        len(content or ""))
            return content or ""
        finally:
            self._stop_service_best_effort(SERVICE_VISION)
            self.restore()

    def generate_image(self, prompt: str) -> str:
        """Genera una imagen con ComfyUI (SD1.5 txt2img) y devuelve la ruta.

        Arranca ``comfyui`` liberando antes ``qwen-rapido``, envía un
        workflow txt2img estándar (512x512, 20 steps, cfg 7, euler), sondea
        ``/history`` hasta obtener la salida y, al terminar, apaga el
        servicio y relanza ``qwen-rapido`` (best-effort).

        :param prompt: texto descriptivo de la imagen a generar.
        :raises ServiceError: si el servicio no arranca a tiempo.
        :raises RuntimeError: si la petición HTTP falla, se agota el timeout
            de generación o no se localiza el fichero de salida.
        """
        try:
            self._activate(SERVICE_COMFYUI, _COMFYUI_STARTUP_TIMEOUT)
            self._wait_until_ready(_COMFYUI_URL, _COMFYUI_STARTUP_TIMEOUT)
            workflow = self._build_txt2img_workflow(prompt)
            logger.info("Enviando workflow txt2img a ComfyUI "
                        "(prompt: %.80s)...", prompt)
            data = self._http_json(
                "POST", f"{_COMFYUI_URL}/prompt",
                {"prompt": workflow, "client_id": str(uuid.uuid4())},
                timeout=30.0)
            prompt_id = data.get("prompt_id")
            if not prompt_id:
                raise RuntimeError(
                    "ComfyUI no devolvió 'prompt_id' al encolar la imagen.")
            outputs = self._wait_for_outputs(prompt_id)
            return self._extract_output_path(outputs)
        finally:
            self._stop_service_best_effort(SERVICE_COMFYUI)
            self.restore()

    # -------------------------------------------------------------- internos

    def _activate(self, service_id: str,
                  timeout: Optional[float] = None) -> None:
        """Activa un servicio temporal liberando antes ``qwen-rapido``.

        Idempotente: si el servicio ya está arrancándose o en ejecución, no se
        relanza (solo se asegura de que ``qwen-rapido`` esté parado).
        """
        entry = self._registry.entry_of(service_id)  # ServiceError si no existe
        if not entry.available:
            raise ServiceError(
                f"'{service_id}' no está disponible "
                "(su instalación está pendiente)."
            )
        with self._lock:
            self._stop_rapido_if_active()
            state = self._registry.state_of(service_id)
            if state in (STATE_STARTING, STATE_RUNNING):
                logger.info("'%s' ya está activo (%s); no se relanza.",
                            service_id, state)
                return
            self._registry.start_service(service_id)
            self._wait_until_running(
                service_id, timeout if timeout is not None
                else VISION_STARTUP_TIMEOUT)

    def _stop_rapido_if_active(self) -> None:
        """Detiene ``qwen-rapido`` si está activo; los fallos solo se registran."""
        state = self._registry.state_of(SERVICE_RAPIDO)
        if state not in (STATE_STARTING, STATE_RUNNING):
            return
        try:
            self._registry.stop_service(SERVICE_RAPIDO)
        except ServiceError as exc:
            logger.warning("No se pudo detener '%s': %s", SERVICE_RAPIDO, exc)

    def _wait_until_running(self, service_id: str, timeout: float) -> None:
        """Sondea el estado hasta ``running``; lanza :class:`ServiceError` si el
        servicio entra en error o se agota el plazo.

        El registro transiciona STARTING -> RUNNING (puerto abierto) o
        STARTING -> ERROR (proceso muerto / timeout de arranque) en un hilo de
        monitor; aquí solo se observa ese estado.
        """
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            state = self._registry.state_of(service_id)
            if state == STATE_RUNNING:
                logger.info("'%s' listo.", service_id)
                return
            if state == STATE_ERROR:
                detail = self._registry.detail_of(service_id)
                raise ServiceError(
                    f"Error al arrancar '{service_id}': {detail or 'sin detalle'}"
                )
            time.sleep(_POLL_INTERVAL)
        raise ServiceError(
            f"Timeout ({timeout:g}s) esperando que '{service_id}' esté listo."
        )

    def _stop_service_best_effort(self, service_id: str) -> None:
        """Detiene un servicio si es posible; los fallos solo se registran."""
        try:
            self._registry.stop_service(service_id)
        except ServiceError as exc:
            logger.warning("No se pudo detener '%s': %s", service_id, exc)

    def _wait_until_ready(self, url: str, timeout: float) -> None:
        """Sondea ``url`` (GET) hasta obtener una respuesta HTTP.

        :raises ServiceError: si se agota el plazo sin respuesta.
        """
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                req = urllib.request.Request(url, method="GET")
                with urllib.request.urlopen(req, timeout=5) as resp:
                    if resp.status == 200:
                        logger.info("Readiness OK en %s.", url)
                        return
            except (urllib.error.URLError, OSError):
                pass  # aún no responde; se reintenta
            time.sleep(_POLL_INTERVAL)
        raise ServiceError(
            f"Timeout ({timeout:g}s) esperando respuesta de {url}."
        )

    def _http_json(self, method: str, url: str,
                   payload: Optional[dict] = None,
                   timeout: float = 30.0) -> dict:
        """Realiza una petición HTTP con cuerpo JSON y devuelve la respuesta.

        :raises RuntimeError: en errores HTTP, de red o de JSON inválido.
        """
        body = None
        headers = {}
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=body, headers=headers,
                                     method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            raise RuntimeError(
                f"HTTP {exc.code} en {url}: {detail or exc.reason}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(
                f"Error de conexión con {url}: {exc.reason}") from exc
        except OSError as exc:
            raise RuntimeError(f"Error de red en {url}: {exc}") from exc
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise RuntimeError(f"Respuesta no JSON de {url}.") from exc

    def _wait_for_outputs(self, prompt_id: str) -> dict:
        """Sondea ``/history/{prompt_id}`` hasta que haya salidas.

        :raises RuntimeError: si se agota el timeout (generación en CPU es
            lenta) o ComfyUI reporta un error en la ejecución.
        """
        deadline = time.monotonic() + _COMFYUI_GENERATION_TIMEOUT
        while time.monotonic() < deadline:
            history = self._http_json(
                "GET", f"{_COMFYUI_URL}/history/{prompt_id}", timeout=10.0)
            entry = history.get(prompt_id) if isinstance(history, dict) else None
            if entry:
                status = (entry.get("status") or {}).get("status_str")
                if status == "error":
                    raise RuntimeError(
                        f"ComfyUI reportó un error generando la imagen "
                        f"(prompt_id={prompt_id}).")
                outputs = entry.get("outputs")
                if outputs:
                    logger.info("Generación completada (prompt_id=%s).",
                                prompt_id)
                    return outputs
            time.sleep(_POLL_INTERVAL * 5)  # cada ~2s es suficiente
        raise RuntimeError(
            f"Timeout ({_COMFYUI_GENERATION_TIMEOUT:g}s) esperando la "
            f"generación (prompt_id={prompt_id})."
        )

    @staticmethod
    def _build_txt2img_workflow(prompt: str) -> dict:
        """Construye el workflow txt2img estándar de ComfyUI (SD1.5, 512x512).

        Nodos: CheckpointLoaderSimple -> CLIPTextEncode (positivo/negativo)
        + EmptyLatentImage -> KSampler -> VAEDecode -> SaveImage.
        """
        return {
            "1": {"class_type": "CheckpointLoaderSimple",
                  "inputs": {"ckpt_name": _CKPT_NAME}},
            "2": {"class_type": "CLIPTextEncode",
                  "inputs": {"text": prompt, "clip": ["1", 1]}},
            "3": {"class_type": "CLIPTextEncode",
                  "inputs": {"text": _NEGATIVE_PROMPT, "clip": ["1", 1]}},
            "4": {"class_type": "EmptyLatentImage",
                  "inputs": {"width": 512, "height": 512, "batch_size": 1}},
            "5": {"class_type": "KSampler",
                  "inputs": {"seed": random.randint(0, 2**31 - 1),
                             "steps": 20, "cfg": 7.0,
                             "sampler_name": "euler", "scheduler": "normal",
                             "denoise": 1.0,
                             "model": ["1", 0], "positive": ["2", 0],
                             "negative": ["3", 0], "latent_image": ["4", 0]}},
            "6": {"class_type": "VAEDecode",
                  "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
            "7": {"class_type": "SaveImage",
                  "inputs": {"filename_prefix": "jarvis", "images": ["6", 0]}},
        }

    @staticmethod
    def _extract_output_path(outputs: dict) -> str:
        """Extrae de los outputs de ComfyUI la ruta absoluta del fichero.

        Recorre ``outputs[*].images[*]`` (SaveImage) y devuelve la ruta bajo
        :data:`~jarvis_pro.config.COMFYUI_DIR` ``/ output``.

        :raises RuntimeError: si no hay ninguna imagen en la respuesta.
        """
        for node_output in outputs.values():
            if not isinstance(node_output, dict):
                continue
            for image in node_output.get("images") or []:
                filename = image.get("filename")
                if not filename:
                    continue
                subfolder = image.get("subfolder") or ""
                full_path = Path(COMFYUI_DIR) / "output" / subfolder / filename
                logger.info("Imagen generada: %s", full_path)
                return str(full_path)
        raise RuntimeError(
            "La respuesta de ComfyUI no incluye ninguna imagen generada."
        )