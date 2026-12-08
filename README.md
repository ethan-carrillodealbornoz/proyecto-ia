[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

# Proyecto IA — Orquestación de Agentes 100 % Local

Repositorio de documentación de un sistema de **orquestación de agentes de IA completamente local y gratuito**, basado en:

- **OpenCode** como capa de orquestación, delegación y definición de agentes (`opencode.jsonc` + subagentes `.md`).
- **llama.cpp con backend Vulkan** como motor de inferencia local.
- **Dos servidores `llama-server` en paralelo**, cada uno con un modelo distinto:
  - Puerto **8080** — `Qwen4-35B-A3B-Q4_K_M.gguf` (orquestador: razonamiento, código, Git; alias `qwen4-orquestador`).
  - Puerto **8081** — `Qwen3-8B-Q4_K_M.gguf` (subagente: tareas rápidas, auditoría; alias `qwen-rapido`).
- **Jarvis Launcher** — GUI en tkinter que arranca/para los dos servidores, comprueba puertos, muestra logs y abre OpenCode.

El orquestador delega tareas en subagentes definidos en archivos `.md` con **permisos aislados** (`allow`/`deny` por recurso) y **sesión propia**, de modo que no contaminan el historial del padre. Las tareas rápidas (auditoría, lecturas) se envían al modelo denso del puerto 8081.

> Este repositorio es **solo de documentación**. El código del launcher (`jarvis_launcher.py`) y los modelos GGUF viven **fuera** de él, en `<RUTA_IA>` (ver glosario de rutas más abajo); no se incluyen ni se versionan aquí.

## Convenciones de rutas (glosario)

- `<RUTA_IA>`: directorio de trabajo del proyecto en el equipo local (scripts, copias de seguridad y modelos).
- `%USERPROFILE%`: carpeta de perfil del usuario en Windows (equivalente a `~` en Linux/macOS).
- `<FUENTE_NOTES>`: archivo de notas externo utilizado como fuente de esta documentación.

## Tabla de contenidos

| # | Documento | Contenido |
|---|---|---|
| 1 | [Arquitectura](docs/01-arquitectura.md) | Componentes, flujo de trabajo, puertos y detalles del launcher Jarvis |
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
- Detalle completo y diagrama de flujo en [01-arquitectura.md](docs/01-arquitectura.md).

### Modelos

- Orquestador: **Qwen4-35B-A3B (MoE, ~20 GB, Q4_K_M)** — contexto 32768, `-ngl 99`.
- Subagente: **Qwen3-8B (denso, ~5 GB, Q4_K_M)** — contexto 16384, `-ngl 99`.
- Los GGUF divididos (`-00001-of-00002.gguf`) se cargan automáticamente: no hay que fusionarlos.
- Ignorar los `mmproj-*.gguf` (visión/multimodal, no necesarios).
- Detalle en [03-modelos.md](docs/03-modelos.md).

### Hardware

- GPU **AMD RX 9060 XT (16 GB VRAM)** + **32 GB RAM DDR5**.
- El MoE de ~20 GB no cabe completo en 16 GB de VRAM: offload parcial de expertos a RAM; riesgo de `ErrorOutOfDeviceMemory` con ambos modelos cargados.
- Ajustes recomendados para 16 GB: bajar contexto del orquestador a `-c 16384` y del subagente a `-c 8192` (o bajar `-ngl` del 35B de 99 a 35).
- Detalle en [04-hardware.md](docs/04-hardware.md).

### Pasos clave

1. **Fase 1** — Compilar/instalar llama.cpp con Vulkan y descargar los GGUF.
2. **Fase 2** — Arrancar `llama-server` en 8080 (orquestador) y 8081 (subagente); probar endpoints.
3. **Fase 3** — Instalar OpenCode, crear `opencode.jsonc` (**UTF-8 sin BOM**) y los agentes `.md` en `%USERPROFILE%\.config\opencode\agents\`.
4. **Fase 4** — Escribir y compilar el launcher (`pyinstaller --onefile --windowed ...`); nunca ejecutar PyInstaller desde `C:\WINDOWS\system32`.
5. **Fase 5** — Abrir OpenCode desde el launcher (fix de `open_opencode` con `cmd.exe /c start` o `powershell.exe -NoExit`).
- Detalle en [05-pasos-clave.md](docs/05-pasos-clave.md).

## Requisitos previos

| Requisito | Detalle |
|---|---|
| GPU compatible con Vulkan | Recomendado ≥ 16 GB VRAM (ver ajustes de VRAM en `04-hardware.md`) |
| RAM | 32 GB recomendados (offload de expertos MoE a RAM) |
| llama.cpp | Binarios Vulkan (`bin-win-vulkan-x64` en Windows) o compilación con `-DGGML_VULKAN=ON` en Linux |
| OpenCode | Instalador oficial: `curl -fsSL https://opencode.ai/install \| bash` (Linux/macOS) o `irm https://opencode.ai/install.ps1 \| iex` (Windows) |
| Python 3 + tkinter | Solo para el launcher Jarvis (y PyInstaller para compilarlo a `.exe`) |

Instalación paso a paso: [02-configuracion.md](docs/02-configuracion.md).

## Estado y pendientes

Documentación escrita a partir de una fuente externa (`<FUENTE_NOTES>`, 2841 líneas). Marcadores `[PENDIENTE]` registrados en los docs:

- **01-arquitectura / 05-pasos-clave:** confirmar tramos del fuente truncados (1688–1789, 1834–1939, 1986–2049, 2118–2199, 2246–2349, 2364–2500, 2537–2649, 2670–2799, 2826–2841).
- **04-hardware:** medir tokens/s reales en el equipo local (la cifra de ~44 tokens/s es de una RTX 3060 12 GB externa, solo orientativa) y confirmar consumo real de VRAM/RAM por modelo.
- **06-notas:** diagnóstico sin resolver del problema "Ahí no aparece ningún Qwen" en el selector de modelos de OpenCode; contenido de la imagen `image_bc76e1.png` no adjunta en la fuente.

Incidencias conocidas documentadas: ver [06-notas-y-observaciones.md](docs/06-notas-y-observaciones.md) ("Big Pickle" — modelo remoto por defecto en vez del local; `ECONNREFUSED` tras delegación por servidor 8080 caído; fallo de PyInstaller desde `system32`).