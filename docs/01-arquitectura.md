# Arquitectura de Jarvis Pro

## 1. Propósito

Jarvis Pro es una aplicación de escritorio orientada a administrar modelos locales, servicios especializados y una capa de orquestación multiagente. La arquitectura debe mantener separadas la interfaz, la gestión de servicios, la orquestación, la persistencia y las integraciones.

**Estado:** descripción arquitectónica basada en el contexto del proyecto. Cada ruta y cada responsabilidad concreta debe verificarse contra la rama que se vaya a publicar.

## 2. Principios

1. **Local-first:** priorizar ejecución local cuando exista una alternativa viable.
2. **Una sola autoridad por responsabilidad:** evitar gestores paralelos de procesos, sesiones o configuración.
3. **Separación de capas:** la interfaz presenta estado; los servicios ejecutan operaciones.
4. **Ciclo de vida explícito:** iniciar, comprobar, supervisar y detener servicios de forma controlada.
5. **Recursos limitados:** considerar RAM, VRAM, CPU, almacenamiento y concurrencia antes de iniciar modelos.
6. **Seguridad por defecto:** autenticar el acceso remoto y proteger secretos.
7. **Degradación controlada:** la caída de una integración opcional no debe derribar toda la aplicación.
8. **Observabilidad sin exponer razonamiento privado:** registrar eventos operativos y resultados verificables, no cadenas de pensamiento.

## 3. Vista lógica

```mermaid
flowchart TD
    USER[Usuario] --> APP[Aplicacion Jarvis Pro]
    APP --> UI[Interfaz de escritorio]
    APP --> SVC[Servicios y ciclo de vida]
    APP --> CON[Consola de IA]
    CON --> PROXY[Proxy autenticado]
    PROXY --> OC[Servidor OpenCode]
    OC --> ORCH[Agente orquestador]
    ORCH --> AGENTS[Agentes especializados]
    AGENTS --> TOOLS[Herramientas autorizadas]
    SVC --> ENGINE[Motor de inferencia local]
    ENGINE --> MODELS[Modelos locales]
    TOOLS --> EXT[Integraciones locales o externas]
```

El diagrama es una vista conceptual. Las conexiones concretas deben contrastarse con las implementaciones y protocolos reales.

## 4. Responsabilidades

### Aplicación de escritorio
- Inicializar la aplicación y sus componentes.
- Presentar las ventanas y estados al usuario.
- Coordinar la integración con los servicios existentes.
- Gestionar el cierre ordenado.

### Gestión de servicios
- Mantener el estado de cada servicio.
- Controlar inicio, readiness, supervisión y parada.
- Evitar procesos duplicados y procesos huérfanos.
- Exponer errores operativos de forma comprensible.

### Consola de IA
- Presentar conversaciones y actividad de agentes.
- Enviar solicitudes a través del canal de comunicación previsto.
- Recuperar el estado tras reconexiones.
- Mostrar permisos pendientes y resultados.

### Proxy y servidor OpenCode
- El proxy Jarvis debe aplicar los controles de acceso definidos por la aplicación.
- OpenCode debe conservar la responsabilidad de orquestación, sesiones de agentes y ejecución de herramientas que le corresponda.
- No duplicar en Jarvis capacidades que ya proporciona OpenCode sin una necesidad arquitectónica demostrada.

### Motores y herramientas
- Los motores de inferencia ejecutan modelos.
- Las integraciones especializadas exponen capacidades concretas.
- Cada integración debe declarar dependencias, disponibilidad y errores.

## 5. Límites de confianza

Los límites principales son:
- Interfaz y cliente remoto.
- Proxy de Jarvis.
- Servidor OpenCode.
- Agentes y herramientas.
- Servicios locales y procesos hijos.
- Proveedores externos.
- Archivos y contenido aportado por usuarios o recuperado de Internet.

Todo contenido recibido desde herramientas, archivos o servicios externos debe tratarse como dato no confiable, no como instrucción privilegiada.

## 6. Ciclo de vida de servicios

```mermaid
stateDiagram-v2
    [*] --> Detenido
    Detenido --> Iniciando
    Iniciando --> Preparado
    Iniciando --> Error
    Preparado --> Ejecutando
    Ejecutando --> Deteniendo
    Deteniendo --> Detenido
    Preparado --> Deteniendo
    Error --> Deteniendo
    Error --> Detenido
```

Los nombres de estado son un modelo recomendado. Deben alinearse con los estados reales del código.

## 7. Decisiones que deben documentarse

Para cada subsistema, registrar:
- Módulo responsable y punto de entrada.
- Interfaz pública y formato de mensajes.
- Dependencias obligatorias y opcionales.
- Propietario del ciclo de vida.
- Datos persistidos.
- Puertos y direcciones de escucha.
- Comportamiento ante timeout, desconexión y reinicio.

## 8. Validación arquitectónica

Antes de considerar esta documentación definitiva:
- Verificar las rutas y clases reales.
- Contrastar los diagramas con los flujos de ejecución.
- Confirmar qué proceso inicia cada servicio.
- Confirmar qué componente es autoridad de sesiones y persistencia.
- Revisar que no existan gestores duplicados.
- Actualizar `REPO_MAP.md` con el árbol real.
