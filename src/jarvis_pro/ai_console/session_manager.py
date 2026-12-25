"""Gestor centralizado de la sesión activa global de la consola JarvisPro.

Coordina el ciclo de vida de la sesión activa: inicialización perezosa,
creación, activación (con control de revisión optimista), invalidación y
difusión de cambios a los suscriptores SSE.

Hilos: el estado se protege con un ``threading.RLock``; las notificaciones a
suscriptores son *best-effort* mediante colas acotadas sin bloqueo
(``put_nowait``); si una cola está llena se descarta el evento más antiguo.
"""

from __future__ import annotations

import hashlib
import logging
import queue
import secrets
import threading
from datetime import datetime, timezone
from typing import Any, Dict, Generator, List, Optional

from . import session_store

_LOG = logging.getLogger("jarvis_pro.ai_console.session_manager")

#: Segundos entre dos *heartbeats* SSE cuando no hay cambios.
SSE_HEARTBEAT_S: float = 20.0

#: Tamaño máximo de eventos pendientes por suscriptor (best-effort).
_SUBSCRIBER_MAXSIZE: int = 16


def _utc_now_iso() -> str:
    """Devuelve la marca de tiempo actual en UTC como cadena ISO-8601."""
    return datetime.now(timezone.utc).isoformat()


def _redact_session_id(session_id: Any) -> str:
    """Devuelve una huella corta y no reversible del id para los logs.

    Mantiene la correlación del mismo id entre líneas de log sin exponer
    su valor real (F02-T01b). No se usa para comparar ids: los puntos de
    control siguen usando ``secrets.compare_digest``.
    """
    if not isinstance(session_id, str) or not session_id:
        return "<none>"
    return hashlib.sha256(session_id.encode("utf-8")).hexdigest()[:8]


