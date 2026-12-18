"""Voz opcional: TTS (salida) y STT (entrada) desacoplados del resto de JARVIS.

Módulo independiente para que la aplicación siga arrancando aunque falten las
dependencias de voz. Todas las librerías se importan de forma lazy y
tolerante: ``pyttsx3`` (TTS multiplataforma), ``win32com`` (SAPI5 nativo de
Windows), ``vosk`` + ``sounddevice`` (STT offline) y, como último recurso en
Windows, PowerShell con ``SAPI.SpVoice``.

Orden de detección de TTS: ``pyttsx3`` → ``win32com`` → PowerShell. El TTS
queda deshabilitado por defecto (``TTS.enabled`` es ``False``): debe activarse
explícitamente con :meth:`TTS.enable`.

Para el STT hace falta un modelo Vosk (no se incluye): definir la variable de
entorno ``JARVIS_VOSK_MODEL`` con la ruta a un modelo (p. ej.
``vosk-model-small-es-0.42``) o colocar la carpeta del modelo en ``models/``
junto a este fichero. Descarga: https://alphacephei.com/vosk/models

Público:

- :func:`clean_markdown` — convierte texto markdown en texto hablable.
- :class:`TTS` — síntesis de voz asíncrona (encola textos, hilo worker).
- :class:`STT` — escucha un fragmento de voz y lo transcribe.
- :class:`Voice` — fachada con ``.tts`` y ``.stt``.
- :func:`get_voice` — singleton de :class:`Voice`.
- :func:`voice_status` — snapshot JSON-safe del estado de ambas capacidades.
"""

from __future__ import annotations

import importlib
import json
import logging
import os
import queue
import re
import shutil
import threading
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

__all__ = ["clean_markdown", "TTS", "STT", "Voice", "get_voice", "voice_status"]

# ---------------------------------------------------------------- markdown

# Bloques de código cercados (``` ... ```), incluidos los sin cerrar.
_RE_FENCED_CODE = re.compile(r"```.*?(?:```|\Z)", re.DOTALL)

# Líneas horizontales (---, ***, ___) y separadores de tabla (| --- | :---: |).
_RE_HORIZONTAL_RULE = re.compile(r"^\s{0,3}([-*_])(?:\s*\1){2,}\s*$")
_RE_TABLE_SEPARATOR = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")

# Estructura: encabezados, citas, marcadores de lista y tareas.
_RE_HEADING = re.compile(r"^\s{0,3}#{1,6}\s*")
_RE_BLOCKQUOTE = re.compile(r"^\s{0,3}>\s?")
_RE_LIST_MARKER = re.compile(r"^\s*(?:[-*+]\s+(?:\[[ xX]\]\s*)?|\d+[.)]\s+(?:\[[ xX]\]\s*)?)")

# Inline: imágenes, enlaces y código.
_RE_IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)]*)\)")
_RE_LINK = re.compile(r"\[([^\]]+)\]\(([^)]*)\)")
_RE_INLINE_CODE = re.compile(r"`([^`\n]+)`")

# Énfasis: negrita (**x** / __x__) y cursiva (*x* / _x_), con grupos alternos
# por lo que el reemplazo debe elegir el grupo no nulo.
_RE_BOLD = re.compile(r"\*\*([^*\n]+)\*\*|__([^_\n]+)__")
_RE_ITALIC = re.compile(r"(?<!\*)\*([^*\n]+)\*(?!\*)|(?<!_)_([^_\n]+)_(?!_)")


