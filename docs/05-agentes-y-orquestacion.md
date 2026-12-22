# Agentes y orquestación

## 1. Objetivo

Documentar el uso de OpenCode como infraestructura de orquestación y las reglas de integración desde Jarvis Pro.

## 2. Responsabilidades

- Jarvis Pro integra la experiencia de usuario y los servicios de la aplicación.
- OpenCode administra la ejecución de agentes, herramientas y sesiones según su configuración.
- El agente orquestador descompone y delega tareas.
- Los agentes especializados realizan tareas delimitadas.
- Las Skills aportan procedimientos reutilizables; no deben utilizarse para duplicar políticas generales.

## 3. Delegación

Cada tarea delegada debe incluir:
- Objetivo concreto.
- Archivos permitidos y prohibidos.
- Límites de modificación.
- Dependencias relevantes.
- Criterios de aceptación.
- Pruebas que deben ejecutarse.
- Formato del informe final.

Evitar que varios agentes editen simultáneamente los mismos archivos. El agente principal integra y revisa los resultados.

## 4. Permisos

Los permisos efectivos dependen de la versión de OpenCode y de la configuración cargada. No copiar sintaxis de otra versión sin verificarla.

Antes de modificar permisos:
1. Identificar versión.
2. Consultar documentación y esquema correspondiente.
3. Inspeccionar configuración efectiva.
4. Probar con `debug agent` o mecanismo equivalente disponible.
5. Confirmar que no se han ampliado permisos indirectamente.

## 5. Skills

Las Skills globales residen en la configuración global de OpenCode. Las Skills específicas del proyecto pueden vivir dentro del repositorio.

Reglas:
- No duplicar Skills con el mismo nombre sin entender la resolución de conflictos.
- Mantener separadas las instrucciones globales y las particularidades del proyecto.
- Una Skill no debe conceder permisos que el agente no tenga.
- Validar carga e invocación después de cambios.

## 6. Observabilidad

Registrar eventos operativos verificables:
- Agente y tarea.
- Inicio y finalización.
- Delegaciones.
- Herramientas invocadas.
- Archivos modificados.
- Comandos ejecutados.
- Resultado, error y duración.

No almacenar ni mostrar cadenas de pensamiento privadas. Utilizar resúmenes breves, decisiones comunicables y evidencias operativas.
