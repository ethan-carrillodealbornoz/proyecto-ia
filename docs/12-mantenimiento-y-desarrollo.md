# Mantenimiento y desarrollo

## 1. Objetivo

Establecer prácticas para mantener Jarvis Pro de forma segura y coherente.

## 2. Antes de modificar

1. Revisar `AGENTS.md`.
2. Consultar `REPO_MAP.md`.
3. Inspeccionar el estado de Git.
4. Identificar cambios locales previos.
5. Consultar Graphify cuando la tarea requiera comprender relaciones entre módulos.
6. Localizar interfaces, pruebas y consumidores afectados.

## 3. Cambios

- Mantener el alcance reducido.
- Reutilizar servicios y abstracciones existentes.
- Evitar duplicar gestores de procesos o sesiones.
- No cambiar protocolos sin actualizar consumidores.
- No introducir dependencias sin justificarlo.
- Mantener compatibilidad con Windows.
- No sobrescribir cambios ajenos.
- Pedir autorización para acciones destructivas o externas.

## 4. Git

Antes de commit:
- Revisar `git status`.
- Revisar `git diff`.
- Revisar archivos nuevos y eliminados.
- Confirmar que no hay secretos ni datos locales.
- Revisar que los artefactos generados no se incluyen por accidente.

No ejecutar reset, clean, rebase destructivo ni force push sin autorización expresa.

## 5. Dependencias

Para cada dependencia:
- Justificar su necesidad.
- Revisar licencia y mantenimiento.
- Evaluar compatibilidad Windows.
- Fijar versiones cuando corresponda.
- Actualizar manifiesto y documentación.
- Probar instalación reproducible.

## 6. Versionado de configuración

La configuración personal de OpenCode, modelos y rutas locales no debe mezclarse con la configuración pública del proyecto.

Publicar ejemplos genéricos, no configuraciones privadas ni credenciales.

## 7. Actualización documental

Actualizar:
- README cuando cambie la instalación o el uso.
- REPO_MAP cuando cambie la estructura o arquitectura.
- Documento especializado cuando cambie un flujo.
- PROGRESO cuando cambie el estado o los objetivos.
- CHANGELOG cuando haya un cambio relevante para usuarios o desarrolladores.

## 8. Definition of Done

Una modificación está terminada cuando:
- El cambio cumple el objetivo.
- Se revisó el diff.
- Las pruebas relevantes se ejecutaron o se declararon pendientes.
- La seguridad y los datos se revisaron.
- La documentación afectada está actualizada.
- El informe distingue hechos, inferencias y limitaciones.
