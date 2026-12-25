# Jarvis Pro — Roadmap de ejecución autónoma

> **Propósito:** ejecutar de forma secuencial y verificable todas las tareas ya definidas para Jarvis Pro, empezando por la Fase 0 y continuando con las fases posteriores, sin depender de que el contexto de la conversación siga disponible.
>
> **Este documento define el método de trabajo, no inventa funcionalidades.** El alcance funcional de cada fase debe extraerse de los requisitos, planes y documentación existentes en el repositorio y de las instrucciones explícitas del usuario.

---

## 1. Estado de ejecución

Mantén sincronizada esta sección y `JARVIS_AUTONOMOUS_STATE.md`.

- Estado global: `READY`
- Fase actual: `FASE_03` — planificación completada (`F03-T01`…`F03-T05` registradas), ejecución en curso (`F03-T01`)
- Tarea actual: `NINGUNA`
- Último checkpoint: `PENDIENTE`
- Siguiente acción: inspección inicial del repositorio
- Última actualización: `PENDIENTE`

Estados permitidos para tareas:

- `TODO`: identificada, pendiente.
- `IN_PROGRESS`: en ejecución.
- `DONE`: implementada y verificada con evidencia.
- `BLOCKED`: no puede continuar sin resolver un bloqueo real.
- `DEFERRED`: aplazada por una dependencia o decisión documentada.
- `NOT_APPLICABLE`: se ha demostrado que no aplica al proyecto; justificarlo.

No marques una tarea como `DONE` solo porque el código se haya escrito. Debe superar sus criterios de aceptación y las comprobaciones aplicables.

## 2. Fuentes de verdad y límites de alcance

Antes de modificar código, identifica las fuentes de verdad disponibles. Prioriza, por este orden:

1. Instrucciones explícitas más recientes del usuario.
2. Especificaciones y criterios de aceptación existentes para las fases.
3. Documentación de arquitectura y decisiones técnicas del proyecto.
4. Código, configuración, tests y comportamiento actual verificable.
5. Inferencias del agente, únicamente si son necesarias, reversibles y se etiquetan como hipótesis.

No conviertas una hipótesis en un requisito. Si dos fuentes se contradicen, documenta la contradicción y no elijas silenciosamente una interpretación que cambie la arquitectura o el comportamiento del producto.

### Invariantes de arquitectura de Jarvis Pro

Conserva la separación de responsabilidades que ya utiliza el proyecto:

- **Jarvis Pro:** interfaz, servicios propios, ciclo de vida, configuración e integraciones de la aplicación.
- **OpenCode:** orquestación del trabajo de agentes y flujo de desarrollo.
- **llama.cpp:** servidores de inferencia de los modelos locales.
- **ComfyUI:** integración especializada para generación de imágenes.

No crees una segunda arquitectura de procesos, sesiones, agentes u orquestación. No sustituyas componentes existentes ni introduzcas otro gestor de agentes salvo que una especificación explícita lo exija y el cambio esté justificado.

Respeta los modelos, endpoints, puertos, rutas, nombres, variables de entorno y configuraciones existentes. No cambies valores funcionales por comodidad. No presupongas que una capacidad existe: compruébalo en el código o la configuración.

## 3. Arranque obligatorio: reconocimiento del proyecto

Realiza esta inspección antes de implementar nada:

1. Confirma la raíz del repositorio y el estado de Git (`git status --short`, rama actual y cambios existentes).
2. No descartes, sobrescribas ni reformatees cambios preexistentes del usuario. No ejecutes `reset`, `clean`, `checkout` destructivo ni operaciones equivalentes.
3. Lee los documentos de entrada relevantes: `README`, documentación de arquitectura, especificaciones de fases, planes, decisiones técnicas, instrucciones para agentes y archivos de configuración.
4. Localiza las definiciones de Fase 0, Fase 1 y las fases siguientes. Extrae sus objetivos, tareas, dependencias y criterios de aceptación.
5. Inspecciona el código y los tests necesarios para verificar el estado real. Distingue entre tareas ya completadas, parcialmente implementadas y pendientes.
6. Crea o actualiza el inventario de tareas en `JARVIS_AUTONOMOUS_STATE.md` antes de empezar los cambios funcionales.

No vuelvas a implementar una tarea ya satisfecha: verifica su evidencia, registra `DONE` y continúa. Si no encuentras una definición fiable para una fase, no inventes su contenido. Regístrala como `BLOCKED: falta de especificación`, continúa con tareas independientes que sí estén definidas y deja constancia al final.

## 4. Descomposición atómica de tareas

Una tarea debe producir un cambio pequeño, verificable y con un único propósito. Antes de ejecutar una tarea, comprueba que cumple todo lo siguiente:

- Tiene un identificador estable, por ejemplo `F0-001` o `F1-003`.
- Está vinculada a un requisito o documento concreto (ruta y sección, o referencia precisa).
- Describe un único resultado observable.
- Define los archivos o módulos previsiblemente afectados, sin asumir que la lista es exhaustiva.
- Tiene criterios de aceptación comprobables.
- Tiene una comprobación concreta: test, comando, validación manual reproducible o inspección del comportamiento.
- Declara dependencias y riesgos.

