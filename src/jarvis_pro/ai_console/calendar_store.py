"""Calendario persistente de la Consola IA (T1a del plan de tareas).

Almacena los eventos del calendario en un JSON fuera del repo
(:data:`jarvis_pro.config.CALENDAR_PATH`, por defecto
``%APPDATA%\\JarvisPro\\calendar.json``), expuesto por :mod:`.console_window`
a través de la API ``/api/calendar/events``:

- ``GET    /api/calendar/events?from=YYYY-MM-DD&to=YYYY-MM-DD`` → lista.
- ``POST   /api/calendar/events`` (cuerpo ``{"date", "time", "text"}``) → alta.
- ``PUT    /api/calendar/events/<id>`` → edición parcial.
- ``DELETE /api/calendar/events/<id>`` → borrado.

Diseño:

- Un único fichero JSON ``{"events": [...]}`` con caché en memoria protegida
  por :class:`threading.Lock` (el servidor HTTP es ``ThreadingHTTPServer``).
- Escritura atómica: se escribe un temporal en el mismo directorio y se
  renombra con :func:`os.replace`, de modo que un fallo a mitad de escritura
  nunca deja el calendario corrupto.
- Errores tipados con :class:`CalendarError`, que lleva el código HTTP
  sugerido (mismo patrón que :class:`.gemini_bridge.GeminiError`).
- Singleton por defecto (:func:`get_default_store`) con doble comprobación de
  lock, igual que el registro de servicios.

El frontend (``web/js/calendar.js``) consume esta API y, si el backend no
responde, cae a ``localStorage`` como respaldo.
"""

from __future__ import annotations

import json
import logging
import os
import re
import tempfile
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..config import CALENDAR_PATH

_LOG = logging.getLogger(__name__)

#: Formato estricto de fecha/hora aceptado en los eventos.
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TIME_RE = re.compile(r"^\d{2}:\d{2}$")

#: Longitud máxima del texto del evento (frontend: ``MAX_TEXT = 120``; el
#: backend es tolerante con un límite algo mayor para no bloquear importes).
MAX_TEXT_LEN = 500


class CalendarError(Exception):
    """Error del calendario con el código HTTP sugerido para responder.

    Attributes:
        status: Código HTTP a devolver en el endpoint (400/404/500/…).
    """

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


