[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

# Proyecto IA — Orquestación de Agentes 100 % Local

Repositorio con el **código fuente del launcher Jarvis Pro** y la **documentación** de un sistema de **orquestación de agentes de IA completamente local y gratuito**, basado en:

- **OpenCode** como capa de orquestación, delegación y definición de agentes (`opencode.jsonc` + subagentes `.md`).
- **llama.cpp con backend Vulkan** como motor de inferencia local.
- **Dos servidores `llama-server` en paralelo**, cada uno con un modelo distinto:
  - Puerto **8080** — `Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf` (orquestador: razonamiento, código, Git; alias `qwen4-orquestador`; GGUF dividido en 2 partes).
  - Puerto **8081** — `Qwen3-8B-Q4_K_M.gguf` (subagente: tareas rápidas, auditoría; alias `qwen-rapido`).
- **Jarvis Pro** (`src/jarvis_pro/`) — GUI en tkinter que arranca/para los dos servidores, comprueba puertos y abre OpenCode e incluye una **consola IA embebida** (pywebview + `ai_console/opencode_server.py`).

El orquestador delega tareas en subagentes definidos en archivos `.md` con **permisos aislados** (`allow`/`deny` por recurso) y **sesión propia**, de modo que no contaminan el historial del padre. Las tareas rápidas (auditoría, lecturas) se envían al modelo denso del puerto 8081.

> El código fuente del launcher v2 (`src/jarvis_pro/`) vive **dentro** de este repositorio. Los binarios de `llama-server` y los modelos GGUF viven **fuera**, en `<RUTA_IA>` (ver glosario de rutas más abajo); no se incluyen ni se versionan aquí.

## Convenciones de rutas (glosario)

- `<RUTA_IA>`: directorio de trabajo del proyecto en el equipo local (scripts, copias de seguridad y modelos).
- `%USERPROFILE%`: carpeta de perfil del usuario en Windows (equivalente a `~` en Linux/macOS).
- `<FUENTE_NOTES>`: archivo de notas externo utilizado como fuente de esta documentación.

## Tabla de contenidos

| # | Documento | Contenido |
|---|---|---|
| 1 | [Arquitectura](docs/01-arquitectura.md) | Componentes, flujo de trabajo, puertos, detalles del launcher Jarvis Pro y la consola IA embebida |
| 2 | [Configuración](docs/02-configuracion.md) | Instalación de llama.cpp y OpenCode, `opencode.jsonc`, directorio de agentes, actualización segura, CLI |
| 3 | [Modelos](docs/03-modelos.md) | GGUF del orquestador y subagente, cuantizaciones, archivos divididos, parámetros de arranque |
| 4 | [Hardware](docs/04-hardware.md) | Configuración del equipo, gestión de VRAM/RAM, ajustes recomendados para 16 GB |
| 5 | [Pasos clave](docs/05-pasos-clave.md) | Guía de instalación en 5 fases (motor → servidores → OpenCode → launcher → apertura de OpenCode) |
| 6 | [Notas y observaciones](docs/06-notas-y-observaciones.md) | Incidencias reales registradas ("Big Pickle", `ECONNREFUSED`, PyInstaller), revisión de agentes |

Índice completo: [docs/INDEX.md](docs/INDEX.md).

## Resumen de puntos clave

### Arquitectura

- OpenCode (UI/CLI) se conecta a ambos endpoints OpenAI-compatibles (`http://127.0.0.1:8080/v1` y `http://127.0.0.1:8081/v1`).
- El orquestador delega en subagentes `.md` (p. ej. `htb-obsidian`, `git-operator`, `security-auditor`, `consultor-de-tiempo`).
- El launcher arranca los `llama-server` con `subprocess.Popen` y espera hasta 90 iteraciones a que ambos puertos respondan.
- Consola IA: proxy inverso `/opencode/*` en el puerto 8765 (frontend same-origin + sesión global única sincronizada por SSE) → el acceso remoto vía Tailscale funciona sin golpear `127.0.0.1` desde el dispositivo cliente.
- Detalle completo y diagrama de flujo en [01-arquitectura.md](docs/01-arquitectura.md).

### Modelos

- Orquestador: **Qwen4-35B-A3B (MoE, UD-IQ4_XS, GGUF dividido en 2 partes)** — contexto 32768, `-ngl 32` (offload parcial).
- Subagente: **Qwen3-8B (denso, ~5 GB, Q4_K_M)** — contexto 8192, `-ngl 99`.
- Los GGUF divididos (`-00001-of-00002.gguf`) se cargan automáticamente: no hay que fusionarlos.
- Ignorar los `mmproj-*.gguf` (visión/multimodal, no necesarios).
- Detalle en [03-modelos.md](docs/03-modelos.md).

### Hardware

- GPU **AMD RX 9060 XT (16 GB VRAM)** + **32 GB RAM DDR5**.
- El MoE de ~20 GB no cabe completo en 16 GB de VRAM: offload parcial de expertos a RAM; riesgo de `ErrorOutOfDeviceMemory` con ambos modelos cargados.
- Ajustes para 16 GB ya aplicados en `src/jarvis_pro/config.py`: `-ngl 32` en el orquestador y contexto `8192` en el subagente (si hay `ErrorOutOfDeviceMemory`, bajar antes el contexto del orquestador).
- Detalle en [04-hardware.md](docs/04-hardware.md).

### Pasos clave

1. **Fase 1** — Compilar/instalar llama.cpp con Vulkan y descargar los GGUF.
2. **Fase 2** — Arrancar `llama-server` en 8080 (orquestador) y 8081 (subagente); probar endpoints.
3. **Fase 3** — Instalar OpenCode, crear `opencode.jsonc` (**UTF-8 sin BOM**) y los agentes `.md` en `%USERPROFILE%\.config\opencode\agents\`.
4. **Fase 4** — Escribir y compilar el launcher (`.\build_exe.ps1`, PyInstaller `--onefile`; nunca ejecutar PyInstaller desde `C:\WINDOWS\system32`).
5. **Fase 5** — Abrir OpenCode desde el launcher (fix de `open_opencode` con `cmd.exe /c start` o `powershell.exe -NoExit`).
- Detalle en [05-pasos-clave.md](docs/05-pasos-clave.md).

## Ejecución

```powershell
# Arranque de la GUI (Jarvis Pro)
.venv\Scripts\python.exe src\jarvis_pro\main.py

# Comprobación previa: valida binario GGUF, modelos, puertos 8080/8081 y hace
# un smoke test de ServiceManager. Sale con código 0 (TODO CORRECTO) o 1 ([FAIL])
.venv\Scripts\python.exe src\jarvis_pro\main.py --check

# Compilación con PyInstaller (--onefile; genera dist_v2\JarvisPro_v2.exe)
.\build_exe.ps1
```

La consola IA embebida requiere pywebview/WebView2; si no están disponibles, `_open_ai()` abre OpenCode de forma independiente (fallback). Detalle en [01-arquitectura.md](docs/01-arquitectura.md).

## Requisitos previos

| Requisito | Detalle |
|---|---|
| GPU compatible con Vulkan | Recomendado ≥ 16 GB VRAM (ver ajustes de VRAM en `04-hardware.md`) |
| RAM | 32 GB recomendados (offload de expertos MoE a RAM) |
| llama.cpp | Binarios Vulkan (`bin-win-vulkan-x64` en Windows) o compilación con `-DGGML_VULKAN=ON` en Linux |
| OpenCode | Instalador oficial: `curl -fsSL https://opencode.ai/install \| bash` (Linux/macOS) o `irm https://opencode.ai/install.ps1 \| iex` (Windows) |
| Python 3 + tkinter | Para el launcher Jarvis Pro (`src/jarvis_pro/`); opcional: pywebview/WebView2 para la consola IA embebida, PyInstaller para compilarlo a `.exe` |

Instalación paso a paso: [02-configuracion.md](docs/02-configuracion.md).

## Estado y pendientes

Documentación escrita a partir de una fuente externa (`<FUENTE_NOTES>`, 2841 líneas). Marcadores `[PENDIENTE]` registrados en los docs:

- **01-arquitectura / 05-pasos-clave:** confirmar tramos del fuente truncados (1688–1789, 1834–1939, 1986–2049, 2118–2199, 2246–2349, 2364–2500, 2537–2649, 2670–2799, 2826–2841).
- **04-hardware:** medir tokens/s reales en el equipo local (la cifra de ~44 tokens/s es de una RTX 3060 12 GB externa, solo orientativa) y confirmar consumo real de VRAM/RAM por modelo.
- **03-modelos:** tamaño del GGUF `Qwen4-35B-A3B-UD-IQ4_XS` (marcador `[PENDIENTE: tamaño del GGUF UD-IQ4_XS]`).
- **06-notas:** diagnóstico sin resolver del problema "Ahí no aparece ningún Qwen" en el selector de modelos de OpenCode; contenido de la imagen `image_bc76e1.png` no adjunta en la fuente.

**Pendientes técnicos del código v2** (detallados en [PROGRESO.md](PROGRESO.md)): validación visual/manual del HUD; supuesto no verificado de los nombres de campos en `permission.asked` (`props.id || props.permissionID || props.requestID`); renderizado TUI/ConPTY sin prueba real; sin suite de tests (cobertura pendiente de `AIConsoleWindow`/`OpenCodeServer`); prueba funcional manual del exe v2 y decisión sobre sustituir `dist\JarvisPro.exe`.

**Pendientes del acceso remoto (T1–T4, 2026-12-20)** (detalle en [PROGRESO.md](PROGRESO.md)): proxy inverso `/opencode/*`, sesión global única y sincronización en tiempo real por SSE ya están implementados y verificados automáticamente (`py_compile`, `node --check`, `main.py --check`, revisión de diff); falta la validación manual multi-dispositivo por Tailscale y el commit. Limitaciones conocidas: token del `EventSource` solo como fallback en query string; `POST /api/session/new` sin consumidor en el frontend; `clearActiveSession()` no detiene el timer de uptime; `jarvis.auth401.reload` no se limpia tras recargar; `CONSOLE_HOST` por defecto `0.0.0.0` (contradice el comentario de loopback).

Incidencias conocidas documentadas: ver [06-notas-y-observaciones.md](docs/06-notas-y-observaciones.md) ("Big Pickle" — modelo remoto por defecto en vez del local; `ECONNREFUSED` tras delegación por servidor 8080 caído; fallo de PyInstaller desde `system32`).