# Reglas y restricciones globales — Jarvis Pro

Estas reglas se aplican a todas las fases.

## Integridad del proyecto
1. Inspeccionar antes de modificar. No asumir que una ruta, archivo, función o servicio existe.
2. Respetar la arquitectura vigente y los contratos existentes.
3. No duplicar gestores de agentes, sesiones, procesos, colas, servidores o configuraciones.
4. No hacer refactors amplios cuando la tarea requiere un cambio localizado.
5. No modificar archivos fuera del alcance salvo dependencia demostrada y documentada.
6. No borrar, sobrescribir ni migrar datos/configuración del usuario sin autorización explícita.
7. No introducir secretos, tokens, contraseñas ni datos personales en código, logs o documentación.
8. No realizar operaciones destructivas, despliegues externos, compras, publicaciones o cambios remotos sin autorización explícita.

## Disciplina de requisitos
1. Cada tarea debe enlazar uno o más IDs de requisito.
2. Si no existe requisito que autorice el cambio, no implementarlo.
3. No rellenar huecos funcionales mediante imaginación.
4. Las ambigüedades que afecten al diseño, seguridad, compatibilidad o comportamiento deben registrarse como bloqueos/preguntas.
5. No convertir una hipótesis en un hecho. Etiquetar `HECHO`, `INFERENCIA` o `PENDIENTE`.
6. No cambiar el alcance para poder declarar una fase completada.

## Atomicidad
Cada tarea debe tener:
- identificador único;
- objetivo único y acotado;
- requisito(s) de origen;
- archivos/componentes previsiblemente afectados;
- precondiciones y dependencias;
- criterio de aceptación objetivo;
- prueba o método de verificación;
- resultado y evidencia.

Si aparecen dos cambios independientes, dividirlos en tareas distintas. Mantener el diff pequeño y revisar `git diff` antes de cerrar.

## Prevención de loops y alucinaciones
1. No repetir el mismo intento sin cambiar hipótesis o estrategia.
2. Máximo dos intentos de corrección distintos por fallo. Después, registrar bloqueo con logs relevantes, causa probable y opciones.
3. No ejecutar el mismo comando/test indefinidamente.
4. Establecer timeout razonable a comandos potencialmente bloqueantes.
5. Si faltan datos, inspeccionar fuentes locales disponibles; si siguen faltando, preguntar o bloquear. No inventar.
6. Tras cada tarea, persistir checkpoint antes de iniciar la siguiente.
7. Si el contexto de la conversación se aproxima al límite, resumir hechos, decisiones, archivos tocados y siguiente paso en el estado persistente; no reconstruir el proyecto a partir de memoria conversacional.
8. No marcar una tarea como completada solo porque el código se haya escrito: requiere verificación.

## Git y cambios
- Comprobar `git status` antes de empezar.
- No descartar ni sobrescribir cambios preexistentes del usuario.
- No hacer `reset --hard`, `clean -fd`, rebase destructivo ni push sin autorización.
- No crear commits salvo que el roadmap o el usuario lo autoricen expresamente.
- Revisar diff y estado al cerrar cada unidad de trabajo.
- Si el árbol ya contiene cambios del usuario, identificarlos y preservarlos.

## Seguridad y privacidad
- No mostrar ni copiar valores de secretos.
- No desactivar autenticación, validaciones, permisos o controles de seguridad para hacer pasar pruebas.
- No ejecutar código descargado o scripts externos sin inspección.
- No abrir servicios a redes externas ni cambiar reglas de firewall sin autorización.
- Usar datos de prueba sintéticos cuando sea posible.

## Criterio de bloqueo
Bloquear únicamente la tarea afectada cuando:
- el requisito sea ambiguo o contradictorio;
- falte una dependencia esencial;
- una prueba revele riesgo de pérdida de datos o regresión grave;
- la acción requiera credenciales, permisos o aprobación no disponibles;
- la implementación exija un cambio arquitectónico no autorizado.

Continuar con tareas independientes y seguras, dejando el bloqueo documentado.
