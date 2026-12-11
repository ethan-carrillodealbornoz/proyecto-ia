"""Ventana de chat nativo IA (pywebview + WebView2 + OpenCodeServer).

Fase 3: la consola deja de ser una terminal xterm/ConPTY y pasa a ser un
chat de burbujas servido por el frontend web (``web/index.html`` +
``web/js/app.js``), que habla directamente con la API HTTP/SSE de
``opencode serve`` (:mod:`.opencode_server`).

Flujo de arranque:

1. Se lanza el servidor embebido ``OpenCodeServer`` (``opencode serve`` en
   127.0.0.1, puerto libre del rango 4096-4196). Si falla, ``open()`` lanza
   ``AIConsoleError`` (con la cola de stderr del servidor) y
   ``ui/window.py`` decide el fallback clásico.
2. Se copia ``web/`` a un directorio temporal, sustituyendo el placeholder
   ``__OPENCODE_BASE__`` de ``index.html`` por la URL real del servidor.
   La CSP de la copia permite ``connect-src 'self'
   http://127.0.0.1:{puerto} https://api.open-meteo.com``.
3. La copia se sirve desde ``http://127.0.0.1:{puerto_web}`` con un servidor
   HTTP local efímero y la ventana se carga con esa URL. Servir por HTTP (y
   no ``file://``) evita el ``Origin: null`` que WebView2 genera con
   ficheros locales: ese origen dispara la preflight Private Network Access
   que ``opencode serve`` no responde (sin
   ``Access-Control-Allow-Private-Network``), lo que rompía ``POST
   /session`` ("Failed to fetch") y el EventSource.
4. Al cerrar la ventana se para el servidor, se para el HTTP local y se
   borra la copia temporal.

El frontend no llama a ninguna API de Python (``window.pywebview``), así
que no se expone ``js_api``.
"""

from __future__ import annotations

import functools
import logging
import shutil
import sys
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional

from ..config import AI_CONSOLE_SIZE, WORK_DIR
from .opencode_server import OpenCodeServer, OpenCodeServerError

_LOG = logging.getLogger(__name__)

#: Placeholder de ``index.html`` que se sustituye por la URL del servidor.
_BASE_PLACEHOLDER = "__OPENCODE_BASE__"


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


def _make_temp_frontend(base_url: str) -> Path:
    """Copia ``web/`` a un directorio temporal con la base URL sustituida.

    Reemplaza ``__OPENCODE_BASE__`` en todos los ficheros de texto de la
    copia (basta con ``index.html``, que es donde vive el placeholder tanto
    en la CSP como en la meta tag), y devuelve la ruta a la copia.
    """
    temp_root = Path(tempfile.mkdtemp(prefix="jarvis_ai_console_"))
    web_copy = temp_root / "web"
    shutil.copytree(_WEB_DIR, web_copy)

    index_copy = web_copy / "index.html"
    text = index_copy.read_text(encoding="utf-8")
    if _BASE_PLACEHOLDER not in text:
        # Sin placeholder no hay nada que sustituir: se sirve tal cual.
        return temp_root
    index_copy.write_text(
        text.replace(_BASE_PLACEHOLDER, base_url), encoding="utf-8")
    return temp_root


class _QuietHTTPRequestHandler(SimpleHTTPRequestHandler):
    """``SimpleHTTPRequestHandler`` que no registra cada petición en stderr."""

    def log_message(self, fmt, *args):  # noqa: D102 (intencional: silenciar)
        pass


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

    El puerto se elige con 0 (asignación efímera del SO), por lo que nunca
    choca con el puerto del servidor OpenCode ni entre aperturas sucesivas.
    """

    def __init__(self, directory: Path):
        handler = functools.partial(
            _QuietHTTPRequestHandler, directory=str(directory))
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self._httpd.daemon_threads = True
        self._thread = threading.Thread(target=self._httpd.serve_forever,
                                        name="frontend-http", daemon=True)

    @property
    def base_url(self) -> str:
        """URL base del servidor local (``http://127.0.0.1:{puerto}``)."""
        host, port = self._httpd.server_address[:2]
        return f"http://{host}:{port}"

    def start(self) -> None:
        """Lanza el hilo daemon que sirve las peticiones."""
        self._thread.start()

    def stop(self) -> None:
        """Para el bucle de servicio y libera el socket (idempotente)."""
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=2)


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
            # 2. Copia temporal de web/ con la base URL del servidor.
            self._temp_root = _make_temp_frontend(server.base_url)

            # 3. Servir la copia desde http://127.0.0.1 (no file://): origen
            #    real que evita el bloqueo PNA de WebView2 (ver _FrontendServer).
            self._frontend = _FrontendServer(self._temp_root / "web")
            self._frontend.start()

            # 4. Ventana sobre el servidor local (la CSP autoriza el origen
            #    real del servidor y Open-Meteo; los puertos difieren, así que
            #    sigue siendo cross-origin y la CSP no cambia).
            self._window = webview.create_window(
                "J.A.R.V.I.S — Consola IA",
                url=self._frontend.base_url + "/index.html",
                width=AI_CONSOLE_SIZE[0],
                height=AI_CONSOLE_SIZE[1],
                min_size=(900, 560),
                background_color="#050a14",
            )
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