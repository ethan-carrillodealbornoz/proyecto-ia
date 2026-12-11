"""Gestión de ciclos de vida de los servidores: arranque, parada, monitorización.

Diseñado para ejecutarse desde cualquier hilo: los callbacks (on_log / on_state)
se invocan desde hilos de trabajo, por lo que la UI debe encolarlos con
``tkinter.after`` (ver ui/window.py).
"""

from __future__ import annotations

import enum
import logging
import socket
import subprocess
import threading
import time
from typing import Callable, Dict, List, Optional

from .config import STARTUP_TIMEOUT, STOP_TIMEOUT, ServiceConfig

logger = logging.getLogger(__name__)

# Flags de Windows (0 en otros sistemas, p.ej. para pruebas).
_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class ServiceState(enum.Enum):
    """Estado posible de un servicio."""

    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    ERROR = "error"


class ServiceError(Exception):
    """Error controlado al iniciar/parar un servicio."""


def port_open(port: int, host: str = "127.0.0.1", timeout: float = 0.5) -> bool:
    """Devuelve True si algo está escuchando en ``port``."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        return s.connect_ex((host, port)) == 0


class ServiceManager:
    """Controla varios procesos llama-server, uno por :class:`ServiceConfig`.

    :param services: configuraciones de los servicios a gestionar.
    :param on_log: callback ``(service_name, message)`` para el panel de logs.
    :param on_state: callback ``(service_name, ServiceState, detail)`` al cambiar
        el estado de un servicio.
    """

    def __init__(
        self,
        services: List[ServiceConfig],
        on_log: Callable[[str, str], None],
        on_state: Callable[[str, ServiceState, str], None],
    ) -> None:
        self._services = {s.name: s for s in services}
        self._on_log = on_log
        self._on_state = on_state
        self._procs: Dict[str, subprocess.Popen] = {}
        self._states: Dict[str, ServiceState] = {
            s.name: ServiceState.STOPPED for s in services
        }
        self._details: Dict[str, str] = {s.name: "" for s in services}
        self._lock = threading.RLock()
        self._stopping = threading.Event()

    # ------------------------------------------------------------------ API

    @property
    def service_names(self) -> List[str]:
        return list(self._services)

    def state_of(self, name: str) -> ServiceState:
        with self._lock:
            return self._states.get(name, ServiceState.STOPPED)

    def detail_of(self, name: str) -> str:
        with self._lock:
            return self._details.get(name, "")

    def start(self, name: str) -> None:
        """Arranca un servicio. Lanza :class:`ServiceError` si ya está activo
        o si el proceso falla al iniciar."""
        cfg = self._services.get(name)
        if cfg is None:
            raise ServiceError(f"Servicio desconocido: {name}")
        with self._lock:
            current = self._states[name]
            if current in (ServiceState.STARTING, ServiceState.RUNNING):
                raise ServiceError(f"'{name}' ya está en ejecución.")
            if port_open(cfg.port):
                # El puerto ya está en uso: puede ser una instancia externa.
                raise ServiceError(
                    f"El puerto {cfg.port} ya está en uso "
                    f"(cierra el proceso que lo ocupa antes de iniciar '{name}')."
                )
            self._set_state(name, ServiceState.STARTING, "arrancando…")
            self._log(name, f"Arrancando '{name}' en el puerto {cfg.port}…")

        proc = self._spawn(cfg)
        with self._lock:
            self._procs[name] = proc

        threading.Thread(
            target=self._stream_output, args=(name, proc), daemon=True
        ).start()
        threading.Thread(
            target=self._monitor_startup, args=(name, proc, cfg), daemon=True
        ).start()

    def stop(self, name: str) -> None:
        """Detiene un servicio de forma limpia (terminate -> wait -> kill)."""
        with self._lock:
            proc = self._procs.pop(name, None)
        if proc is None:
            self._log(name, f"'{name}' no se está ejecutando.")
            return
        self._log(name, f"Deteniendo '{name}'…")
        self._terminate(proc)
        with self._lock:
            self._set_state(name, ServiceState.STOPPED, "")
        self._log(name, f"'{name}' detenido.")

    def stop_all(self) -> None:
        """Detiene todos los servicios activos."""
        self._stopping.set()
        with self._lock:
            names = list(self._procs)
        for name in names:
            try:
                self.stop(name)
            except Exception as exc:  # pragma: no cover - defensivo
                logger.exception("Error deteniendo %s", name)
                self._log(name, f"Error al detener '{name}': {exc}")
        self._stopping.clear()

    # -------------------------------------------------------------- internos

    def _spawn(self, cfg: ServiceConfig) -> subprocess.Popen:
        cmd = cfg.build_command()
        try:
            return subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=_CREATE_NO_WINDOW,
            )
        except FileNotFoundError as exc:
            raise ServiceError(
                f"No se encuentra el ejecutable: {cmd[0]}. "
                "Revisa LLAMA_EXE en config.py."
            ) from exc
        except OSError as exc:
            raise ServiceError(f"Error del sistema al lanzar '{cfg.name}': {exc}") from exc

    def _stream_output(self, name: str, proc: subprocess.Popen) -> None:
        """Reenvía la salida del proceso al callback de log."""
        try:
            if proc.stdout is None:
                return
            for line in iter(proc.stdout.readline, ""):
                if not line:
                    break
                self._log(name, line.rstrip())
        except (ValueError, OSError):
            # El pipe se cerró al terminar el proceso: comportamiento esperado.
            pass

    def _monitor_startup(self, name: str, proc: subprocess.Popen,
                         cfg: ServiceConfig) -> None:
        """Espera a que el puerto responda; detecta fallos tempranos."""
        deadline = time.monotonic() + STARTUP_TIMEOUT
        while time.monotonic() < deadline:
            if self._stopping.is_set():
                return
            if proc.poll() is not None:
                with self._lock:
                    if self._states[name] == ServiceState.STARTING:
                        self._set_state(
                            name,
                            ServiceState.ERROR,
                            f"el proceso terminó con código {proc.returncode}",
                        )
                self._log(
                    name,
                    f"[ERROR] '{name}' se cerró durante el arranque "
                    f"(código {proc.returncode}). Revisa el log.",
                )
                return
            if port_open(cfg.port):
                with self._lock:
                    if self._states[name] == ServiceState.STARTING:
                        self._set_state(name, ServiceState.RUNNING, "")
                self._log(name, f"[OK] '{name}' escuchando en el puerto {cfg.port}.")
                return
            time.sleep(1)
        # Timeout: el proceso sigue vivo pero el puerto no responde.
        if proc.poll() is None:
            with self._lock:
                if self._states[name] == ServiceState.STARTING:
                    self._set_state(
                        name, ServiceState.ERROR,
                        f"timeout tras {STARTUP_TIMEOUT}s esperando el puerto {cfg.port}",
                    )
            self._log(
                name,
                f"[ERROR] Timeout esperando que el puerto {cfg.port} respondiera "
                f"({STARTUP_TIMEOUT}s). El proceso sigue vivo; revisa el log.",
            )

    def _terminate(self, proc: subprocess.Popen) -> None:
        if proc.poll() is not None:
            return
        proc.terminate()
        try:
            proc.wait(timeout=STOP_TIMEOUT)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=STOP_TIMEOUT)

    def _set_state(self, name: str, state: ServiceState, detail: str) -> None:
        with self._lock:
            self._states[name] = state
            self._details[name] = detail
        try:
            self._on_state(name, state, detail)
        except Exception:  # pragma: no cover - la UI no debe romper el manager
            logger.exception("Callback on_state falló para %s", name)

    def _log(self, name: str, message: str) -> None:
        try:
            self._on_log(name, message)
        except Exception:  # pragma: no cover
            logger.exception("Callback on_log falló para %s", name)