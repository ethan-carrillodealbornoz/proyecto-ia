"""Apertura de la IA (OpenCode), igual que en el script original.

El original ejecuta ``cmd.exe /k opencode`` en una consola nueva con cwd
``~``. Aquí se conserva el comportamiento pero con manejo de errores.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Sequence

from .config import OPENCODE_COMMAND, WORK_DIR

_CREATE_NEW_CONSOLE = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)


class AILaunchError(Exception):
    """Error controlado al intentar abrir la IA."""


def open_ai(
    command: Sequence[str] = OPENCODE_COMMAND,
    cwd: Path = WORK_DIR,
) -> None:
    """Abre OpenCode en una consola nueva.

    :raises AILaunchError: si el comando no se puede lanzar.
    """
    executable = command[0]
    # Aviso temprano si 'opencode' no está en el PATH (solo informativo para cmd).
    if executable.lower() == "cmd.exe" and len(command) > 2:
        if shutil.which(command[2]) is None:
            raise AILaunchError(
                f"No se encuentra '{command[2]}' en el PATH. "
                "Instala OpenCode o ajusta OPENCODE_COMMAND en config.py."
            )
    try:
        subprocess.Popen(
            list(command),
            cwd=str(cwd),
            creationflags=_CREATE_NEW_CONSOLE,
        )
    except OSError as exc:
        raise AILaunchError(
            f"No se pudo abrir la IA ({' '.join(command)}): {exc}"
        ) from exc