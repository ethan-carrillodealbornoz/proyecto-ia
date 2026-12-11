# 03 — Modelos

## Modelos principales

| Modelo | Archivo | Tamaño aprox. | Uso | Puerto |
|---|---|---|---|---|
| Qwen4-35B-A3B (MoE) | `Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf` | [PENDIENTE: tamaño del GGUF UD-IQ4_XS] | Orquestador (razonamiento, código, Git) | 8080 |
| Qwen3-8B (denso) | `Qwen3-8B-Q4_K_M.gguf` | ~5 GB | Subagente (tareas rápidas, auditoría) | 8081 |

- Alternativa para el subagente: `Qwen3.5-9B GGUF`.
- Ignorar los archivos `mmproj-*.gguf` (son para visión/multimodal, no necesarios aquí).

## Variantes de cuantización del orquestador

- Carpetas `UD-Q4_K_M` / `UD-Q4_K_XL` de unsloth (`danielhanchen`); también disponibles en bartowski.
- Elegir la que mejor encaje en la VRAM disponible (ver `04-hardware.md`).

## Archivos divididos

- Si el GGUF viene partido en `-00001-of-00002.gguf` + `-00002-of-00002.gguf`, **llama-server carga la parte 2 automáticamente**. No es necesario fusionarlos manualmente.

## Parámetros de arranque usados en el launcher

| Parámetro | Orquestador (8080) | Subagente (8081) |
|---|---|---|
| `-m` | `MODEL_ORQ` | `MODEL_SUB` |
| `--port` | 8080 | 8081 |
| `-ngl` | 32 | 99 |
| `-c` (contexto) | 32768 | 8192 |
| `--alias` | `qwen4-orquestador` | `qwen-rapido` |

> **Ajuste VRAM (16 GB):** los valores ya aplicados en `src/jarvis_pro/config.py` son `-ngl 32` (offload parcial del orquestador) y `-ngl 99` con contexto reducido a `8192` en el subagente. Si aparecen `ErrorOutOfDeviceMemory` al encadenar subagentes, bajar antes el contexto del orquestador (`-c 32768` → `16384`) o reducir más `-ngl`. Verificación: desaparecen los `ErrorOutOfDeviceMemory` al encadenar subagentes.

## Rutas de modelos

- Linux: `~/modelos`
- Windows: `<RUTA_IA>\modelos`