# Glosario — Jarvis Pro

| Término | Significado en este proyecto |
|---|---|
| Jarvis Pro | Aplicación/proyecto principal que gestiona interfaz, servicios, ciclo de vida e integraciones propias. Verificar definición completa en documentación del repositorio. |
| OpenCode | Herramienta que orquesta agentes de desarrollo en el flujo conocido. |
| llama.cpp | Motor/servidor de inferencia de modelos, utilizado mediante endpoints. |
| llama-server | Ejecutable servidor de llama.cpp. |
| GGUF | Formato de archivo de modelos usado en el entorno conocido. |
| Qwen4-35B-A3B-UD-IQ4_XS | Modelo identificado como orquestador en la configuración conocida; confirmar nombre exacto y archivos. |
| Qwen3-8B-Q4_K_M | Modelo identificado como trabajador rápido; confirmar alias y configuración reales. |
| qwen-rapido | Alias conocido del modelo trabajador Qwen3. |
| ComfyUI | Sistema especializado integrado para generación de imágenes. |
| Agente | Unidad de trabajo/orquestación de OpenCode; no asumir que equivale a un proceso llama-server. |
| Endpoint | Dirección de servicio a la que un cliente envía solicitudes de inferencia u operaciones. |
| Contexto (`n_ctx`) | Capacidad de tokens de contexto configurada para una instancia/modelo. |
| `--parallel` | Parámetro de llama.cpp relacionado con slots/solicitudes de inferencia concurrentes del servidor; no equivale al número de agentes OpenCode. |
| Checkpoint | Registro persistente del estado de ejecución para poder reanudar el trabajo. |
| Tarea atómica | Unidad de trabajo pequeña, con un único objetivo verificable y criterio de aceptación. |
| Puerta de fase | Condiciones que deben cumplirse antes de avanzar a la fase siguiente. |
| Hecho | Dato observado directamente en el repositorio, configuración o ejecución. |
| Inferencia | Conclusión razonada que aún no está demostrada. |
| Pendiente | Dato o decisión que falta confirmar. |

Añadir términos únicamente cuando aparezcan en el proyecto y definirlos según su uso real. No crear equivalencias técnicas no verificadas.
