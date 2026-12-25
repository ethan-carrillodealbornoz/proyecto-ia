# FASE 05 — SESIONES, PERSISTENCIA Y RECUPERACIÓN

## Objetivo
Asegurar la fiabilidad de las sesiones sin duplicar la fuente de verdad de OpenCode.

## 1. Fuente de Verdad y Sesión Activa
- Identificar qué almacena `SessionStore` frente a lo que almacena OpenCode.
- Revisar almacenamiento de identificador, revisión, fecha de actualización y estado.
- Verificar escritura atómica, manejo de corrupción, concurrencia y recuperación.
- No afirmar que se respalda el historial completo si solo se guarda el ID de sesión.

## 2. Invalidación de Sesión Global
- Garantizar coherencia entre cliente y backend para: seleccionar, crear, desvincular y recuperar sesión.
- Tratar identificadores vacíos de forma explícita y segura.
- Al recargar, una sesión limpiada no debe reaparecer por error.
- Distinguir claramente entre: desvincular sesión activa, crear nueva, eliminar conversación y eliminar historial persistido.

## 3. Recuperación y Reconexión
- Reconectar sin crear sesiones duplicadas ni reejecutar tareas automáticamente por pérdida de conexión.
- Distinguir entre estado confirmado, tiempo real, reconstruido, desconocido e inferido.
- Si OpenCode no permite restaurar una operación en curso, degradar de forma segura y documentar la limitación.

## 4. Persistencia y Backups
- Documentar datos respaldados, ubicación configurable, frecuencia, retención, restauración, integridad y protección.
- Probar restauración únicamente con copias o datos temporales (sin sobrescribir datos reales).