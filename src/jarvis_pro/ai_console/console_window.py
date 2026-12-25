"""Ventana de chat nativo IA (pywebview + WebView2 + OpenCodeServer).

Fase 3: la consola deja de ser una terminal xterm/ConPTY y pasa a ser un
chat de burbujas servido por el frontend web (``web/index.html`` +
``web/js/app.js``), que habla con la API HTTP/SSE de ``opencode serve``
(:mod:`.opencode_server`) a través del proxy same-origin ``/opencode/*``
del servidor HTTP local.

Flujo de arranque:

1. Se lanza el servidor embebido ``OpenCodeServer`` (``opencode serve`` en
   127.0.0.1, puerto libre del rango 4096-4196). Si falla, ``open()`` lanza
   ``AIConsoleError`` (con la cola de stderr del servidor) y
   ``ui/window.py`` decide el fallback clásico.
2. Se copia ``web/`` a un directorio temporal, sustituyendo en ``index.html``
   los placeholders ``__SERVER_PID__`` (PID del proceso OpenCode) y
   ``__CONTEXT_LIMIT__`` (ventana de contexto del orquestador según
   ``config.py``). La CSP de la copia permite ``connect-src 'self'`` (las
   llamadas a OpenCode pasan por el proxy same-origin ``/opencode/*``) más
   los dominios externos que usa el frontend (Open-Meteo, Nominatim, OSRM).
3. La copia se sirve desde ``http://127.0.0.1:{puerto_web}`` con un servidor
   HTTP local efímero y la ventana se carga con esa URL. Servir por HTTP (y
   no ``file://``) evita el ``Origin: null`` que WebView2 genera con
   ficheros locales: ese origen dispara la preflight Private Network Access
   que ``opencode serve`` no responde (sin
   ``Access-Control-Allow-Private-Network``), lo que rompía ``POST
   /session`` ("Failed to fetch") y el EventSource. El frontend habla con la
   API de OpenCode a través de este mismo servidor: las peticiones
   ``/opencode/*`` se reenvían (proxy inverso) al ``opencode serve``
   embebido, con una cookie de sesión opaca (``jarvis_session``) emitida al
   cargar la página para autentificar el EventSource de SSE, que no puede
   adjuntar headers.
4. Al cerrar la ventana se para el servidor, se para el HTTP local y se
   borra la copia temporal.

Fase 11: se expone una API de voz opcional (``window.pywebview.api``) vía
:class:`VoiceAPI` (TTS/STT de :mod:`jarvis_pro.voice`). La ventana se crea
con ``js_api`` solo si la API de voz se construye sin errores; si
``create_window`` falla con ella presente, se reintenta sin ``js_api`` para
que la consola siga abriendo aunque el módulo de voz tenga problemas. El
resto del frontend no llama a ninguna API de Python.
"""

from __future__ import annotations

import functools
import http.client
import json
import logging
import re
import secrets
import shutil
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, List, Optional, Tuple
from urllib.parse import parse_qsl, parse_qs, unquote, urlparse

from ..config import (AI_CONSOLE_SIZE, COMFYUI_DIR, CONSOLE_HOST,
                      CONSOLE_PORT, CONSOLE_TOKEN, CYBER_SECURITY_MODE,
                      LORA_CYBER, SERVICES, WORK_DIR)
from ..service_registry import (STATE_RUNNING, STATE_STARTING, ServiceError,
                                get_default_registry)
from ..vision_orchestrator import (SERVICE_COMFYUI, SERVICE_RAPIDO,
                                   SERVICE_VISION, VisionOrchestrator)
from . import calendar_store
from . import gemini_bridge
from . import session_manager
from .opencode_server import OpenCodeServer, OpenCodeServerError

_LOG = logging.getLogger(__name__)

#: Placeholder de la meta ``server-pid``: PID real del proceso OpenCode.
_PID_PLACEHOLDER = "__SERVER_PID__"

#: Placeholder de la meta ``context-limit`` y del texto estático de tokens.
_CONTEXT_PLACEHOLDER = "__CONTEXT_LIMIT__"

#: Nombre del servicio orquestador cuyo ``context`` se inyecta al frontend.
_ORQUESTADOR_NAME = "qwen4-orquestador"

_CYBER_ENABLED = bool(CYBER_SECURITY_MODE)

#: Timeout (en segundos) del sondeo de salud del orquestador que hace
#: ``GET /api/orchestrator/health``. Debe ser corto: bloquea el hilo del
#: servidor HTTP mientras llama-server responde (o no).
_HEALTH_TIMEOUT_S = 2.0

#: Direcciones IP que se consideran "locales" para el control de acceso de la
#: consola: desde ellas no se exige token (la propia ventana pywebview y las
#: herramientas de desarrollo corren en loopback).
_LOOPBACK_ADDRS = frozenset({"127.0.0.1", "::1"})

#: Servicios que expone ``GET /api/vision/status``: el ligero (que se libera
#: VRAM al activar visión/imagen) y los dos modelos de visión/imagen.
_VISION_SERVICE_IDS = frozenset((SERVICE_RAPIDO, SERVICE_VISION,
                                 SERVICE_COMFYUI))

#: Prefijo del proxy inverso hacia ``opencode serve``. Las peticiones a
#: ``/opencode/*`` se reenvían al upstream conservando el resto de la ruta
#: (``/opencode/session`` -> ``/session``).
_OPENCODE_PREFIX = "/opencode"

#: Expresión de las rutas del proxy que crean/envían prompts a una sesión de
#: OpenCode (``/session/<id>/prompt`` y ``/session/<id>/prompt_async``). Se
#: usan en el gate de sesión activa global (ver ``_session_gate_denied``).
_SESSION_PROMPT_RE = re.compile(r"^/session/([^/]+)/prompt(?:_async)?$")

#: Nombre de la cookie de sesión opaca que el proxy emite al autenticar al
#: cliente remoto, para que EventSource (SSE) y los ``fetch`` del frontend
#: sin cabecera ``X-Jarvis-Token`` queden autorizados.
_SESSION_COOKIE = "jarvis_session"

#: Caducidad (en segundos) de cada sesión opaca emitida por el proxy: 12
#: horas, para no obligar a re-autenticar durante una sesión de trabajo.
_SESSION_TTL_S = 12 * 3600

#: Cabeceras de salto (hop-by-hop) que no se reenvían entre cliente y
#: upstream ni del upstream al cliente: son por conexión y las gestiona
#: ``http.client`` / ``http.server`` por separado.
_HOP_HEADERS = frozenset(("connection", "keep-alive", "proxy-authenticate",
                          "proxy-authentication-info", "proxy-authorization",
                          "te", "trailer", "trailers", "transfer-encoding",
                          "upgrade"))

#: Cabeceras de petición que el proxy no reenvía al upstream: además de las
#: de salto y ``host`` (``http.client`` fija el ``Host`` correcto), las
#: credenciales de la consola (cookie de sesión y token) son de dominio
#: propio y no deben llegar a OpenCode.
_REQUEST_STRIP_HEADERS = _HOP_HEADERS | {"host", "cookie", "x-jarvis-token",
                                         "authorization"}

#: Cabeceras que se descarta al copiar la respuesta del upstream al cliente:
#: las de salto más las identificativas del servidor (``server``, ``date``) y
#: ``set-cookie`` (las cookies de sesión son de dominio propio, no del
#: upstream). ``content-length`` y ``content-encoding`` se conservan.
_RESPONSE_STRIP_HEADERS = _HOP_HEADERS | {"server", "date", "set-cookie"}

#: Cabeceras a descarta además para respuestas SSE: ``content-length`` no es
#: fiable en un flujo infinito y se envía sin él (el cierre de la conexión
#: delimita la respuesta bajo HTTP/1.0).
_SSE_STRIP_HEADERS = _RESPONSE_STRIP_HEADERS | {"content-length"}

#: Mensaje 503 cuando el proxy no encuentra el servidor OpenCode vivo.
_PROXY_UNAVAILABLE_MSG = "El servidor OpenCode no está disponible."

#: Mensaje 502 cuando hay servidor pero falla la conexión/reenvío.
_PROXY_BAD_GATEWAY_MSG = "No se pudo conectar con el servidor OpenCode."

#: Estado compartido de los trabajos de visión/imagen lanzados en segundo
#: plano (``POST /api/vision/analyze`` y ``POST /api/vision/generate``). El
#: hilo HTTP responde de inmediato y el cliente sondea ``GET
#: /api/vision/status`` (campo ``jobs``) para ver el progreso. Protegido por
#: ``_vision_jobs_lock`` (lectura/escritura desde hilos distintos).
_vision_jobs = {
    "analyze": {"state": "idle", "result": None, "error": None,
                "started_at": None},
    "generate": {"state": "idle", "result": None, "error": None,
                 "started_at": None},
}
_vision_jobs_lock = threading.Lock()

#: Content-Type servido por ``GET /api/vision/output/<nombre>``, por
#: extensión del fichero generado por ComfyUI.
_OUTPUT_MIME = {".png": "image/png", ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg", ".gif": "image/gif",
                ".webp": "image/webp", ".bmp": "image/bmp"}


def _is_loopback(addr: str) -> bool:
    """``True`` si ``addr`` es una dirección loopback (incl. IPv4 mapeada)."""
    if not addr:
        return False
    addr = addr.strip().lower()
    if addr == "localhost":
        return True
    # IPv4 mapeada sobre IPv6 (::ffff:127.0.0.1) — forma habitual en
    # socketserver con dual-stack.
    if addr.startswith("::ffff:"):
        addr = addr[7:]
    return addr in _LOOPBACK_ADDRS


def _resolve_console_token() -> Optional[str]:
    """Token exigido a las peticiones remotas de la consola, o ``None``.

    Prioridad: ``CONSOLE_TOKEN`` (env ``JARVIS_CONSOLE_TOKEN``). Si no hay
    token configurado y ``CONSOLE_HOST`` es loopback, se devuelve ``None``
    (la consola queda abierta como antes, porque solo la ve el equipo local).
    Si no hay token y la consola se expone fuera de loopback, se autogenera
    uno aleatorio: fail-closed, solo entra quien lea el token del log.
    """
    if CONSOLE_TOKEN:
        return CONSOLE_TOKEN
    if _is_loopback(CONSOLE_HOST):
        return None
    return secrets.token_urlsafe(16)


def _local_ip(host: str) -> str:
    """IP local por la que se alcanzaría este host, para armar la URL.

    Sondea una conexión UDP (no envía paquetes) hacia un resolvedor público
    para que el SO elija la interfaz de salida; nunca falla: ante cualquier
    error devuelve ``host`` tal cual. Sirve tanto para un bind concreto (p.
    ej. la IP de Tailscale) como para un bind wildcard (``0.0.0.0``/``::``),
    del que devuelve la IP real de la red por la que saldrían las peticiones.
    Devuelve ``127.0.0.1`` si ``host`` está vacío.
    """
    if not host:
        return "127.0.0.1"
    probe_host = "8.8.8.8" if ":" not in host else "2606:4700:4700::1111"
    family = socket.AF_INET if ":" not in host else socket.AF_INET6
    sock = None
    try:
        sock = socket.socket(family, socket.SOCK_DGRAM)
        sock.connect((probe_host, 80))
        return sock.getsockname()[0]
    except OSError:
        return host
    finally:
        if sock is not None:
            sock.close()


