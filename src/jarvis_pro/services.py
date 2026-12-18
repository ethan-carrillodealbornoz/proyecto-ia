"""Gestión de ciclos de vida de los servidores: fachada de compatibilidad.

La lógica real vive en :mod:`service_registry` (registro declarativo de
servicios con operaciones atómicas y estado por servicio). Este módulo se
mantiene como fachada para los consumidores legacy (``main.py``,
``ui/window.py``): conserva ``ServiceState``, ``ServiceError``, ``port_open``
y la API ``ServiceManager.start/stop/stop_all/state_of/detail_of/service_names``.

Diseñado para ejecutarse desde cualquier hilo: los callbacks (on_log / on_state)
se invocan desde hilos de trabajo, por lo que la UI debe encolarlos con
``tkinter.after`` (ver ui/window.py).
"""

from __future__ import annotations

import enum
import logging
from typing import Callable, Dict, List

from .config import ServiceConfig
from .service_registry import (
    STATE_ERROR,
    STATE_RUNNING,
    STATE_STARTING,
    STATE_STOPPED,
    STATE_STOPPING,
    ServiceError,
    ServiceRegistry,
    entries_from_configs,
    port_open,
)

logger = logging.getLogger(__name__)

# Reexport para no romper importaciones legacy (main.py importa port_open).
__all__ = [
    "ServiceError",
    "ServiceManager",
    "ServiceState",
    "port_open",
]


class ServiceState(enum.Enum):
    """Estado posible de un servicio (valores legacy + ``STOPPING``)."""

    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    ERROR = "error"
    STOPPING = "stopping"


# Mapa estado (str del registro) -> enum legacy.
_STATE_MAP: Dict[str, ServiceState] = {
    STATE_STOPPED: ServiceState.STOPPED,
    STATE_STARTING: ServiceState.STARTING,
    STATE_RUNNING: ServiceState.RUNNING,
    STATE_ERROR: ServiceState.ERROR,
    STATE_STOPPING: ServiceState.STOPPING,
}


class ServiceManager:
    """Controla varios procesos llama-server, uno por :class:`ServiceConfig`.

    Fachada de compatibilidad: delega en un :class:`ServiceRegistry` construido
    a partir de las configuraciones recibidas.

    :param services: configuraciones de los servicios a gestionar.
    :param on_log: callback ``(service_name, message)`` para el panel de logs.
    :param on_state: callback ``(service_name, ServiceState, detail)`` al cambiar
        el estado de un servicio (el estado ``STOPPING`` se filtra y no se
        notifica, para no romper a consumidores que solo esperan los cuatro
        estados legacy).
    """

    def __init__(
        self,
        services: List[ServiceConfig],
        on_log: Callable[[str, str], None],
        on_state: Callable[[str, ServiceState, str], None],
    ) -> None:
        self._services: Dict[str, ServiceConfig] = {cfg.name: cfg for cfg in services}
        self._on_log = on_log
        self._on_state = on_state
        self._registry = ServiceRegistry(
            entries_from_configs(services),
            on_log=self._on_registry_log,
            on_state=self._forward_state,
        )

    # --------------------------------------------------------------- API ---

    @property
    def registry(self) -> ServiceRegistry:
        """Registro subyacente (para acceso avanzado: swap_service, get_status…)."""
        return self._registry

    @property
    def service_names(self) -> List[str]:
        return self._registry.service_ids

    def state_of(self, name: str) -> ServiceState:
        """Estado actual de un servicio; ``STOPPED`` si es desconocido."""
        raw = self._registry.state_of(name)
        return _STATE_MAP.get(raw, ServiceState.STOPPED)

    def detail_of(self, name: str) -> str:
        return self._registry.detail_of(name)

    def start(self, name: str) -> None:
        """Arranca un servicio. Lanza :class:`ServiceError` ante conflictos.

        Se usa ``check_exclusive=False``: el arranque inicial de la UI
        (``_start_all``) lanza todos los LLMs a la vez y ninguno excluye a otro.
        """
        self._registry.start_service(name, check_exclusive=False)

    def stop(self, name: str) -> None:
        """Detiene un servicio de forma limpia (terminate -> wait -> kill).

        Detener un servicio desconocido o no en ejecución no es un error: solo
        se registra en el log (comportamiento legacy).
        """
        if name not in self._services:
            self._log(name, f"'{name}' no se está ejecutando.")
            return
        self._registry.stop_service(name)

    def stop_all(self) -> None:
        """Detiene todos los servicios activos."""
        self._registry.stop_all()

    # ---------------------------------------------------------- internos ---

    def _forward_state(self, name: str, state: str, detail: str) -> None:
        """Traduce el estado del registro al enum legacy y notifica a la UI.

        ``STOPPING`` es un estado transitorio del registro que los consumidores
        legacy no conocen: se filtra para evitar KeyError en sus diccionarios
        de estados.
        """
        if state == STATE_STOPPING:
            return
        legacy = _STATE_MAP.get(state, ServiceState.STOPPED)
        try:
            self._on_state(name, legacy, detail)
        except Exception:  # pragma: no cover - la UI no debe romper el manager
            logger.exception("Callback on_state falló para %s", name)

    def _on_registry_log(self, name: str, message: str) -> None:
        self._log(name, message)

    def _log(self, name: str, message: str) -> None:
        try:
            self._on_log(name, message)
        except Exception:  # pragma: no cover
            logger.exception("Callback on_log falló para %s", name)