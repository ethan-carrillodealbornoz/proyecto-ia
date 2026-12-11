"""Punto de entrada de Jarvis Pro.

Uso (desde la raíz del repositorio):
    python src/jarvis_pro/main.py            # abre la ventana de control
    python src/jarvis_pro/main.py --check    # modo test: valida configuración/imports sin GUI
"""

from __future__ import annotations

import sys
from pathlib import Path

# Consolas Windows (cp1252) corrompen acentos/símbolos al imprimir UTF-8.
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Permitir ejecutar directamente el archivo sin instalar el paquete.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jarvis_pro import __app_name__, __version__          # noqa: E402
from jarvis_pro.ai_launcher import open_ai                # noqa: E402,F401
from jarvis_pro.config import LLAMA_EXE, SERVICES, WORK_DIR  # noqa: E402
from jarvis_pro.services import ServiceManager, port_open  # noqa: E402
from jarvis_pro.ui.window import JarvisWindow            # noqa: E402


def check() -> int:
    """Modo test: valida configuración e imports sin abrir la GUI.

    Devuelve 0 si todo es correcto, 1 si hay problemas (rutas faltantes, etc.).
    """
    print(f"{__app_name__} v{__version__} — modo --check")
    print("-" * 60)

    ok = True

    # Ejecutable de llama.cpp
    if LLAMA_EXE.exists():
        print(f"[OK]   llama-server: {LLAMA_EXE}")
    else:
        ok = False
        print(f"[FAIL] llama-server NO encontrado: {LLAMA_EXE}")

    # Modelos y puertos de cada servicio
    for cfg in SERVICES:
        if cfg.model.exists():
            print(f"[OK]   modelo '{cfg.name}': {cfg.model}")
        else:
            ok = False
            print(f"[FAIL] modelo '{cfg.name}' NO encontrado: {cfg.model}")
        estado = "ocupado (algo ya escucha aquí)" if port_open(cfg.port) else "libre"
        print(f"[INFO] puerto {cfg.port}: {estado}")
        print(f"[INFO] comando: {' '.join(cfg.build_command())}")

    print(f"[INFO] directorio de trabajo OpenCode: {WORK_DIR}")

    # Smoke test del manager (sin lanzar procesos)
    events = []
    mgr = ServiceManager(SERVICES,
                         on_log=lambda n, m: events.append(("log", n, m)),
                         on_state=lambda n, s, d: events.append(("state", n, s)))
    assert mgr.service_names == [c.name for c in SERVICES]
    print("[OK]   ServiceManager instanciado correctamente")
    print("[OK]   imports de ui.window y widgets resueltos (sin crear la ventana)")

    print("-" * 60)
    print("RESULTADO:", "TODO CORRECTO" if ok else "HAY PROBLEMAS (ver [FAIL])")
    return 0 if ok else 1


def main() -> int:
    if "--check" in sys.argv:
        return check()
    app = JarvisWindow()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())