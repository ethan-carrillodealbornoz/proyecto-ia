# Flujos de datos y comunicación

## 1. Objetivo

Describir cómo viajan las solicitudes, eventos, resultados y errores entre la aplicación de escritorio, la consola, el proxy, OpenCode y los servicios especializados.

**Pendiente de verificar:** protocolos, endpoints, puertos, esquemas JSON y nombres de eventos deben extraerse del código actual. No deben inferirse a partir de este documento.

## 2. Flujo de una solicitud de agente

```mermaid
sequenceDiagram
    actor U as Usuario
    participant J as Jarvis Pro
    participant C as Consola
    participant P as Proxy
    participant O as OpenCode
    participant A as Agentes
    U->>J: Introduce solicitud
    J->>C: Presenta solicitud
    C->>P: Solicitud autenticada
    P->>O: Reenvía solicitud
    O->>A: Orquesta tarea
    A-->>O: Resultado y eventos
    O-->>P: Respuesta/eventos
    P-->>C: Respuesta autorizada
    C-->>J: Actualiza interfaz
    J-->>U: Muestra resultado
```

El diagrama representa el flujo lógico; el mecanismo real puede usar HTTP, SSE, WebSocket u otro transporte. Documentar el transporte real al verificarlo.

## 3. Categorías de datos

| Categoría | Ejemplos | Tratamiento |
|---|---|---|
| Entrada del usuario | Mensajes, instrucciones, archivos | Validar y limitar |
| Estado de sesión | Identificador, título, estado | Persistir según diseño |
| Eventos de agente | Inicio, herramienta, progreso, error | Registrar sin secretos |
| Resultados | Texto, referencias, artefactos | Asociar a sesión |
| Credenciales | Tokens, API keys | Nunca registrar en claro |
| Telemetría | Duraciones, uso de recursos | Minimizar y evitar datos personales |

## 4. Eventos y orden

La interfaz debe distinguir:
- Evento recibido en tiempo real.
- Estado reconstruido tras reconexión.
- Estado inferido o estimado.
- Resultado final confirmado.

Si el transporte no garantiza entrega exactamente una vez, el cliente debe poder tolerar duplicados mediante identificadores de evento o mecanismos equivalentes, si existen.

## 5. Errores de comunicación

Documentar para cada llamada:
- Timeout.
- Política de reintentos.
- Idempotencia.
- Cancelación.
- Respuesta cuando el servicio no está disponible.
- Correlación con la operación original.

No repetir automáticamente operaciones con efectos secundarios si no se puede demostrar que son idempotentes.

## 6. Contratos que deben mantenerse

Crear o enlazar esquemas para:
- Solicitudes de consola.
- Respuestas y errores.
- Eventos de sesión.
- Solicitudes de autorización.
- Estado de servicios.
- Estado de modelos.

No inventar nombres de campos ni formatos. Obtenerlos del código o de los contratos existentes.