class SessionError(Exception):
    """Error del ciclo de vida de la sesión, con estado HTTP asociado."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


class SessionConflictError(SessionError):
    """Conflicto de activación (revisión obsoleta u otra sesión activa)."""

    def __init__(self, message: str, state: Optional[Dict[str, Any]]) -> None:
        super().__init__(message, status=409)
        self.state = state


class SessionManager:
    """Administra la sesión activa global y difunde sus cambios."""

    def __init__(self, store: Optional[session_store.SessionStore] = None) -> None:
        self._store = store if store is not None else session_store.get_default_store()
        self._lock = threading.RLock()
        self._state: Optional[Dict[str, Any]] = None
        self._initialized = False
        self._subscribers: List[queue.Queue] = []

    # ------------------------------------------------------------------ estado

    def get_state(self) -> Optional[Dict[str, Any]]:
        """Devuelve una copia del estado de la sesión activa, o ``None``.

        La primera llamada inicializa el gestor de forma perezosa (no crea
        sesión alguna: sólo recupera la existente en disco si la hay).
        """
        with self._lock:
            self._ensure_initialized_locked()
            return dict(self._state) if self._state is not None else None

    def _ensure_initialized_locked(self) -> None:
        """Recupera el estado persistido una sola vez. Idempotente."""
        if self._initialized:
            return
        self._initialized = True
        # ``store.load()`` valida el esquema y pone en cuarentena los ficheros
        # corruptos; sólo devuelve un estado válido o ``None``.
        self._state = self._store.load()
        if self._state is not None:
            _LOG.info(
                "Sesión activa recuperada de disco: id=%s revision=%s",
                _redact_session_id(self._state.get("session_id")),
                self._state.get("revision"),
            )

    def initialize(self) -> None:
        """Inicializa el gestor (idempotente). No crea sesión ni difunde."""
        with self._lock:
            self._ensure_initialized_locked()

    # ------------------------------------------------------------- mutaciones

    def create_session(self) -> Dict[str, Any]:
        """Crea una sesión nueva si no hay ninguna activa.

        Idempotente: si ya existe una sesión activa, la devuelve tal cual
        (sin bump de revisión). Si la persistencia falla, error 500.
        """
        with self._lock:
            self._ensure_initialized_locked()
            if self._state is not None:
                return dict(self._state)
            new_state: Dict[str, Any] = {
                "session_id": secrets.token_hex(16),
                "updated_at": _utc_now_iso(),
                "revision": 1,
            }
            if not self._store.save(new_state):
                raise SessionError("No se pudo persistir la nueva sesión en disco.", status=500)
            self._state = new_state
            _LOG.info("Sesión activa creada: id=%s",
                      _redact_session_id(new_state["session_id"]))
            self._broadcast_locked()
            return dict(new_state)

    def activate_session(
        self, session_id: Any, expected_revision: Any = None
    ) -> Dict[str, Any]:
        """Activa una sesión concreta con control de revisión optimista.

        Valida ``session_id`` (cadena no vacía) y ``expected_revision``
        (entero no negativo, opcional). Si ya hay otra sesión activa, o la
        revisión esperada está obsoleta, lanza :class:`SessionConflictError`
        (409) adjuntando el estado actual. Si no hay sesión activa, la crea
        con el id dado (revisión 1). En caso contrario incrementa la revisión.
        """
        if not isinstance(session_id, str) or not session_id.strip():
            raise SessionError("'session_id' debe ser una cadena no vacía.")
        session_id = session_id.strip()
        if expected_revision is not None and (
            isinstance(expected_revision, bool) or not isinstance(expected_revision, int)
        ):
            raise SessionError("'expected_revision' debe ser un entero.")
        if expected_revision is not None and expected_revision < 0:
            raise SessionError("'expected_revision' no puede ser negativo.")
        with self._lock:
            self._ensure_initialized_locked()
            if self._state is not None and self._state.get("session_id") != session_id:
                raise SessionConflictError(
                    "Ya hay otra sesión activa; no se puede activar la solicitada.",
                    dict(self._state),
                )
            if self._state is None:
                new_state = {
                    "session_id": session_id,
                    "updated_at": _utc_now_iso(),
                    "revision": 1,
                }
                if not self._store.save(new_state):
                    raise SessionError(
                        "No se pudo persistir la nueva sesión en disco.", status=500
                    )
                self._state = new_state
                _LOG.info("Sesión activa creada al activar: id=%s",
                          _redact_session_id(session_id))
                self._broadcast_locked()
                return dict(new_state)
            if expected_revision is not None and expected_revision != self._state.get("revision"):
                raise SessionConflictError(
                    "La revisión esperada está obsoleta: la revisión actual es "
                    f"{self._state.get('revision')}.",
                    dict(self._state),
                )
            new_state = dict(self._state)
            new_state["revision"] = int(new_state.get("revision", 0)) + 1
            new_state["updated_at"] = _utc_now_iso()
            if not self._store.save(new_state):
                raise SessionError(
                    "No se pudo persistir la activación de la sesión en disco.",
                    status=500,
                )
            self._state = new_state
            _LOG.info(
                "Sesión activada: id=%s revision=%s",
                _redact_session_id(new_state["session_id"]),
                new_state["revision"],
            )
            self._broadcast_locked()
            return dict(new_state)

    def invalidate_session(self) -> bool:
        """Invalida la sesión activa y difunde el cambio.

        Devuelve ``True`` si había una sesión activa que invalidar; ``False``
        si no había ninguna (sin efectos). La persistencia se elimina de disco;
        si falla, error 500 (el estado en memoria se mantiene intacto).
        """
        with self._lock:
            self._ensure_initialized_locked()
            if self._state is None:
                return False
            removed_id = self._state.get("session_id")
            if not self._store.delete():
                raise SessionError(
                    "No se pudo eliminar la sesión de disco.", status=500
                )
            self._state = None
            _LOG.info("Sesión activa invalidada: id=%s",
                      _redact_session_id(removed_id))
            self._broadcast_locked()
            return True

    # ------------------------------------------------------------- difusión

    def _broadcast_locked(self, state: Optional[Dict[str, Any]] = None) -> None:
        """Difunde el evento ``session.active.changed`` a los suscriptores.

        ``state`` es el estado a emitir; si se omite se usa el estado interno
        actual (``None`` se emite como payload de "sin sesión": id ``None``,
        revisión 0).
        """
        if state is None:
            state = self._state
        if state is not None:
            payload_state = dict(state)
        else:
            payload_state = {
                "session_id": None,
                "revision": 0,
                "updated_at": _utc_now_iso(),
            }
        event = {"event": "session.active.changed", "data": {"state": payload_state}}
        for subscriber in list(self._subscribers):
            self._offer(subscriber, event)

    @staticmethod
    def _offer(subscriber: "queue.Queue", event: Dict[str, Any]) -> None:
        """Entrega un evento a una cola sin bloqueo (best-effort)."""
        try:
            subscriber.put_nowait(event)
            return
        except queue.Full:
            pass
        # Cola llena: descarta el evento más antiguo para hacer sitio.
        try:
            subscriber.get_nowait()
        except queue.Empty:
            return
        try:
            subscriber.put_nowait(event)
        except queue.Full:
            pass

    def subscribe(self) -> "queue.Queue":
        """Registra un suscriptor nuevo y devuelve su cola."""
        with self._lock:
            subscriber: "queue.Queue" = queue.Queue(maxsize=_SUBSCRIBER_MAXSIZE)
            self._subscribers.append(subscriber)
            return subscriber

    def unsubscribe(self, subscriber: "queue.Queue") -> None:
        """Elimina un suscriptor (idempotente)."""
        with self._lock:
            try:
                self._subscribers.remove(subscriber)
            except ValueError:
                pass

    def stream_events(self) -> Generator[Dict[str, Any], None, None]:
        """Generador de eventos SSE: estado inicial, cambios y heartbeats.

        El primer evento emitido es el estado actual; a continuación se emite
        cada cambio difundido y, si no hay novedades, un ``heartbeat`` cada
        :data:`SSE_HEARTBEAT_S` segundos. La suscripción se libera siempre.
        """
        subscriber = self.subscribe()
        try:
            initial = self.get_state()
            if initial is None:
                initial = {
                    "session_id": None,
                    "revision": 0,
                    "updated_at": _utc_now_iso(),
                }
            yield {
                "event": "session.active.changed",
                "data": {"state": initial},
            }
            while True:
                try:
                    yield subscriber.get(timeout=SSE_HEARTBEAT_S)
                except queue.Empty:
                    yield {"event": "heartbeat", "data": None}
        finally:
            self.unsubscribe(subscriber)


_DEFAULT_MANAGER: Optional[SessionManager] = None
_DEFAULT_MANAGER_LOCK = threading.Lock()


def get_default_manager() -> SessionManager:
    """Devuelve el singleton global de :class:`SessionManager`.

    Patrón de doble comprobación con bloqueo, igual que
    ``session_store.get_default_store()``. Se usa un singleton de módulo
    porque el handler HTTP se instancia por petición
    (``ThreadingHTTPServer``), de modo que el estado compartido no puede
    vivir en una propiedad del handler.
    """
    global _DEFAULT_MANAGER
    if _DEFAULT_MANAGER is None:
        with _DEFAULT_MANAGER_LOCK:
            if _DEFAULT_MANAGER is None:
                _DEFAULT_MANAGER = SessionManager()
    return _DEFAULT_MANAGER