def clean_markdown(text: Optional[str]) -> str:
    """Convierte texto markdown en un texto apto para leerse en voz alta.

    Elimina bloques de código cercados, encabezados, citas, marcadores de
    lista y sintaxis inline (énfasis, enlaces, código); conserva el texto de
    los enlaces e imágenes (alt) y une las celdas de las filas de tabla con
    comas. No habla tablas vacías. Devuelve ``""`` si ``text`` es ``None``;
    con otro tipo lo convierte con ``str()`` primero.
    """
    if text is None:
        return ""
    if not isinstance(text, str):
        text = str(text)

    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # 1) Bloques de código completos (sin cerrar también se descartan).
    text = _RE_FENCED_CODE.sub("", text)

    out_lines: list[str] = []
    for raw in text.split("\n"):
        line = raw

        # Estructura de línea.
        if _RE_HORIZONTAL_RULE.match(line) or _RE_TABLE_SEPARATOR.match(line):
            continue
        line = _RE_HEADING.sub("", line)
        line = _RE_BLOCKQUOTE.sub("", line)
        line = _RE_LIST_MARKER.sub("", line)

        # Filas de tabla: unir celdas; descartar si todas quedan vacías.
        if "|" in line:
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            line = ", ".join(cell for cell in cells if cell)
            if not line:
                continue

        # Inline: imágenes y enlaces conservan su texto; el código, su contenido.
        line = _RE_IMAGE.sub(lambda m: m.group(1).strip() or m.group(2).strip(), line)
        line = _RE_LINK.sub(lambda m: m.group(1), line)
        line = _RE_INLINE_CODE.sub(lambda m: m.group(1), line)

        # Énfasis (los grupos alternos exigen elegir el no nulo).
        line = _RE_BOLD.sub(lambda m: m.group(1) or m.group(2), line)
        line = _RE_ITALIC.sub(lambda m: m.group(1) or m.group(2), line)

        line = line.strip()
        if line:
            out_lines.append(line)

    # Colapsar saltos de línea múltiples y recortar extremos.
    result = re.sub(r"\n{3,}", "\n\n", "\n".join(out_lines))
    return result.strip()


# --------------------------------------------------------------------- TTS

def _probe_module(name: str):
    """Intenta importar ``name`` y devuelve el módulo o ``None``.

    Usado para detectar backends sin lanzar ImportError al usuario: cualquier
    fallo de importación (módulo ausente, DLL de COM, etc.) se registra como
    debug y se devuelve ``None``.
    """
    try:
        return importlib.import_module(name)
    except Exception as exc:
        logger.debug("Backend de voz '%s' no disponible: %s", name, exc)
        return None


