# Visión y objetivos — Jarvis Pro

## Visión conocida
Jarvis Pro es un proyecto de asistente/entorno de IA local cuya arquitectura existente integra componentes especializados para coordinar la experiencia, orquestar agentes y servir modelos de inferencia.

La intención de diseño conocida es mantener responsabilidades separadas:
- Jarvis Pro gestiona la interfaz, servicios, ciclo de vida e integraciones propias.
- OpenCode orquesta el trabajo de agentes de desarrollo.
- llama.cpp sirve modelos de lenguaje mediante endpoints de inferencia.
- ComfyUI se integra como sistema especializado para generación de imágenes.

Esta descripción procede del contexto de trabajo disponible y debe contrastarse con el repositorio antes de considerarse documentación técnica definitiva.

## Objetivos de ingeniería
1. Preservar la arquitectura y los flujos existentes salvo que una especificación aprobada autorice un cambio.
2. Ejecutar el trabajo por fases, con tareas pequeñas y verificables.
3. Mantener trazabilidad entre requisito, cambio, prueba y evidencia.
4. Evitar duplicación de servicios, procesos, sesiones, agentes o mecanismos ya existentes.
5. Hacer que las operaciones sean recuperables tras interrupciones mediante checkpoints persistentes.
6. No declarar terminado un requisito sin evidencia verificable.

## Fuera de alcance por defecto
No se debe asumir que forman parte de una fase:
- Rediseñar la arquitectura global.
- Migrar de backend de inferencia o cambiar de hardware.
- Añadir nuevos proveedores, modelos, agentes o servicios.
- Sustituir OpenCode, llama.cpp o ComfyUI.
- Modificar contratos públicos, formatos de configuración o interfaces existentes sin requisito explícito.

## Información pendiente
El propósito de producto completo, usuarios objetivo, funcionalidades finales, prioridades y criterios de éxito de negocio deben completarse a partir de los documentos originales del proyecto. No inventarlos.
