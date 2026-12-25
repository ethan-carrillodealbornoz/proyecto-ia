"""Configuración centralizada: rutas, puertos, comandos y parámetros de arranque.

Todos los valores por defecto reproducen exactamente los del script original
(D:\\IA\\jarvis_launcher.py). Ajusta aquí si cambian tus rutas o puertos.
"""

import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple

# ---------------------------------------------------------------------------
# Archivo .env (raíz del repo): configuración persistente sin dependencias
# ---------------------------------------------------------------------------

#: Raíz del repositorio (directorio padre de ``src``).
_REPO_ROOT: Path = Path(__file__).resolve().parent.parent.parent

#: Ruta del archivo ``.env`` opcional (ver ``.env.example``).
DOTENV_PATH: Path = _REPO_ROOT / ".env"


def _load_dotenv(path: Path = DOTENV_PATH) -> None:
    """Carga variables desde ``.env`` en ``os.environ`` (sin sobreescribir).

    Formato mínimo admitido (una variable por línea): ``KEY=VAL`` o
    ``KEY="VAL"``. Se ignoran las líneas vacías y las que empiezan por ``#``.
    Prioridad: variable de entorno real > ``.env`` (nunca pisa lo ya definido).
    """
    try:
        raw = path.read_text(encoding="utf-8-sig", errors="ignore")
    except OSError:
        return  # sin .env (o ilegible) → se ignora silenciosamente
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]  # elimina comillas envolventes
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv()

# ---------------------------------------------------------------------------
# Rutas principales (ajusta aquí si tu instalación difiere)
# ---------------------------------------------------------------------------

#: Ejecutable de llama.cpp server. Se puede reubicar con la variable de
#: entorno ``JARVIS_LLAMA_EXE``.
LLAMA_EXE: Path = Path(
    os.environ.get("JARVIS_LLAMA_EXE", r"C:\IA\llama\llama-server.exe")
)

#: Modelo grande (orquestador), con offload parcial para no saturar 16 GB de VRAM.
#: Se puede reubicar con la variable de entorno ``JARVIS_MODEL_ORQUESTADOR``.
MODEL_ORQUESTADOR: Path = Path(
    os.environ.get("JARVIS_MODEL_ORQUESTADOR",
                   r"D:\IA\modelos\Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf")
)

#: Modelo ligero (subagentes/respuestas rápidas), cargado por completo en GPU.
#: Se puede reubicar con la variable de entorno ``JARVIS_MODEL_RAPIDO``.
MODEL_RAPIDO: Path = Path(
    os.environ.get("JARVIS_MODEL_RAPIDO", r"D:\IA\modelos\Qwen3-8B-Q4_K_M.gguf")
)

#: Directorio de trabajo al abrir OpenCode (equivalente a os.path.expanduser("~")).
WORK_DIR: Path = Path.home()

#: Comando para abrir la IA (OpenCode), igual que el original.
OPENCODE_COMMAND: Tuple[str, ...] = ("cmd.exe", "/k", "opencode")

# ---------------------------------------------------------------------------
# Consola IA embebida (pywebview)
# ---------------------------------------------------------------------------

#: Si True, el botón "ABRIR IA" intenta la consola embebida; si falta alguna
#: dependencia o falla el arranque, cae al fallback clásico (consola cmd).
AI_CONSOLE_EMBEDDED: bool = True

#: Tamaño inicial de la ventana de la consola IA (ancho, alto) en píxeles.
AI_CONSOLE_SIZE: Tuple[int, int] = (1280, 800)

# Listen on all interfaces to allow authenticated remote clients,
# including mobile devices connected through Tailscale.
# External access must be restricted by authentication and firewall rules.
CONSOLE_HOST: str = os.environ.get("JARVIS_CONSOLE_HOST", "0.0.0.0")

#: Puerto del servidor HTTP de la consola IA. ``0`` = efímero (asignación del
#: SO, como hasta ahora). Para un acceso estable vía Tailscale conviene fijar
#: uno (p. ej. ``8765``). Se lee de ``JARVIS_CONSOLE_PORT``.
CONSOLE_PORT: int = int(os.environ.get("JARVIS_CONSOLE_PORT", "0"))

#: Token que deben presentar las peticiones remotas a ``/api/*`` y a la página
#: principal de la consola (header ``X-Jarvis-Token`` o query ``?token=``).
#: Vacío → se autogenera uno aleatorio al abrir la consola (solo accesible
#: quien vea el log). Se lee de ``JARVIS_CONSOLE_TOKEN``.
CONSOLE_TOKEN: str = os.environ.get("JARVIS_CONSOLE_TOKEN", "")

# ---------------------------------------------------------------------------
# Datos persistentes de la Consola IA (calendario y otros estados locales)
# ---------------------------------------------------------------------------

