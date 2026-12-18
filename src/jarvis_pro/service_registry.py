"""Registro declarativo de servicios locales (llama-server y futuras herramientas).

Backend puro (solo stdlib): cada servicio se describe de forma declarativa con
:class:`ServiceEntry` y :class:`ServiceRegistry` expone operaciones atómicas
para arrancar/parar procesos, consultar su estado y obtener un snapshot
serializable (:meth:`ServiceRegistry.get_status`, JSON-safe) de todo el sistema.

Los callbacks ``on_log`` / ``on_state`` (opcionales) se invocan desde hilos de
trabajo, por lo que la UI debe encolarlos con ``tkinter.after``.
"""

from __future__ import annotations

import logging
import os
import socket
import subprocess
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from .config import (
    COMFYUI_DIR,
    COMFYUI_EXTRA_ARGS,
    PORT_COMFYUI,
    SERVICES,
    STARTUP_TIMEOUT,
    STOP_TIMEOUT,
    VISION_SERVICE,
    ServiceConfig,
)

logger = logging.getLogger(__name__)

# Flags de Windows (0 en otros sistemas, p.ej. para pruebas).
_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Categorías de servicio.
CATEGORY_LLM = "llm"
CATEGORY_TOOL = "tool"

# Estados posibles de un servicio (valores serializables).
STATE_STOPPED = "stopped"
STATE_STARTING = "starting"
STATE_RUNNING = "running"
STATE_STOPPING = "stopping"
STATE_ERROR = "error"

# Estimación de VRAM (GB) por servicio; 0.0 si se desconoce.
_SERVICE_META: Dict[str, float] = {
    "qwen4-orquestador": 7.0,
    "qwen-rapido": 5.0,
    "vision": 2.0,   # SmolVLM2-2.2B + mmproj (apartado 10).
    "comfyui": 4.0,  # SD1.5 fp16 (apartado 10).
}

# Parámetros de parada limpia (imitan ai_console/opencode_server.py).
_POLL_INTERVAL = 0.4
RELEASE_TIMEOUT = 5.0

# Carpeta de ficheros de log por servicio (uno por id); ver _open_log_file.
LOG_DIR = Path(__file__).resolve().parents[2] / "logs"

# Límites de lectura del "tail" de un fichero de log (API del frontend).
_LOG_TAIL_DEFAULT = 50
_LOG_TAIL_MAX = 500


class ServiceError(Exception):
    """Error controlado al iniciar/parar un servicio."""


