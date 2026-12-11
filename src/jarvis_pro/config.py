"""Configuración centralizada: rutas, puertos, comandos y parámetros de arranque.

Todos los valores por defecto reproducen exactamente los del script original
(D:\\IA\\jarvis_launcher.py). Ajusta aquí si cambian tus rutas o puertos.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Tuple

# ---------------------------------------------------------------------------
# Rutas principales (ajusta aquí si tu instalación difiere)
# ---------------------------------------------------------------------------

#: Ejecutable de llama.cpp server.
LLAMA_EXE: Path = Path(r"C:\IA\llama\llama-server.exe")

#: Modelo grande (orquestador), con offload parcial para no saturar 16 GB de VRAM.
MODEL_ORQUESTADOR: Path = Path(
    r"D:\IA\modelos\Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf"
)

#: Modelo ligero (subagentes/respuestas rápidas), cargado por completo en GPU.
MODEL_RAPIDO: Path = Path(r"D:\IA\modelos\Qwen3-8B-Q4_K_M.gguf")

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
        context=32768,
    ),
    ServiceConfig(
        name="qwen-rapido",
        port=8081,
        model=MODEL_RAPIDO,
        alias="qwen-rapido",
        gpu_layers=99,      # 8B completo en GPU: respuestas rápidas
        context=8192,
    ),
)