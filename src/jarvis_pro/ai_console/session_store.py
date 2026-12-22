"""Persistencia de la sesión activa global de la Consola IA.

Almacena en ``ACTIVE_SESSION_PATH`` (JSON, UTF-8) el estado de la sesión
activa con tres campos: ``session_id`` (str), ``updated_at`` (ISO-8601 en
UTC) y ``revision`` (int, se incrementa en cada cambio).

Garantías:

- **Thread-safe**: el acceso se protege con un ``RLock`` (el servidor HTTP
  es ``ThreadingHTTPServer`` y las peticiones llegan de hilos distintos).
- **Escritura atómica**: se escribe a un archivo temporal en el mismo
  directorio y se renombra con ``os.replace`` (nunca queda un JSON a medias).
- **JSON corrupto o esquema inválido**: NO se sobrescribe ni se crea una
  sesión nueva; el archivo se pone en cuarentena como
  ``active_session.json.corrupt.<timestamp>`` y el estado se considera
  vacío. El log solo registra la ruta y el tipo de error, nunca el
  contenido del archivo.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional

from ..config import ACTIVE_SESSION_PATH

_LOG = logging.getLogger(__name__)


class SessionStore:
    """Almacén thread-safe y atómico del estado de la sesión activa."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self._path = Path(path) if path is not None else ACTIVE_SESSION_PATH
        self._lock = threading.RLock()
        self._state: Optional[Dict[str, Any]] = None
        self._loaded = False

    @property
    def path(self) -> Path:
        """Ruta del archivo JSON de la sesión activa."""
        return self._path

    # -- Lectura ---------------------------------------------------------

    def load(self) -> Optional[Dict[str, Any]]:
        """Devuelve el estado persistido (copia) o ``None`` si no hay.

        La primera llamada lee del disco; las siguientes usan la caché. Un
        archivo corrupto se pone en cuarentena y se devuelve ``None``.
        """
        with self._lock:
            if not self._loaded:
                self._state = self._load_locked()
                self._loaded = True
            return dict(self._state) if self._state is not None else None

    def _load_locked(self) -> Optional[Dict[str, Any]]:
        try:
            raw = self._path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None
        except OSError as exc:
            # Error de E/S transitorio: no se cuarentena el archivo.
            _LOG.error("No se pudo leer %s: %s", self._path, exc)
            return None
        try:
            state = json.loads(raw)
        except ValueError as exc:
            _LOG.warning("Sesión activa corrupta (%s); se pone en cuarentena: %s",
                         type(exc).__name__, self._path)
            self._quarantine_locked()
            return None
        if not self._is_valid_state(state):
            _LOG.warning("Sesión activa con esquema inválido; se pone en "
                         "cuarentena: %s", self._path)
            self._quarantine_locked()
            return None
        return state

    def _quarantine_locked(self) -> None:
        """Mueve el archivo corrupto a ``<nombre>.corrupt.<timestamp>``."""
        target = self._path.with_name(
            self._path.name + ".corrupt." + str(int(time.time())))
        try:
            os.replace(self._path, target)
        except OSError as exc:
            _LOG.error("No se pudo poner en cuarentena %s: %s",
                       self._path, exc)

    @staticmethod
    def _is_valid_state(state: Any) -> bool:
        """True si ``state`` cumple el esquema {session_id, updated_at, revision}."""
        return (
            isinstance(state, dict)
            and isinstance(state.get("session_id"), str)
            and state.get("session_id") != ""
            and isinstance(state.get("updated_at"), str)
            and isinstance(state.get("revision"), int)
            and not isinstance(state.get("revision"), bool)
        )

    # -- Escritura -------------------------------------------------------

    def save(self, state: Dict[str, Any]) -> bool:
        """Persiste ``state`` de forma atómica. ``True`` si tuvo éxito.

        Ante un fallo de E/S (o de serialización) NO se actualiza la caché
        y se devuelve ``False``; el archivo anterior (si existía) se
        conserva intacto gracias al ``os.replace``.
        """
        with self._lock:
            try:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                fd, tmp_name = tempfile.mkstemp(
                    prefix=self._path.name + ".", suffix=".tmp",
                    dir=self._path.parent)
                try:
                    with os.fdopen(fd, "w", encoding="utf-8") as fh:
                        json.dump(state, fh, ensure_ascii=False, indent=2)
                        fh.write("\n")
                        fh.flush()
                        os.fsync(fh.fileno())
                    os.replace(tmp_name, self._path)
                except BaseException:
                    # Limpieza del temporal si algo falla antes del replace.
                    try:
                        os.unlink(tmp_name)
                    except OSError:
                        pass
                    raise
            except (OSError, TypeError, ValueError) as exc:
                _LOG.error("No se pudo persistir la sesión activa en %s: %s",
                           self._path, exc)
                return False
            self._state = dict(state)
            self._loaded = True
            return True

    def delete(self) -> bool:
        """Borra el estado persistido.

        Idempotente: devuelve ``True`` si borró el archivo o si no existía;
        ``False`` solo ante un error de E/S (el estado en memoria se
        conserva en ese caso).
        """
        with self._lock:
            try:
                self._path.unlink()
            except FileNotFoundError:
                self._state = None
                self._loaded = True
                return True
            except OSError as exc:
                _LOG.error("No se pudo borrar %s: %s", self._path, exc)
                return False
            self._state = None
            self._loaded = True
            return True


#: Singleton del almacén ligado a ``ACTIVE_SESSION_PATH``.
_DEFAULT_STORE: Optional[SessionStore] = None
_DEFAULT_STORE_LOCK = threading.Lock()


def get_default_store() -> SessionStore:
    """Devuelve el almacén singleton (creado bajo demanda, thread-safe)."""
    global _DEFAULT_STORE
    if _DEFAULT_STORE is None:
        with _DEFAULT_STORE_LOCK:
            if _DEFAULT_STORE is None:
                _DEFAULT_STORE = SessionStore()
    return _DEFAULT_STORE