def _context_limit() -> Optional[int]:
    """Ventana de contexto (tokens) configurada para el orquestador.

    OpenCode no reporta la ventana real del modelo, así que el límite que
    ve el frontend se toma de ``SERVICES`` en ``config.py`` (el ``context``
    que se pasa a llama-server con ``-c``). Devuelve ``None`` si no se
    encuentra el servicio: en ese caso el placeholder se deja intacto y
    ``app.js`` aplica su valor por defecto.
    """
    for svc in SERVICES:
        if svc.name == _ORQUESTADOR_NAME:
            return svc.context
    return None


def _orchestrator_port() -> Optional[int]:
    """Puerto configurado para el orquestador en ``SERVICES``.

    Misma fuente que :func:`_context_limit` (``config.py``), para no
    hardcodear el 8080. Devuelve ``None`` si el servicio no está
    configurado.
    """
    for svc in SERVICES:
        if svc.name == _ORQUESTADOR_NAME:
            return svc.port
    return None


def _probe_orchestrator(port: int) -> dict:
    """Sondea ``GET http://127.0.0.1:{port}/health`` sin lanzar excepciones.

    Resultado (JSON que consume el frontend):

    - ``{"ok": true, "operational": true, "state": "operational"}`` → 2xx.
    - ``state: "loading"`` → el servidor responde pero el modelo aún no está
      listo (503/425 de llama-server).
    - ``state: "down"`` → conexión rechazada, timeout u otro estado.
    """
    url = f"http://127.0.0.1:{port}/health"
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=_HEALTH_TIMEOUT_S) as resp:
            if 200 <= resp.status < 300:
                return {"ok": True, "operational": True, "state": "operational"}
            return {"ok": True, "operational": False, "state": "down"}
    except urllib.error.HTTPError as exc:
        # llama-server devuelve 503 mientras carga el modelo (425 en warmup);
        # el resto de códigos se consideran "down".
        state = "loading" if exc.code in (503, 425) else "down"
        return {"ok": True, "operational": False, "state": state}
    except Exception:  # noqa: BLE001 - cualquier fallo de red es "down"
        return {"ok": True, "operational": False, "state": "down"}


def _cyber_command(command: Tuple[str, ...], enable: bool) -> Tuple[str, ...]:
    """Reconstruye ``command`` del orquestador para el modo ciber.

    Elimina cualquier par ``--lora <ruta>`` existente y, si ``enable`` y
    ``LORA_CYBER`` existe, añade ``("--lora", str(LORA_CYBER))`` al final
    (misma lógica que ``config.SERVICES``).
    """
    cleaned: List[str] = []
    skip_next = False
    for token in command:
        if skip_next:
            skip_next = False
            continue
        if token == "--lora":
            skip_next = True
            continue
        cleaned.append(token)
    if enable and LORA_CYBER.exists():
        cleaned.extend(["--lora", str(LORA_CYBER)])
    return tuple(cleaned)


def _resolve_web_dir() -> Path:
    """Devuelve la carpeta del frontend, compatible con PyInstaller.

    En desarrollo ``web/`` vive junto a este módulo. En un exe empaquetado
    (onefile) los datos se extraen en ``sys._MEIPASS``, con la misma
    estructura de paquete, así que se prueba esa ruta primero y, si no
    existe, se vuelve a la de siempre (modo ``--onedir``/source).
    """
    if getattr(sys, "frozen", False):
        candidate = Path(getattr(sys, "_MEIPASS", "")) / "jarvis_pro" / "ai_console" / "web"
        if candidate.is_dir():
            return candidate
    return Path(__file__).parent / "web"


#: Carpeta del frontend (index.html + assets locales en js/css, sin CDN).
_WEB_DIR = _resolve_web_dir()
_INDEX = _WEB_DIR / "index.html"


class AIConsoleError(Exception):
    """Error controlado al abrir la consola IA embebida."""


def _run_webview_loop() -> None:
    """Ejecuta ``webview.start()`` desde un hilo daemon (workaround Windows).

    pywebview 6.x con el backend WinForms/EdgeChrome impone dos condiciones
    que no se cumplen en un hilo daemon normal:

    1. ``webview/__init__.py`` exige que el hilo se llame ``"MainThread"``
       (la comprobación es solo por nombre) → se renombra el hilo actual.
    2. ``platforms/winforms.py`` registra ``signal.signal(SIGINT)`` sin
       try/except, lo que lanza ``ValueError`` en cualquier hilo que no sea
       el hilo principal real de CPython → se sustituye ``signal.signal``
       por un envoltorio que ignora ese error mientras dura ``webview.start()``
       y se restaura al terminar.

    WinForms lanza su propio hilo STA para el bucle de mensajes de Windows
    (``Form.Run``), por lo que este hilo no necesita ser STA.
    """
    import signal

    import webview

    threading.current_thread().name = "MainThread"

    _orig_signal = signal.signal

    def _safe_signal(signum, handler):
        try:
            return _orig_signal(signum, handler)
        except ValueError:
            return None

    signal.signal = _safe_signal
    try:
        webview.start()
    finally:
        signal.signal = _orig_signal


def _make_temp_frontend(server_pid: int = 0) -> Path:
    """Copia ``web/`` a un directorio temporal con los placeholders sustituidos.

    Reemplaza ``__SERVER_PID__`` (PID real del proceso OpenCode) y
    ``__CONTEXT_LIMIT__`` (ventana de contexto del orquestador según
    ``config.py``) en ``index.html``. Los placeholders que no se puedan
    resolver (p. ej. PID desconocido) se dejan intactos: ``app.js`` los
    detecta y aplica su fallback. Devuelve la ruta a la copia.
    """
    temp_root = Path(tempfile.mkdtemp(prefix="jarvis_ai_console_"))
    web_copy = temp_root / "web"
    shutil.copytree(_WEB_DIR, web_copy)

    index_copy = web_copy / "index.html"
    text = index_copy.read_text(encoding="utf-8")
    if server_pid > 0:
        text = text.replace(_PID_PLACEHOLDER, str(server_pid))
    context_limit = _context_limit()
    if context_limit is not None:
        text = text.replace(_CONTEXT_PLACEHOLDER, str(context_limit))
    index_copy.write_text(text, encoding="utf-8")
    return temp_root


class _SessionStore:
    """Almacén en memoria de las sesiones opacas emitidas por el proxy.

    Cada sesión es un token aleatorio con fecha de expiración (``monotonic``)
    ``ttl_s`` segundos tras su emisión. No hay revocación explícita: las
    sesiones caducan solas. Todo el acceso se protege con un lock porque el
    servidor es ``ThreadingHTTPServer`` y las peticiones llegan de hilos
    distintos.
    """

    def __init__(self, ttl_s: int = _SESSION_TTL_S) -> None:
        self._ttl_s = ttl_s
        self._lock = threading.Lock()
        self._sessions: dict[str, float] = {}

    def issue(self) -> str:
        """Emite un token nuevo, limpia los expirados y lo devuelve."""
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._sessions[token] = time.monotonic() + self._ttl_s
            self._purge_expired()
        return token

    def is_valid(self, token: str | None) -> bool:
        """``True`` si ``token`` está en el almacén y no ha expirado."""
        if not token:
            return False
        with self._lock:
            exp = self._sessions.get(token)
            if exp is None:
                return False
            if time.monotonic() >= exp:
                del self._sessions[token]
                return False
            return True

    def _purge_expired(self) -> None:
        """Elimina las sesiones caducadas. Exige tener el lock tomado."""
        now = time.monotonic()
        expired = [tok for tok, exp in self._sessions.items() if exp <= now]
        for tok in expired:
            del self._sessions[tok]


class _QuietHTTPRequestHandler(SimpleHTTPRequestHandler):
    """``SimpleHTTPRequestHandler`` que no registra cada petición en stderr."""

    def log_message(self, fmt, *args):  # noqa: D102 (intencional: silenciar)
        pass


