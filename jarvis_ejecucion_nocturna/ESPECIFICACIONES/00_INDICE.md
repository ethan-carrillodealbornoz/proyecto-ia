# Índice de especificaciones — Jarvis Pro

## Propósito
Este directorio contiene la fuente de requisitos que gobierna la ejecución autónoma de Jarvis Pro.

## Orden de lectura
1. `01_VISION_Y_OBJETIVOS.md`
2. `02_ARQUITECTURA_Y_COMPONENTES.md`
3. `03_REGLAS_Y_RESTRICCIONES.md`
4. `04_ESTANDARES_DE_CALIDAD_Y_PRUEBAS.md`
5. `05_GLOSARIO.md`
6. El documento de la fase activa en `FASES/`.

El agente debe leer primero este índice y después únicamente la documentación general y de fase necesaria para la tarea actual.

## Documentos de fase
- `FASES/FASE_00.md`: especificación pendiente de incorporar/verificar con la definición original de la Fase 0.
- `FASES/FASE_01.md`: especificación pendiente de incorporar/verificar con la definición original de la Fase 1.

Añadir aquí cada fase adicional cuando exista una especificación fuente aprobada. No crear fases por inferencia.

## Autoridad y conflictos
- Los requisitos funcionales aprobados de cada fase definen qué debe construirse.
- La arquitectura y las restricciones globales limitan cómo puede construirse.
- El roadmap define el orden de ejecución; no inventa requisitos.
- El archivo de estado registra hechos y progreso; no modifica requisitos.
- Ante contradicciones, documentar el conflicto y bloquear solo las tareas afectadas. No resolverlo mediante suposiciones.

## Estado documental
Los datos específicos del repositorio, interfaces, contratos, nombres de módulos y objetivos detallados deben verificarse contra el código y la documentación fuente del proyecto. Los documentos que indiquen «pendiente» no autorizan implementación.
