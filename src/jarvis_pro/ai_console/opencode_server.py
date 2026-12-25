"""Gestión del servidor HTTP de OpenCode (``opencode serve``) para el chat nativo.

Esta clase lanza ``opencode serve`` como subprocess headless y expone su API
HTTP/SSE al frontend web (ver ``web/js/app.js``), que pinta el chat de
burbujas.

El servidor se lanza en ``127.0.0.1`` con un puerto libre del rango
``port_range``. Sin contraseña, OpenCode solo responde a peticiones locales,
que es exactamente el único cliente que tiene esta aplicación.

Notas de Windows:

* ``opencode`` suele ser un lanzador ``.cmd`` de npm: se encapsula con
  ``cmd.exe /c`` (CreateProcess no lanza esos ficheros directamente).
* ``terminate()`` sobre el lanzador ``.cmd`` NO mata al proceso real
  (``opencode.exe`` queda huérfano y el puerto ocupado), por eso ``stop()``
  usa ``taskkill /F /T`` para matar el árbol completo de procesos.
"""

from __future__ import annotations

import shutil
import socket
import subprocess
import threading
import time
import urllib.request
from collections import deque
from pathlib import Path
from typing import Callable, Deque, Optional, Sequence, Tuple

from ..config import WORK_DIR

#: Rango de puertos candidatos (se usa el primero libre).
DEFAULT_PORT_RANGE: Tuple[int, int] = (4096, 4196)

#: Segundos máximos de espera a que la API responda tras el arranque.
DEFAULT_STARTUP_TIMEOUT: float = 20.0

#: Segundos máximos de espera a que el puerto se libere tras ``stop()``.
RELEASE_TIMEOUT: float = 5.0

#: Intervalo de sondeo durante la espera de arranque (segundos).
_POLL_INTERVAL: float = 0.4

#: Ejecutable del servidor (se resuelve en PATH al arrancar).
_OPENCODE_EXE: str = "opencode"


class OpenCodeServerError(Exception):
    """Error controlado al lanzar o detener el servidor ``opencode serve``."""


def resolve_serve_argv(command: Sequence[str] = (_OPENCODE_EXE,)) -> list:
    """Convierte el comando en un argv ejecutable con ``subprocess.Popen``.

    Si el ejecutable es un lanzador ``.cmd``/``.bat`` de npm (caso de
    ``opencode`` en Windows), se encapsula con ``cmd.exe /c`` porque
    CreateProcess no puede lanzar esos ficheros directamente.
    """
    argv = list(command)
    first = argv[0] if argv else ""
    if not first or "\\" in first or "/" in first:
        return argv  # ruta absoluta: se lanza tal cual
    resolved = shutil.which(first)
    if not resolved:
        raise OpenCodeServerError(
            f"No se encuentra el ejecutable '{first}' en el PATH."
        )
    if resolved.lower().endswith((".cmd", ".bat")):
        return ["cmd.exe", "/c", resolved, *argv[1:]]
    return argv


class _StderrTail:
    """Drena ``stderr`` del subprocess y conserva las últimas líneas.

    Sin drenaje, un pipe de stderr lleno bloquea al proceso hijo; con él,
    además, los fallos de arranque pueden reportarse con la salida real.
    """

    def __init__(self, max_lines: int = 20):
        self._lines: Deque[str] = deque(maxlen=max_lines)
        self._thread: Optional[threading.Thread] = None

    def attach(self, stream) -> None:
        """Lanza el hilo daemon que consume ``stream`` hasta EOF."""
        if stream is None:
            return
        self._thread = threading.Thread(target=self._drain, args=(stream,),
                                        name="serve-stderr", daemon=True)
        self._thread.start()

    def _drain(self, stream) -> None:
        try:
            for raw in stream:
                line = raw.decode("utf-8", errors="replace").rstrip()
                if line:
                    self._lines.append(line)
        except Exception:
            pass  # pipe cerrado de golpe: no hay nada más que reportar

    def tail(self) -> str:
        """Últimas líneas capturadas (para mensajes de error)."""
        return "\n".join(self._lines)


