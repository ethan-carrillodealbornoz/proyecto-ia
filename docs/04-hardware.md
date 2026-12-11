# 04 — Hardware

## Configuración del equipo

| Componente | Especificación |
|---|---|
| GPU | AMD RX 9060 XT — **16 GB VRAM** |
| RAM | **32 GB DDR5** |

## Referencia de rendimiento (fuente externa)

- Post X `https://x.com/Oluwaphilemon1/status/2128818776996970599`: Qwen4-35B-A3B local con **~44 tokens/s en RTX 3060 12 GB** usando llama.cpp.
- **Nota:** esta cifra corresponde a una RTX 3060 12 GB, no al equipo local (RX 9060 XT 16 GB). Tomarla solo como referencia orientativa. [PENDIENTE: medir tokens/s reales en el equipo local]

## Gestión de VRAM y RAM

- El orquestador (MoE 35B, GGUF UD-IQ4_XS) no cabe completo en 16 GB de VRAM: en `src/jarvis_pro/config.py` se usa **offload parcial** (`-ngl 32` en vez de `-ngl 99`).
- Con ambos modelos cargados (35B + 8B) y contexto 32768/8192, el consumo de VRAM+RAM puede provocar `ErrorOutOfDeviceMemory` o swapping.

### Ajustes aplicados para 16 GB (en `src/jarvis_pro/config.py`)

1. Orquestador: `-ngl 32` y `-c 32768`; subagente: `-ngl 99` y `-c 8192`.
2. Si persisten problemas: bajar antes el contexto del orquestador a `-c 16384` (o reducir más `-ngl`).
3. Verificar que desaparecen los `ErrorOutOfDeviceMemory` al encadenar subagentes.

## Observaciones

- Jarvis Pro espera a que ambos puertos respondan (`STARTUP_TIMEOUT = 90` s en `src/jarvis_pro/config.py`) antes de habilitar la UI; si la VRAM no alcanza, el arranque puede tardar o fallar.
- [PENDIENTE: confirmar consumo real de VRAM/RAM por modelo con datos del usuario]