# Índice de documentación

Documentación principal del proyecto de orquestación de agentes de IA 100 % local (OpenCode + llama.cpp/Vulkan). Ver [README.md](../README.md) de la raíz para la presentación general.

| # | Documento | Resumen |
|---|---|---|
| 1 | [01-arquitectura.md](01-arquitectura.md) | Componentes (dos `llama-server` en 8080/8081, OpenCode, Jarvis Pro, agentes `.md`), flujo de orquestación/delegación con permisos aislados, detalles internos del launcher tkinter (`src/jarvis_pro/`) y la consola IA embebida. |
| 2 | [02-configuracion.md](02-configuracion.md) | Instalación de llama.cpp (Linux con Vulkan / Windows binarios), instalación de OpenCode, esquema completo de `opencode.jsonc` (UTF-8 sin BOM), directorio y formato de agentes `.md`, actualización segura y referencia de la CLI `opencode`. |
| 3 | [03-modelos.md](03-modelos.md) | Modelos GGUF (Qwen4-35B-A3B orquestador, Qwen3-8B subagente), variantes de cuantización, archivos GGUF divididos, parámetros de arranque de `llama-server` y ajuste de VRAM para 16 GB. |
| 4 | [04-hardware.md](04-hardware.md) | Equipo de referencia (AMD RX 9060 XT 16 GB + 32 GB DDR5), gestión de VRAM/RAM con MoE, ajustes recomendados frente a `ErrorOutOfDeviceMemory` y referencia de rendimiento externa. |
| 5 | [05-pasos-clave.md](05-pasos-clave.md) | Guía de puesta en marcha en 5 fases: motor de inferencia → servidores → OpenCode y agentes → launcher Jarvis Pro (PyInstaller) → apertura de OpenCode desde el launcher. |
| 6 | [06-notas-y-observaciones.md](06-notas-y-observaciones.md) | Incidencias reales (modelo remoto "Big Pickle" en vez del local, `ECONNREFUSED` tras delegación, PyInstaller desde `system32`), revisión de los agentes existentes y propuesta del agente `consultor-de-tiempo.md`. |

## Pendientes globales

Los documentos contienen marcadores `[PENDIENTE: ...]`. El listado consolidado está en la sección "Estado y pendientes" del [README](../README.md).