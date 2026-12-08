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

- El orquestador (MoE ~20 GB en Q4_K_M) no cabe completo en 16 GB de VRAM: se usa **offload parcial de expertos a RAM** (`-ngl 99` delega capas, pero los pesos MoE grandes pueden spills a RAM del host).
- Con ambos modelos cargados (35B + 8B) y contexto 32768/16384, el consumo de VRAM+RAM puede provocar `ErrorOutOfDeviceMemory` o swapping.

### Ajustes recomendados para 16 GB

1. Bajar contexto del orquestador a `-c 16384` y del subagente a `-c 8192` en `<RUTA_IA>\jarvis_launcher.py`.
2. Alternativa: bajar `-ngl` del 35B de 99 a 35.
3. Verificar que desaparecen los `ErrorOutOfDeviceMemory` al encadenar subagentes.

## Observaciones

- El launcher espera a que ambos puertos respondan (`for _ in range(90)`) antes de habilitar la UI; si la VRAM no alcanza, el arranque puede tardar o fallar.
- [PENDIENTE: confirmar consumo real de VRAM/RAM por modelo con datos del usuario]