class CalendarStore:
    """CRUD thread-safe del calendario persistente en ``path`` (JSON).

    Args:
        path: Fichero JSON del calendario. ``None`` →
            :data:`jarvis_pro.config.CALENDAR_PATH`.
    """

    def __init__(self, path: Optional[Path] = None):
        self._path = Path(path) if path else CALENDAR_PATH
        self._lock = threading.Lock()
        self._events: Optional[List[Dict[str, Any]]] = None

    # -- propiedades ---------------------------------------------------------

    @property
    def path(self) -> Path:
        """Fichero JSON donde se persiste el calendario."""
        return self._path

    # -- lectura / escritura interna -----------------------------------------

    def _load_locked(self) -> List[Dict[str, Any]]:
        """Lee el JSON del disco (primera vez) y lo cachea en memoria.

        Raises:
            CalendarError: 500 si el fichero existe pero no se puede leer o
                parsear (no se resetea en silencio: el usuario debe saber que
                su calendario está dañado).
        """
        if self._events is not None:
            return self._events
        if not self._path.exists():
            self._events = []
            return self._events
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise CalendarError(
                f"No se pudo leer el calendario ({self._path}): {exc}",
                status=500,
            ) from exc
        if not isinstance(raw, dict) or not isinstance(raw.get("events"), list):
            raise CalendarError(
                f"El calendario ({self._path}) tiene un formato inesperado; "
                "se esperaba un objeto JSON con la clave \"events\".",
                status=500,
            )
        self._events = [e for e in raw["events"] if isinstance(e, dict)]
        return self._events

    def _save_locked(self, events: List[Dict[str, Any]]) -> None:
        """Persiste ``events`` de forma atómica y actualiza la caché.

        Raises:
            CalendarError: 500 si no se puede escribir el fichero.
        """
        self._events = events
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            payload = json.dumps(
                {"events": events}, ensure_ascii=False, indent=2
            )
            fd, tmp_name = tempfile.mkstemp(
                dir=str(self._path.parent),
                prefix=self._path.name,
                suffix=".tmp",
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    fh.write(payload)
                os.replace(tmp_name, self._path)
            except BaseException:
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
                raise
        except OSError as exc:
            raise CalendarError(
                f"No se pudo guardar el calendario ({self._path}): {exc}",
                status=500,
            ) from exc

    # -- validación -----------------------------------------------------------

    @staticmethod
    def _validate(data: Any) -> Dict[str, Any]:
        """Valida el cuerpo de un evento y devuelve el evento limpio.

        Raises:
            CalendarError: 400 si falta algún campo, el formato de
                ``date``/``time`` es inválido o ``text`` está vacío/demerado.
        """
        if not isinstance(data, dict):
            raise CalendarError(
                'Cuerpo inválido: se esperaba un objeto JSON con '
                '{"date", "time", "text"}.'
            )

        date = str(data.get("date") or "").strip()
        if not _DATE_RE.match(date):
            raise CalendarError(
                "Fecha inválida: se esperaba 'date' con formato YYYY-MM-DD."
            )
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError as exc:
            raise CalendarError(f"Fecha inválida: {exc}") from exc

        time_raw = data.get("time")
        time_str = "" if time_raw is None else str(time_raw).strip()
        if time_str:
            if not _TIME_RE.match(time_str):
                raise CalendarError(
                    "Hora inválida: se esperaba 'time' con formato HH:MM "
                    "o vacío."
                )
            try:
                datetime.strptime(time_str, "%H:%M")
            except ValueError as exc:
                raise CalendarError(f"Hora inválida: {exc}") from exc

        text = str(data.get("text") or "").strip()
        if not text:
            raise CalendarError("El evento necesita un texto ('text').")
        if len(text) > MAX_TEXT_LEN:
            raise CalendarError(
                f"Texto demasiado largo ({len(text)} caracteres; "
                f"máximo {MAX_TEXT_LEN})."
            )

        return {"date": date, "time": time_str, "text": text}

    # -- API pública -----------------------------------------------------------

    def list_events(
        self, start: Optional[str] = None, end: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Devuelve los eventos (copias), opcionalmente filtrados por rango.

        Args:
            start: ``YYYY-MM-DD`` (inclusive); ``None`` → sin límite inferior.
            end: ``YYYY-MM-DD`` (inclusive); ``None`` → sin límite superior.

        Returns:
            Lista de eventos ordenados por ``(date, time, created_at)``.
            Los eventos sin hora se ordenan como ``"00:00"``.
        """
        with self._lock:
            events = [dict(e) for e in self._load_locked()]
        if start and end and start > end:
            start, end = end, start
        if start:
            events = [e for e in events if str(e.get("date", "")) >= start]
        if end:
            events = [e for e in events if str(e.get("date", "")) <= end]
        events.sort(
            key=lambda e: (
                str(e.get("date", "")),
                str(e.get("time") or "00:00"),
                str(e.get("created_at", "")),
            )
        )
        return events

    def add_event(self, data: Any) -> Dict[str, Any]:
        """Crea un evento y lo persiste. Devuelve una copia del evento."""
        clean = self._validate(data)
        event = {
            "id": uuid.uuid4().hex,
            **clean,
            "created_at": datetime.now().isoformat(timespec="seconds"),
        }
        with self._lock:
            events = list(self._load_locked())
            events.append(event)
            self._save_locked(events)
        _LOG.info("Evento de calendario creado: %s %s", event["date"], event.get("time") or "-")
        return dict(event)

    def update_event(self, event_id: str, data: Any) -> Dict[str, Any]:
        """Actualiza (sustituye los campos validados de) un evento existente.

        Raises:
            CalendarError: 404 si no existe ``event_id``; 400 si el cuerpo es
                inválido.
        """
        clean = self._validate(data)
        with self._lock:
            events = list(self._load_locked())
            for idx, event in enumerate(events):
                if event.get("id") == event_id:
                    updated = dict(event)
                    updated.update(clean)
                    updated["updated_at"] = datetime.now().isoformat(
                        timespec="seconds"
                    )
                    events[idx] = updated
                    self._save_locked(events)
                    _LOG.info("Evento de calendario actualizado: %s", event_id)
                    return dict(updated)
        raise CalendarError(
            f"No existe ningún evento con id '{event_id}'.", status=404
        )

    def delete_event(self, event_id: str) -> None:
        """Borra un evento por ``id``.

        Raises:
            CalendarError: 404 si no existe ``event_id``.
        """
        with self._lock:
            events = list(self._load_locked())
            kept = [e for e in events if e.get("id") != event_id]
            if len(kept) == len(events):
                raise CalendarError(
                    f"No existe ningún evento con id '{event_id}'.",
                    status=404,
                )
            self._save_locked(kept)
        _LOG.info("Evento de calendario borrado: %s", event_id)


# ---------------------------------------------------------------------------
# Singleton por defecto
# ---------------------------------------------------------------------------

_store: Optional[CalendarStore] = None
_store_lock = threading.Lock()


def get_default_store() -> CalendarStore:
    """Devuelve el :class:`CalendarStore` por defecto (singleton, doble check)."""
    global _store
    if _store is None:
        with _store_lock:
            if _store is None:
                _store = CalendarStore()
    return _store