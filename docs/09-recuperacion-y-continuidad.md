# Recuperación y continuidad

## 1. Objetivo

Definir cómo diagnosticar y recuperar Jarvis Pro ante fallos de la aplicación, desconexiones, reinicios de servicios o pérdida de disponibilidad de modelos.

**Importante:** esta guía distingue procedimientos seguros de recuperación de capacidades que deben implementarse o verificarse. No presupone que exista recuperación automática.

## 2. Principios

- No destruir datos para intentar recuperar un servicio.
- Identificar primero el componente que ha fallado.
- Preservar logs y estado útil.
- Evitar iniciar procesos duplicados.
- No repetir acciones con efectos secundarios sin conocer su resultado.
- Recuperar desde la fuente de verdad.
- Informar al usuario de operaciones pendientes o de resultado incierto.

## 3. Matriz de fallos

| Fallo | Primera comprobación | Recuperación segura |
|---|---|---|
| Interfaz cerrada | Comprobar procesos de backend | Reabrir interfaz y recuperar estado |
| Proxy no disponible | Estado del proceso y logs | Reiniciar solo el proxy si es seguro |
| OpenCode no disponible | Proceso, puerto y logs | Recuperar servicio sin duplicar sesiones |
| Modelo no carga | RAM, VRAM, parámetros y logs | Liberar recursos o corregir configuración |
| ComfyUI no disponible | Servicio y endpoint | Marcar integración como no disponible |
| Pérdida de red móvil | VPN, firewall y conectividad | Reconectar y reconciliar sesión |
| Aplicación bloqueada | Logs y proceso responsable | Capturar diagnóstico antes de terminar |
| Datos de sesión inconsistentes | Fuente de verdad y backups | Restaurar solo tras preservar copia |

## 4. Recuperación tras desconexión

```mermaid
flowchart TD
    A[Se pierde la conexion] --> B[Conservar identificador de sesion]
    B --> C[Reconectar y autenticar]
    C --> D[Consultar estado autoritativo]
    D --> E{Sesion recuperable}
    E -->|Si| F[Reconciliar mensajes y eventos]
    E -->|No| G[Informar al usuario]
    F --> H[Mostrar tareas y permisos pendientes]
    H --> I[Continuar sin duplicar operaciones]
```

El cliente no debe asumir que una solicitud falló solo porque se perdió la respuesta de red.

## 5. Reinicio ordenado

Antes de reiniciar:
1. Determinar qué componente está degradado.
2. Comprobar si existen tareas activas.
3. Preservar logs y datos de diagnóstico.
4. Evitar terminar procesos que pertenecen a otras tareas.
5. Usar el mecanismo oficial de parada.
6. Esperar confirmación de cierre.
7. Iniciar una sola instancia.
8. Comprobar readiness.
9. Recuperar sesiones y estado.

Los comandos exactos de parada e inicio deben añadirse después de verificar el gestor de servicios real.

## 6. Copias de seguridad

Definir una política que identifique:
- Datos que deben respaldarse.
- Ubicación configurable.
- Frecuencia.
- Retención.
- Cifrado.
- Responsable.
- Procedimiento de restauración.
- Prueba periódica de restauración.

No basta con crear backups: hay que probar que pueden restaurarse.

## 7. Restauración

Procedimiento recomendado:
1. Detener los componentes que escriben en los datos afectados.
2. Crear una copia del estado actual, incluso si parece dañado.
3. Identificar el backup correcto.
4. Verificar integridad y fecha.
5. Restaurar en una ubicación controlada.
6. Ejecutar validaciones.
7. Reabrir el servicio.
8. Confirmar que sesiones y datos son coherentes.

No sobrescribir el único ejemplar de datos.

## 8. Operaciones no automáticas

Requerir confirmación explícita antes de:
- Eliminar sesiones o historiales.
- Borrar directorios de datos.
- Sobrescribir backups.
- Forzar reconstrucciones.
- Terminar procesos no identificados.
- Repetir tareas externas no idempotentes.

## 9. Pruebas de continuidad

Probar de forma controlada:
- Cerrar y abrir la interfaz durante una tarea.
- Interrumpir temporalmente la red.
- Reiniciar el proxy.
- Reiniciar OpenCode.
- Detener un motor de inferencia.
- Recuperar una copia de seguridad.

Registrar qué se conserva, qué se pierde y qué requiere intervención manual.