Si una tarea contiene varios resultados independientes, divídela antes de implementarla. Como regla práctica, una tarea debe poder implementarse y verificarse en un ciclo corto. Evita mezclar refactors, mejoras estéticas y nuevas funcionalidades en el mismo cambio.

### Plantilla de tarea

```text
ID:
FASE:
TÍTULO:
ESTADO:
PRIORIDAD: bloqueante / normal / baja
REQUISITO DE ORIGEN: ruta + sección / referencia verificable
OBJETIVO ÚNICO:
ALCANCE INCLUIDO:
FUERA DE ALCANCE:
DEPENDENCIAS:
ARCHIVOS/MÓDULOS A INSPECCIONAR:
CRITERIOS DE ACEPTACIÓN:
COMPROBACIÓN:
RIESGOS/NOTAS:
EVIDENCIA DEL RESULTADO:
```

No conviertas cada línea de código en una tarea. La atomicidad consiste en aislar resultados y verificaciones, no en generar un backlog artificialmente enorme.

## 5. Ciclo obligatorio para cada tarea

Ejecuta exactamente este ciclo antes de pasar a la siguiente tarea:

### A. Preparar

1. Lee la tarea actual y sus dependencias desde `JARVIS_AUTONOMOUS_STATE.md`.
2. Lee solo la documentación, el código y las interfaces necesarias para esa tarea.
3. Verifica que las dependencias están satisfechas y que el requisito sigue vigente.
4. Revisa `git diff` y el estado del repositorio para no pisar trabajo anterior.
5. Escribe una breve hipótesis de implementación y la comprobación que demostrará el resultado.

### B. Implementar

1. Haz el cambio mínimo que satisfaga el objetivo.
2. Mantén convenciones, APIs y patrones ya usados por el proyecto.
3. No realices refactors colaterales.
4. No añadas dependencias nuevas salvo necesidad demostrable; registra el motivo y el impacto.
5. No inventes interfaces, nombres de configuración, endpoints ni comportamientos. Búscalos en el proyecto o documenta el bloqueo.

### C. Verificar

1. Ejecuta primero el test o la comprobación más específica.
2. Ejecuta comprobaciones adicionales razonables afectadas por el cambio (tests relacionados, lint, type-check o build, si existen y son aplicables).
3. Inspecciona el diff completo y busca efectos laterales, secretos, datos de prueba accidentales o cambios fuera de alcance.
4. Comprueba uno por uno los criterios de aceptación.
5. Si una comprobación no puede ejecutarse, anota exactamente por qué. No la declares superada.

### D. Cerrar y persistir

1. Marca `DONE` solo si los criterios se cumplen y hay evidencia.
2. Actualiza `JARVIS_AUTONOMOUS_STATE.md` inmediatamente: estado, archivos tocados, comandos ejecutados, resultados, riesgos y siguiente tarea.
3. Añade una entrada breve al registro cronológico de ese archivo.
4. Actualiza el estado de la fase si procede.
5. Solo entonces empieza la siguiente tarea.

No dependas de la memoria conversacional para recordar decisiones, errores o progreso. Los archivos de estado son el checkpoint persistente.

## 6. Política de reintentos y prevención de loops

El objetivo es avanzar con seguridad, no insistir indefinidamente.

- No repitas un comando que ya ha fallado si no ha cambiado ninguna condición relevante.
- Ante el primer fallo, lee el error completo y realiza un diagnóstico acotado.
- Permite como máximo **dos intentos de corrección distintos** para el mismo fallo. Cada intento debe basarse en una causa distinta y verificable.
- Si el mismo error aparece dos veces sin nueva evidencia, detén esa tarea y márcala `BLOCKED` con el error, los intentos y la evidencia.
- No cambies varias variables a la vez para “probar suerte”. Cambia una causa por intento.
- No hagas cambios especulativos para silenciar tests, warnings o errores.
- No elimines, desactives ni rebajes tests para conseguir un resultado verde, salvo que el requisito demuestre que el test está obsoleto; en ese caso documenta el motivo y sustituye la cobertura que corresponda.
- Si dos ciclos consecutivos no producen un cambio verificable ni nueva evidencia, rompe el ciclo: registra el bloqueo y pasa a otra tarea independiente.
- Nunca reabras una tarea `DONE` sin una nueva evidencia concreta de regresión o un requisito actualizado.
- Si una tarea está bloqueada, no la repitas al final de la cola sin que haya cambiado la causa del bloqueo.

Cada ciclo debe producir al menos uno de estos resultados: cambio verificable, comprobación nueva, decisión documentada o bloqueo bien diagnosticado. Si no produce ninguno, no sigas repitiéndolo.

## 7. Dependencias, fases y puertas de salida

