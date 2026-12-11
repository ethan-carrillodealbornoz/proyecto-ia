# Changelog

Todos los cambios notables de este proyecto se documentarán en este archivo.

El formato se basa en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/),
y este proyecto adhiere a [Versionado Semántico](https://semver.org/lang/es/).

## [1.1.0] - 2026-12-11

### Added

- Código fuente del launcher v2 **Jarvis Pro** dentro del repositorio (`src/jarvis_pro/`):
  - `config.py` (rutas y parámetros reales: `ServiceConfig`, `build_command()`, `STARTUP_TIMEOUT=90`, `STOP_TIMEOUT=3`, `AI_CONSOLE_EMBEDDED`, `AI_CONSOLE_SIZE`, `OPENCODE_COMMAND`).
  - `main.py` con modo diagnóstico `--check` (valida `llama-server`, modelos y puertos; smoke test de `ServiceManager`) y arranque de la GUI (`JarvisWindow`).
  - `services.py` y `ai_launcher.py` (gestión de los dos `llama-server` y apertura de OpenCode).
  - `ui/window.py` (GUI tkinter: `btn_start_all`/`btn_stop_all`, `_open_ai()` con fallback a `ai_launcher.open_ai()`, cierre best-effort en `_on_close()`).
- Consola IA embebida (paquete `ai_console/`):
  - `console_window.py` (ventana pywebview/WebView2; `webview` se importa de forma perezosa → dependencia opcional con fallback).
  - `opencode_server.py` (servidor embebido solo con librería estándar: `http.server`/`urllib`, sin dependencias externas).
- `build_exe.ps1` (empaquetado con PyInstaller `--onefile`, salida en `dist\`) y specs `JarvisPro.spec` / `JarvisPro_v2.spec`.
- Ejecutable v2: `dist_v2\JarvisPro_v2.exe` (18,043,701 bytes, 11/12/2026); instalación original `dist\JarvisPro.exe` intacta.
- `PROGRESO.md` con el registro completo de fases del desarrollo v2.

### Changed

- El repositorio deja de ser **solo de documentación**: ahora incluye el código fuente v2 del launcher. La documentación (`README.md`, `docs/`) se actualiza en consecuencia.
- Documentación actualizada con los datos reales de `src/jarvis_pro/config.py`:
  - Orquestador: GGUF `Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf` (dividido en 2 partes), puerto 8080, `-ngl 32`, `-c 32768`, alias `qwen4-orquestador`.
  - Subagente: GGUF `Qwen3-8B-Q4_K_M.gguf`, puerto 8081, `-ngl 99`, `-c 8192`, alias `qwen-rapido`.
  - Nombre del launcher: "Jarvis Launcher" → **Jarvis Pro**.
- `.gitignore` añade `build_v2/` y `dist_v2/` (además de `build/`, `dist/`, `.venv/`).

### Removed (movido a backup, no borrado)

- Artefactos legacy movidos a `D:\Repositorios\proyecto-ia_backup_legacy`: `build/`, `dist/` (con `JarvisPro.exe` v1 del 08/12) y `__pycache__` de `src/`.
- Fuera del código v2: `pty_bridge.py`, `context_tracker.py`, `web/vendor/` y las opciones `OPENCODE_API_URL` / `OPENCODE_CONTEXT_LIMIT` (ver `PROGRESO.md`, FASE 4).
- `winpty` ya no es requerido por el código v2 (aunque `build_exe.ps1` aún lo lista como dependencia).

### Verified

- `main.py --check` → `RESULTADO: TODO CORRECTO` (exit 0) tras la limpieza de artefactos legacy.
- Smoke test del exe v2: procesos vivos tras >2 min, logs a 0 bytes, sin traceback.

## [1.0.0] - 2026-12-08

### Added

- Estructura inicial de documentación:
  - `README.md` con presentación general, glosario de rutas y resumen de puntos clave.
  - `docs/INDEX.md` como índice de la documentación.
  - Documentos 01–06: arquitectura, configuración, modelos, hardware, pasos clave y notas y observaciones.
- `LICENSE` bajo licencia MIT (© 2026 Ethan Carrillo de Albornoz Díaz).
- `.gitignore` adecuado para un repositorio de documentación pura.