#: Directorio de datos persistentes (se crea en el primer uso). Fuera del
#: repo para sobrevivir a reinstalaciones y no ensuciar el árbol de código.
#: Se lee de ``JARVIS_DATA_DIR``; por defecto ``%APPDATA%\JarvisPro``.
DATA_DIR: Path = Path(
    os.environ.get("JARVIS_DATA_DIR")
    or Path(os.environ.get("APPDATA", str(Path.home()))) / "JarvisPro"
)

#: Calendario persistente de la Consola IA (JSON, UTF-8). Lo gestiona
#: :mod:`jarvis_pro.ai_console.calendar_store` (T1a).
CALENDAR_PATH: Path = DATA_DIR / "calendar.json"

#: Sesión activa global de la Consola IA (JSON, UTF-8). Lo gestiona
#: :mod:`jarvis_pro.ai_console.session_store` (Tarea 3).
ACTIVE_SESSION_PATH: Path = DATA_DIR / "active_session.json"

# ---------------------------------------------------------------------------
# Gemini (apartado 4 del plan 2026-12-15: vista "Gemini" en la consola)
# ---------------------------------------------------------------------------

#: Clave de API de Google AI Studio. Se lee de la variable de entorno
#: ``GEMINI_API_KEY`` o del archivo ``.env`` de la raíz del repo (nunca se
#: hardcodea aquí). Vacía → la vista Gemini usa la CLI como respaldo y, si
#: tampoco existe, responde 503.
GEMINI_API_KEY: str = os.environ.get("GEMINI_API_KEY", "")

#: Modelo Gemini usado por ``generateContent``. ``gemini-2.5-flash`` dejó de
#: estar disponible para usuarios nuevos (la API responde 404 con ese modelo);
#: se usa el recomendado por Google en el mensaje de error.
GEMINI_MODEL: str = "gemini-3.5-flash-lite"

#: Ejecutable de la CLI de Gemini (respaldo sin clave de API). Vacío → se
#: busca ``gemini`` en el PATH.
GEMINI_CLI_EXE: str = ""

#: Raíz permitida para las rutas que el usuario consulta desde la vista
#: Gemini: cualquier ruta fuera de este directorio se rechaza (403).
#: Se puede reubicar con la variable de entorno ``JARVIS_GEMINI_ALLOWED_ROOT``.
GEMINI_ALLOWED_ROOT: str = os.environ.get("JARVIS_GEMINI_ALLOWED_ROOT",
                                          r"D:\Repositorios")

# ---------------------------------------------------------------------------
# Modo ciberseguridad (apartado 9 del plan 2026-12-15: LoRA del orquestador)
# ---------------------------------------------------------------------------

#: Adaptador LoRA de ciberseguridad aplicado al modelo del orquestador.
#: Se puede reubicar con la variable de entorno ``JARVIS_LORA_CYBER``.
LORA_CYBER: Path = Path(
    os.environ.get("JARVIS_LORA_CYBER",
                   r"D:\IA\modelos\Adaptadores\Qwen4-35B-A3B-Cyber-LoRA.gguf")
)

#: Si True, el orquestador arranca con ``--lora LORA_CYBER`` (perfil
#: ciberseguridad). Se conmuta con la variable de entorno
#: ``JARVIS_CYBER_MODE`` (``1``/``true``/``yes``/``on`` activan; cualquier
#: otro valor o ausente desactiva). Si el archivo LoRA no existe, se avisa por
#: stderr y el orquestador arranca en modo normal (sin LoRA).
CYBER_SECURITY_MODE: bool = os.environ.get(
    "JARVIS_CYBER_MODE", ""
).strip().lower() in ("1", "true", "yes", "on")

# Aviso explícito si el modo está activo pero falta el LoRA: se continúa en
# modo normal (``main.py --check`` además lo reporta como [FAIL]).
if CYBER_SECURITY_MODE and not LORA_CYBER.exists():
    print(
        "[config] AVISO: JARVIS_CYBER_MODE activo pero no existe el LoRA "
        f"{LORA_CYBER}",
        file=sys.stderr,
    )
    print(
        "[config] El orquestador arrancará en modo normal (sin --lora).",
        file=sys.stderr,
    )

# ---------------------------------------------------------------------------
# Visión y generación de imágenes (apartado 10 del plan 2026-12-15)
# ---------------------------------------------------------------------------
# Servicios "bajo demanda": NO forman parte de SERVICES (arranque manual),
# se gestionan a través del registro por defecto y del orquestador de visión
# (vision_orchestrator.py) para no saturar los 16 GB de VRAM.

#: Modelo de visión SmolVLM2-2.2B-Instruct (cuantizado Q4_K_M, ~1 GB).
#: Se puede reubicar con la variable de entorno ``JARVIS_MODEL_VISION``.
MODEL_VISION: Path = Path(
    os.environ.get("JARVIS_MODEL_VISION",
                   r"D:\IA\modelos\SmolVLM2-2.2B-Instruct-Q4_K_M.gguf")
)