class TTS:
    """Síntesis de voz asíncrona con backends opcionales.

    Orden de detección: ``pyttsx3`` → ``win32com`` (SAPI5) → PowerShell
    (``SAPI.SpVoice``). El backend se determina en el primer uso (lazy) y se
    cachea; :attr:`backend` devuelve su nombre o ``""`` si no hay ninguno.

    El TTS está deshabilitado por defecto: :meth:`speak` solo encola cuando
    :attr:`enabled` es ``True` (activar con :meth:`enable`). Los textos se
    encolan y se hablan en un hilo worker daemon (``tts-worker``), de modo que
    ``speak()`` nunca bloquea al llamante.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._queue: Optional[queue.Queue] = None  # se crea en el primer speak()
        self._worker: Optional[threading.Thread] = None
        self._engine = None          # motor pyttsx3 (creado en el worker)
        self._proc = None            # proceso PowerShell en uso
        self._backend: Optional[str] = None   # None = sin detectar
        self._enabled = False

    # ------------------------------------------------------------- estado

    @property
    def available(self) -> bool:
        """``True`` si al menos un backend de TTS está disponible."""
        return self._detect_backend() != ""

    @property
    def backend(self) -> str:
        """Nombre del backend en uso (``pyttsx3``/``win32com``/``powershell``) o ``""``."""
        return self._detect_backend()

    @property
    def enabled(self) -> bool:
        """``True`` si el TTS está activo (:meth:`speak` encola textos)."""
        return self._enabled

    def enable(self) -> bool:
        """Activa el TTS. Devuelve ``False`` si no hay backend disponible."""
        if self._detect_backend() == "":
            logger.warning("TTS solicitado pero no hay backend disponible.")
            return False
        self._enabled = True
        logger.info("TTS activado (backend: %s).", self.backend)
        return True

    def disable(self) -> None:
        """Desactiva el TTS y detiene la habla en curso."""
        self._enabled = False
        self.stop()

    def _detect_backend(self) -> str:
        """Detecta (una sola vez) el primer backend disponible y lo cachea."""
        with self._lock:
            if self._backend is not None:
                return self._backend
            backend = ""
            if _probe_module("pyttsx3") is not None:
                backend = "pyttsx3"
            elif _probe_module("win32com.client") is not None:
                backend = "win32com"
            elif shutil.which("powershell") is not None:
                backend = "powershell"
            self._backend = backend
            return backend

    # ------------------------------------------------------------- hablar

    def speak(self, text: Optional[str]) -> bool:
        """Encola ``text`` para leerlo en voz alta. No bloqueante.

        Aplica :func:`clean_markdown` antes de encolar. Devuelve ``True`` si
        el texto quedó encolado; ``False`` si el TTS está desactivado, no hay
        backend o el texto queda vacío tras limpiar.
        """
        if not self._enabled:
            return False
        if self._detect_backend() == "":
            return False
        spoken = clean_markdown(text)
        if not spoken:
            return False

        with self._lock:
            if self._queue is None:
                self._queue = queue.Queue()
            self._queue.put(spoken)
            self._ensure_worker()
        return True

    def stop(self) -> None:
        """Vacía la cola y detiene la emisión en curso (idempotente)."""
        if self._queue is not None:
            # Vaciar sin cerrar la cola (el worker sigue vivo para futuros
            # speak()); el sentinel permite interrumpir un habla en curso.
            while True:
                try:
                    item = self._queue.get_nowait()
                except Exception:
                    break
                if item is _TTS_STOP:
                    break
            self._queue.put(_TTS_STOP)
        if self._engine is not None:
            try:
                self._engine.stop()
            except Exception:
                pass
        proc = self._proc
        self._proc = None
        if proc is not None:
            try:
                proc.kill()
            except Exception:
                pass

    def _ensure_worker(self) -> None:
        """Lanza el hilo worker si aún no existe (llamar con ``_lock``)."""
        if self._worker is None or not self._worker.is_alive():
            self._worker = threading.Thread(target=self._worker_loop,
                                            name="tts-worker", daemon=True)
            self._worker.start()

    def _worker_loop(self) -> None:
        """Consume la cola y habla bloqueante, texto a texto."""
        while True:
            item = self._queue.get()
            if item is _TTS_STOP:
                continue
            try:
                self._speak_backend(item)
            except Exception:
                logger.exception("Error hablando con el backend %s.", self.backend)

    def _speak_backend(self, text: str) -> None:
        """Emite ``text`` con el backend detectado (bloqueante)."""
        backend = self.backend
        if backend == "pyttsx3":
            self._speak_pyttsx3(text)
        elif backend == "win32com":
            self._speak_win32com(text)
        elif backend == "powershell":
            self._speak_powershell(text)

    def _speak_pyttsx3(self, text: str) -> None:
        pyttsx3 = _probe_module("pyttsx3")
        if pyttsx3 is None:
            return
        if self._engine is None:
            self._engine = pyttsx3.init()
        self._engine.say(text)
        self._engine.runAndWait()

    def _speak_win32com(self, text: str) -> None:
        pythoncom = _probe_module("pythoncom")
        win32com_client = _probe_module("win32com.client")
        if pythoncom is None or win32com_client is None:
            return
        pythoncom.CoInitialize()
        try:
            voice = win32com_client.Dispatch("SAPI.SpVoice")
            voice.Speak(text)
        finally:
            pythoncom.CoUninitialize()

    def _speak_powershell(self, text: str) -> None:
        import subprocess
        flags = 0
        if os.name == "nt":
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self._proc = subprocess.Popen(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             _PS_TTS_SCRIPT],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, creationflags=flags,
        )
        try:
            self._proc.communicate(text.encode("utf-8"), timeout=None)
        except BrokenPipeError:
            pass
        finally:
            self._proc = None


#: Sentinel para vaciar la cola de :meth:`TTS.stop` sin cerrarla.
_TTS_STOP = object()

#: Script PowerShell que lee el texto por stdin (UTF-8) y lo habla con SAPI5.
_PS_TTS_SCRIPT = (
    "[Console]::InputEncoding=[System.Text.Encoding]::UTF8;"
    "$voice = New-Object -ComObject SAPI.SpVoice;"
    "$text = [Console]::In.ReadToEnd();"
    "if ($text) { $voice.Speak($text) }"
)


# --------------------------------------------------------------------- STT

#: Carpeta de modelos Vosk por defecto (junto a este módulo), si no hay env.
_MODEL_DIR = Path(__file__).parent / "models"


def _find_vosk_model() -> Optional[Path]:
    """Ruta al modelo Vosk o ``None`` si no se encuentra.

    Orden: variable de entorno ``JARVIS_VOSK_MODEL`` (directorio o fichero de
    modelo) y, si no, ``models/`` junto a este módulo (subcarpeta con
    ``am/`` o ficheros ``*.bin``/``*.mdl``).
    """
    env = os.environ.get("JARVIS_VOSK_MODEL")
    if env:
        path = Path(env)
        if path.is_dir():
            return path
        if path.is_file():
            return path
        logger.warning("JARVIS_VOSK_MODEL apunta a una ruta inexistente: %s", env)

    if _MODEL_DIR.is_dir():
        for child in sorted(_MODEL_DIR.iterdir()):
            if child.is_dir() and (child / "am").is_dir():
                return child
        for pattern in ("*.bin", "*.mdl"):
            for hit in sorted(_MODEL_DIR.glob(pattern)):
                if hit.is_file():
                    return hit
    return None


class STT:
    """Reconocimiento de voz offline (Vosk + sounddevice).

    Las dos librerías son opcionales: si falta alguna (o el modelo Vosk),
    :attr:`available` es ``False`` y :meth:`listen` devuelve ``None`` con un
    registro explicativo. No hay dependencias de red: la transcripción es
    local vía Vosk y la captura de audio usa PortAudio a través de
    ``sounddevice`` (cuyas wheels ya incluyen la DLL de PortAudio).
    """

    #: Frecuencia de muestreo esperada por el modelo Vosk.
    _SAMPLE_RATE = 16000
    #: RMS (int16) por debajo del cual se considera silencio.
    _SILENCE_RMS = 350.0
    #: Segundos de silencio tras hablar para dar la frase por terminada.
    _END_SILENCE_S = 0.9
    #: Intervalo del bucle de escucha (s) para comprobar el fin de frase.
    _POLL_S = 0.05

    def __init__(self):
        self._vosk = _probe_module("vosk")
        self._sd = _probe_module("sounddevice")
        self._model = None
        self._model_path: Optional[Path] = None

    @property
    def available(self) -> bool:
        """``True`` si las librerías y el modelo Vosk están disponibles."""
        return (self._vosk is not None and self._sd is not None
                and _find_vosk_model() is not None)

    def listen(self, timeout: float = 5.0) -> Optional[str]:
        """Escucha un fragmento de voz y devuelve su transcripción.

        Bloqueante: captura audio del micrófono predeterminado hasta que
        pasan ``timeout`` segundos o hasta detectar el fin de la frase
        (``_END_SILENCE_S`` segundos de silencio tras hablar). Devuelve
        ``None`` si no se capta voz, si falta alguna dependencia o el
        modelo, o si se agota el tiempo de escucha.
        """
        if self._vosk is None or self._sd is None:
            logger.info(
                "STT no disponible: faltan dependencias (vosk=%s, "
                "sounddevice=%s).", self._vosk is not None,
                self._sd is not None)
            return None

        model_path = _find_vosk_model()
        if model_path is None:
            logger.info(
                "STT no disponible: no se encuentra el modelo Vosk. Define "
                "JARVIS_VOSK_MODEL o coloca el modelo en %s. Descarga en "
                "https://alphacephei.com/vosk/models (p. ej. "
                "vosk-model-small-es-0.42).", _MODEL_DIR)
            return None

        try:
            self._ensure_model(model_path)
            return self._record_and_transcribe(timeout)
        except Exception:
            logger.exception("Error en la escucha STT.")
            return None

    def _ensure_model(self, model_path: Path) -> None:
        """Carga (y cachea) el modelo Vosk si no está ya en memoria."""
        if self._model is not None and self._model_path == model_path:
            return
        self._vosk.SetLogLevel(-1)  # silenciar logs internos de Vosk
        self._model = self._vosk.Model(str(model_path))
        self._model_path = model_path

    def _record_and_transcribe(self, timeout: float) -> Optional[str]:
        """Capta audio con sounddevice y lo transcribe con Vosk (bloqueante).

        El callback de PortAudio alimenta el :class:`KaldiRecognizer` y mide
        el RMS de cada bloque; el bucle principal termina al detectar fin de
        frase (voz seguida de silencio) o al agotar ``timeout``.
        """
        import array
        import math
        import time

        state = {"speech": False, "last_sound": time.monotonic()}
        kaldi = self._vosk.KaldiRecognizer(self._model, self._SAMPLE_RATE)

        def _callback(indata, frames, time_info, status):  # noqa: ANN001
            if status:
                logger.debug("STT: aviso de PortAudio: %s", status)
            samples = array.array("h", bytes(indata))
            if samples:
                rms = math.sqrt(sum(s * s for s in samples) / len(samples))
                if rms >= self._SILENCE_RMS:
                    state["speech"] = True
                    state["last_sound"] = time.monotonic()
            kaldi.AcceptWaveform(bytes(indata))

        try:
            with self._sd.RawInputStream(
                    samplerate=self._SAMPLE_RATE, channels=1, dtype="int16",
                    callback=_callback):
                deadline = time.monotonic() + timeout
                while time.monotonic() < deadline:
                    time.sleep(self._POLL_S)
                    if (state["speech"]
                            and time.monotonic() - state["last_sound"]
                            > self._END_SILENCE_S):
                        break
        finally:
            # Cerrar el stream aborta el callback; FinalResult cierra la frase.
            result = json.loads(kaldi.FinalResult())
            del kaldi

        text = (result.get("text") or "").strip()
        if not text:
            logger.debug("STT: sin voz detectada (%.1fs).", timeout)
        return text or None


# ------------------------------------------------------------------ fachada

class Voice:
    """Fachada de las capacidades de voz: :attr:`tts` y :attr:`stt`."""

    def __init__(self):
        self.tts = TTS()
        self.stt = STT()

    def status(self) -> dict:
        """Snapshot JSON-safe del estado (ver :func:`voice_status`)."""
        return voice_status(self)


_VOICE_LOCK = threading.Lock()
_VOICE: Optional[Voice] = None


def get_voice() -> Voice:
    """Devuelve el singleton :class:`Voice` (creado bajo lock)."""
    global _VOICE
    with _VOICE_LOCK:
        if _VOICE is None:
            _VOICE = Voice()
        return _VOICE


def voice_status(voice: Optional[Voice] = None) -> dict:
    """Estado de las capacidades de voz, seguro para JSON.

    :param voice: instancia a inspeccionar; ``None`` usa :func:`get_voice`.
    :returns: ``{"tts_available": bool, "tts_enabled": bool,
                "stt_available": bool}``.
    """
    if voice is None:
        voice = get_voice()
    return {
        "tts_available": voice.tts.available,
        "tts_enabled": voice.tts.enabled,
        "stt_available": voice.stt.available,
    }