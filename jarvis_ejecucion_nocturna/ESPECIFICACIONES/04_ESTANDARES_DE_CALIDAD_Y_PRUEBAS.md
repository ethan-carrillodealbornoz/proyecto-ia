# Estándares de calidad y pruebas — Jarvis Pro

## Definition of Ready (antes de ejecutar una tarea)
Una tarea solo está lista si:
- tiene ID y requisito de origen;
- el objetivo y el alcance son inequívocos;
- se conocen las dependencias;
- existe un criterio de aceptación comprobable;
- se ha inspeccionado el estado actual y los cambios locales.

Si no cumple, refinar o bloquear; no improvisar.

## Definition of Done (antes de cerrar una tarea)
- El cambio satisface el criterio de aceptación.
- Se ejecutaron las pruebas pertinentes.
- Se revisaron errores, warnings y regresiones relevantes.
- Se revisó el diff y no hay cambios ajenos al alcance.
- Se actualizaron documentación y estado persistente.
- Se adjuntó evidencia reproducible (comando, resultado, ruta de informe o captura textual sin secretos).

## Estrategia de pruebas
Elegir las pruebas según el cambio real:
1. Estáticas/lint/typecheck cuando existan.
2. Unitarias para lógica aislada.
3. Integración para contratos entre módulos/servicios.
4. Regresión para comportamiento existente afectado.
5. Smoke test para arranque y operación básica cuando sea seguro.
6. Pruebas manuales solo cuando no exista automatización o el requisito lo exija; describir pasos y resultado.

No inventar comandos de prueba. Descubrirlos en README, scripts, configuración CI y package/build files.

## Ejecución segura
- No iniciar servicios persistentes ni procesos costosos sin entender cómo detenerlos.
- No matar procesos que no haya iniciado la tarea.
- No consumir recursos de GPU intensivamente sin que sea necesario para la tarea.
- No alterar datos reales para probar.
- No usar servicios externos de pago ni enviar información privada.
- Registrar timeout y código de salida de comandos importantes.

## Evidencias
Por cada tarea registrar:
- ID de tarea y requisito;
- archivos modificados;
- comandos ejecutados;
- resultado/código de salida;
- pruebas pasadas/fallidas/no ejecutadas y motivo;
- limitaciones conocidas.

## Métricas de calidad
No imponer cobertura porcentual ni umbrales no definidos por el proyecto. Si ya existen, respetarlos. Cualquier nuevo umbral debe justificarse y aprobarse.

## Puerta de fase
Una fase solo puede declararse completada cuando:
- todos los requisitos incluidos están implementados o tienen una disposición aprobada;
- todos los criterios de aceptación se han verificado;
- las pruebas obligatorias pasan, o las excepciones están explícitamente documentadas y aprobadas;
- no quedan bloqueos críticos;
- se ha actualizado el inventario/documentación correspondiente;
- existe un informe final con evidencias y riesgos residuales.

Agotar tareas o tiempo no equivale a completar una fase.