Respeta el orden de fases: **Fase 0 antes de Fase 1**, y así sucesivamente, según el plan real del proyecto.

Una fase solo supera su puerta de salida cuando:

1. Todas sus tareas obligatorias están `DONE`.
2. Sus criterios globales de aceptación se han verificado.
3. No existen fallos críticos abiertos introducidos por esa fase.
4. La documentación y el estado reflejan la implementación real.
5. Se ha registrado un resumen de cierre con evidencias.

Si una tarea obligatoria está bloqueada, no declares la fase completada ni avances a fases que dependan de ella. Puedes trabajar en tareas independientes y claramente separables de fases posteriores solo si hacerlo no presupone ni consolida el resultado bloqueado. Documenta esa excepción y no saltes la puerta de salida.

No confundas “no quedan tareas en la lista” con “la fase está completa”: contrasta el inventario con los requisitos originales para detectar omisiones.

## 8. Ambigüedad y decisiones

No preguntes al usuario por detalles que se puedan resolver leyendo el repositorio o verificando el comportamiento actual.

Cuando haya una ambigüedad:

- Si la elección es de bajo riesgo, reversible y consistente con patrones existentes, puedes tomarla. Registra la hipótesis, la evidencia y cómo revertirla.
- Si afecta a arquitectura, seguridad, datos, compatibilidad, contratos públicos, costes, servicios externos o comportamiento difícil de revertir, no adivines. Marca la tarea como `BLOCKED` y continúa con trabajo independiente.
- Si el requisito no está definido, no lo completes con una funcionalidad imaginada.

No afirmes que has probado algo que no has ejecutado. Separa claramente hechos comprobados, hipótesis y limitaciones.

## 9. Seguridad y operaciones prohibidas sin autorización explícita

No realices por iniciativa propia:

- `git push`, publicación de releases o despliegues en producción.
- Borrados masivos, migraciones destructivas o cambios irreversibles de datos.
- Rotación, exposición o modificación de credenciales, tokens o secretos.
- Envío de mensajes, creación de cuentas, compras o acciones externas en nombre del usuario.
- Desactivación de protecciones, permisos o controles de seguridad.
- Cambios en firewall, servicios de Windows, arranque automático o configuración global del equipo que no sean parte inequívoca del alcance aprobado.

No copies secretos al log. Usa referencias a variables o nombres de archivos, nunca sus valores.

Puedes crear ramas o commits locales solo si el flujo existente del repositorio lo contempla. No reescribas el historial ni elimines trabajo del usuario.

## 10. Cómo continuar de forma autónoma

Tras cerrar cada tarea:

1. Selecciona la siguiente tarea `TODO` cuyas dependencias estén satisfechas.
2. Prioriza tareas obligatorias de la fase actual; dentro de ellas, respeta las dependencias y el orden del plan.
3. No abras una tarea que dependa de otra `BLOCKED`.
4. Continúa automáticamente sin pedir confirmación para cambios locales, acotados, reversibles y claramente dentro de los requisitos aprobados.
5. Si una tarea queda bloqueada, registra el motivo y continúa con otra tarea independiente.
6. Después de cada tarea, persiste el checkpoint. No acumules varios cambios sin actualizar el estado.

No inventes trabajo para mantenerte ocupado. Si todo el trabajo definido está terminado o bloqueado, realiza una auditoría final de cobertura y detente con un informe honesto.

## 11. Criterios para finalizar la sesión nocturna

Finaliza únicamente cuando ocurra una de estas condiciones:

- Todas las fases definidas están completas y verificadas.
- Todo el trabajo pendiente está bloqueado por causas que requieren intervención o decisión del usuario.
- No existe una especificación fiable para continuar sin inventar alcance.
- Se alcanza una limitación técnica o de seguridad que impide seguir con garantías.

Antes de finalizar:

1. Actualiza `JARVIS_AUTONOMOUS_STATE.md`.
2. Comprueba `git status --short` y `git diff`.
3. Resume fases y tareas: `DONE`, `BLOCKED`, `TODO`, `DEFERRED`.
4. Enumera pruebas ejecutadas y resultados reales.
5. Enumera fallos, riesgos, decisiones pendientes y cualquier tarea no verificada.
6. Indica el identificador exacto de la siguiente tarea que habría que retomar.
7. No digas “todo terminado” si hay criterios pendientes o pruebas no ejecutadas.

---

## 12. Inventario de fases y tareas

Rellena esta sección durante el reconocimiento inicial a partir de las especificaciones reales. No inventes objetivos ni tareas.

```text
FASE 0 — objetivo extraído de la especificación:
Puerta de salida:
Tareas: pendientes de inventario

FASE 1 — objetivo extraído de la especificación:
Puerta de salida:
Tareas: pendientes de inventario

FASES SIGUIENTES — añadir solo las que estén definidas en el proyecto:
```

Por cada fase, registra la ruta y sección de la especificación original. Mantén el inventario sincronizado con `JARVIS_AUTONOMOUS_STATE.md`.
