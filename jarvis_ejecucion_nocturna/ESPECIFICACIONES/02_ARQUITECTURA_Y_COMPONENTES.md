# Arquitectura y componentes — Jarvis Pro

## Principio rector
Antes de modificar arquitectura, inspeccionar el repositorio y documentar el estado real. La siguiente separación de responsabilidades es la arquitectura conocida que debe preservarse mientras no exista una especificación aprobada que indique lo contrario.

## Responsabilidades conocidas

| Componente | Responsabilidad conocida | No asumir |
|---|---|---|
| Jarvis Pro | Interfaz, servicios, ciclo de vida e integraciones propias. | Que deba reemplazar la orquestación de OpenCode o el servidor de inferencia. |
| OpenCode | Orquestación de agentes de desarrollo. | Que Jarvis deba implementar un segundo sistema de agentes/sesiones. |
| llama.cpp | Servir modelos de lenguaje mediante servidores/endpoints. | Que todos los agentes tengan un proceso de inferencia exclusivo. |
| ComfyUI | Flujo especializado de generación de imágenes. | Que generación de imágenes y visión sean el mismo subsistema. |

## Entorno conocido (verificar antes de actuar)
- Sistema de trabajo: Windows.
- Repositorio habitual: `D:\Repositorios\proyecto-ia`.
- Configuración global de OpenCode habitual: `C:\Users\ethan\.config\opencode`.
- Ejecutable llama.cpp habitual: `C:\IA\llama\llama-server.exe`.
- Backend de inferencia conocido: Vulkan.
- GPU conocida: AMD RX 9060 XT con 16 GB de VRAM.
- RAM conocida: 32 GB DDR5.
- Modelo orquestador conocido: Qwen4-35B-A3B-UD-IQ4_XS, contexto configurado de 28.672 tokens.
- Modelo trabajador conocido: Qwen3-8B-Q4_K_M.gguf, alias `qwen-rapido`, contexto configurado de 16.384 tokens.
- Los dos servidores se han configurado con `--parallel 1`.

Estos valores son contexto histórico, no una autorización para cambiar configuración. Comprobar el estado real en los archivos del repositorio y en la máquina. No imprimir secretos ni credenciales.

## Reglas de integración
1. Reutilizar servicios, endpoints, contratos y mecanismos existentes cuando sea posible.
2. No crear un segundo gestor de agentes, sesiones, procesos o colas para resolver algo que ya gestione OpenCode/Jarvis.
3. No cambiar puertos, rutas, nombres de modelos, esquemas, variables de entorno ni formatos de configuración sin requisito y análisis de impacto.
4. Tratar visión, inferencia de texto y generación de imágenes como cargas distintas, aunque puedan compartir hardware.
5. No asumir que varias GPU forman un único pool de VRAM.
6. Verificar compatibilidad de backend, drivers y versiones antes de introducir dependencias.

## Inventario técnico obligatorio en Fase 0
El agente debe inspeccionar el repositorio y producir un inventario basado en evidencia:
- estructura de directorios y puntos de entrada;
- módulos, servicios y procesos existentes;
- configuración y contratos entre componentes;
- endpoints y puertos detectados, ocultando secretos;
- pruebas, scripts de ejecución y documentación;
- dependencias y versiones relevantes;
- riesgos, deuda técnica y zonas no comprendidas.

Cada afirmación sobre el código debe incluir ruta de archivo y, cuando sea útil, símbolo o fragmento/línea. Distinguir hechos observados, inferencias y preguntas abiertas.

## Incertidumbres
No se conocen aquí los diagramas completos, contratos, módulos, API, puertos, esquemas de datos ni topología real del repositorio. Deben descubrirse, no inventarse.
