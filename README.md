# NEXUS-AI

**Asistente de IA local, modular y *local-first*.**

> Estado: fase de definición y auditoría. Este repositorio todavía no contiene una aplicación ejecutable.

## Visión

NEXUS-AI será una aplicación de IA local con interfaz propia. Su núcleo estará formado por un **harness implementado en código** que controla un agente LLM generalista, el contexto, los permisos, las herramientas y la persistencia. El motor de inferencia estará desacoplado para poder utilizar `llama.cpp` inicialmente y evaluar alternativas en el futuro.

El proyecto parte de una refactorización conceptual de [`proyecto-ia`](https://github.com/ethan-carrillodealbornoz/proyecto-ia), pero se desarrolla en un repositorio nuevo. El código anterior se reutilizará únicamente después de inspeccionarlo y registrar una decisión de migración.

## Objetivos

- Ejecutar modelos localmente y gestionar su ciclo de vida.
- Ofrecer una interfaz propia para conversar y administrar las capacidades del asistente.
- Utilizar un agente generalista como opción predeterminada.
- Cargar Skills y contexto de forma progresiva, según la tarea.
- Conectar herramientas locales y servicios compatibles mediante adaptadores y MCP cuando aporte valor.
- Incorporar RAG para consultar documentos propios.
- Mantener memoria conversacional y memoria a largo plazo diferenciadas.
- Utilizar Graphify para conocimiento estructural del código/proyecto cuando sea útil.
- Aplicar permisos, aislamiento, auditoría y pruebas desde el diseño.
- Mantener los datos del usuario en local por defecto.

## No objetivos iniciales

- Construir desde el primer día un sistema multiagente complejo.
- Incorporar simultáneamente varias bases de datos o motores de inferencia.
- Ejecutar comandos arbitrarios o código generado por el modelo sin aislamiento.
- Copiar el repositorio anterior entero sin auditoría.
- Crear módulos vacíos para completar una arquitectura visualmente.

## Principios de arquitectura

1. Un agente LLM principal por defecto; subagentes solo con justificación y evaluación.
2. El harness aplica las políticas y controla el ciclo de ejecución; el modelo no es una frontera de seguridad.
3. Las Skills describen procedimientos; las herramientas realizan operaciones; RAG recupera conocimiento; la memoria conserva información pertinente.
4. LangGraph puede coordinar workflows y persistencia de estado, pero no obliga a convertir cada nodo en un agente.
5. Los componentes se separan por responsabilidad y se conectan mediante interfaces explícitas.
6. No añadir complejidad operativa antes de necesitarla.

La decisión inicial sobre agentes está desarrollada en [`ADR-0001`](docs/decisions/ADR-0001-agent-architecture.md).

## Documentación

- [Visión de arquitectura](docs/architecture/overview.md)
- [ADR-0001: agente principal y harness](docs/decisions/ADR-0001-agent-architecture.md)
- [Inventario del proyecto anterior](docs/migration/legacy-inventory.md)
- [Matriz de migración](docs/migration/migration-matrix.md)

## Estado y siguientes hitos

- [x] Crear el repositorio nuevo y separar su historial del proyecto anterior.
- [ ] Auditar el repositorio anterior: estructura, código, dependencias, configuración, pruebas y documentación.
- [ ] Completar el inventario y la matriz de migración con rutas y evidencias verificadas.
- [ ] Cerrar la arquitectura objetivo mediante ADR.
- [ ] Crear el esqueleto mínimo ejecutable.
- [ ] Integrar el primer recorrido vertical: interfaz/API → harness → modelo local → respuesta.
- [ ] Añadir capacidades progresivamente y con pruebas.

## Requisitos y ejecución

Todavía no hay una aplicación ejecutable ni instrucciones de instalación. Se documentarán aquí cuando se elijan y prueben las primeras dependencias y comandos.

## Seguridad y datos

No subir a Git modelos GGUF, bases de datos, documentos privados, índices vectoriales, memoria, logs, cachés, credenciales ni archivos `.env`. Consulta `.gitignore` y utiliza `.env.example` únicamente como plantilla sin secretos.

## Licencia

Pendiente de decisión. Antes de reutilizar código del repositorio anterior o incorporar dependencias, comprobar sus licencias y obligaciones correspondientes.
