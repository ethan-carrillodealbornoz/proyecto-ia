# 01 — Arquitectura del proyecto

> **Nota de rutas:** `<RUTA_IA>` es un placeholder genérico que representa el directorio de trabajo del proyecto en el equipo local (ver glosario en el [README](../README.md)). El código fuente del launcher v2 (**Jarvis Pro**) vive **dentro** de este repositorio (`src/jarvis_pro/`); los binarios de `llama-server` y los modelos GGUF viven **fuera**, en `<RUTA_IA>`.

## Resumen

Proyecto de orquestación de agentes de IA **100 % local y gratuita** basado en:

- **OpenCode** como capa de orquestación, delegación y definición de agentes.
- **llama.cpp** con backend **Vulkan** como motor de inferencia local.
- Dos servidores `llama-server` en paralelo, cada uno con un modelo distinto.

## Componentes

| Componente | Rol | Puerto | Modelo | Alias |
|---|---|---|---|---|
| llama-server (orquestador) | Razonamiento, código, Git | 8080 | `Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf` | `qwen4-orquestador` |
| llama-server (subagente) | Tareas rápidas, auditoría | 8081 | `Qwen3-8B-Q4_K_M.gguf` | `qwen-rapido` |
| OpenCode (CLI/UI) | Orquestación y delegación a subagentes | — | — | — |
| Jarvis Pro (`src/jarvis_pro/`, GUI tkinter) | Arranque/parada de servidores, apertura de OpenCode y consola IA embebida | — | — | — |
| Agentes `.md` | Subagentes con permisos aislados | — | — | — |

## Flujo de trabajo

```
┌─────────────┐      ┌────────────────────────────────────────┐
│             │─────▶│ llama-server :8080  Qwen4-35B-A3B     │  Orquestador
│  OpenCode   │      └────────────────────────────────────────┘
│  (UI / CLI) │      ┌────────────────────────────────────────┐
│             │─────▶│ llama-server :8081  Qwen3-8B          │  Subagente
└─────────────┘      └────────────────────────────────────────┘
```

- El **orquestador** (Qwen4-35B) delega tareas en **subagentes** definidos en archivos `.md`.
- Cada subagente tiene **permisos aislados** (`allow`/`deny` por recurso) y **sesión propia**, de modo que no contamina el historial del padre.
- Las tareas rápidas (auditoría, lecturas) se envían al modelo denso del puerto 8081.

## Launcher Jarvis Pro (`src/jarvis_pro/`)

Código fuente v2 dentro de este repositorio. Estructura y comportamiento verificado:

- **`config.py`** — fuente de verdad de rutas y parámetros:
  - `LLAMA_EXE` (binario `llama-server.exe`), `MODEL_ORQUESTADOR` (GGUF UD-IQ4_XS dividido en 2 partes, puerto 8080, `-ngl 32`, `-c 32768`) y `MODEL_RAPIDO` (GGUF Q4_K_M, puerto 8081, `-ngl 99`, `-c 8192`).
  - `ServiceConfig` (dataclass frozen) y `build_command()`, que construye: `[LLAMA_EXE, "-m", model, "--port", port, "-ngl", gpu_layers, "-c", context, "--alias", alias, *extra_args]`.
  - `STARTUP_TIMEOUT = 90` y `STOP_TIMEOUT = 3` (segundos); `OPENCODE_COMMAND = ("cmd.exe", "/k", "opencode")`.
  - Consola IA embebida: `AI_CONSOLE_EMBEDDED = True`, `AI_CONSOLE_SIZE = (1280, 800)`.
- **`main.py`** — punto de entrada:
  - `python main.py --check`: valida existencia de `LLAMA_EXE` y de los GGUF, comprueba los puertos con `port_open()` y hace un smoke test de `ServiceManager`. Imprime `RESULTADO: TODO CORRECTO` o `HAY PROBLEMAS (ver [FAIL])` y sale con código 0/1.
  - Sin `--check`: arranca la GUI con `JarvisWindow().mainloop()`.
- **`services.py` / `ai_launcher.py`** — arranque y parada de los dos `llama-server` y apertura de OpenCode.
- **`ui/window.py`** — GUI tkinter:
  - Widgets principales: `btn_start_all` y `btn_stop_all`.
  - `_open_ai()`: abre la consola IA embebida si `AI_CONSOLE_EMBEDDED` y las dependencias están disponibles; si no, hace fallback a `ai_launcher.open_ai()`.
  - `_on_close()`: cierre de procesos best-effort al salir.
- **`ai_console/`** — consola IA embebida:
  - `console_window.py`: ventana con pywebview/WebView2; `webview` se importa de forma perezosa dentro de las funciones → dependencia opcional con fallback.
  - `opencode_server.py`: servidor embebido usando solo la librería estándar (`http.server`, `urllib.request`, `socket`, `subprocess`, `threading`, `deque`), sin dependencias externas.

> El launcher histórico (`jarvis_launcher.py`, tkinter puro con `log_box`/`lbl_status`/`btn_start`/`btn_opencode`/`btn_stop`) quedó obsoleto; sus artefactos se movieron a `D:\Repositorios\proyecto-ia_backup_legacy` (ver `CHANGELOG.md` [1.1.0] y `PROGRESO.md`).

## Referencias

- Guía OpenCode V2: `https://ai.manz.dev/guides/text/opencode-orquestador/`
- Post X (Qwen4-35B-A3B local, ~44 tokens/s): `https://x.com/Oluwaphilemon1/status/2128818776996970599`

---

[PENDIENTE: confirmar tramos del fuente por truncamiento de lecturas: 1688–1789, 1834–1939, 1986–2049, 2118–2199, 2246–2349, 2364–2500, 2537–2649, 2670–2799, 2826–2841]