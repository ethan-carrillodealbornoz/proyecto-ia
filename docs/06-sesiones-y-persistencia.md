# Sesiones y persistencia

## 1. Objetivo

Definir las expectativas de continuidad de las conversaciones y tareas cuando la interfaz se cierra, pierde conectividad o se reinicia un servicio.

**Pendiente de verificación:** identificar en el código cuál componente es la autoridad de sesiones, dónde se almacenan y qué garantías de persistencia existen.

## 2. Fuente de verdad

Debe existir una autoridad claramente definida para:
- Identificadores de sesión.
- Historial de mensajes.
- Estado de ejecución.
- Identificadores de tareas.
- Eventos y resultados.
- Permisos pendientes.

No mantener dos almacenes independientes que puedan divergir.

## 3. Ciclo de vida conceptual

```mermaid
stateDiagram-v2
    [*] --> Creada
    Creada --> Activa
    Activa --> EnPausa
    EnPausa --> Activa
    Activa --> Completada
    Activa --> Error
    Activa --> Cancelada
    Error --> Recuperable
    Recuperable --> Activa
    Completada --> [*]
    Cancelada --> [*]
```

Los estados deben mapearse a los estados reales del sistema.

## 4. Persistencia

Documentar:
- Formato y esquema.
- Ubicación configurable.
- Política de escritura.
- Atomicidad y consistencia.
- Migraciones de esquema.
- Retención y limpieza.
- Copias de seguridad.
- Protección de datos sensibles.

No afirmar que una sesión sobrevive a un reinicio hasta haberlo probado.

## 5. Reconexión

Al reconectar una interfaz:
1. Autenticar al cliente.
2. Recuperar la sesión existente.
3. Obtener estado actual desde la autoridad.
4. Recuperar mensajes/eventos faltantes si el protocolo lo permite.
5. Reconciliar eventos duplicados.
6. Mostrar tareas todavía activas y permisos pendientes.
7. Evitar iniciar de nuevo una operación solo porque se perdió la conexión.

## 6. Idempotencia

Las operaciones con efectos secundarios deben disponer de un identificador o mecanismo equivalente que permita reconocer reintentos. Si no existe esa garantía, pedir confirmación antes de repetir una operación cuyo resultado sea incierto.

## 7. Retención y eliminación

Definir explícitamente:
- Qué se conserva.
- Durante cuánto tiempo.
- Qué puede borrar el usuario.
- Cómo se eliminan copias y exportaciones.
- Qué datos pueden permanecer en logs o backups.

La eliminación de una sesión no debe presentarse como borrado seguro de todas las copias si no se ha verificado.