#: Proyector multimodal (mmproj) requerido por llama-server para procesar
#: imágenes con el modelo de visión anterior (~0,8 GB).
#: Se puede reubicar con la variable de entorno ``JARVIS_MODEL_VISION_MMPROJ``.
MODEL_VISION_MMPROJ: Path = Path(
    os.environ.get("JARVIS_MODEL_VISION_MMPROJ",
                   r"D:\IA\modelos\SmolVLM2-2.2B-Instruct-mmproj-f16.gguf")
)

#: Modelo Stable Diffusion 1.5 (fp16, ~2 GB) usado por ComfyUI. Solo se
#: valida en ``--check``; ComfyUI lo carga desde su propio directorio.
#: Se puede reubicar con la variable de entorno ``JARVIS_SD_MODEL_PATH``.
SD_MODEL_PATH: Path = Path(
    os.environ.get("JARVIS_SD_MODEL_PATH",
                   r"D:\IA\modelos\v1-5-pruned-emaonly-fp16.safetensors")
)

#: Directorio de la instalación de ComfyUI. Si no existe, el servicio se
#: registra como "no disponible" (``available=False``) sin romper el panel.
#: Se puede reubicar con la variable de entorno ``JARVIS_COMFYUI_DIR``.
COMFYUI_DIR: Path = Path(
    os.environ.get("JARVIS_COMFYUI_DIR",
                   r"D:\Repositorios\proyecto-ia\ComfyUI")
)

#: Argumentos extra con los que se lanza ComfyUI. ``--cpu`` es obligatorio en
#: esta máquina: la GPU AMD no tiene soporte CUDA en ComfyUI y, sin él,
#: ``main.py`` aborta con ``AssertionError`` al no encontrar GPU compatible.
COMFYUI_EXTRA_ARGS: Tuple[str, ...] = ("--cpu",)

#: Puerto del servidor de visión (llama-server con SmolVLM2 + mmproj).
PORT_VISION: int = 8082

#: Puerto del servidor de ComfyUI (generación de imágenes).
PORT_COMFYUI: int = 8188

#: Segundos máximos que el orquestador de visión espera a que el servicio
#: temporal (visión/ComfyUI) esté listo (los modelos vision tardan más).
VISION_STARTUP_TIMEOUT: int = 120

# ---------------------------------------------------------------------------
# Parámetros de los servidores
# ---------------------------------------------------------------------------

#: Segundos máximos de espera a que los puertos respondan tras el arranque.
STARTUP_TIMEOUT: int = 90

#: Segundos de tolerancia antes de marcar un servicio como "deteniéndose".
STOP_TIMEOUT: int = 3


@dataclass(frozen=True)
class ServiceConfig:
    """Configuración inmutable de un servidor llama-server."""

    name: str          # identificador interno y etiqueta en la UI
    port: int          # puerto TCP que debe servir
    model: Path        # archivo .gguf
    alias: str         # --alias pasado a llama-server
    gpu_layers: int    # -ngl (capas offload a GPU)
    context: int       # -c (tokens de contexto)
    extra_args: Tuple[str, ...] = ()  # argumentos adicionales opcionales

    def build_command(self) -> list:
        """Construye la línea de comandos completa del proceso."""
        return [
            str(LLAMA_EXE),
            "-m", str(self.model),
            "--port", str(self.port),
            "-ngl", str(self.gpu_layers),
            "-c", str(self.context),
            "--alias", self.alias,
            *self.extra_args,
        ]


#: Servicios que se arrancan (idénticos a los dos cmd_* del script original).
SERVICES: Tuple[ServiceConfig, ...] = (
    ServiceConfig(
        name="qwen4-orquestador",
        port=8080,
        model=MODEL_ORQUESTADOR,
        alias="qwen4-orquestador",
        gpu_layers=32,      # offload parcial: 35B en 16 GB de VRAM
        context=28672,
        # Apartado 9: modo ciberseguridad → LoRA opcional en el arranque.
        extra_args=("--parallel", "1") + (
            ("--lora", str(LORA_CYBER))
            if CYBER_SECURITY_MODE and LORA_CYBER.exists()
            else ()
        ),
    ),
    ServiceConfig(
        name="qwen-rapido",
        port=8081,
        model=MODEL_RAPIDO,
        alias="qwen-rapido",
        gpu_layers=99,      # 8B completo en GPU: respuestas rápidas
        context=16384,
        extra_args=("--parallel", "1"),
    ),
)

#: Servicio de visión (SmolVLM2 + mmproj), arrancado solo bajo demanda por
#: ``vision_orchestrator``. NO se incluye en ``SERVICES``: el arranque
#: automático lo dejaría cargado permanentemente y contendría VRAM con los
#: servidores principales. Se registra aparte vía ``entries_from_configs``
#: en ``service_registry.build_default_entries``.
VISION_SERVICE: ServiceConfig = ServiceConfig(
    name="vision",
    port=PORT_VISION,
    model=MODEL_VISION,
    alias="vision",
    gpu_layers=99,      # 2.2B + mmproj caben holgados en 16 GB de VRAM
    context=4096,       # contexto reducido: los tokens de imagen lo ocupan
    extra_args=("--mmproj", str(MODEL_VISION_MMPROJ)),
)