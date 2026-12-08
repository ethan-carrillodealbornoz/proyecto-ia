# 03 — Modelos

## Modelos principales

| Modelo | Archivo | Tamaño aprox. | Uso | Puerto |
|---|---|---|---|---|
| Qwen4-35B-A3B (MoE) | `Qwen4-35B-A3B-Q4_K_M.gguf` | ~20 GB | Orquestador (razonamiento, código, Git) | 8080 |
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
| `-ngl` | 99 | 99 |
| `-c` (contexto) | 32768 | 16384 |
| `--alias` | `qwen4-orquestador` | `qwen-rapido` |

> **Ajuste VRAM (16 GB):** en `<RUTA_IA>\jarvis_launcher.py` bajar contexto del orquestador `"-c","32768"` → `"-c","16384"` y del subagente `"-c","16384"` → `"-c","8192"` (o bajar `-ngl` del 35B de 99 a 35). Verificación: desaparecen los `ErrorOutOfDeviceMemory` al encadenar subagentes.

## Rutas de modelos

- Linux: `~/modelos`
- Windows: `<RUTA_IA>\modelos`