"""Punto de entrada de Jarvis Pro.

Uso (desde la raíz del repositorio):
    python src/jarvis_pro/main.py            # abre la Consola IA (pywebview)
    python src/jarvis_pro/main.py --check    # modo test: valida configuración/imports sin GUI
    python src/jarvis_pro/main.py --cyber   # activa el modo ciberseguridad (LoRA) en esta ejecución
"""

from __future__ import annotations

import os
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

# ``--cyber`` equivale a fijar ``JARVIS_CYBER_MODE=1``. Debe aplicarse ANTES
# de importar :mod:`jarvis_pro.config`, que lee la variable en el momento del
# import (y ``setdefault`` no pisa un valor ya definido por el usuario).
if "--cyber" in sys.argv:
    os.environ.setdefault("JARVIS_CYBER_MODE", "1")

from jarvis_pro import __app_name__, __version__          # noqa: E402
from jarvis_pro.ai_launcher import AILaunchError, open_ai  # noqa: E402
from jarvis_pro.config import (  # noqa: E402
    COMFYUI_DIR, CYBER_SECURITY_MODE, LLAMA_EXE, LORA_CYBER, MODEL_VISION,
    MODEL_VISION_MMPROJ, SD_MODEL_PATH, SERVICES, WORK_DIR,
)
from jarvis_pro.services import ServiceManager, port_open  # noqa: E402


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

    # LoRA de ciberseguridad (apartado 9), solo si el modo está activo
    if CYBER_SECURITY_MODE:
        if LORA_CYBER.exists():
            print(f"[OK]   modo ciberseguridad activo — LoRA: {LORA_CYBER}")
        else:
            ok = False
            print(f"[FAIL] modo ciberseguridad activo pero LoRA NO encontrado: {LORA_CYBER}")
    else:
        print("[INFO] modo ciberseguridad desactivado (JARVIS_CYBER_MODE)")

    # Modelos de visión e imagen (apartado 10)
    for label, path in (("visión SmolVLM2", MODEL_VISION),
                        ("mmproj SmolVLM2", MODEL_VISION_MMPROJ),
                        ("SD1.5 (ComfyUI)", SD_MODEL_PATH)):
        if path.exists():
            print(f"[OK]   modelo {label}: {path}")
        else:
            ok = False
            print(f"[FAIL] modelo {label} NO encontrado: {path}")
    if COMFYUI_DIR.is_dir():
        print(f"[OK]   ComfyUI instalado: {COMFYUI_DIR}")
    else:
        # No es FAIL: la instalación de ComfyUI es una subtarea aparte (10b/10c).
        print(f"[INFO] ComfyUI no instalado (subtarea pendiente): {COMFYUI_DIR}")

    print(f"[INFO] directorio de trabajo OpenCode: {WORK_DIR}")

    # Smoke test del manager (sin lanzar procesos)
    events = []
    mgr = ServiceManager(SERVICES,
                         on_log=lambda n, m: events.append(("log", n, m)),
                         on_state=lambda n, s, d: events.append(("state", n, s)))
    assert mgr.service_names == [c.name for c in SERVICES]
    print("[OK]   ServiceManager instanciado correctamente")

    # Smoke test del registro por defecto con visión/ComfyUI (apartado 10)
    from jarvis_pro.service_registry import build_default_entries  # noqa: E402
    entry_ids = {e.id for e in build_default_entries()}
    expected = {"qwen4-orquestador", "qwen-rapido", "vision", "comfyui"}
    assert expected <= entry_ids, f"faltan entradas: {expected - entry_ids}"
    print(f"[OK]   build_default_entries: {sorted(entry_ids)}")

    # Smoke test del orquestador de visión (solo import, sin lanzar procesos)
    from jarvis_pro.vision_orchestrator import VisionOrchestrator  # noqa: F401
    print("[OK]   jarvis_pro.vision_orchestrator importado")

    # Smoke test de imports de la GUI (sin crear la ventana)
    from jarvis_pro.ui.window import JarvisWindow  # noqa: F401
    from jarvis_pro.ai_console.console_window import AIConsoleWindow  # noqa: F401
    print("[OK]   imports de ui.window y consola IA resueltos (sin crear la ventana)")

    print("-" * 60)
    print("RESULTADO:", "TODO CORRECTO" if ok else "HAY PROBLEMAS (ver [FAIL])")
    return 0 if ok else 1


def main() -> int:
    if "--check" in sys.argv:
        return check()

    # Flujo directo: la Consola IA (pywebview + OpenCode embebido) es la
    # ventana de arranque; el panel local (JarvisWindow) deja de ser el paso
    # inicial, aunque su código se conserva en ui/window.py.
    from jarvis_pro.ai_console.console_window import AIConsoleError, AIConsoleWindow
    from jarvis_pro.service_registry import get_default_registry

    console = AIConsoleWindow()
    try:
        console.open()  # no bloqueante: webview.start() va en un hilo daemon
    except AIConsoleError as exc:
        # Fallback idéntico al del panel local: consola clásica de OpenCode.
        print(f"[ia] {exc}", file=sys.stderr)
        try:
            open_ai()
            print("[ia] OpenCode abierto en una consola nueva.")
            return 0
        except AILaunchError as launch_exc:
            print(f"[ia] {launch_exc}", file=sys.stderr)
            return 1

    # webview.start() corre en un hilo daemon: sin este bloqueo el proceso
    # terminaría en cuanto main() retornara, dejando vivos los modelos.
    try:
        console.wait_closed()
    finally:
        # Liberar los puertos 8080/8081: detener todos los modelos activos.
        # El servidor OpenCode y el HTTP local ya los había detenido
        # AIConsoleWindow._cleanup() al cerrarse la ventana.
        get_default_registry().stop_all()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())