class _ServicesAPIHandler(_QuietHTTPRequestHandler):
    """Añade el puente ``/api/services`` al servidor HTTP del frontend.

    Rutas (JSON en ambas direcciones; éxito ``{"ok": true, ...}``, error
    ``{"ok": false, "error": "<mensaje>"}``; nunca se envía un traceback):

    - ``GET  /api/services`` → estado de todos los servicios
      (``ServiceRegistry.get_status()``).
    - ``GET  /api/services/logs?id=<id>&tail=<n>`` → últimas ``n`` líneas del
      fichero de log del servicio. ``tail`` es opcional; si falta o no es un
      entero se usa el valor por defecto del registro.
    - ``GET  /api/orchestrator/health`` → sondea ``/health`` del orquestador
      (puerto tomado de ``SERVICES``) y responde ``{"ok": true,
      "operational": bool, "state": "operational"|"loading"|"down"}``. Nunca
      lanza un traceback: si el orquestador no está configurado responde 500.
    - ``GET  /api/cyber/status`` → modo ciber del orquestador:
      ``{"ok": true, "cyber": bool, "lora": <ruta|null>,
      "orchestrator_running": bool}``.
    - ``POST /api/cyber/toggle`` → conmuta el modo ciber del orquestador,
      actualiza su comando (``--lora``) y lo reinicia con
      ``JARVIS_CYBER_MODE`` si estaba corriendo: ``{"ok": true, "cyber":
      bool, "restarting": bool}``.
    - ``POST /api/services/<id>/start`` → arranca el servicio.
    - ``POST /api/services/<id>/stop`` → detiene el servicio.
    - ``POST /api/services/swap`` (cuerpo ``{"stop": ..., "start": ...}``)
      → detiene uno y arranca el otro.
    - ``GET  /api/gemini/status`` → configuración de Gemini
      (:func:`gemini_bridge.status`).
    - ``POST /api/gemini/ask`` (cuerpo ``{"prompt": ..., "path": ...}``) →
      respuesta de Gemini (:func:`gemini_bridge.ask`); los errores se mapean
      desde :class:`gemini_bridge.GeminiError` usando su atributo ``status``.
    - ``GET  /api/vision/status`` → estado de ``qwen-rapido``, ``vision`` y
      ``comfyui`` (``{"ok": true, "services": {"<id>": {...}}}``, entradas del
      registro): disponibilidad, estado, puerto y último error.
    - ``POST /api/vision/activate`` (cuerpo ``{"kind": "vision"|"image"}``) →
      activa el servidor de visión (SmolVLM2) o de imagen (ComfyUI) mediante
      :class:`~jarvis_pro.vision_orchestrator.VisionOrchestrator` en un hilo
      de trabajo (no bloquea al servidor HTTP): la respuesta es inmediata con
      ``state: "starting"`` y el cliente sondea ``/api/vision/status``.
      Errores previsibles: ``kind`` inválido o JSON no válido → 400, servicio
      desconocido → 404, servicio no disponible (instalación pendiente) → 503.
    - ``POST /api/vision/restore`` → detiene los dos modelos temporales y
      relanza ``qwen-rapido`` (:meth:`~jarvis_pro.vision_orchestrator.
      VisionOrchestrator.restore`, best-effort, en hilo de trabajo).
    - ``POST /api/vision/analyze`` (cuerpo ``{"image_path": ...}``) →
      analiza una imagen con el servicio de visión en un hilo de trabajo
      (:meth:`~jarvis_pro.vision_orchestrator.VisionOrchestrator.
      analyze_image`); respuesta inmediata con ``state: "processing"`` y un
      segundo lanzamiento concurrente se rechaza con 409. La ruta debe existir
      y ser un fichero (400 si no).
    - ``POST /api/vision/generate`` (cuerpo ``{"prompt": ...}``) → genera una
      imagen con ComfyUI en un hilo de trabajo (mismo patrón de job que
      ``analyze``); el resultado incluye la ruta absoluta del fichero y su
      nombre base.
    - ``GET  /api/vision/output/<nombre>`` → sirve ficheros de
      ``COMFYUI_DIR/output``; el nombre no puede contener ``/``, ``\\``, ``..``
      ni estar vacío (400), y la ruta resuelta debe existir (404).
    El estado de los dos jobs se expone en el campo ``jobs`` de
    ``GET /api/vision/status``.

    Sesión activa global (gestor centralizado):

    - ``GET  /api/session/state`` → ``{"ok": true, "state": {...}}`` con el
      estado global vigente (``session_id``, ``revision``, ``updated_at``) o
      ``state: null`` si aún no hay sesión creada.
    - ``POST /api/session/new`` → crea la sesión global de forma idempotente
      (si ya existe, devuelve la existente sin cambiar su revisión).
    - ``PUT  /api/session/active`` (cuerpo ``{"session_id",
      "expected_revision"}``) → activa la sesión indicada; responde 409
      ``session_conflict`` (con el estado actual en ``state``) si el id no
      coincide o la revisión esperada está obsoleta.
    - ``GET  /api/session/events`` → SSE que emite
      ``session.active.changed`` en cada cambio y ``heartbeat`` periódico.

    Además, el proxy ``/opencode/*`` rechaza con 409 los verbos con cuerpo
    sobre ``/session/<id>/prompt`` o ``/session/<id>/prompt_async`` cuando
    ``<id>`` no coincide con la sesión activa global (ver
    :meth:`_session_gate_denied`).

    Control de acceso (acceso móvil/Tailscale): las peticiones cuyo origen
    (``self.client_address``) no sea loopback deben presentar el token de
    acceso —header ``X-Jarvis-Token`` o query ``?token=``—; si falta o no
    coincide se responde 401 en JSON sin ejecutar la ruta. Las peticiones
    desde loopback quedan exentas (la propia ventana pywebview). Se aplican a
    ``/``, ``/index.html`` y todas las rutas ``/api/*``; los assets estáticos
    (css/js/img/vendor) no se protegen.

    Cualquier otro ``GET`` se delega en ``SimpleHTTPRequestHandler`` (ficheros
    estáticos); un ``POST`` no reconocido consume el cuerpo y responde 404 en
    JSON. Los errores se mapean desde :class:`ServiceError` por prefijo del
    mensaje: servicio desconocido → 404, fallo al lanzar el proceso → 500, el
    resto (puerto ocupado, grupo exclusivo, ya en ejecución…) → 409.

    El registro se lee de ``self.server._registry`` (inyectado por
    :class:`_FrontendServer`); si es ``None`` se usa el singleton por defecto
    (:func:`get_default_registry`).
    """

    # ------------------------------------------------------------------ utils

    @property
    def _registry(self):
        """Registro inyectado; ``None`` → singleton por defecto."""
        registry = getattr(self.server, "_registry", None)
        if registry is None:
            registry = get_default_registry()
        return registry

    @property
    def _vision(self):
        """Orquestador de visión/imagen ligado al registro inyectado.

        Se crea de forma diferida y se cachea en el servidor
        (``server._vision_orchestrator``): sus métodos bloqueantes
        (:meth:`~jarvis_pro.vision_orchestrator.VisionOrchestrator.
        activate_vision`, ``activate_image``, ``restore``) se invocan desde
        hilos de trabajo —el servidor HTTP nunca se bloquea— y el mismo
        orquestador serializa activaciones concurrentes con su propio lock.
        """
        orchestrator = getattr(self.server, "_vision_orchestrator", None)
        if orchestrator is None:
            orchestrator = VisionOrchestrator(registry=self._registry)
            self.server._vision_orchestrator = orchestrator
        return orchestrator

    @property
    def _calendar(self):
        """Almacén persistente de calendario ligado al servidor.

        Se crea de forma diferida y se cachea en el servidor
        (``server._calendar_store``). El singleton del módulo
        (:func:`~jarvis_pro.ai_console.calendar_store.get_default_store`)
        serializa el acceso concurrentes al JSON con su propio lock.
        """
        store = getattr(self.server, "_calendar_store", None)
        if store is None:
            store = calendar_store.get_default_store()
            self.server._calendar_store = store
        return store

    @property
    def _session_manager(self):
        """Gestor de la sesión activa global ligado al servidor.

        El handler HTTP se instancia por petición (``ThreadingHTTPServer``),
        de modo que el estado compartido no puede vivir en el handler: se
        delega en el singleton de módulo
        (:func:`~jarvis_pro.ai_console.session_manager.get_default_manager`),
        que serializa el acceso al JSON con su propio lock.
        """
        return session_manager.get_default_manager()

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_error(self, status: int, message: str) -> None:
        self._send_json(status, {"ok": False, "error": message})

    def _service_error(self, exc: ServiceError) -> None:
        """Mapea un :class:`ServiceError` a un código HTTP y responde."""
        text = str(exc)
        if text.startswith("Servicio desconocido"):
            self._send_error(404, text)
        elif (text.startswith("No se encuentra el ejecutable")
              or text.startswith("Error del sistema al lanzar")):
            self._send_error(500, text)
        else:
            self._send_error(409, text)

    def _body_length(self) -> int:
        try:
            return max(0, int(self.headers.get("Content-Length", 0) or 0))
        except ValueError:
            return 0

    def _reject_chunked(self) -> bool:
        """``True`` si la petición trae ``Transfer-Encoding: chunked``.

        Este servidor no puede delimitar un cuerpo ``chunked`` sin desincronizar
        el ``keep-alive`` (todo el código asume ``Content-Length``), así que se
        responde 411 explícito antes de leer nada.
        """
        encoding = (self.headers.get("Transfer-Encoding") or "").lower()
        if "chunked" in encoding:
            self._send_error(
                411, "Transfer-Encoding: chunked no admitido; use "
                     "Content-Length.")
            return True
        return False

    def _authorized(self) -> bool:
        """``True`` si la petición puede continuar sin más comprobaciones.

        Loopback queda exento (la propia ventana pywebview). Para el resto de
        orígenes se admite cualquiera de las siguientes:

        - una cookie de sesión opaca (``jarvis_session``) válida emitida por
          el proxy (:meth:`_proxy`), que autoriza peticiones como
          ``EventSource`` que no pueden llevar cabecera ``X-Jarvis-Token``;
        - el token de acceso del servidor (``self.server._token``, inyectado
          por :class:`_FrontendServer`) en el header ``X-Jarvis-Token`` o en
          la query ``?token=``.

        Fail-closed: si el servidor no tiene token configurado, toda petición
        remota sin cookie se deniega. La comparación es en tiempo constante
        (:func:`secrets.compare_digest`).
        """
        client = self.client_address[0] if self.client_address else ""
        if _is_loopback(client):
            return True
        if self._sessions.is_valid(self._cookie_value()):
            return True
        expected = getattr(self.server, "_token", None)
        if not expected:
            return False
        candidate = self.headers.get("X-Jarvis-Token")
        if not candidate:
            candidate = self._query_token(urlparse(self.path))
        if not candidate:
            return False
        return secrets.compare_digest(str(candidate), str(expected))

    def _deny_unauthorized(self) -> None:
        """Responde 401 en JSON con el mismo contrato ``{ok, error}``."""
        self._send_error(
            401, "No autorizado: falta el token de acceso de la consola.")

    # ------------------------------------------------------ proxy /opencode

    @property
    def _sessions(self) -> _SessionStore:
        """Almacén de sesiones opacas del servidor.

        :class:`_FrontendServer` lo crea de forma eagerly en ``__init__``
        (``self._httpd._session_store = _SessionStore()``), así que la ruta
        normal es acceso directo sin carrera. El fallback solo cubre la
        instanciación del handler fuera de ``_FrontendServer`` (p. ej. tests).
        """
        store = getattr(self.server, "_session_store", None)
        if store is None:
            store = _SessionStore()
            self.server._session_store = store
        return store

    @staticmethod
    def _is_opencode_path(path: str) -> bool:
        """``True`` si ``path`` pertenece al proxy inverso de OpenCode."""
        return (path == _OPENCODE_PREFIX
                or path.startswith(_OPENCODE_PREFIX + "/"))

    def _cookie_value(self) -> str | None:
        """Valor de la cookie ``jarvis_session``, si la petición la trae."""
        header = self.headers.get("Cookie")
        if not header:
            return None
        for part in header.split(";"):
            name, _, value = part.partition("=")
            if name.strip() == _SESSION_COOKIE:
                return value.strip()
        return None

    def _session_cookie_header(self, token: str) -> str:
        """Cookie ``Set-Cookie`` con la sesión opaca emitida por el proxy.

        Atributos: ``Path=/; HttpOnly; SameSite=Strict; Max-Age=12h`` y
        cookie host-only (sin ``Domain``, valor por defecto del navegador).

        Decisión F02-T04 (auditoría): **no se incluye ``Secure``**. El
        servidor se sirve por HTTP sin TLS en todas sus rutas de acceso
        (loopback, IP de LAN y Tailscale); con ``Secure`` los navegadores
        descartarían la cookie en orígenes ``http://`` no confiables y el
        acceso remoto (EventSource/fetch de ``web/``) caería con 401.
        ``SameSite=Strict`` es suficiente porque todos los flujos de la
        consola son same-origin (el canje 302 del token es una navegación
        top-level al propio sitio). La exposición residual queda acotada:
        loopback no es sniffeable por terceros, Tailscale cifra el enlace,
        la autenticación es fail-closed, la cookie es HttpOnly y caduca en
        12 h con purga activa. Si se despliega con HTTPS (reverse proxy) o
        con binding exclusivo loopback, añadir ``Secure`` aquí — ver
        ``FASE_11``/despliegue del checkpoint.
        """
        return (f"{_SESSION_COOKIE}={token}; Path=/; HttpOnly; "
                f"SameSite=Strict; Max-Age={_SESSION_TTL_S}")

    def _query_token(self, parsed) -> str | None:
        """Token de acceso presentado en la query (``?token=...``)."""
        for key, value in parse_qsl(parsed.query):
            if key == "token":
                return value
        return None

    def _valid_console_token(self, candidate: str | None) -> bool:
        """``True`` si ``candidate`` coincide con el token del servidor."""
        expected = getattr(self.server, "_token", None)
        if not expected or not candidate:
            return False
        return secrets.compare_digest(str(candidate), str(expected))

    def _redirect_with_session(self, parsed, location: str) -> None:
        """Emite una sesión opaca y responde 302 a ``location`` sin query.

        La cookie ``jarvis_session`` queda asociada al token recién emitido
        en :class:`_SessionStore`, de modo que las peticiones siguientes
        (EventSource, fetch) van autorizadas por cookie sin repetir el token
        de acceso en la URL.
        """
        session = self._sessions.issue()
        self.send_response(302)
        self.send_header("Location", location)
        self.send_header("Set-Cookie", self._session_cookie_header(session))
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _session_gate_denied(self, parsed, method: str) -> bool:
        """Gate de sesión activa global para los prompts del proxy de OpenCode.

        Bloquea (409) los verbos con cuerpo POST/PUT/PATCH/DELETE sobre
        ``/session/<id>/prompt`` o ``/session/<id>/prompt_async`` cuando
        ``<id>`` no coincide con la sesión activa global. Devuelve ``True``
        si la petición fue rechazada y no debe reenviarse al upstream.

        Falla abierta si el estado no puede leerse o aún no hay sesión
        creada: el gate es una conveniencia de UI, no un control de acceso.
        """
        if method not in ("POST", "PUT", "PATCH", "DELETE"):
            return False
        match = _SESSION_PROMPT_RE.match(parsed.path[len(_OPENCODE_PREFIX):])
        if match is None:
            return False
        requested_id = unquote(match.group(1))
        try:
            state = self._session_manager.get_state()
        except Exception:
            _LOG.exception("No se pudo leer la sesión global; gate abierto.")
            return False
        if state is None or state.get("session_id") == requested_id:
            return False
        # Rechazo: consumir el cuerpo (si lo hay) y responder 409. El
        # frontend se reconcilia por su cuenta (GET /api/session/state y el
        # SSE); el 409 no incluye el estado ni el id de la sesión activa
        # para no exponerlos en una respuesta de error (F02-T01b).
        if self._body_length() > 0:
            self.rfile.read(self._body_length())
        self._send_json(409, {
            "ok": False,
            "error": "session_conflict",
            "message": "La sesión solicitada no es la sesión activa global.",
        })
        return True

    def _proxy(self, parsed, method: str = "") -> None:
        """Rutea la petición al proxy inverso de ``opencode serve``.

        ``method`` es el verbo HTTP (GET/POST/PUT/PATCH/DELETE/HEAD); vacío
        se usa ``self.command``. Desde loopback se reenvía directamente (la
        propia ventana pywebview). Desde un origen remoto: cookie de sesión
        válida → reenvío directo; token de acceso válido en un GET con query
        → se emite la cookie y se responde 302 a la misma ruta sin query (el
        token no queda en el historial y las peticiones siguientes, como
        ``EventSource``, van autorizadas por cookie); token válido en el
        resto de casos → reenvío directo; sin token → 401.

        El control de acceso se resuelve primero (auth primero, consumir
        body después) y solo después se aplica el gate de sesión activa
        global: un prompt dirigido a una sesión que no es la activa se
        rechaza con 409 ``session_conflict`` (ver
        :meth:`_session_gate_denied`), antes de reenviar el cuerpo al
        upstream.
        """
        method = method or self.command
        client = self.client_address[0] if self.client_address else ""
        if _is_loopback(client) or self._sessions.is_valid(self._cookie_value()):
            authenticated = True
        else:
            token = self._query_token(parsed) or self.headers.get("X-Jarvis-Token")
            if self._valid_console_token(token) and method == "GET" and parsed.query:
                self._redirect_with_session(parsed, parsed.path)
                return
            authenticated = self._valid_console_token(token)
        if not authenticated:
            self._deny_unauthorized()
            return
        if self._session_gate_denied(parsed, method):
            return
        self._relay(parsed)

    def _relay(self, parsed) -> None:
        """Reenvía la petición al upstream y copia la respuesta al cliente.

        Se conserva la query; el cuerpo se reenvía en los métodos con
        cuerpo (POST/PUT/PATCH/DELETE). Las cabeceras de salto, ``host``
        y las credenciales de la consola (``cookie``, ``x-jarvis-token``,
        ``authorization``) se descartan
        (:data:`_REQUEST_STRIP_HEADERS`; ``http.client`` fija el ``Host``
        correcto hacia el upstream). Sin servidor vivo → 503; fallo de
        conexión o reenvío → 502.
        """
        upstream = getattr(self.server, "_opencode", None)
        if upstream is None or not upstream.is_alive():
            self._send_error(503, _PROXY_UNAVAILABLE_MSG)
            return
        base = urlparse(upstream.base_url)
        target = parsed.path[len(_OPENCODE_PREFIX):] or "/"
        if parsed.query:
            target += "?" + parsed.query
        body = None
        if self.command in ("POST", "PUT", "PATCH", "DELETE"):
            length = self._body_length()
            if length > 0:
                body = self.rfile.read(length)
        headers = {key: value for key, value in self.headers.items()
                   if key.lower() not in _REQUEST_STRIP_HEADERS}
        conn = http.client.HTTPConnection(base.hostname or "127.0.0.1",
                                          base.port or 80, timeout=None)
        try:
            conn.request(self.command, target, body=body, headers=headers)
            resp = conn.getresponse()
        except (http.client.HTTPException, OSError):
            _LOG.exception("Error al conectar con opencode serve (proxy)")
            conn.close()
            self._send_error(502, _PROXY_BAD_GATEWAY_MSG)
            return
        self._send_upstream_response(resp, conn)

    def _send_upstream_response(self, resp, conn) -> None:
        """Copia la respuesta del upstream al cliente y cierra todo.

        Las respuestas SSE (``text/event-stream``) se copian en trozos con
        ``read1`` y se envían de inmediato (``content-length`` se descarta:
        bajo HTTP/1.0 el cierre de la conexión delimita el flujo). El resto
        se copia íntegro con :func:`shutil.copyfileobj`, conservando
        ``content-length`` y ``content-encoding``. Un corte del upstream
        (``http.client.HTTPException``, p. ej. ``IncompleteRead``) se
        registra a nivel debug sin traceback. Siempre se cierran
        ``resp`` y ``conn``.
        """
        try:
            content_type = resp.getheader("Content-Type", "")
            strip = (_SSE_STRIP_HEADERS if "text/event-stream"
                     in content_type else _RESPONSE_STRIP_HEADERS)
            self.send_response(resp.status, resp.reason or "")
            for key, value in resp.getheaders():
                if key.lower() not in strip:
                    self.send_header(key, value)
            self.end_headers()
            if "text/event-stream" in content_type:
                while True:
                    chunk = resp.read1(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    self.wfile.flush()
            else:
                shutil.copyfileobj(resp, self.wfile)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except http.client.HTTPException as exc:
            # opencode serve murió a mitad de la respuesta (típico en SSE:
            # IncompleteRead): se corta la copia sin traceback.
            _LOG.debug("Corte de la respuesta del upstream (proxy): %s", exc)
        finally:
            resp.close()
            conn.close()

    # ------------------------------------------------------------------- GET

    def do_GET(self):  # noqa: N802 (API de http.server)
        parsed = urlparse(self.path)
        path = parsed.path
        # Proxy inverso de OpenCode: se rutea antes que el resto.
        if self._is_opencode_path(path):
            self._proxy(parsed, "GET")
            return
        # Página principal con ?token= válido desde un origen remoto: se emite
        # la cookie de sesión y se responde 302 sin query, de modo que el token
        # no queda en el historial ni en el referer.
        if (path == "/" or path == "/index.html") and parsed.query:
            token = self._query_token(parsed)
            if self._valid_console_token(token):
                self._redirect_with_session(parsed, path)
                return
        # Página principal y API: requieren token salvo desde loopback.
        if (path == "/" or path == "/index.html"
                or path.startswith("/api/")):
            if not self._authorized():
                self._deny_unauthorized()
                return
        if path == "/api/services":
            self._handle_list()
            return
        if path == "/api/services/logs":
            self._handle_logs(parse_qs(parsed.query))
            return
        if path == "/api/orchestrator/health":
            self._handle_orchestrator_health()
            return
        if path == "/api/cyber/status":
            self._handle_cyber_status()
            return
        if path == "/api/gemini/status":
            self._handle_gemini_status()
            return
        if path == "/api/vision/status":
            self._handle_vision_status()
            return
        if path.startswith("/api/vision/output/"):
            self._handle_vision_output(
                unquote(path[len("/api/vision/output/"):]))
            return
        if path == "/api/calendar/events":
            self._handle_calendar_list(parse_qs(parsed.query))
            return
        if path == "/api/session/state":
            self._handle_session_state()
            return
        if path == "/api/session/events":
            self._handle_session_events()
            return
        if path.startswith("/api/"):
            self._send_error(404, f"Ruta no encontrada: {path}")
            return
        # Assets estáticos (UI/JS/vendor/favicon): deliberadamente sin auth
        # (decisión F02-T04). No contienen secretos (verificado en F02-T02b)
        # y toda la superficie sensible (/, /index.html, /api/*, /opencode/*)
        # ya está gateada por token/cookie. Auth aquí solo añadiría riesgo de
        # ruptura sin ganancia de confidencialidad.
        super().do_GET()

    # ------------------------------------------------------------------ POST

    def do_POST(self):  # noqa: N802 (API de http.server)
        if self._reject_chunked():
            return
        parsed = urlparse(self.path)
        path = parsed.path
        # Proxy inverso de OpenCode: se rutea antes que el resto.
        if self._is_opencode_path(path):
            self._proxy(parsed, "POST")
            return
        # API POST: token obligatorio salvo desde loopback. Se consume el
        # cuerpo antes de responder para no romper la conexión con el cliente.
        if path.startswith("/api/") and not self._authorized():
            if self._body_length() > 0:
                self.rfile.read(self._body_length())
            self._deny_unauthorized()
            return
        if path == "/api/services/swap":
            self._handle_swap()
            return
        if path == "/api/gemini/ask":
            self._handle_gemini_ask()
            return
        if path == "/api/vision/activate":
            self._handle_vision_activate()
            return
        if path == "/api/vision/restore":
            self._handle_vision_restore()
            return
        if path == "/api/vision/analyze":
            self._handle_vision_analyze()
            return
        if path == "/api/vision/generate":
            self._handle_vision_generate()
            return
        if path == "/api/calendar/events":
            self._handle_calendar_add()
            return
        if path == "/api/cyber/toggle":
            self._handle_cyber_toggle()
            return
        if path == "/api/session/new":
            self._handle_session_new()
            return
        parts = path.strip("/").split("/")
        if (len(parts) == 4 and parts[0] == "api" and parts[1] == "services"
                and parts[3] in ("start", "stop")):
            self._handle_action(parts[2], parts[3])
            return
        # POST no reconocido: consumir el cuerpo y responder 404 en JSON.
        if self._body_length() > 0:
            self.rfile.read(self._body_length())
        self._send_error(404, f"Ruta no encontrada: {path}")

    def do_PUT(self):  # noqa: N802 (API de http.server)
        if self._reject_chunked():
            return
        parsed = urlparse(self.path)
        path = parsed.path
        # Proxy inverso de OpenCode: se rutea antes que el resto.
        if self._is_opencode_path(path):
            self._proxy(parsed, "PUT")
            return
        # API PUT: token obligatorio salvo desde loopback. Se consume el
        # cuerpo antes de responder para no romper la conexión con el cliente.
        if path.startswith("/api/") and not self._authorized():
            if self._body_length() > 0:
                self.rfile.read(self._body_length())
            self._deny_unauthorized()
            return
        if path == "/api/session/active":
            self._handle_session_activate()
            return
        prefix = "/api/calendar/events/"
        if path.startswith(prefix):
            event_id = unquote(path[len(prefix):])
            if event_id:
                self._handle_calendar_update(event_id)
                return
        # PUT no reconocido: consumir el cuerpo y responder 404 en JSON.
        if self._body_length() > 0:
            self.rfile.read(self._body_length())
        self._send_error(404, f"Ruta no encontrada: {path}")

    def do_DELETE(self):  # noqa: N802 (API de http.server)
        if self._reject_chunked():
            return
        parsed = urlparse(self.path)
        path = parsed.path
        # Proxy inverso de OpenCode: se rutea antes que el resto.
        if self._is_opencode_path(path):
            self._proxy(parsed, "DELETE")
            return
        # API DELETE: token obligatorio salvo desde loopback. Se consume el
        # cuerpo antes de responder para no romper la conexión con el cliente.
        if path.startswith("/api/") and not self._authorized():
            if self._body_length() > 0:
                self.rfile.read(self._body_length())
            self._deny_unauthorized()
            return
        prefix = "/api/calendar/events/"
        if path.startswith(prefix):
            event_id = unquote(path[len(prefix):])
            if event_id:
                self._handle_calendar_delete(event_id)
                return
        self._send_error(404, f"Ruta no encontrada: {path}")

    # ------------------------------------------------------------------ PATCH

    def do_PATCH(self):  # noqa: N802 (API de http.server)
        if self._reject_chunked():
            return
        parsed = urlparse(self.path)
        path = parsed.path
        # Proxy inverso de OpenCode: se rutea antes que el resto.
        if self._is_opencode_path(path):
            self._proxy(parsed, "PATCH")
            return
        # PATCH no reconocido: consumir el cuerpo y responder 404 en JSON.
        if self._body_length() > 0:
            self.rfile.read(self._body_length())
        self._send_error(404, f"Ruta no encontrada: {path}")

    # ------------------------------------------------------------------- HEAD

    def do_HEAD(self):  # noqa: N802 (API de http.server)
        parsed = urlparse(self.path)
        path = parsed.path
        # Proxy inverso de OpenCode: HEAD se reenvía como GET sin cuerpo; la
        # respuesta del upstream (cabeceras y estado, sin body) se copia tal
        # cual. Para el resto se conserva el comportamiento estático estándar.
        if self._is_opencode_path(path):
            self._proxy(parsed, "HEAD")
            return
        super().do_HEAD()

    # ---------------------------------------------------------------- OPTIONS

    def do_OPTIONS(self):  # noqa: N802 (API de http.server)
        # El frontend y /api y /opencode se sirven en el mismo origen, así que
        # no hay preflights CORS legítimos; se responde 405 en JSON.
        self._send_error(405, "Método no permitido.")

    # ----------------------------------------------------------- handlers

    def _handle_list(self) -> None:
        try:
            services = self._registry.get_status()
        except Exception:
            _LOG.exception("Error al listar los servicios")
            self._send_error(500, "Error interno al listar los servicios.")
            return
        self._send_json(200, {"ok": True, "services": services})

    def _handle_orchestrator_health(self) -> None:
        """Proxy de salud del orquestador para el gate de la consola."""
        port = _orchestrator_port()
        if port is None:
            self._send_error(
                500, "El servicio orquestador no está configurado en SERVICES.")
            return
        self._send_json(200, _probe_orchestrator(port))

    def _handle_cyber_status(self) -> None:
        """Estado del modo ciber del orquestador para el frontend."""
        state = self._registry.state_of(_ORQUESTADOR_NAME)
        lora = str(LORA_CYBER) if LORA_CYBER.exists() else None
        self._send_json(200, {
            "ok": True,
            "cyber": bool(_CYBER_ENABLED),
            "lora": lora,
            "orchestrator_running": (
                state in (STATE_STARTING, STATE_RUNNING)),
        })

    def _handle_cyber_toggle(self) -> None:
        """Conmuta el modo ciber del orquestador y lo reinicia con el nuevo
        comando si estaba en marcha."""
        global _CYBER_ENABLED
        length = self._body_length()
        if length > 0:
            self.rfile.read(length)
        _CYBER_ENABLED = not _CYBER_ENABLED
        enable = _CYBER_ENABLED
        registry = self._registry
        try:
            entry = registry.entry_of(_ORQUESTADOR_NAME)
            registry.replace_entry(
                _ORQUESTADOR_NAME,
                command=_cyber_command(entry.command, enable),
                cyber_mode=enable and LORA_CYBER.exists(),
            )
            restarting = False
            state = registry.state_of(_ORQUESTADOR_NAME)
            if state in (STATE_STARTING, STATE_RUNNING):
                registry.stop_service(_ORQUESTADOR_NAME)
                registry.start_service(
                    _ORQUESTADOR_NAME,
                    env={"JARVIS_CYBER_MODE": "1" if enable else "0"},
                )
                restarting = True
        except ServiceError as exc:
            self._service_error(exc)
            return
        except Exception:
            _LOG.exception(
                "Error al conmutar el modo ciber del orquestador")
            self._send_error(500, "Error interno al conmutar el modo ciber.")
            return
        self._send_json(
            200, {"ok": True, "cyber": enable, "restarting": restarting})

    def _handle_logs(self, query: dict) -> None:
        ids = query.get("id") or []
        if not ids or not ids[0]:
            self._send_error(400, "Falta el parámetro 'id'.")
            return
        service_id = ids[0]
        # tail ausente o inválido → valor por defecto del registro; el clamp
        # (0.._LOG_TAIL_MAX) lo hace log_tail().
        tail: Optional[int] = None
        raw_tail = (query.get("tail") or [None])[0]
        if raw_tail is not None:
            try:
                tail = int(raw_tail)
            except ValueError:
                tail = None
        try:
            lines = self._registry.log_tail(service_id, tail)
        except ServiceError as exc:
            self._service_error(exc)
            return
        except Exception:
            _LOG.exception("Error al leer el log de '%s'", service_id)
            self._send_error(
                500, f"Error interno al leer el log de '{service_id}'.")
            return
        self._send_json(
            200, {"ok": True, "service": service_id, "lines": lines})

    def _handle_action(self, service_id: str, action: str) -> None:
        try:
            registry = self._registry
            if action == "start":
                registry.start_service(service_id)
            else:
                registry.stop_service(service_id)
        except ServiceError as exc:
            self._service_error(exc)
            return
        except Exception:
            _LOG.exception("Error en '%s' de '%s'", action, service_id)
            self._send_error(
                500, f"Error interno en '{action}' de '{service_id}'.")
            return
        self._send_json(
            200, {"ok": True, "service": service_id, "action": action})

    def _handle_swap(self) -> None:
        length = self._body_length()
        raw = self.rfile.read(length) if length > 0 else b""
        try:
            data = json.loads(raw.decode("utf-8")) if raw else None
        except (ValueError, UnicodeDecodeError):
            data = None
        if not isinstance(data, dict):
            self._send_error(
                400,
                'Cuerpo JSON inválido: se espera {"stop": ..., "start": ...}.')
            return
        stop_id, start_id = data.get("stop"), data.get("start")
        if not isinstance(stop_id, str) or not isinstance(start_id, str):
            self._send_error(400, "Faltan los campos 'stop'/'start'.")
            return
        try:
            self._registry.swap_service(stop_id, start_id)
        except ServiceError as exc:
            self._service_error(exc)
            return
        except Exception:
            _LOG.exception("Error en el swap '%s' -> '%s'", stop_id, start_id)
            self._send_error(500, "Error interno en el swap de servicios.")
            return
        self._send_json(
            200, {"ok": True, "stopped": stop_id, "started": start_id})

    # --------------------------------------------------------------- Gemini

    def _handle_gemini_status(self) -> None:
        """Estado de la configuración de Gemini para la vista "Gemini"."""
        try:
            self._send_json(200, gemini_bridge.status())
        except Exception:
            _LOG.exception("Error al consultar el estado de Gemini")
            self._send_error(500, "Error interno al consultar Gemini.")

    def _handle_gemini_ask(self) -> None:
        """``POST /api/gemini/ask`` → respuesta de Gemini (bridge opcional)."""
        length = self._body_length()
        raw = self.rfile.read(length) if length > 0 else b""
        try:
            data = json.loads(raw.decode("utf-8")) if raw else None
        except (ValueError, UnicodeDecodeError):
            data = None
        if not isinstance(data, dict):
            self._send_error(
                400,
                'Cuerpo JSON inválido: se espera {"prompt": ..., "path": ...}.'
            )
            return
        prompt = data.get("prompt")
        path = data.get("path")
        if not isinstance(prompt, str) or not prompt.strip():
            self._send_error(400, "Falta el campo 'prompt'.")
            return
        if path is not None and not isinstance(path, str):
            self._send_error(400, "El campo 'path' debe ser una cadena.")
            return
        try:
            result = gemini_bridge.ask(prompt, path or None)
        except gemini_bridge.GeminiError as exc:
            # El bridge ya trae el código HTTP sugerido (400/403/429/502/503).
            self._send_error(exc.status, str(exc))
            return
        except Exception:
            _LOG.exception("Error inesperado en /api/gemini/ask")
            self._send_error(500, "Error interno al consultar Gemini.")
            return
        self._send_json(200, {"ok": True, **result})

    # -------------------------------------------------------- Visión/imagen

    def _handle_vision_status(self) -> None:
        """Estado de los servicios de visión/imagen para la vista "Visión".

        Filtra el registro a ``qwen-rapido``, ``vision`` y ``comfyui`` y los
        expone indexados por id (``services.vision.state``, …): el frontend
        sondea esta ruta para conocer disponibilidad y el progreso de un
        arranque lanzado en segundo plano. Además expone el estado de los
        trabajos ``analyze``/``generate`` en el campo ``jobs``.
        """
        try:
            statuses = self._registry.get_status()
        except Exception:
            _LOG.exception("Error al consultar el estado de visión/imagen")
            self._send_error(500, "Error interno al consultar el estado de visión.")
            return
        services = {entry["id"]: entry for entry in statuses
                    if entry.get("id") in _VISION_SERVICE_IDS}
        with _vision_jobs_lock:
            jobs = {name: dict(job) for name, job in _vision_jobs.items()}
        self._send_json(200, {"ok": True, "services": services, "jobs": jobs})

    def _handle_vision_activate(self) -> None:
        """``POST /api/vision/activate`` → activa visión o imagen sin bloquear.

        El arranque real (que puede tardar hasta ``VISION_STARTUP_TIMEOUT``)
        se lanza en un hilo de trabajo; la respuesta inmediata indica que el
        servicio queda en ``starting`` y el cliente sondea
        ``/api/vision/status``. Los errores previsibles se responden ya en el
        hilo HTTP: ``kind`` inválido o JSON no válido → 400, servicio
        desconocido → 404, servicio no disponible (instalación pendiente) →
        503. Si el servicio ya está arrancándose o en marcha, la llamada es
        idempotente y responde 200 sin relanzar (mismo criterio que el
        orquestador).
        """
        length = self._body_length()
        raw = self.rfile.read(length) if length > 0 else b""
        try:
            data = json.loads(raw.decode("utf-8")) if raw else None
        except (ValueError, UnicodeDecodeError):
            data = None
        if not isinstance(data, dict):
            self._send_error(
                400,
                'Cuerpo JSON inválido: se espera {"kind": "vision"|"image"}.')
            return
        kind = data.get("kind")
        if kind not in ("vision", "image"):
            self._send_error(400, "El campo 'kind' debe ser 'vision' o 'image'.")
            return
        service_id = SERVICE_VISION if kind == "vision" else SERVICE_COMFYUI
        try:
            entry = self._registry.entry_of(service_id)
        except ServiceError as exc:
            self._service_error(exc)  # servicio desconocido → 404
            return
        if not entry.available:
            self._send_error(
                503,
                f"'{service_id}' no está disponible "
                "(su instalación está pendiente).")
            return
        state = self._registry.state_of(service_id)
        if state in (STATE_STARTING, STATE_RUNNING):
            self._send_json(
                200, {"ok": True, "service": service_id, "state": state,
                      "message": f"'{service_id}' ya está activo."})
            return
        # Arranque en segundo plano: el registro transiciona
        # starting → running/error y el cliente lo observa sondeando
        # /api/vision/status.
        orchestrator = self._vision
        threading.Thread(
            target=self._run_vision_activate,
            args=(orchestrator, service_id),
            name=f"vision-activate-{service_id}",
            daemon=True).start()
        self._send_json(
            200, {"ok": True, "service": service_id, "state": "starting",
                  "message": ("Arranque en curso; consulta /api/vision/status "
                              "para ver el progreso.")})

    def _run_vision_activate(self, orchestrator, service_id: str) -> None:
        """Ejecuta la activación en el hilo de trabajo; los fallos se registran.

        El resultado lo observa el cliente sondeando ``/api/vision/status``:
        el registro transiciona ``starting`` → ``running``/``error`` con el
        detalle del fallo en ``error`` de la entrada del servicio.
        """
        try:
            if service_id == SERVICE_VISION:
                orchestrator.activate_vision()
            else:
                orchestrator.activate_image()
        except ServiceError as exc:
            _LOG.warning("Activación de '%s' fallida: %s", service_id, exc)
        except Exception:
            _LOG.exception("Error inesperado activando '%s'", service_id)

    def _handle_vision_restore(self) -> None:
        """``POST /api/vision/restore`` → libera VRAM y relanza ``qwen-rapido``.

        ``restore()`` es best-effort (detener servicios parados no es error y
        el relanzamiento de ``qwen-rapido`` no propaga fallos), así que se
        lanza en un hilo de trabajo y la respuesta es inmediata; el resultado
        se observa sondeando ``/api/vision/status``.
        """
        length = self._body_length()
        if length > 0:
            self.rfile.read(length)
        orchestrator = self._vision
        threading.Thread(target=orchestrator.restore,
                         name="vision-restore", daemon=True).start()
        self._send_json(
            200, {"ok": True, "action": "restore",
                  "message": ("Servicios de visión/imagen detenidos; "
                              "qwen-rapido se relanza en segundo plano.")})

    def _handle_vision_analyze(self) -> None:
        """``POST /api/vision/analyze`` → describe una imagen sin bloquear.

        ``analyze_image`` es bloqueante (arranca el servicio de visión y puede
        tardar minutos), así que se lanza en un hilo de trabajo y el estado se
        publica en ``_vision_jobs["analyze"]``; la respuesta es inmediata y el
        cliente sondea ``/api/vision/status`` (campo ``jobs``). Un segundo
        lanzamiento mientras hay uno en curso se rechaza con 409. La ruta se
        valida en el hilo HTTP: JSON inválido o ``image_path`` ausente → 400,
        ruta inexistente o que no es fichero → 400.
        """
        length = self._body_length()
        raw = self.rfile.read(length) if length > 0 else b""
        try:
            data = json.loads(raw.decode("utf-8")) if raw else None
        except (ValueError, UnicodeDecodeError):
            data = None
        if not isinstance(data, dict):
            self._send_error(
                400, 'Cuerpo JSON inválido: se espera {"image_path": "..."}.'
            )
            return
        image_path = data.get("image_path")
        if not isinstance(image_path, str) or not image_path.strip():
            self._send_error(400, "Falta el campo 'image_path'.")
            return
        path = Path(image_path)
        if not path.is_file():
            self._send_error(
                400,
                f"La imagen no existe o no es un fichero: {image_path}")
            return
        self._start_vision_job(
            "analyze",
            lambda: self._vision.analyze_image(image_path),
            "Análisis de imagen")

    def _handle_vision_generate(self) -> None:
        """``POST /api/vision/generate`` → genera una imagen sin bloquear.

        Igual que ``analyze`` pero con ComfyUI: el job
        ``_vision_jobs["generate"]`` guarda al terminar la ruta absoluta del
        fichero generado y su nombre base (para que el frontend pueda pedir
        ``/api/vision/output/<filename>``). ``prompt`` ausente o vacío → 400.
        """
        length = self._body_length()
        raw = self.rfile.read(length) if length > 0 else b""
        try:
            data = json.loads(raw.decode("utf-8")) if raw else None
        except (ValueError, UnicodeDecodeError):
            data = None
        if not isinstance(data, dict):
            self._send_error(
                400, 'Cuerpo JSON inválido: se espera {"prompt": "..."}.'
            )
            return
        prompt = data.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            self._send_error(400, "Falta el campo 'prompt'.")
            return
        self._start_vision_job(
            "generate", lambda: self._generate_image_job(prompt),
            "Generación de imagen")

    def _generate_image_job(self, prompt: str) -> dict:
        """Ejecuta ``generate_image`` y devuelve ruta absoluta + nombre base."""
        path = Path(self._vision.generate_image(prompt)).resolve()
        return {"path": str(path), "filename": path.name}

    def _start_vision_job(self, job: str, call: Callable[[], object],
                          label: str) -> None:
        """Lanza ``call`` en un hilo de trabajo registrando el estado en ``job``.

        Si ya hay un trabajo del mismo nombre en ``processing`` responde 409;
        si no, transiciona a ``processing``, lanza el hilo y responde 200. El
        resultado (``done``) o el fallo (``error``) quedan visibles en
        ``GET /api/vision/status``.
        """
        with _vision_jobs_lock:
            if _vision_jobs[job]["state"] == "processing":
                busy = True
            else:
                _vision_jobs[job].update(
                    {"state": "processing", "result": None, "error": None,
                     "started_at": time.time()})
                busy = False
        if busy:
            self._send_error(
                409,
                f"Ya hay un trabajo de {label.lower()} en curso; "
                "espera a que termine.")
            return
        threading.Thread(target=self._run_vision_job, args=(job, call, label),
                         name=f"vision-{job}", daemon=True).start()
        self._send_json(200, {"ok": True, "job": job, "state": "processing"})

    def _run_vision_job(self, job: str, call: Callable[[], object],
                        label: str) -> None:
        """Ejecuta el trabajo en el hilo; publica el resultado o el error.

        El ``restore`` best-effort post-análisis/generación ya lo gestiona
        ``analyze_image``/``generate_image`` en su ``finally`` interno.
        """
        try:
            result = call()
        except Exception as exc:
            _LOG.exception("Trabajo '%s' (%s) fallido", job, label)
            message = str(exc) or exc.__class__.__name__
            with _vision_jobs_lock:
                _vision_jobs[job].update({"state": "error", "error": message})
            return
        with _vision_jobs_lock:
            _vision_jobs[job].update({"state": "done", "result": result})

    def _handle_vision_output(self, name: str) -> None:
        """``GET /api/vision/output/<nombre>`` → fichero de ``COMFYUI_DIR/output``.

        Valida el nombre (no vacío, sin ``/``, ``\\`` ni ``..``) y que la ruta
        resuelta quede dentro de ``output`` y exista. El Content-Type se elige
        por extensión (png/jpeg/gif/webp/bmp); cualquier otra extensión → 400.
        """
        if not name or "/" in name or "\\" in name or ".." in name:
            self._send_error(400, "Nombre de fichero no válido.")
            return
        output_dir = Path(COMFYUI_DIR) / "output"
        try:
            target = (output_dir / name).resolve()
            target.relative_to(output_dir.resolve())
        except (ValueError, OSError):
            self._send_error(400, "Nombre de fichero no válido.")
            return
        if not target.is_file():
            self._send_error(
                404, f"No existe el fichero: {name}")
            return
        mime = _OUTPUT_MIME.get(target.suffix.lower())
        if mime is None:
            self._send_error(
                400,
                f"Extensión no soportada '{target.suffix}' "
                f"(válidas: {', '.join(sorted(_OUTPUT_MIME))}).")
            return
        try:
            body = target.read_bytes()
        except OSError:
            _LOG.exception("Error al leer el fichero generado '%s'", target)
            self._send_error(500, "Error interno al leer el fichero.")
            return
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    # ------------------------------------------------------------ Calendario

    def _read_json_body(self) -> Optional[dict]:
        """Lee el cuerpo de la petición y lo parsea como objeto JSON.

        Returns:
            El diccionario parseado, o ``None`` si el cuerpo está vacío, no
            es UTF-8 válido, no es JSON o no es un objeto.
        """
        length = self._body_length()
        raw = self.rfile.read(length) if length > 0 else b""
        if not raw:
            return None
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None
        return data if isinstance(data, dict) else None

    def _handle_calendar_list(self, query: dict) -> None:
        """``GET /api/calendar/events?from=&to=`` → eventos del calendario."""
        start = (query.get("from") or [None])[0]
        end = (query.get("to") or [None])[0]
        try:
            events = self._calendar.list_events(start, end)
        except calendar_store.CalendarError as exc:
            # El store ya trae el código HTTP sugerido (400/500).
            self._send_error(exc.status, str(exc))
            return
        except Exception:
            _LOG.exception("Error inesperado en GET /api/calendar/events")
            self._send_error(500, "Error interno al leer el calendario.")
            return
        self._send_json(200, {"ok": True, "events": events})

    def _handle_calendar_add(self) -> None:
        """``POST /api/calendar/events`` → alta de un evento."""
        data = self._read_json_body()
        if data is None:
            self._send_error(
                400,
                'Cuerpo JSON inválido: se espera {"date", "time", "text"}.')
            return
        try:
            event = self._calendar.add_event(data)
        except calendar_store.CalendarError as exc:
            self._send_error(exc.status, str(exc))
            return
        except Exception:
            _LOG.exception("Error inesperado en POST /api/calendar/events")
            self._send_error(500, "Error interno al guardar el calendario.")
            return
        self._send_json(200, {"ok": True, "event": event})

    def _handle_calendar_update(self, event_id: str) -> None:
        """``PUT /api/calendar/events/<id>`` → edición de un evento."""
        data = self._read_json_body()
        if data is None:
            self._send_error(
                400,
                'Cuerpo JSON inválido: se espera {"date", "time", "text"}.')
            return
        try:
            event = self._calendar.update_event(event_id, data)
        except calendar_store.CalendarError as exc:
            # 400 si el cuerpo es inválido, 404 si el id no existe, 500 si
            # falla el disco (el store trae el código en ``status``).
            self._send_error(exc.status, str(exc))
            return
        except Exception:
            _LOG.exception("Error inesperado en PUT /api/calendar/events")
            self._send_error(500, "Error interno al guardar el calendario.")
            return
        self._send_json(200, {"ok": True, "event": event})

    def _handle_calendar_delete(self, event_id: str) -> None:
        """``DELETE /api/calendar/events/<id>`` → borrado de un evento."""
        try:
            self._calendar.delete_event(event_id)
        except calendar_store.CalendarError as exc:
            self._send_error(exc.status, str(exc))
            return
        except Exception:
            _LOG.exception("Error inesperado en DELETE /api/calendar/events")
            self._send_error(500, "Error interno al borrar del calendario.")
            return
        self._send_json(200, {"ok": True})

    # ------------------------------------------------- Sesión activa global

    def _handle_session_state(self) -> None:
        """``GET /api/session/state`` → estado de la sesión global."""
        try:
            state = self._session_manager.get_state()
        except Exception:
            _LOG.exception("Error inesperado en GET /api/session/state")
            self._send_error(500, "Error interno al leer la sesión global.")
            return
        self._send_json(200, {"ok": True, "state": state})

    def _handle_session_new(self) -> None:
        """``POST /api/session/new`` → crea la sesión global (idempotente)."""
        try:
            state = self._session_manager.create_session()
        except session_manager.SessionError as exc:
            self._send_error(exc.status, str(exc))
            return
        except Exception:
            _LOG.exception("Error inesperado en POST /api/session/new")
            self._send_error(500, "Error interno al crear la sesión global.")
            return
        self._send_json(200, {"ok": True, "state": state})

    def _handle_session_activate(self) -> None:
        """``PUT /api/session/active`` → activa la sesión indicada.

        Cuerpo ``{"session_id": str, "expected_revision": int}``; 409
        ``session_conflict`` si el id no coincide o la revisión esperada
        está obsoleta. El 409 no incluye el estado (el frontend se
        resincroniza con ``GET /api/session/state``) para no exponer el id
        de la sesión activa en la respuesta de error (F02-T01b).
        """
        body = self._read_json_body()
        if not isinstance(body, dict) or not {
                "session_id", "expected_revision"} <= set(body):
            self._send_error(
                400,
                'Cuerpo JSON inválido: se espera {"session_id", '
                '"expected_revision"}.')
            return
        try:
            state = self._session_manager.activate_session(
                body["session_id"], body["expected_revision"])
        except session_manager.SessionConflictError as exc:
            self._send_json(409, {"ok": False, "error": "session_conflict",
                                  "message": str(exc)})
            return
        except session_manager.SessionError as exc:
            self._send_error(exc.status, str(exc))
            return
        except Exception:
            _LOG.exception("Error inesperado en PUT /api/session/active")
            self._send_error(500, "Error interno al activar la sesión global.")
            return
        self._send_json(200, {"ok": True, "state": state})

    def _handle_session_events(self) -> None:
        """``GET /api/session/events`` → SSE de cambios de sesión global.

        Emite ``session.active.changed`` en cada cambio (con el estado
        completo) y ``heartbeat`` periódico mientras no haya novedades.
        """
        try:
            self.send_response(200)
            self.send_header("Content-Type",
                             "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            for event in self._session_manager.stream_events():
                payload = json.dumps(event["data"], ensure_ascii=False)
                self.wfile.write(
                    f"event: {event['event']}\ndata: {payload}\n\n"
                    .encode("utf-8"))
                self.wfile.flush()
        except OSError:
            # El cliente cerró la conexión (BrokenPipe/ConnectionReset son
            # subclases de OSError): desconexión normal de un SSE.
            _LOG.debug("Cliente SSE de sesión global desconectado.")
        except Exception:
            _LOG.exception("Error inesperado en GET /api/session/events")


class _FrontendServer:
    """Servidor HTTP efímero que sirve la copia temporal de ``web/``.

    Sirve la copia desde ``http://127.0.0.1:{puerto}`` en vez de ``file://``
    para que el frontend tenga un origen real. Con ``file://`` WebView2
    envía ``Origin: null`` y Chromium/WebView2 aplica la restricción Private
    Network Access: la preflight con
    ``Access-Control-Request-Private-Network: true`` recibe 204 pero sin
    ``Access-Control-Allow-Private-Network: true``, y el navegador bloquea
    ``POST /session`` ("Failed to fetch") y el EventSource. Local→local está
    exento de PNA, así que el problema desaparece.

    El puerto por defecto se elige con 0 (asignación efímera del SO), por lo
    que nunca choca con el puerto del servidor OpenCode ni entre aperturas
    sucesivas; puede fijarse con :data:`~jarvis_pro.config.CONSOLE_PORT`. La
    interfaz de escucha viene de :data:`~jarvis_pro.config.CONSOLE_HOST`
    (``127.0.0.1`` por defecto).

    Además sirve el puente ``/api/services`` (estado/logs/arranque/parada de
    los servicios locales) sobre el mismo origen que ``web/``; ver
    :class:`_ServicesAPIHandler`.

    Si se inyecta ``token``, el servidor queda accesible desde la red (por
    ejemplo vía Tailscale) y :meth:`access_url` devuelve la URL limpia de
    acceso para abrir la consola en un dispositivo remoto (el token secanjea
    una única vez por cookie ``jarvis_session``; F02-T03); sin token, las
    peticiones no loopback se deniegan (ver
    :meth:`_ServicesAPIHandler._authorized`).
    """

    def __init__(self, directory: Path, registry=None, host=None, port=None,
                 token=None, opencode=None):
        """
        :param directory: carpeta a servir (copia de ``web/``).
        :param registry: :class:`~jarvis_pro.service_registry.ServiceRegistry`
            que se expone vía ``/api/services``; ``None`` usa el singleton por
            defecto (:func:`get_default_registry`).
        :param host: interfaz de escucha; ``None`` usa
            :data:`~jarvis_pro.config.CONSOLE_HOST`.
        :param port: puerto de escucha; ``None`` usa
            :data:`~jarvis_pro.config.CONSOLE_PORT` (``0`` → puerto efímero
            asignado por el SO).
        :param token: token de acceso para peticiones remotas (móvil/Tailnet);
            ``None`` o vacío → sin token y las peticiones remotas se deniegan.
        :param opencode: instancia de
            :class:`~jarvis_pro.ai_console.opencode_server.OpenCodeServer`
            inyectada para el proxy inverso ``/opencode/*`` (ver
            :meth:`_ServicesAPIHandler._relay`); ``None`` → el proxy responde
            503.
        """
        if host is None:
            host = CONSOLE_HOST
        if port is None:
            port = CONSOLE_PORT
        handler = functools.partial(
            _ServicesAPIHandler, directory=str(directory))
        self._httpd = ThreadingHTTPServer((host, int(port)), handler)
        self._httpd.daemon_threads = True
        # Registro inyectado para el puente /api/services (ver _ServicesAPIHandler).
        self._httpd._registry = registry
        # Token de acceso inyectado para _ServicesAPIHandler._authorized().
        self._httpd._token = token or None
        # Upstream del proxy inverso /opencode/* (ver _ServicesAPIHandler._relay).
        self._httpd._opencode = opencode
        # Almacén de sesiones opacas creado eagerly: los handlers solo lo leen
        # (ver _ServicesAPIHandler._sessions), así no hay carrera lazy.
        self._httpd._session_store = _SessionStore()
        self._thread = threading.Thread(target=self._httpd.serve_forever,
                                        name="frontend-http", daemon=True)

    @property
    def base_url(self) -> str:
        """URL base del servidor local (``http://127.0.0.1:{puerto}``).

        Si el servidor está ligado a una interfaz wildcard (``0.0.0.0``,
        ``::`` o ``""``) se usa la dirección loopback, ya que pywebview
        necesita una URL alcanzable desde la máquina local.
        """
        host, port = self._httpd.server_address[:2]
        if host in ("", "0.0.0.0", "::"):
            host = "127.0.0.1"
        return f"http://{host}:{port}"

    def access_url(self) -> Optional[str]:
        """URL limpia de acceso remoto, o ``None`` si no aplica.

        Solo devuelve URL cuando hay token configurado y el servidor no está
        ligado exclusivamente a loopback. Si la interfaz es wildcard se usa la
        IP local de la red (ver :func:`_local_ip`); si está ligada a una IP
        concreta (p. ej. la de Tailscale) se usa tal cual.

        F02-T03: el token ya NO viaja en la URL. El dispositivo remoto abre
        una única vez ``/?token=<token>`` (o una ruta ``/opencode/...?token=``
        emitida por el propio servidor OpenCode); el servidor valida el token,
        emite la cookie ``jarvis_session`` y responde 302 a la misma ruta sin
        query, de modo que desde el primer arranque toda la sesión se autentica
        por cookie (ver :meth:`_ServicesAPIHandler._authorized`).
        """
        token = getattr(self._httpd, "_token", None)
        if not token:
            return None
        host, port = self._httpd.server_address[:2]
        if host in ("", "0.0.0.0", "::"):
            host = _local_ip(host or "0.0.0.0")
        elif host == "127.0.0.1":
            # Ligado solo a loopback: no hay acceso remoto posible.
            return None
        return f"http://{host}:{port}/"

    def start(self) -> None:
        """Lanza el hilo daemon que sirve las peticiones."""
        self._thread.start()

    def stop(self) -> None:
        """Para el bucle de servicio y libera el socket (idempotente)."""
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=2)


class VoiceAPI:
    """API de voz opcional expuesta al frontend vía ``js_api`` de pywebview.

    Fase 11: el frontend la invoca desde JS con
    ``window.pywebview.api.<método>(...)`` (cada llamada devuelve una
    promesa). Todos los métodos devuelven dicts JSON-safe y **nunca**
    lanzan excepciones hacia JS: los errores se registran en el log y se
    devuelven como ``{"ok": False, "error": "..."}``.

    Métodos:

    - ``tts_speak(text)`` → ``{"ok": bool, "queued": bool}``
    - ``tts_stop()`` → ``{"ok": bool}``
    - ``tts_set_enabled(enabled)`` → ``{"ok": bool, "enabled": bool}``
    - ``stt_listen(timeout=5.0)`` → ``{"ok": bool, "text": str | None}``
    - ``voice_status()`` → ``{"ok": True, "tts_available": bool,
      "tts_enabled": bool, "stt_available": bool}``
    """

    def __init__(self):
        # Import diferido: si :mod:`jarvis_pro.voice` fallara al importarse,
        # el error aparece aquí y ``open()`` abre la consola sin ``js_api``.
        from ..voice import get_voice, voice_status
        self._get_voice = get_voice
        self._voice_status = voice_status

    # ------------------------------------------------------------- helpers

    @staticmethod
    def _error(exc: BaseException) -> dict:
        """Registra la excepción y la traduce a un dict JSON-safe."""
        _LOG.exception("Error en VoiceAPI.")
        return {"ok": False, "error": str(exc) or exc.__class__.__name__}

    # ----------------------------------------------------------------- TTS

    def tts_speak(self, text) -> dict:
        """Encola ``text`` para hablarlo (no bloqueante).

        :returns: ``{"ok": True, "queued": bool}``; ``queued`` es ``False``
            si el TTS está desactivado o no hay backend disponible.
        """
        try:
            if not isinstance(text, str) or not text.strip():
                return {"ok": False, "error": "text vacío o no válido"}
            queued = self._get_voice().tts.speak(text)
            return {"ok": True, "queued": bool(queued)}
        except Exception as exc:
            return self._error(exc)

    def tts_stop(self) -> dict:
        """Detiene el habla en curso (idempotente)."""
        try:
            self._get_voice().tts.stop()
            return {"ok": True}
        except Exception as exc:
            return self._error(exc)

    def tts_set_enabled(self, enabled) -> dict:
        """Activa/desactiva el TTS (por defecto viene desactivado)."""
        try:
            enabled = bool(enabled)
            tts = self._get_voice().tts
            if enabled:
                tts.enable()
            else:
                tts.disable()
            return {"ok": True, "enabled": tts.enabled}
        except Exception as exc:
            return self._error(exc)

    # ----------------------------------------------------------------- STT

    def stt_listen(self, timeout=5.0) -> dict:
        """Escucha un fragmento y devuelve su transcripción (bloqueante).

        :param timeout: segundos de escucha; valores no numéricos caen a 5.0.
        :returns: ``{"ok": bool, "text": str | None}``; ``ok`` es ``False``
            y ``text`` ``None`` si no hay STT disponible o no se oye nada.
        """
        try:
            timeout = float(timeout)
        except (TypeError, ValueError):
            timeout = 5.0
        try:
            text = self._get_voice().stt.listen(timeout=timeout)
            return {"ok": text is not None, "text": text}
        except Exception as exc:
            return self._error(exc)

    # -------------------------------------------------------------- estado

    def voice_status(self) -> dict:
        """Snapshot JSON-safe de las capacidades de voz."""
        try:
            return {"ok": True, **self._voice_status()}
        except Exception as exc:
            return self._error(exc)


class AIConsoleWindow:
    """Gestiona la ventana web y el servidor OpenCode asociado.

    :param on_closed: callback ``Callable[[], None]`` ejecutado (desde el hilo
        de eventos de pywebview) cuando el usuario cierra la ventana.
    """

    def __init__(self, on_closed=None):
        self._on_closed = on_closed
        self._server: Optional[OpenCodeServer] = None
        self._frontend: Optional[_FrontendServer] = None
        self._temp_root: Optional[Path] = None
        self._window = None
        self._closed = False
        self._closed_event = threading.Event()

    # ------------------------------------------------------------ ciclo de vida

    def open(self) -> None:
        """Arranca el servidor, prepara la copia temporal y crea la ventana.

        No bloqueante: ``webview.start()`` se lanza en un hilo daemon. Los
        errores de dependencias/servidor se lanzan de forma síncrona como
        ``AIConsoleError``.
        """
        try:
            import webview
        except ImportError as exc:
            raise AIConsoleError("Falta 'pywebview' para la consola IA.") from exc

        if not _INDEX.exists():
            raise AIConsoleError(f"No se encuentra el frontend: {_INDEX}")

        # 1. Servidor embebido (síncrono: devuelve cuando la API responde).
        server = OpenCodeServer(cwd=WORK_DIR)
        try:
            server.start()
        except OpenCodeServerError as exc:
            # str(exc) ya incluye la cola de stderr del servidor.
            raise AIConsoleError(f"No se pudo arrancar OpenCode serve: {exc}") from exc
        self._server = server

        try:
            # 2. Copia temporal de web/ con su PID real y el límite de
            #    contexto del orquestador.
            self._temp_root = _make_temp_frontend(server_pid=server.pid)

            # 3. Servir la copia desde http:// (no file://): origen real que
            #    evita el bloqueo PNA de WebView2 (ver _FrontendServer). Se
            #    inyecta el token de acceso para habilitar el acceso remoto
            #    (móvil/Tailscale); sin token, las peticiones no loopback se
            #    deniegan (ver _ServicesAPIHandler._authorized). Se inyecta
            #    además el servidor OpenCode para el proxy /opencode/* (ver
            #    _ServicesAPIHandler._relay).
            self._frontend = _FrontendServer(
                self._temp_root / "web", token=_resolve_console_token(),
                opencode=server)
            self._frontend.start()
            access_url = self._frontend.access_url()
            if access_url:
                # F02-T02 (P1 #1): el token no debe fugarse por los logs. Desde
                # F02-T03 la URL de acceso ya no contiene el token (el arranque
                # remoto canjea token→cookie con un 302), así que se registra
                # tal cual; el partition defensivo se conserva por si algo
                # volviera a adjuntar una query sensible.
                base, sep, _ = access_url.partition("?")
                _LOG.info("Consola accesible en remoto: %s%s",
                          base, "?token=REDACTED" if sep else "")

            # 4. API de voz opcional: si VoiceAPI no se construye (p. ej. el
            #    módulo voice.py tuviera un problema), la consola abre sin
            #    js_api en vez de fallar el arranque.
            voice_api = None
            try:
                voice_api = VoiceAPI()
            except Exception:
                _LOG.exception("No se pudo crear VoiceAPI; la consola abrirá "
                               "sin API de voz.")

            # 5. Ventana sobre el servidor local: la CSP ya no necesita el
            #    origen del servidor OpenCode porque las llamadas pasan por
            #    el proxy same-origin /opencode/* (connect-src 'self' basta).
            window_kwargs = {
                "url": self._frontend.base_url + "/index.html",
                "width": AI_CONSOLE_SIZE[0],
                "height": AI_CONSOLE_SIZE[1],
                "min_size": (900, 560),
                "background_color": "#050a14",
            }
            if voice_api is not None:
                window_kwargs["js_api"] = voice_api
            try:
                self._window = webview.create_window(
                    "J.A.R.V.I.S — Consola IA", **window_kwargs)
            except Exception:
                if "js_api" not in window_kwargs:
                    raise
                # Falló la creación con js_api: reintentar sin API de voz para
                # que un problema del bridge no impida abrir la consola.
                _LOG.exception("create_window falló con js_api; reintentando "
                               "sin API de voz.")
                window_kwargs.pop("js_api")
                self._window = webview.create_window(
                    "J.A.R.V.I.S — Consola IA", **window_kwargs)
            self._window.events.closed += self._on_window_closed
        except Exception:
            # No dejar procesos ni carpetas huérfanas si falla el arranque.
            self._cleanup()
            raise

        # webview.start() bloquea su hilo: se lanza en un hilo daemon para no
        # bloquear el hilo de la GUI de tkinter. Ver _run_webview_loop.
        threading.Thread(target=_run_webview_loop, name="webview-loop",
                         daemon=True).start()

    def close(self) -> None:
        """Cierra la ventana si sigue abierta (idempotente)."""
        win = self._window
        if win is not None:
            try:
                win.destroy()
            except Exception:
                pass

    def wait_closed(self, timeout: Optional[float] = None) -> bool:
        """Espera (bloqueante) a que la ventana se cierre. Para pruebas."""
        return self._closed_event.wait(timeout)

    # -------------------------------------------------------- cierre de ventana

    def _cleanup(self) -> None:
        """Para el servidor, el HTTP local y borra la copia temporal."""
        server = self._server
        self._server = None
        if server is not None:
            try:
                server.stop()
            except Exception:
                pass
        frontend = self._frontend
        self._frontend = None
        if frontend is not None:
            # Parar el HTTP local antes de borrar: evita que un fichero aún
            # abierto por un handler impida el rmtree en Windows.
            try:
                frontend.stop()
            except Exception:
                pass
        temp_root = self._temp_root
        self._temp_root = None
        if temp_root is not None:
            try:
                shutil.rmtree(temp_root)
            except OSError as exc:
                _LOG.warning("No se pudo borrar la copia temporal %s: %s",
                             temp_root, exc)

    def _on_window_closed(self) -> None:
        """Evento de pywebview: detiene el servidor y avisa al llamante."""
        if self._closed:
            return
        self._closed = True
        self._cleanup()
        self._closed_event.set()
        if self._on_closed is not None:
            try:
                self._on_closed()
            except Exception:
                pass