class OpenCodeServer:
    """Mantiene un proceso ``opencode serve`` y su ciclo de vida.

    :param command: argv base a lanzar (por defecto ``("opencode",)``).
    :param host: interfaz donde escucha el servidor (siempre local).
    :param port_range: rango ``(inicio, fin)`` de puertos candidatos.
    :param startup_timeout: segundos de espera a que la API responda.

    ``start()`` es **síncrono**: lanza el proceso y espera a que el servidor
    HTTP responda antes de devolver el control, de modo que quien llama a
    ``open()`` en la consola solo continúa cuando la API ya está disponible
    para el frontend. Tarda típicamente 2–5 segundos.
    """

    def __init__(self,
                 command: Optional[Sequence[str]] = None,
                 host: str = "127.0.0.1",
                 port_range: Tuple[int, int] = DEFAULT_PORT_RANGE,
                 startup_timeout: float = DEFAULT_STARTUP_TIMEOUT,
                 cwd: Path = WORK_DIR):
        self._command = tuple(command) if command else (_OPENCODE_EXE,)
        self._host = host
        self._port_range = port_range
        self._startup_timeout = startup_timeout
        self._cwd = Path(cwd)
        self._proc: Optional[subprocess.Popen] = None
        self._port: Optional[int] = None
        self._started_at: Optional[float] = None
        self._stderr = _StderrTail()
        self._lock = threading.Lock()

    # ------------------------------------------------------------ ciclo de vida

    def start(self) -> int:
        """Lanza ``opencode serve`` y espera a que la API responda.

        Devuelve el PID del proceso lanzado. Lanza ``OpenCodeServerError`` si
        no hay puerto libre en el rango, el ejecutable no está en PATH o el
        servidor no responde dentro de ``startup_timeout`` (en ese caso el
        proceso huérfano se termina antes de propagar el error).
        """
        with self._lock:
            if self.is_alive():
                return self.pid
            port = self._find_free_port()
            self._port = port
            # El comando base ("opencode" por defecto) no incluye subcomando
            # ni puerto: sin esto se lanzaría la TUI (y ``serve`` además
            # escucharía en un puerto aleatorio porque --port vale 0).
            command = list(self._command)
            if "serve" not in command:
                command.append("serve")
            if "--port" not in command:
                # Sin --cors a propósito (verificado empíricamente contra el
                # binario npm de opencode, 2026-12-24): el frontend se sirve
                # desde la propia consola (mismo origen vía proxy /opencode/*),
                # así que no necesita cabeceras CORS. OpenCode solo emite
                # Access-Control-Allow-Origin para orígenes listados
                # exactamente en --cors; "*" se trata como un origen literal
                # que nunca coincide con un Origin real (no-op), y el
                # comentario anterior que afirmaba que "*" refleja el Origin
                # de la petición era falso. Quitarlo no cambia el
                # comportamiento y evita que una versión futura que sí
                # implemente "*" como comodín abra de golpe el servidor.
                # (Antes se usaba --cors null para file://, pero ese origen
                # dispara la preflight Private Network Access de Chromium y
                # WebView2 bloqueaba POST /session y el EventSource.)
                command += ["--hostname", self._host, "--port", str(port)]
            argv = resolve_serve_argv(command)
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            try:
                self._proc = subprocess.Popen(
                    argv,
                    cwd=str(self._cwd),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    creationflags=creationflags,
                )
            except OSError as exc:
                self._port = None
                raise OpenCodeServerError(
                    f"No se pudo lanzar el servidor ({' '.join(argv)}): {exc}"
                ) from exc
            self._started_at = time.monotonic()
            self._stderr.attach(self._proc.stderr)

            if not self._wait_ready():
                detail = self._stderr.tail()
                self._terminate()
                message = (f"El servidor no respondió en "
                           f"{self._startup_timeout:.0f} s.")
                if detail:
                    message += f"\nÚltima salida: {detail}"
                raise OpenCodeServerError(message)
            return self.pid

    def stop(self) -> None:
        """Termina el proceso (árbol completo) y espera a que se libere el puerto.

        Idempotente: si el servidor no está lanzado, no hace nada.
        """
        with self._lock:
            proc, port = self._proc, self._port
            self._proc = None
            self._port = None
            self._started_at = None
        if proc is None:
            return
        self._kill_tree(proc)
        if port is not None:
            self._wait_port_released(port)

    def is_alive(self) -> bool:
        proc = self._proc
        if proc is None:
            return False
        try:
            return proc.poll() is None
        except Exception:
            return False

    @property
    def pid(self) -> int:
        """PID del proceso lanzado (0 si no hay proceso)."""
        return self._proc.pid if self._proc is not None else 0

    @property
    def port(self) -> Optional[int]:
        """Puerto TCP del servidor (``None`` si no está lanzado)."""
        return self._port

    @property
    def base_url(self) -> str:
        """URL base de la API (``""`` si no está lanzado)."""
        if self._port is None:
            return ""
        return f"http://{self._host}:{self._port}"

    def uptime_seconds(self) -> float:
        """Segundos desde ``start()`` (0.0 si no hay sesión activa)."""
        if self._started_at is None or not self.is_alive():
            return 0.0
        return time.monotonic() - self._started_at

    # ----------------------------------------------------------------- internos

    def _find_free_port(self) -> int:
        """Primer puerto libre del rango; lanza error si están todos ocupados."""
        start, end = self._port_range
        for port in range(start, end + 1):
            probe = socket.socket()
            try:
                probe.bind((self._host, port))
            except OSError:
                continue
            finally:
                probe.close()
            return port
        raise OpenCodeServerError(
            f"No hay puertos libres en el rango {start}-{end}."
        )

    def _wait_ready(self) -> bool:
        """Sondea ``GET /session`` hasta que responda 200 o expire el timeout."""
        url = f"{self.base_url}/session"
        deadline = time.monotonic() + self._startup_timeout
        while time.monotonic() < deadline:
            proc = self._proc
            if proc is not None and proc.poll() is not None:
                return False  # murió durante el arranque
            try:
                with urllib.request.urlopen(url, timeout=2) as resp:
                    if resp.status == 200:
                        return True
            except Exception:
                time.sleep(_POLL_INTERVAL)
        return False

    def _kill_tree(self, proc: subprocess.Popen) -> None:
        """Mata el proceso y todos sus hijos (``taskkill /F /T``).

        El fallback ``proc.kill()`` solo mata el lanzador ``.cmd`` y deja
        ``opencode.exe`` huérfano, por eso es el último recurso.
        """
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                capture_output=True,
                timeout=10,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except Exception:
            pass
        try:
            proc.wait(timeout=5)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass  # el proceso ya había muerto

    def _terminate(self) -> None:
        """Versión interna de ``stop()`` (el lock ya está tomado)."""
        proc = self._proc
        self._proc = None
        self._port = None
        self._started_at = None
        if proc is not None:
            self._kill_tree(proc)

    @staticmethod
    def _wait_port_released(port: int) -> None:
        """Espera (best-effort) a que el puerto deje de aceptar conexiones."""
        deadline = time.monotonic() + RELEASE_TIMEOUT
        while time.monotonic() < deadline:
            probe = socket.socket()
            try:
                probe.connect(("127.0.0.1", port))
                probe.close()
            except OSError:
                return  # puerto libre
            time.sleep(_POLL_INTERVAL)