def port_open(port: int, host: str = "127.0.0.1", timeout: float = 0.5) -> bool:
    """Devuelve True si algo está escuchando en ``port``."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        return s.connect_ex((host, port)) == 0


@dataclass(frozen=True)
class ServiceEntry:
    """Descripción declarativa de un servicio gestionado.

    :param id: identificador único (en la práctica coincide con ``name``).
    :param name: nombre visible del servicio.
    :param port: puerto TCP que debe escuchar el proceso.
    :param category: ``CATEGORY_LLM`` o ``CATEGORY_TOOL``.
    :param command: argv completo para lanzar el proceso.
    :param vram_estimate: VRAM estimada en GB (0.0 si se desconoce).
    :param exclusive_group: si se define, solo un miembro del grupo puede
        estar activo a la vez (los demás deben detenerse antes).
    :param auto_start: reservado para arranque automático futuro (no usado aún).
    :param startup_timeout: segundos máximos esperando que el puerto responda.
    :param available: si False, el servicio se muestra en el panel pero no se
        puede arrancar (p. ej. ComfyUI no instalado aún).
    :param cyber_mode: si True, el servicio se lanza con el LoRA de
        ciberseguridad (``--lora``, apartado 9). La consola lo usa como
        indicador NORMAL/CIBER del orquestador.
    :param image_model: si True, el servicio genera o analiza imágenes
        (``vision`` vía ``--mmproj``, ``comfyui`` para generación). El
        frontend lo usa como indicador VISIÓN/IMAGEN (apartado 10).
    """

    id: str
    name: str
    port: int
    category: str = CATEGORY_LLM
    command: Tuple[str, ...] = ()
    vram_estimate: float = 0.0
    exclusive_group: Optional[str] = None
    auto_start: bool = False
    startup_timeout: int = STARTUP_TIMEOUT
    available: bool = True
    cyber_mode: bool = False
    image_model: bool = False


def entries_from_configs(configs: Iterable[ServiceConfig]) -> List[ServiceEntry]:
    """Construye entradas del registro a partir de :class:`ServiceConfig`."""
    entries: List[ServiceEntry] = []
    for cfg in configs:
        command = tuple(cfg.build_command())
        entries.append(ServiceEntry(
            id=cfg.name,
            name=cfg.name,
            port=cfg.port,
            category=CATEGORY_LLM,
            command=command,
            vram_estimate=_SERVICE_META.get(cfg.name, 0.0),
            exclusive_group=None,  # ~12 GB en total: cabe en 16 GB, sin exclusión.
            auto_start=False,
            startup_timeout=STARTUP_TIMEOUT,
            # Data-driven: True solo si el comando realmente lleva --lora
            # (modo ciber activo Y LoRA presente; ver config.CYBER_SECURITY_MODE).
            cyber_mode="--lora" in command,
            # Data-driven: True si el comando lleva --mmproj (proyecto
            # multimodal, p. ej. vision/SmolVLM2; apartado 10).
            image_model="--mmproj" in command,
        ))
    return entries


def _comfyui_python() -> str:
    """Ruta del intérprete para ComfyUI: el venv de su instalación si existe.

    ComfyUI necesita sus propias dependencias (torch, etc.) instaladas en
    ``COMFYUI_DIR/venv``; si ese venv no está, se usa el intérprete actual
    como último recurso (el servicio fallará al arrancar si faltan paquetes).
    """
    venv_python = COMFYUI_DIR / "venv" / "Scripts" / "python.exe"
    return str(venv_python) if venv_python.is_file() else sys.executable


def comfyui_entry() -> ServiceEntry:
    """Entrada del servidor de ComfyUI (generación de imágenes, apartado 10).

    No usa :class:`ServiceConfig` porque no es un llama-server: se lanza con
    el Python del venv de ComfyUI (:func:`_comfyui_python`) y ``main.py`` de
    la instalación (:data:`~jarvis_pro.config.COMFYUI_DIR`), con los argumentos
    extra de :data:`~jarvis_pro.config.COMFYUI_EXTRA_ARGS` (``--cpu`` en esta
    máquina, GPU AMD sin CUDA). Si el directorio no existe, la entrada se
    marca ``available=False`` (el panel la muestra como "no disponible") sin
    romper nada.
    """
    return ServiceEntry(
        id="comfyui",
        name="comfyui",
        port=PORT_COMFYUI,
        category=CATEGORY_TOOL,
        command=(
            _comfyui_python(), str(COMFYUI_DIR / "main.py"),
            "--port", str(PORT_COMFYUI),
            *COMFYUI_EXTRA_ARGS,
        ),
        vram_estimate=_SERVICE_META.get("comfyui", 0.0),
        exclusive_group=None,
        auto_start=False,
        startup_timeout=STARTUP_TIMEOUT,
        available=COMFYUI_DIR.is_dir(),
        image_model=True,  # servidor de generación de imágenes (apartado 10).
    )


def build_default_entries() -> List[ServiceEntry]:
    """Entradas del registro por defecto (``SERVICES`` + visión y ComfyUI).

    ``VISION_SERVICE`` se incluye aquí (y no en ``SERVICES``) para que la consola
    lo muestre sin que el arranque automático lo lance: se activa bajo demanda
    desde :mod:`jarvis_pro.vision_orchestrator`.
    """
    entries = entries_from_configs(SERVICES + (VISION_SERVICE,))
    entries.append(comfyui_entry())
    return entries


class ServiceRegistry:
    """Registro de servicios con ciclos de vida atómicos y estado por servicio.

    :param entries: entradas declarativas a gestionar.
    :param on_log: callback opcional ``(service_id, message)`` para el log.
    :param on_state: callback opcional ``(service_id, state, detail)`` al
        cambiar el estado (``state`` es uno de los constantes ``STATE_*``).
    """

    def __init__(
        self,
        entries: Iterable[ServiceEntry],
        on_log: Optional[Callable[[str, str], None]] = None,
        on_state: Optional[Callable[[str, str, str], None]] = None,
    ) -> None:
        self._entries: Dict[str, ServiceEntry] = {e.id: e for e in entries}
        self._on_log = on_log
        self._on_state = on_state
        self._procs: Dict[str, subprocess.Popen] = {}
        self._states: Dict[str, str] = {
            e.id: STATE_STOPPED for e in self._entries.values()
        }
        self._details: Dict[str, str] = {e.id: "" for e in self._entries.values()}
        self._errors: Dict[str, Optional[str]] = {
            e.id: None for e in self._entries.values()
        }
        self._pids: Dict[str, Optional[int]] = {
            e.id: None for e in self._entries.values()
        }
        self._lock = threading.RLock()
        self._stopping = threading.Event()

    # ------------------------------------------------------------------ API

    @property
    def service_ids(self) -> List[str]:
        return list(self._entries)

    def entry_of(self, service_id: str) -> ServiceEntry:
        """Devuelve la entrada; lanza :class:`ServiceError` si es desconocida."""
        with self._lock:
            entry = self._entries.get(service_id)
        if entry is None:
            raise ServiceError(f"Servicio desconocido: {service_id}")
        return entry

    def replace_entry(self, service_id: str, **changes) -> ServiceEntry:
        """Devuelve una copia de la entrada ``service_id`` con los campos
        ``changes`` aplicados y la deja registrada (``dataclasses.replace``).
        Lanza :class:`ServiceError` si el servicio es desconocido."""
        with self._lock:
            entry = self._entries.get(service_id)
            if entry is None:
                raise ServiceError(f"Servicio desconocido: {service_id}")
            updated = replace(entry, **changes)
            self._entries[service_id] = updated
            return updated

    def state_of(self, service_id: str) -> str:
        with self._lock:
            return self._states.get(service_id, STATE_STOPPED)

    def detail_of(self, service_id: str) -> str:
        with self._lock:
            return self._details.get(service_id, "")

    def error_of(self, service_id: str) -> Optional[str]:
        with self._lock:
            return self._errors.get(service_id)

    def pid_of(self, service_id: str) -> Optional[int]:
        with self._lock:
            return self._pids.get(service_id)

    def get_status(self) -> List[Dict]:
        """Snapshot JSON-safe del estado de todos los servicios registrados."""
        with self._lock:
            return [
                {
                    "id": e.id,
                    "name": e.name,
                    "port": e.port,
                    "category": e.category,
                    "state": self._states.get(e.id, STATE_STOPPED),
                    "pid": self._pids.get(e.id),
                    "vram_estimate": e.vram_estimate,
                    "available": e.available,
                    "error": self._errors.get(e.id),
                    "cyber_mode": e.cyber_mode,
                    "image_model": e.image_model,
                }
                for e in self._entries.values()
            ]

    def log_tail(self, service_id: str,
                 tail: Optional[int] = None) -> List[str]:
        """Últimas líneas del fichero de log del servicio (``[]`` si no existe).

        :param tail: número de líneas a devolver; por defecto
            ``_LOG_TAIL_DEFAULT`` y máximo ``_LOG_TAIL_MAX``. Lanza
            :class:`ServiceError` si el servicio es desconocido.
        """
        entry = self.entry_of(service_id)  # ServiceError si es desconocido
        if tail is None:
            tail = _LOG_TAIL_DEFAULT
        tail = max(0, min(int(tail), _LOG_TAIL_MAX))
        path = LOG_DIR / f"{entry.id}.log"
        if not path.is_file():
            return []
        try:
            with path.open("r", encoding="utf-8", errors="replace") as fh:
                return [ln.rstrip("\r\n") for ln in deque(fh, maxlen=tail)]
        except OSError as exc:
            logger.warning("No se pudo leer el log %s: %s", path, exc)
            return []

    def start_service(self, service_id: str,
                      check_exclusive: bool = True,
                      env: Optional[Dict[str, str]] = None) -> None:
        """Arranca un servicio. Lanza :class:`ServiceError` si ya está activo,
        si el puerto está ocupado, si entra en conflicto con su grupo exclusivo
        o si el proceso falla al iniciar. ``env`` se mezcla sobre ``os.environ``
        al lanzar el proceso."""
        entry = self.entry_of(service_id)
        if not entry.available:
            raise ServiceError(
                f"'{service_id}' no está disponible "
                "(revisa su ruta de instalación en config.py)."
            )
        with self._lock:
            current = self._states.get(service_id, STATE_STOPPED)
            if current in (STATE_STARTING, STATE_RUNNING):
                raise ServiceError(f"'{service_id}' ya está en ejecución.")
            if check_exclusive and entry.exclusive_group:
                conflict = self._conflicting_member(entry)
                if conflict is not None:
                    raise ServiceError(
                        f"'{service_id}' entra en el grupo exclusivo "
                        f"'{entry.exclusive_group}': '{conflict}' ya está en "
                        f"ejecución. Usa swap_service('{conflict}', "
                        f"'{service_id}') para sustituirlo."
                    )
            if port_open(entry.port):
                # El puerto ya está en uso: puede ser una instancia externa.
                raise ServiceError(
                    f"El puerto {entry.port} ya está en uso "
                    f"(cierra el proceso que lo ocupa antes de iniciar "
                    f"'{service_id}')."
                )
            self._set_state(service_id, STATE_STARTING, "arrancando…")
            self._log(service_id,
                      f"Arrancando '{service_id}' en el puerto {entry.port}…")

        try:
            proc = self._spawn(entry, env=env)
        except ServiceError as exc:
            # Fallo al lanzar: dejar el servicio en ERROR con el detalle.
            self._set_state(service_id, STATE_ERROR, str(exc))
            raise
        with self._lock:
            self._procs[service_id] = proc
            self._pids[service_id] = proc.pid

        threading.Thread(
            target=self._stream_output, args=(service_id, proc), daemon=True
        ).start()
        threading.Thread(
            target=self._monitor_startup, args=(service_id, proc, entry),
            daemon=True,
        ).start()

    def stop_service(self, service_id: str) -> None:
        """Detiene un servicio de forma limpia (terminate -> wait -> kill y
        espera a que el puerto se libere). Lanza :class:`ServiceError` si el
        id es desconocido; si no está corriendo, solo lo registra en el log."""
        entry = self.entry_of(service_id)
        with self._lock:
            proc = self._procs.pop(service_id, None)
        if proc is None:
            self._log(service_id, f"'{service_id}' no se está ejecutando.")
            return
        self._set_state(service_id, STATE_STOPPING, "deteniendo…")
        self._log(service_id, f"Deteniendo '{service_id}'…")
        self._terminate(proc)
        self._wait_port_released(entry.port)
        with self._lock:
            self._pids[service_id] = None
            self._set_state(service_id, STATE_STOPPED, "")
        self._log(service_id, f"'{service_id}' detenido.")

    def stop_all(self) -> None:
        """Detiene todos los servicios activos."""
        self._stopping.set()
        with self._lock:
            ids = list(self._procs)
        for service_id in ids:
            try:
                self.stop_service(service_id)
            except Exception as exc:  # pragma: no cover - defensivo
                logger.exception("Error deteniendo %s", service_id)
                self._log(service_id, f"Error al detener '{service_id}': {exc}")
        self._stopping.clear()

    def swap_service(self, stop_id: str, start_id: str) -> None:
        """Detiene ``stop_id`` (si está activo) y arranca ``start_id`` en su
        lugar. Útil para sustituir un servicio por otro del mismo grupo
        exclusivo sin dejar el puerto ocupado. Si ``start_id`` ya está en
        ejecución o falla al arrancar, se propaga :class:`ServiceError`."""
        self.entry_of(stop_id)
        self.entry_of(start_id)
        self.stop_service(stop_id)  # tolera que no esté corriendo
        self.start_service(start_id)

    # -------------------------------------------------------------- internos

    def _conflicting_member(self, entry: ServiceEntry) -> Optional[str]:
        """Devuelve el id de un miembro activo del mismo grupo exclusivo."""
        with self._lock:
            for other in self._entries.values():
                if other.id == entry.id or other.exclusive_group != entry.exclusive_group:
                    continue
                if self._states.get(other.id) in (STATE_STARTING, STATE_RUNNING):
                    return other.id
        return None

    def _spawn(self, entry: ServiceEntry,
               env: Optional[Dict[str, str]] = None) -> subprocess.Popen:
        cmd = list(entry.command)
        run_env = {**os.environ, **env} if env else None
        try:
            return subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=_CREATE_NO_WINDOW,
                env=run_env,
            )
        except FileNotFoundError as exc:
            raise ServiceError(
                f"No se encuentra el ejecutable: {cmd[0]}. "
                "Revisa LLAMA_EXE en config.py."
            ) from exc
        except OSError as exc:
            raise ServiceError(
                f"Error del sistema al lanzar '{entry.id}': {exc}"
            ) from exc

    @staticmethod
    def _open_log_file(service_id: str):
        """Abre (modo appending, utf-8) el fichero de log de ``service_id``.

        Devuelve ``None`` si no puede crearse (el callback ``on_log`` seguirá
        funcionando): el fichero es best-effort y permite el tail del
        frontend vía :meth:`log_tail`.
        """
        try:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            return (LOG_DIR / f"{service_id}.log").open(
                "a", encoding="utf-8", errors="replace")
        except OSError as exc:  # pragma: no cover - defensivo
            logger.warning(
                "No se pudo abrir el log de '%s': %s", service_id, exc)
            return None

    def _stream_output(self, service_id: str, proc: subprocess.Popen) -> None:
        """Reenvía la salida del proceso al callback de log y al fichero de log."""
        log_file = self._open_log_file(service_id)
        try:
            if proc.stdout is None:
                return
            for line in iter(proc.stdout.readline, ""):
                if not line:
                    break
                self._log(service_id, line.rstrip())
                if log_file is not None:
                    try:
                        log_file.write(line)
                        log_file.flush()
                    except (ValueError, OSError):
                        # Fichero cerrado o roto: dejar de escribir en él.
                        log_file = None
        except (ValueError, OSError):
            # El pipe se cerró al terminar el proceso: comportamiento esperado.
            pass
        finally:
            if log_file is not None:
                try:
                    log_file.close()
                except OSError:
                    pass

    def _monitor_startup(self, service_id: str, proc: subprocess.Popen,
                         entry: ServiceEntry) -> None:
        """Espera a que el puerto responda; detecta fallos tempranos."""
        deadline = time.monotonic() + entry.startup_timeout
        while time.monotonic() < deadline:
            if self._stopping.is_set():
                return
            if proc.poll() is not None:
                with self._lock:
                    if self._states.get(service_id) == STATE_STARTING:
                        self._set_state(
                            service_id,
                            STATE_ERROR,
                            f"el proceso terminó con código {proc.returncode}",
                        )
                self._log(
                    service_id,
                    f"[ERROR] '{service_id}' se cerró durante el arranque "
                    f"(código {proc.returncode}). Revisa el log.",
                )
                return
            if port_open(entry.port):
                with self._lock:
                    if self._states.get(service_id) == STATE_STARTING:
                        self._set_state(service_id, STATE_RUNNING, "")
                self._log(
                    service_id,
                    f"[OK] '{service_id}' escuchando en el puerto "
                    f"{entry.port}.",
                )
                return
            time.sleep(_POLL_INTERVAL)
        # Timeout: el proceso sigue vivo pero el puerto no responde.
        if proc.poll() is None:
            with self._lock:
                if self._states.get(service_id) == STATE_STARTING:
                    self._set_state(
                        service_id, STATE_ERROR,
                        f"timeout tras {entry.startup_timeout}s esperando "
                        f"el puerto {entry.port}",
                    )
            self._log(
                service_id,
                f"[ERROR] Timeout esperando que el puerto {entry.port} "
                f"respondiera ({entry.startup_timeout}s). El proceso sigue "
                "vivo; revisa el log.",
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

    def _wait_port_released(self, port: int) -> None:
        """Espera (como máximo ``RELEASE_TIMEOUT``) a que el puerto se libere."""
        deadline = time.monotonic() + RELEASE_TIMEOUT
        while time.monotonic() < deadline:
            if not port_open(port):
                return
            time.sleep(_POLL_INTERVAL)

    def _set_state(self, service_id: str, state: str, detail: str = "",
                   notify: bool = True) -> None:
        """Actualiza estado/detalle/error bajo lock y notifica fuera del lock."""
        with self._lock:
            self._states[service_id] = state
            self._details[service_id] = detail
            self._errors[service_id] = detail if state == STATE_ERROR else None
        if notify and self._on_state is not None:
            try:
                self._on_state(service_id, state, detail)
            except Exception:  # pragma: no cover - la UI no debe romper el registro
                logger.exception("Callback on_state falló para %s", service_id)

    def _log(self, service_id: str, message: str) -> None:
        if self._on_log is None:
            return
        try:
            self._on_log(service_id, message)
        except Exception:  # pragma: no cover
            logger.exception("Callback on_log falló para %s", service_id)


# ------------------------------------------------------------- singleton ---

_default_registry: Optional[ServiceRegistry] = None
_default_lock = threading.Lock()


def get_default_registry() -> ServiceRegistry:
    """Devuelve (creando si es necesario) el registro global por defecto."""
    global _default_registry
    with _default_lock:
        if _default_registry is None:
            _default_registry = ServiceRegistry(build_default_entries())
        return _default_registry


def get_services_status() -> List[Dict]:
    """Snapshot JSON-safe del estado de los servicios del registro por defecto."""
    return get_default_registry().get_status()