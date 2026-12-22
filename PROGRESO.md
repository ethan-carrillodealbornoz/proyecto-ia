# PROGRESO — Iteración dic-2026

Registro vivo de avance de la iteración actual del proyecto. Este fichero se actualiza al cerrar cada fase: se marca el estado, se completan los ítems del checklist y se anota la fecha de cierre.

## Estado global

| Fase | Descripción | Estado | Fecha de cierre |
|------|-------------|--------|-----------------|
| 1 | Diagnóstico SSE y traceback de errores de sesión | Completada | 2026-12-13 |
| 2 | Inspector/desplegable central de agente | Completada | 2026-12-13 |
| 3 | Tokens en tiempo real, compactación y tokens por agente | Completada | 2026-12-13 |
| 4 | Ciclo de vida de sesiones | Completada | 2026-12-13 |
| 5 | Scaffolding de repositorios | Completada | 2026-12-13 |

## Fase 1 — Diagnóstico SSE y traceback de errores de sesión (Completada)

**Objetivo:** cubrir los ítems 1 y 3.5 de los requisitos.

- Cuando ocurra un error de sesión, mostrar traceback/detalles identificables en vez de "Error de sesión: desconocido" (origen actual: `ai_console/web/js/app.js` L965-979, handler `session.error`).
- Evitar que eventos de sesiones secundarias o reconexiones disparen avisos de "Error de sesión: desconocido" en el chat principal.

**Notas técnicas:** los payloads SSE se han verificado solo vía comentarios de `app.js` (OpenCode 1.19.6 local no trae documentación de API); se usarán manejadores defensivos con nombres de evento candidatos.

**Checklist:**

- [x] Handler `session.error` mejorado con traceback
- [x] Filtrado de eventos de sesión no activa
- [x] Verificación manual

Cierre: handler session.error con traceback detallado + filtrado de eventos de sesión no activa + sin literal 'desconocido'.

## Fase 2 — Inspector/desplegable central de agente (Completada)

**Objetivo:** cubrir el ítem 2 (2.1-2.4).

- Rail izquierdo AGENTES/TAREAS ligero: selección con estado y tokens, sin textos largos.
- Desplegable colapsable en el panel central (encima del chat, sin tapar el disco Cortana) con: orden/prompt recibido, estado actual mientras trabaja, informe final persistente hasta plegar/cerrar/cambiar de agente.
- Enlace a eventos de tarea/subagente/mensajes de la sesión activa.
- Renderizado Markdown local (`marked.min.js` + `purify.min.js` ya vendorizados) también en informes del inspector.

**Checklist:**

- [x] Selección en rail
- [x] Desplegable central
- [x] Enlace a eventos
- [x] Markdown en informes

Cierre: inspector central colapsable (ORDEN/ESTADO/INFORME) con Markdown local, selección de agente en rail (.is-selected) y enlace a eventos SSE de la sesión activa y subagentes registrados.

## Fase 3 — Tokens en tiempo real, compactación y tokens por agente (Completada)

**Objetivo:** cubrir los ítems 3 y 4.

- 3.1 No resetear contexto a 0 al enviar prompt (solo `/clean` o sesión nueva vacía).
- 3.2 Contador en vivo en panel CONTEXTO e indicador junto al compositor; métricas reales si llegan (input, cache.read, output, reasoning), si no estimación progresiva marcada con `~` y reconciliación al final del turno.
- 3.3 Detección de compactación (`session.compacted` o reducción tras resumen) → actualizar anillo/porcentaje/indicador y registrar limpiamente en ACTIVIDAD.
- 3.4 Tokens por agente y subagente en tarjeta del rail y en el inspector (real o `~`estimado).
- 4. Luz de barra superior: "COMPACTANDO..." en naranja y "DELEGANDO..." en violeta cuando aplique.

**Checklist:**

- [x] No-reset al enviar
- [x] Contador vivo/estimación
- [x] Detección compactación
- [x] Tokens por agente
- [x] Luces COMPACTANDO/DELEGANDO

Cierre: Fase 3 completada el 2026-12-13. Tokens por agente, detección de compactación y luces de estado operativos; pendiente verificación manual en navegador.

## Fase 4 — Ciclo de vida de sesiones (Completada)

**Objetivo:** cubrir los ítems 6 y 7.

- Al crear sesión nueva: resetear panel izquierdo AGENTES/TAREAS (ningún agente usado aún) y contadores de contexto.
- Al cargar conversación anterior: restaurar el texto del chat y los agentes usados (reconstruir rail desde mensajes/historial de la sesión).

**Checklist:**

- [x] Reset rail en sesión nueva
- [x] Restauración de historial y agentes al cargar sesión

Cierre: Fase 4 completada el 2026-12-13. Reset del rail al crear/cambiar sesión y restauración de historial y agentes desde el historial operativos; pendiente verificación manual en navegador.

## Fase 5 — Scaffolding de repositorios (Completada)

**Objetivo:** cubrir el ítem 5.

- Script `C:\Users\ethan\scripts\New-StructuredRepo.ps1`: crea repo estructurado al instante (`docs/`, `src/`, `tests/` con placeholder, `REPO_MAP.md`, `.gitignore`, `CHANGELOG.md`, `PROGRESO.md`, `README.md`, `LICENSE` MIT "Ethan Carrillo de Albornoz Díaz", `requirements.txt` fijo con flag `-NoPython` para omitir, `.editorconfig`, `.env.example` sin secretos; `git init`/commit solo con flag opcional `-Git`; `CONTRIBUTING.md` fuera por defecto o flag opcional).
- Actualizar agente `repo-scaffolder` en `C:\Users\ethan\.config\opencode\agents` para que su trabajo sea exclusivamente ejecutar el script con parámetros y reportar resultado.

**Checklist:**

- [x] Script creado
- [x] Agente actualizado
- [x] Prueba de creación

Cierre: Fase 5 completada el 2026-12-13. Script New-StructuredRepo.ps1 creado en C:\Users\ethan\scripts y verificado en 5 casos (básico, -NoPython, -Git, -Contributing y casos negativos) sin desviaciones; agente repo-scaffolder actualizado en C:\Users\ethan\.config\opencode\agents\repo-scaffolder.md para ejecutar el script y reportar el resultado; pendiente reiniciar opencode para que surta efecto.

## Pendientes técnicos heredados (de README v2)

1. Validación visual/manual del HUD sin hacer.
2. Supuesto no verificado en campos de `permission.asked` (`props.id || props.permissionID || props.requestID`, `app.js:996`).
3. Renderizado TUI/ConPTY sin prueba.
4. Sin suite de tests (cobertura `AIConsoleWindow`/`OpenCodeServer`).
5. Prueba manual de `dist_v2\JarvisPro_v2.exe`.

## Notas de payloads SSE (referencia rápida)

- Conexión: EventSource a `/event` (`app.js` `connectEvents` L1064), dispatcher `handleEvent` L898.
- Eventos manejados hoy: `message.part.delta` (L906), `message.part.updated` (L928), `session.status` (L950), `session.idle` (L959), `session.error` (L965), `message.updated` con `props.info.tokens` (L981), `permission.asked` (L990), `permission.replied` (L996).
- No hay manejadores de compactación ni de tokens por turno; `step-start`/`step-finish` ignorados.
- `updateContext()` L732-756: `used = tokens.input + tokens.cache.read`; percent sobre `CONTEXT_LIMIT` (meta `context-limit`, 32768).

## Fase 0 (2026-12-14) — Análisis inicial del proyecto (solo lectura)

- Revisión de `docs/01-arquitectura.md`, `PROGRESO.md` y estructura del repositorio como punto de partida de la sesión.
- Sin cambios en el código; sirve de base para el reparto de requisitos en las fases siguientes.

## Fase 6 (2026-12-14) — Conservación del conteo de contexto al enviar prompt

**Objetivo:** al enviar un prompt nuevo no resetear el conteo de contexto a 0; conservar el último conteo de la sesión activa (reset solo en `/clean`, sesión nueva y cambio de sesión).

- Verificado en `app.js`: `sendPrompt` no llama a `resetContextPanel` y `startContextEstimate` parte de `lastSnapshot.total` (base real del turno anterior).
- `resetContextPanel` es la única ruta que pone el conteo a 0 y solo se invoca en `cleanChat`, `createSession` y `switchSession`.
- Sin cambios de código (requisito ya cubierto por la Fase 3.1); `node --check` sobre `app.js`: OK.

## Fase 7 (2026-12-14) — Detención manual con indicador y reanudación

**Objetivo:** al pulsar DETENER, mostrar un indicador "⏹ Generación detenida manualmente" con botón REANUDAR (reenvía el último prompt en la misma sesión) en vez del traceback de `session.error`.

- `app.js`: nuevo estado `manualAbortPending`/`lastUserPrompt`/`stoppedIndicatorEl`; `abortCurrent` marca la detención; `session.error` con abort y detención pendiente muestra el indicador sin traceback; `finishTurn` mantiene el anillo en `stopped` y deduplica el indicador.
- `resumeFromStop` reutiliza `sendPrompt` (restaura el input, retira el indicador y el anillo vuelve a "thinking"); el indicador se resetea en sesión nueva, cambio de sesión y `/clean`.
- `theme.css`: nuevas clases `.bubble-stopped` (ámbar `--warn`, punteada, centrada) y `.stopped-resume-btn` (`--glow`/`--accent` con hover y estado deshabilitado).
- Verificación: `node --check` sobre `app.js`: OK. Pendiente prueba manual en la consola (detener un turno y pulsar REANUDAR).

## Fase 8 (2026-12-14) — Registro declarativo de servicios (backend)

**Objetivo:** sustituir la gestión imperativa de procesos de `services.py` por un registro declarativo (`service_registry.py`) con operaciones atómicas y estado por servicio, manteniendo compatibilidad total con `ui/window.py` y `main.py`.

- Nuevo `src/jarvis_pro/service_registry.py`: `ServiceEntry` (id, name, port, category, command, vram_estimate, exclusive_group, auto_start, startup_timeout) y `ServiceRegistry` con `start_service/stop_service/stop_all/swap_service(stop_id, start_id)/get_status()` (snapshot JSON-safe: id, name, port, category, state, pid, vram_estimate, error); estados `stopped/starting/running/stopping/error`; singleton `get_default_registry()` y `get_services_status()`.
- `services.py` pasa a fachada de compatibilidad: `ServiceState` (+`STOPPING`, filtrado para no romper la UI), `ServiceError`, `port_open` y `ServiceManager.start/stop/stop_all/state_of/detail_of/service_names` delegando en el registro (`check_exclusive=False` en `start` para `_start_all`).
- Mejoras: estado ERROR si falla el spawn, espera de liberación del puerto al parar (`RELEASE_TIMEOUT=5s`) y sondeo 0.4s en el arranque; `config.py` sin cambios; `auto_start` reservado para arranque automático futuro.
- Verificación: `py_compile` de los 4 módulos afectados OK y smoke test (sin lanzar llama-server) OK: entradas por defecto, `get_status`, fachada, nombres desconocidos y firma de `swap_service`.

## Fase 9 (2026-12-14) — Puente HTTP /api/services (backend)

**Objetivo:** exponer el registro de servicios al frontend de la consola IA a través del mismo servidor HTTP que sirve `web/` (mismo origen, sin CORS), con captura de logs por servicio.

- `service_registry.py`: `LOG_DIR = <raíz>/logs`; `_stream_output` con tee a `logs/<id>.log` (best-effort, utf-8) y nuevo `log_tail(service_id, tail)` con `_LOG_TAIL_DEFAULT=50`/`_LOG_TAIL_MAX=500` (clamp en el registro).
- `console_window.py`: `_ServicesAPIHandler` sobre `_QuietHTTPRequestHandler` — `GET /api/services`, `GET /api/services/logs?id=&tail=`, `POST /api/services/<id>/start|stop`, `POST /api/services/swap`; JSON `{ok, ...}`/`{ok:false, error}`; `ServiceError` → 404/500/409 por prefijo; otros GET → estáticos, POST desconocido → 404 JSON.
- `_FrontendServer.__init__(directory, registry=None)` inyecta el registro en `self._httpd._registry` (`None` → `get_default_registry()`); `AIConsoleWindow.open()` y `ui/window.py` sin cambios; frontend (JS/HTML/CSS) sin cambios.
- `.gitignore`: nueva entrada `logs/` (los ficheros de log ya estaban cubiertos por `*.log`).
- Verificación: `py_compile` de ambos módulos OK y smoke test con servidor temporal en puerto libre (sin lanzar llama-server): listado, logs (`[]` y tail), 400/404/409, swap inválido y estáticos OK.

## Fase 10 (2026-12-14) — Vistas unificadas Consola IA / Servicios · Logs + panel lateral

**Objetivo:** unificar en una sola ventana el panel local de servicios y la consola IA, con dos vistas conmutables y acciones start/stop/swap sobre el puente `/api/services`.

- Nuevo `web/js/services.js`: IIFE con `window.JarvisServices` (`init/refresh/setView/select`); tarjetas con badges de estado (diff mínimo), panel lateral `#services-panel` compacto, visor de logs con auto-scroll y polling de 3 s pausado con `document.hidden`; toast breve para errores del backend.
- `web/index.html`: tabs `#view-tabs` (CONSOLA IA / SERVICIOS · LOGS), `#services-view` (conmutable vía `body.view-services`, sin destruir el DOM del chat ni la sesión SSE), `#svc-toast` y `<script src="js/services.js">` antes de `app.js`.
- `web/js/app.js`: `boot()` invoca `JarvisServices.init()` con guard; `web/css/theme.css`: bloque Fase 10 (tabs, tarjetas, filas rápidas, visor de logs, toast, media query ≤900 px) sin violar la CSP ni la regla de no usar violeta fuera de `#light-delegating`.
- Verificación: `node --check` de `services.js` y `app.js` OK; smoke test estático: los 8 IDs usados en `services.js` existen en `index.html` y todas las clases CSS usadas están definidas en `theme.css`; `_make_temp_frontend` usa `copytree` (recursivo), no se requiere cambio de backend. Pendiente prueba manual en navegador.

## Fase 11 (2026-12-14) — Módulo de voz desacoplado (voice.py) + bridge JS-API

**Objetivo:** añadir capacidades de voz opcionales (TTS/STT) sin romper la consola: módulo nuevo solo-stdlib con imports tolerantes, expuesto al frontend vía `js_api` de pywebview.

- Nuevo `src/jarvis_pro/voice.py`: `clean_markdown(text)` pura (quita bloques de código/tablas/encabezados/marcadores y deja el texto legible); `TTS` (`available`, `enabled=False` por defecto, `speak` no bloqueante con hilo worker, backends pyttsx3 → SAPI5 vía subprocess PowerShell, `stop/enable/disable`); `STT` (`available`, `listen(timeout=5.0)` con speech_recognition+vosk+pyaudio, modelo vía `JARVIS_VOSK_MODEL` o `models/` junto al módulo); fachada `Voice`, singleton `get_voice()` y `voice_status()` JSON-safe.
- `console_window.py`: nueva clase `VoiceAPI` (`tts_speak/tts_stop/tts_set_enabled/stt_listen/voice_status`; siempre devuelve `{ok,...}` y nunca lanza excepciones a JS); `open()` la construye con try/except y la pasa como `js_api` a `create_window`, con reintento sin `js_api` si la creación falla. Frontend (JS/HTML/CSS), `main.py` y `ui/window.py` sin cambios.
- Verificación: `py_compile` de ambos módulos OK; smoke tests OK: `clean_markdown` con bloque de código/tabla/negrita/enlace/lista, `voice_status()` JSON-safe y `VoiceAPI` completo sin audio ni SAPI5 (`tts_available=True` vía PowerShell; `stt_available=False` al no estar instalados vosk/pyaudio ni el modelo). No se instaló ninguna dependencia; pendiente prueba manual con pywebview.

## Fase 12 (2026-12-14) — Controles de voz en la consola IA (micrófono STT + interruptor TTS)

**Objetivo:** exponer en la consola los controles de voz ya disponibles en el backend (`VoiceAPI`), con toda la lógica centralizada en un módulo nuevo y cambios mínimos en `app.js`.

- Reescrito `web/js/voice_hooks.js`: IIFE con `window.VoiceHooks` (`init/onTurnEnd/stopSpeaking/setRingState`); detección del bridge pywebview con `pywebviewready` + reintento (250 ms × 20), consulta `voice_status()`, preferencia TTS persistida en `localStorage["jarvis.tts_enabled"]` sincronizada con el backend, botón TTS (`#btn-tts-toggle`, "VOZ ON"/"VOZ OFF"), botón MIC (`#btn-mic`) con `stt_listen(6.0)` que inserta el texto en `#chat-input` sin auto-envío, y lectura automática de la última burbuja del asistente (`stripMarkdown` propio + recorte a 1500 chars en límite de palabra) con guard anti-repetición por burbuja. Toast reutilizando `#svc-toast` (clase `hidden`, variante `.is-ok`), sin auto-envío ni dependencias externas.
- `web/index.html`: `#btn-tts-toggle` en `.session-actions` (antes de NUEVA SESIÓN) y `#btn-mic` como primer botón de `.composer-actions`; ambos arrancan `disabled` hasta que el bridge confirme disponibilidad. Sin nuevos `<script>` (la CSP `script-src 'self'` se respeta: `voice_hooks.js` ya estaba enlazado).
- `web/js/app.js`: dos puntos de integración con guard — `boot()` llama a `VoiceHooks.init()` junto a `JarvisServices.init()`, y `finishTurn()` llama a `VoiceHooks.onTurnEnd(!manualAbortPending)` tras `refreshSubagents()` (no habla si el turno terminó por detención manual). `web/css/theme.css`: bloque Fase 12 (`.tts-toggle.is-on` en `--ok`, `.mic-btn.is-listening` con pulso ámbar `mic-pulse`, `#svc-toast.is-ok`) sin morado fuera de `#light-delegating`.
- Verificación: `node --check` de `voice_hooks.js` y `app.js` OK; IDs y clases nuevos sin duplicados en el HTML/CSS. Pendiente prueba manual con pywebview (TTS vía SAPI5/PowerShell y STT solo si se instalan vosk/pyaudio + modelo).

## Resumen sesión 2026-12-14 — 4 peticiones completadas

- **Req 1 — Detención manual** (Fase 7): burbuja "Generación detenida manualmente" con botón REANUDAR que reenvía el último prompt en la misma sesión.
- **Req 2 — Conteo de contexto** (Fase 6): ya cubierto por la Fase 3.1; auditado, sin cambios de código.
- **Req 3 — Consola unificada** (Fases 8-10): registro declarativo de servicios con start/stop/swap, puente HTTP `/api/services` + logs, y vistas Consola IA / Servicios-Logs con panel lateral.
- **Req 4 — Voz** (Fases 11-12): `voice.py` desacoplado (TTS/STT, imports tolerantes) expuesto vía `js_api`; botón MIC (STT inserta texto sin auto-envío) e interruptor TTS con limpieza de Markdown.
- **Bug corregido**: `services.js` — `render(list)` recibía el payload `{ok, services:[...]}` y lanzaba TypeError cada 3 s; normalizado en `render()`: `services = (list && list.services) || (Array.isArray(list) ? list : []);`.
- **Verificación integral**: `py_compile` OK en los 8 módulos tocados en la sesión; `node --check` OK en los 3 JS (`app.js`, `services.js`, `voice_hooks.js`); tests funcionales OK: `clean_markdown`, `voice_status`, `ServiceRegistry`, coherencia de rutas/métodos frontend-backend e IDs únicos en `index.html`.
- **Reparación de encoding**: corregida la sección de cierre con 14 secuencias U+FFFD → 0; glifo ⏹ restaurado; fichero verificado como UTF-8 válido.
- **Pendiente manual**: prueba TTS real con pywebview; STT requiere `pip install SpeechRecognition vosk pyaudio` + modelo Vosk (`JARVIS_VOSK_MODEL`); nada instalado sin aprobación.

## Fix 2026-12-14 — Ventana principal cortada por abajo/arriba

- **Causa**: `LogPanel._text` (`ui/widgets.py`) se creaba sin `height`, así `tk.Text` reservaba sus 24 líneas por defecto (~376 px); la altura mínima total del contenido era 700 px frente a la ventana de 860x620 (`minsize` 720x520), y `pack` recortaba el pie/barra de estado.
- **Cambio**: `height=6` en el `tk.Text` del `LogPanel`; al ir empaquetado con `fill=BOTH, expand=True`, el panel de logs crece hasta llenar el espacio disponible y el resto de la UI queda visible.
- **Verificación**: medición real con `winfo_reqheight` → contenido pasa de 700 px a 430 px (cabe en 620 y en el mínimo 520); `py_compile` OK en `widgets.py`.

## Fix 2026-12-14 — "Session error: ErrorSinNombre" tras pulsar DETENER

- **Causa**: el handler `session.error` de `web/js/app.js` leía `props.name`/`props.data` planos, pero OpenCode v1.19.6 emite `properties = {sessionID, error:{name, data:{message}}}` (schema del binario); el nombre caía a `"ErrorSinNombre"`, la prueba `/abort/i` fallaba y se volcaba el payload completo como traceback. La intermitencia venía de la carrera `session.status idle` vs `session.error`: según el orden, `finishTurn` mostraba (o no) el indicador antes de que el error lo tapara.
- **Cambio 1** (`session.error`): extracción defensiva dual — `errObj = props.error`, `errData = errObj.data || props.data`, `name = props.name || errObj.name || errData.name`, `msg = errData.message || errData.detail`; prueba de abort sobre firma combinada `name + " " + msg`; rama de detención manual (Fase 7) sin tocar `manualAbortPending` para que un `session.status idle` posterior mantenga el anillo "stopped"; traceback usa `errData` y el volcado de respaldo es `errObj || errData || props`.
- **Cambio 2** (`setBusy`): `#rail-stop` se deshabilita igual que `#btn-abort` (`railStop.disabled = !busy`), evitando un `manualAbortPending` huérfano al pulsar DETENER en reposo; el estilo `.hud-btn:disabled` ya existía en `theme.css`.
- **Verificación**: `node --check` OK en `app.js`; revisadas las tres races (error→idle, idle→error, sin error) y los payloads legacy plano y anidado; sin cambios en Python ni en el layout. Pendiente prueba manual en pywebview con detención real.

## Fix 2026-12-14 — Panel de contexto se reseteaba a 0 al restaurar sesión

- **Causa**: `loadHistory()` (`web/js/app.js`) reconstruía el chat tras `switchSession`/`boot()` pero no restauraba el estado de tokens: `resetContextPanel` dejaba `lastSnapshot.total = 0` y la estimación del siguiente turno partía de base 0 (panel "a 0"). La Fase 6 auditó `sendPrompt` (que sí acumula) pero no esta ruta.
- **Cambio**: en `loadHistory` se captura `lastTokens = info.tokens || m.tokens` del último mensaje del asistente (mismo campo que `message.updated`/`resyncLastAssistant`) y, tras el bucle, se llama a `updateContext(lastTokens)` con guard `if (!busy) setRing("idle")` para no dejar el anillo en "responding" sin turno activo.
- Reseteo intacto solo en `/clean` (`cleanChat`) y sesión nueva (`createSession`); sin cambios en Python, HTML ni CSS.
- **Verificación**: `node --check` sobre `app.js` OK. Pendiente prueba manual: abrir consola sobre sesión existente con historial y confirmar que el panel muestra los tokens reales.

## Cambio 2026-12-14 — Arranque directo a la Consola IA (sin panel local previo)

- **Cambio**: `main.py` ya no abre el panel de control local (`JarvisWindow`); `main()` crea `AIConsoleWindow()` y llama a `open()` (no bloqueante). El código del panel se conserva intacto en `ui/window.py` y sigue disponible como ruta de fallback.
- **Fallback**: si `open()` lanza `AIConsoleError` (falta pywebview, frontend o fallo del `OpenCodeServer`), se imprime el motivo en stderr y se usa la consola clásica `open_ai()`; si `open_ai()` lanza `AILaunchError`, salida con código 1.
- **Liberación de puertos 8080/8081**: el hilo principal bloquea en `console.wait_closed()` y, en `finally`, llama a `get_default_registry().stop_all()` para detener todos los modelos activos (el servidor OpenCode y el HTTP local ya los detiene `AIConsoleWindow._cleanup()` al cerrarse la ventana). El bloqueo es necesario porque `webview.start()` corre en un hilo daemon: sin él el proceso terminaría al retornar `main()` dejando los modelos vivos.
- **`--check`**: intacto; añade smoke test de los imports de `ui.window` y `ai_console.console_window` (sin crear ventana).
- **Verificación**: `py_compile` de `main.py` OK; `python src/jarvis_pro/main.py --check` → "RESULTADO: TODO CORRECTO"; smoke test sin GUI (import de `main`, instantación de `AIConsoleWindow` y presence de `open/wait_closed/close/stop_all`) OK. Pendiente prueba manual: abrir la app y confirmar que al cerrar la ventana de la IA los puertos 8080/8081 quedan libres.

## Fase 13 (2026-12-14) — Motor STT offline operativo (Vosk + sounddevice)

**Objetivo:** dejar el dictado por voz del botón MIC operativo sustituyendo la ruta `speech_recognition`+`pyaudio` (no instalable en Python 3.14: sin wheel cp314 y sin MSVC para compilar el sdist) por `vosk`+`sounddevice`, manteniendo la API pública de `voice.py`.

- **Dependencias instaladas** en `.venv`: `vosk 0.3.45` y `sounddevice 0.5.6` (ambas con wheel `win_amd64`; sounddevice incluye PortAudio embebido). `pyaudio` descartado: su build falla sin Build Tools y revierte la transacción de pip completa. `requirements.txt` actualizado: sección de dependencias de voz OPCIONALES (`vosk sounddevice`, `pyttsx3`), el núcleo sigue siendo solo-stdlib.
- **Modelo descargado**: `vosk-model-small-es-0.42` (~40 MB, español) extraído a `src/jarvis_pro/models/` (detectado por `_find_vosk_model()`; también vale `JARVIS_VOSK_MODEL`).
- **`voice.py`**: clase `STT` reescrita con `sounddevice.RawInputStream(16 kHz, int16, mono)` + `vosk.KaldiRecognizer`; fin de frase por RMS (umbral 350) tras 0,9 s de silencio o deadline `timeout`; modelo cacheado; API intacta (`available`, `listen(timeout) -> Optional[str]`); `voice_status()` sin cambios. `console_window.py`, `voice_hooks.js` y `app.js` sin cambios (el cableado de la Fase 12 ya era correcto).
- **Verificación**: `py_compile` de `voice.py` y `console_window.py` OK; `node --check` de `voice_hooks.js` OK; smoke test sin GUI: `voice_status()` → `{tts_available: True, tts_enabled: False, stt_available: True}`, carga real del modelo OK y PortAudio detecta 25 dispositivos. Nota: esto deja obsoleta la nota de la Fase 11/resumen sobre `pip install SpeechRecognition vosk pyaudio`. Pendiente prueba manual: pulsar MIC en la consola y hablar (no probado con audio real para no bloquear el micrófono).

## Cambio 2026-12-14 — TTS operativo: pyttsx3 instalado y verificado

**Objetivo:** dejar la lectura en voz alta (interruptor VOZ) operativa con el backend preferido, sin tocar el cableado de las Fases 11-12 (ya correcto).

- **Dependencia instalada** en `.venv`: `pyttsx3 2.99` (arrastre: `comtypes 1.5.0`, `pypiwin32 223`, `pywin32 312`). Verificado que importa e inicializa en Python 3.14: `pyttsx3.init()` OK y expone 2 voces SAPI5 del sistema.
- **Decisión de motor**: `pyttsx3` (opción 1 de la prioridad) porque funciona en Python 3.14/Windows; `voice.py` ya lo detecta primero (`backend: pyttsx3`), por lo que no se necesita la ruta SAPI5 vía subprocess PowerShell ni `edge-tts`. Sin cambios en `voice.py`, `console_window.py` ni el frontend.
- **`requirements.txt`**: comentario de `pyttsx3` actualizado para indicar que está probado en Python 3.14/Windows y que las alternativas (win32com/SAPI5, PowerShell) siguen disponibles sin instalar nada.
- **Verificación**: `py_compile` de `voice.py` y `console_window.py` OK; `node --check` de `voice_hooks.js` y `app.js` OK; smoke test sin GUI: `voice_status()` → `{tts_available: True, tts_enabled: False, stt_available: True}`, `TTS.available=True` con `backend=pyttsx3`, `enable()` → `True` y `speak('Prueba corta.')` no bloquea (retorna en 0.0 s, el audio se emite en el hilo `tts-worker`). Pendiente prueba manual: activar VOZ ON en la consola y confirmar que la respuesta del asistente se escucha.

## Sesión 2026-12-15 — Plan de trabajo (en curso)
Objetivos: (1) web responsive, (2) gate /health del orquestador, (3) fix MIC, (4) vista Gemini con acceso restringido a D:\Repositorios, (5) acceso móvil vía Tailscale, (6) panel Actividad plegable, (7) mapa Leaflet #map-panel, (8) calendario futurista con eventos, (9) modo ciberseguridad con LoRA (Qwen4-35B-A3B-Cyber-LoRA.gguf), (10) análisis de imágenes con SmolVLM2 + generación con Stable Diffusion 1.5/ComfyUI y orquestación de modelos por el orquestador.
Estado: EN CURSO (se actualizará tras cada apartado).
- [x] 1. Web responsive: layout fluido en theme.css (body flex column, #layout flex:1, columna derecha clamp(260px,25vw,340px), sin calc(100vh) fijos) — 2026-12-15
- [x] 2. Gate /health del orquestador: backend `GET /api/orchestrator/health` en console_window.py (sondeo same-origin a llama-server :8080, timeout 2 s, estados operational/loading/down, fail-closed) + banner `#orch-banner` y bloqueo del composer en el frontend — 2026-12-15
- [x] 3. Fix MIC: `renderMicButton()` en voice_hooks.js habilita `#btn-mic` según `stt_available` (antes quedaba permanentemente deshabilitado pese a tener STT operativo; backend Vosk/sounddevice verificado con captura real de 1 s) — 2026-12-15
- [x] 4. Vista Gemini con acceso restringido a D:\Repositorios: backend `gemini_bridge.py` + endpoints `/api/gemini/status` y `/api/gemini/ask` en console_window.py (API de Google con fallback a CLI, validación de ruta 400/403/404, 503 si no hay clave ni CLI) + frontend autocontenido `js/gemini.js`, pestaña GEMINI, vista `#gemini-view` y estilos en theme.css — 2026-12-15
- [x] 5. Acceso móvil vía Tailscale: consola ligada a `JARVIS_CONSOLE_HOST`/`JARVIS_CONSOLE_PORT` con token de acceso (`JARVIS_CONSOLE_TOKEN`, autogenerado si se expone fuera de loopback), guard 401 fail-closed en `/`, `/index.html` y `/api/*` (loopback exento), `access_url()` logueada al arrancar + frontend con `JarvisAuth.fetchJson()` (header `X-Jarvis-Token` / `?token=`) — 2026-12-15
- [x] 6. Panel Actividad plegable: botón `#activity-toggle` (ya existía en index.html) cableado en app.js con estado persistido en `localStorage` (`jarvis.activity.collapsed`), transición suave `max-height`/`opacity` en theme.css y plegado por defecto en pantallas <= 768 px — 2026-12-15
- [x] 7. Vista MAPA con Leaflet 1.9.4 vendorizado: pestaña `#tab-map` y sección `#map-view`/`#map-panel` en index.html + `js/map.js` (carga perezosa de Leaflet, tiles CARTO dark, geocodificación Nominatim, ruteo OSRM A→B) con `setView()` ampliado en services.js y bloque `body.view-map` en theme.css; CSP ampliada para `basemaps.cartocdn.com` (img) y Nominatim/OSRM (connect) — 2026-12-15
- [x] 8. Vista CALENDARIO futurista: pestaña `#tab-calendar` y sección `#calendar-view` en index.html + `js/calendar.js` (rejilla mensual lun-dom, botones ◀/▶/HOY, día actual/seleccionado resaltados, eventos por día `{time,text}` con alta/borrado, persistencia en `localStorage["jarvis.calendar.events"]`) con `setView()` ampliado en services.js y bloque "Apartado 8" en theme.css; sin red ni backend (CSP intacta) — 2026-12-15
- [x] 9. Modo ciberseguridad con LoRA: constante `LORA_CYBER` + conmutador `JARVIS_CYBER_MODE` en config.py; el orquestador arranca con `--lora Qwen4-35B-A3B-Cyber-LoRA.gguf` cuando el modo está activo y el archivo existe; validación del LoRA en `main.py --check` — 2026-12-15
- [~] 10. Análisis de imágenes con SmolVLM2 + generación con SD1.5/ComfyUI y orquestación de modelos: 10a HECHO (registro de servicios `vision`/`comfyui` en service_registry + API `vision_orchestrator.py` con arranque/parada bajo demanda y liberación de VRAM); 10b HECHO (endpoints `/api/vision/status|activate|restore` en la consola cableando el orquestador en hilo de trabajo); 10c (frontend) pendiente — 2026-12-16

## Cambio 2026-12-15 — Gate de salud del orquestador (apartado 2)

**Objetivo:** evitar enviar prompts al chat cuando el orquestador (`qwen4-orquestador`, llama-server en :8080) no está operativo, con aviso visual en la Consola IA.

- **Backend (`ai_console/console_window.py`)**: nuevo endpoint `GET /api/orchestrator/health` en `_ServicesAPIHandler`. Helpers `_orchestrator_port()` (lee el puerto de `SERVICES` sin hardcodear 8080) y `_probe_orchestrator(port)` (GET a `http://127.0.0.1:<puerto>/health` con timeout 2 s, solo stdlib `urllib`): 2xx → `{"ok":true,"operational":true,"state":"operational"}`; HTTP 503/425 → `state:"loading"` (modelo cargando); conexión rechazada/timeout/otro error → `state:"down"`. Si el servicio no está en `SERVICES` → 500. Nunca lanza excepciones al cliente.
- **Frontend (`web/index.html`, `web/css/theme.css`, `web/js/app.js`)**: banner `#orch-banner` sobre el compositor (estilos `.orch-banner`/`.orch-banner-down`, warn/err, sin inline styles por la CSP) y sondeo same-origin cada 3 s (`checkOrchestrator` → `applyOrchHealth`). Fail-closed: `orchBlocked` arranca en `true` y el banner se muestra hasta el primer sondeo operativo. Mientras esté bloqueado, `sendPrompt()` no envía, conserva el texto del textarea y loguea el aviso con dedupe de 5 s; `#chat-input` y `#btn-send` quedan deshabilitados. Textos: "ORQUESTADOR NO OPERATIVO — ESPERANDO MODELO" (loading) / "… SERVICIO DETENIDO" (down).
- **Supuesto**: "retener la cola" = el texto se conserva en el compositor para reenvío manual; NO hay auto-envío automático cuando el orquestador vuelve a operativo.
- **Verificación**: `py_compile` de `console_window.py` OK; `node --check` de `app.js` OK. Pendiente prueba manual con la consola abierta y llama-server caído/cargando.

## Cambio 2026-12-15 — Fix MIC: el botón nunca se habilitaba (apartado 3)

**Objetivo:** arreglar el botón MIC de la Consola IA, que "no hacía nada" al pulsarlo (no recogía audio ni insertaba texto) pese a tener micrófono y STT operativos.

- **Causa raíz (frontend, 1 línea)**: `web/index.html` crea `#btn-mic` con el atributo `disabled` (línea 155) y `renderMicButton()` en `web/js/voice_hooks.js` solo actualizaba `textContent`/`title`/clase `.is-listening`, nunca lo re-habilitaba. `fetchVoiceStatus()` y `disableForNoBridge()` solo deshabilitan (`if (!sttAvailable) ...`), de modo que el botón quedaba permanentemente deshabilitado aunque `voice_status()` reportara `stt_available: True`. El clic nunca llegaba a `startListening()`.
- **Diagnóstico del backend (todo sano, sin cambios)**: `voice_status()` → `{tts_available: True, tts_enabled: False, stt_available: True}`; `_find_vosk_model()` → `src\jarvis_pro\models\vosk-model-small-es-0.42` (presente); `vosk` y `sounddevice` importables en `.venv`; `sd.query_devices()` detecta el micrófono (G733 Gaming Headset, entrada 1); prueba de grabación real de 1 s con `RawInputStream` (misma ruta que `_record_and_transcribe`, 16 kHz int16 mono): 37 bloques / 15392 muestras / RMS 0.5 — stream operativo (RMS bajo por silencio). Nota: `numpy` NO está instalado, por lo que `sd.rec`/`sd.play`/`sd.playrec` lanzan `ImportError`; la ruta de producción usa `RawInputStream`, que no lo necesita.
- **Fix**: `voice_hooks.js` línea 138, añadir `btn.disabled = !sttAvailable;` al inicio de `renderMicButton()` (tras el null-check), replicando el patrón de `renderTtsButton()`. Durante la escucha `sttAvailable` sigue siendo `true`, así que el botón no se deshabilita y el pulso `.is-listening` funciona (el guard real sigue siendo la bandera `listening`). El bloque redundante de `fetchVoiceStatus()` (~líneas 202-205) se deja intacto a propósito (cambio mínimo). Sin cambios en `voice.py`, `console_window.py`, `index.html` ni `theme.css`.
- **Verificación**: `node --check` de `voice_hooks.js` OK; `py_compile` de `voice.py` y `console_window.py` OK (sin cambios); smoke test de backend sin GUI OK. Pendiente prueba manual: abrir la consola, confirmar que el botón MIC aparece habilitado, pulsarlo (marca "…" con pulso) y hablar para ver el texto dictado insertado en el composer.

## Cambio 2026-12-15 — Integración Gemini con acceso restringido a D:\Repositorios (apartado 4)

**Objetivo:** chat con Google Gemini desde la Consola IA, con acceso a disco restringido a `D:\Repositorios`, usando la API de Google (clave por variable de entorno) con fallback a la CLI `gemini`.

- **Backend — `ai_console/gemini_bridge.py` (nuevo)**: `status()` → `{ok, api_key, cli, model, allowed_root}`; `ask(prompt, path=None)` → `{"backend": "api"|"cli", "text": ...}`. Prioridad: API REST (`generativelanguage.googleapis.com`, modelo `gemini-2.5-flash` de `config.py`, header `x-goog-api-key`, **la clave nunca se loguea**) → CLI `gemini -p` → 503 "Gemini no configurado". Errores tipados con `GeminiError.status`: 400 prompt/ruta inválida, 403 fuera de `D:\Repositorios`, 404 ruta inexistente, 429/400/403 de API = cuota/clave, 502 error de red, 503 no configurado. Timeout interno 120 s.
- **Backend — `ai_console/console_window.py`**: endpoints `GET /api/gemini/status` y `POST /api/gemini/ask` (cuerpo `{"prompt": ..., "path": ...}` opcional) en `_ServicesAPIHandler`, con mapeo de `GeminiError` al HTTP correspondiente.
- **Frontend — `web/js/gemini.js` (nuevo, autocontenido)**: IIFE que expone `window.JarvisGemini.init()`; conmuta la pestaña `#tab-gemini` vía `JarvisServices.setView("gemini")`, muestra el estado de configuración (backends disponibles, modelo, raíz permitida), historial con burbujas (usuario/Gemini/error/"Pensando…"), textarea con Enter=enviar / Shift+Enter=salto de línea, campo de ruta opcional y timeout manual de 130 s. Sin clave ni CLI muestra el mensaje 503 en local sin llamar al backend.
- **Frontend — `web/index.html`**: botón `#tab-gemini` en `#view-tabs`, sección `#gemini-view` (misma estructura que `#services-view`) y `<script src="js/gemini.js">` antes de `app.js`. **`web/js/services.js`**: parche mínimo en `setView()` para aceptar `"gemini"` (toggle `body.view-gemini` y `aria-pressed` de la nueva pestaña); el resto intacto. **`web/js/app.js`**: `JarvisGemini.init()` en `boot()` con el mismo guard opcional que `JarvisServices`/`VoiceHooks`. **`web/css/theme.css`**: estilos de la vista al final del fichero (patrón `body.view-gemini` igual que `view-services`, paleta azul/negro/cian, media query 900 px).
- **Verificación**: `py_compile` de `config.py`, `gemini_bridge.py` y `console_window.py` OK; `node --check` de `gemini.js`, `services.js` y `app.js` OK; smoke test sin GUI: `status()` → `{api_key: False, cli: False, model: "gemini-2.5-flash", allowed_root: "D:\\Repositorios"}`, `ask("hola")` → 503, `ask("hola", "C:\\Windows")` → 403, `ask("hola", "D:\\Repositorios\\noexiste-xyz")` → 404. Pendiente prueba manual con `GEMINI_API_KEY` real y/o CLI instalada.

## Cambio 2026-12-15 — Acceso móvil vía Tailscale (apartado 5)

**Objetivo:** poder abrir la Consola IA desde el móvil (vía Tailscale o red LAN) con autenticación por token, sin abrir la consola a cualquiera; la instalación de Tailscale queda fuera de alcance (solo código).

- **Config (`config.py`)**: nuevas constantes `CONSOLE_HOST` (env `JARVIS_CONSOLE_HOST`, default `127.0.0.1`), `CONSOLE_PORT` (env `JARVIS_CONSOLE_PORT`, default `0` = puerto efímero del SO) y `CONSOLE_TOKEN` (env `JARVIS_CONSOLE_TOKEN`, default vacío). Para Tailscale: fijar `JARVIS_CONSOLE_HOST` a la IP `100.x.y.z` del adaptador (o `0.0.0.0`).
- **Backend (`ai_console/console_window.py`)**: helpers `_LOOPBACK_ADDRS`/`_is_loopback()` (incl. IPv6 mapeada `::ffff:`), `_resolve_console_token()` (token explícito → si no y el bind es loopback `None` = consola abierta como antes; si se expone fuera de loopback se autogenera con `secrets.token_urlsafe(16)`, fail-closed) y `_local_ip()` (sondeo UDP para averiguar la IP de salida, también con bind wildcard). `_ServicesAPIHandler`: `_authorized()` (loopback exento; token en header `X-Jarvis-Token` o query `?token=`; comparación con `secrets.compare_digest`; sin token configurado toda petición remota se deniega) y `_deny_unauthorized()` (401 JSON `{ok:false, error}` consumiendo el body en POST). Guard 401 en `do_GET` para `/`, `/index.html` y `/api/*`, y en `do_POST` antes de despachar; **los assets estáticos quedan sin proteger** (la página principal sí). `_FrontendServer`: nuevos parámetros `host`/`port`/`token` (default `CONSOLE_HOST`/`CONSOLE_PORT`), token inyectado en `self._httpd._token`, `base_url` mapea wildcard → `127.0.0.1` (URL de la ventana pywebview) y `access_url()` devuelve `None` sin token o con bind loopback, si no `http://<ip|token>:<puerto>/?token=…`. `open()` pasa el token resuelto y loguea la URL remota (`"Consola accesible en remoto: …"`).
- **Frontend**: `web/js/app.js` expone `window.JarvisAuth` = `{ token(), fetchJson(url, opts) }` — token desde `?token=` guardado en `sessionStorage` (try/catch por si el navegador lo bloquea), header `X-Jarvis-Token` solo en peticiones same-origin, misma semántica de error que `api()` (`!res.ok || data.ok === false` → throw). `checkOrchestrator()` pasa a usar `JarvisAuth.fetchJson()`. `web/js/services.js` y `web/js/gemini.js`: su `api()` delega en `JarvisAuth.fetchJson()` cuando existe (fallback al `fetch` original si no). CSP de `index.html` y `opencode_server.py` sin cambios.
- **Limitación conocida (fuera de alcance)**: el frontend apunta al orquestador/OpenCode en `http://127.0.0.1:4096` (`FALLBACK_BASE`) y al clima en Open-Meteo, por lo que desde un navegador remoto el chat y el clima no funcionarán (solo la página, el gate del orquestador same-origin, servicios y Gemini); se protege `/api/*` y la página principal, no se redirige el tráfico de OpenCode.
- **Verificación**: `py_compile` de `config.py` y `console_window.py` OK; `node --check` de `app.js`, `services.js` y `gemini.js` OK. Smoke test 16/16: loopback exento (200 sin token en `/index.html` y `/api/*`); desde la IP LAN (`192.168.0.34`): sin token → 401 en página y API, `?token=` correcto → 200, header correcto → no 401, token incorrecto → 401; servidor sin token → remoto 401 (fail-closed) y loopback sigue exento; `access_url()` con token → `http://192.168.0.34:<puerto>/?token=…`, sin token → `None`; unitario de `_authorized()` (loopback/sin credencial/header/query correcta/incorrecta) OK. Durante el smoke test se corrigió `_local_ip()`: devolvía `127.0.0.1` para bind `0.0.0.0` sin sondear, y `access_url()` terminaba con una URL remota inútil. Pendiente prueba manual con Tailscale instalado y `JARVIS_CONSOLE_HOST=100.x.y.z`.

## Cambio 2026-12-15 — Panel Actividad plegable (apartado 6)

**Objetivo:** hacer plegable/desplegable el panel "ACTIVIDAD" (log unificado de actividad: eventos del orquestador, avisos de sesión y errores del chat) con el estado persistido entre sesiones y una transición suave al conmutar.

- **Frontend — `web/js/app.js`**: nueva constante `ACTIVITY_LS_KEY = "jarvis.activity.collapsed"` y tres helpers junto a `log()`/`notify()`: `readActivityPref()` (lee "1"/"0" de `localStorage` con try/catch — mismo patrón defensivo que `voice_hooks.js`; `null` si no hay preferencia o el navegador lo bloquea), `setActivityCollapsed(collapsed, persist)` (conmuta la clase `.collapsed` en `#activity-panel`, sincroniza el caret `#activity-caret` ▾/▸ y persiste solo cuando el usuario conmuta a mano) e `initActivityPanel()` (restaura la preferencia; si no existe, pliega en pantallas <= 768 px y despliega en el resto). `bindUi()` añade el listener de `#activity-toggle` (misma receta que el inspector de agentes) y `boot()` llama a `initActivityPanel()` tras `bindUi()`. Sin cambios en `index.html`: el markup del panel plegable (`#activity-panel` > `button#activity-toggle.panel-title.panel-toggle` + `ul#activity-log`) ya existía.
- **CSS — `web/css/theme.css`**: `#activity-log` gana `transition: max-height 0.25s ease, opacity 0.25s ease`; la regla `#activity-panel.collapsed #activity-log` pasa de `display: none` (corte instantáneo) a `max-height: 0; opacity: 0; overflow: hidden` para animar el colapso. Solo clases: CSP intacto (sin inline styles ni scripts). La media query de 900 px ya deja la columna derecha a ancho completo, y el plegado por defecto <= 768 px cubre móvil.
- **Alcance**: `services.js` y `gemini.js` no se tocan — cada vista ya tiene su propio visor (`#svc-logs` vía `/api/services/logs` y burbujas `#gemini-log`); el log unificado `#activity-log` sigue recibiendo eventos del orquestador y errores de chat/sesión a través de `log()`/`notify()` como antes. Chat OpenCode, `#orch-banner`, vistas SERVICIOS/GEMINI y voz sin cambios.
- **Verificación**: `node --check` de `app.js` OK; balance de llaves de `theme.css` OK (1706/1706). No se tocó Python (`py_compile` no aplica). Pendiente prueba manual: conmutar el panel, recargar y confirmar que la preferencia persiste; comprobar plegado por defecto en viewport <= 768 px.

## Cambio 2026-12-15 — Mapa Leaflet (apartado 7)

**Objetivo:** vista MAPA con Leaflet 1.9.4 vendorizado dentro de la Consola IA web, sin dependencias de red empaquetadas y sin API keys.

- **Vendor**: `web/vendor/leaflet/` — Leaflet 1.9.4 (`leaflet.js` 147 552 B, `leaflet.css` 14 806 B + `images/` de markers/layers), servido same-origin desde el `_FrontendServer`.
- **Frontend — `web/js/map.js` (nuevo)**: IIFE ES5 que expone `window.JarvisMap.init()`. Inyecta `leaflet.css`/`leaflet.js` en `document.head` la primera vez que se abre la pestaña (carga perezosa; nada de `<script>`/`<link>` estáticos → CSP `'self'` intacto). Tiles CARTO dark (`dark_all`, subdominios `abcd`, maxZoom 19) centrado en Madrid (40.4168, −3.7038, zoom 6). Búsqueda con debounce 450 ms contra Nominatim (`format=json&limit=5`, sin headers custom para evitar preflight; chips clicables en `#map-results` que centran el mapa). Ruteo A→B por clics contra OSRM público (`overview=full&geometries=geojson`): polilínea `#00e5ff`, status "Ruta: X km · Y min (en coche)" y botón `#map-clear` para limpiar. Guard `if (!$("map-view")) return;` — idempotente y tolerante a markup ausente.
- **`web/index.html`**: CSP ampliada (`img-src` += `https://*.basemaps.cartocdn.com`; `connect-src` += `https://nominatim.openstreetmap.org https://router.project-osrm.org`); pestaña `#tab-map` tras `#tab-gemini`; `<section id="map-view">` con `#map-head` (título, `form#map-search` + `#map-search-input`, `#map-status[role=status]`, `#map-clear`), `#map-results[aria-live=polite]` y `#map-panel`; `<script src="js/map.js">` entre `gemini.js` y `app.js`. Placeholders `__OPENCODE_BASE__`/`__SERVER_PID__`/`__CONTEXT_LIMIT__` sin cambios.
- **`web/js/services.js`**: `setView()` acepta `"map"` — `body.view-map` + `aria-pressed` de `#tab-map`; el bloque SERVICIOS (`poll()`/timer) queda intacto (solo corre con `currentView === "services"`).
- **`web/js/app.js`**: `boot()` llama a `window.JarvisMap.init()` con guard tras `JarvisGemini.init()`, siguiendo el patrón de inicialización defensiva del resto de módulos.
- **CSS — `web/css/theme.css`**: bloque "Apartado 7 — Vista MAPA" al final (`#map-view` oculto por defecto; `body.view-map #layout` oculto y `#map-view` a flex; cabecera, input con focus `#00b3ff`, status `.is-err`, chips `.map-result`, `#map-panel`, y estilos de integración de Leaflet: `.leaflet-container`, zoom, atribución y popup). Solo clases: sin inline styles ni scripts. Media query de 900 px ya cubre el reflujo.
- **Alcance**: chat OpenCode, vistas SERVICIOS/GEMINI, voz, panel Actividad y orquestación de modelos sin cambios. Python no se toca (`py_compile` no aplica).
- **Verificación**: `node --check` de `map.js`, `services.js` y `app.js` OK; balance de llaves de `theme.css` OK (324/324, 1 879 líneas); `vendor/leaflet` presente y completo. Pendiente prueba manual: abrir la pestaña MAPA y confirmar carga de tiles, búsqueda, ruteo y limpieza.
- **Limitaciones**: tiles y servicios de Nominatim/OSRM requieren red y dependen de endpoints públicos sin SLA (OSRM público: no apto para producción; Nominatim exige User-Agent identificable, no fijable desde `fetch` del navegador). Sin API keys ni cuotas garantizadas.

## Cambio 2026-12-15 — Calendario futurista (apartado 8)

**Objetivo:** vista CALENDARIO en la Consola IA web: calendario mensual estilo HUD con eventos por día, persistidos en el navegador, sin backend ni red.

- **Frontend — `web/js/calendar.js` (nuevo, autocontenido)**: IIFE ES5 que expone `window.JarvisCalendar.init()` (mismo patrón defensivo que `gemini.js`/`map.js`: guard `if (!$("calendar-view")) return;`). Rejilla mensual de 7 columnas (lun-dom, offset `(getDay()+6)%7`, `daysInMonth = new Date(y, m+1, 0).getDate()`), botones `#cal-prev`/`#cal-next`/`#cal-today` (mes anterior/siguiente/HOY con arrastre de año vía `Math.floor(m/12)`), día actual (`.is-today`) y seleccionado (`.is-selected`) resaltados; días con eventos muestran punto-cuenta `.cal-dot` y borde `.has-events`. Panel derecho: eventos del día ordenados por hora (`li.cal-event` con `data-index` RAW para borrar con `splice` correcto) y formulario `#calendar-form` (hora por defecto `09:00`, texto recortado a `MAX_TEXT=120`, hora opcional). Persistencia en `localStorage["jarvis.calendar.events"]` con formato `{"YYYY-MM-DD":[{time,text}]}` (lectura/escritura con try/catch; si la lista queda vacía se borra la clave). Delegación de clics sin `closest` (compatible con el resto del código) y conmutación de pestaña vía `JarvisServices.setView("calendar")` con fallback a `body.view-calendar` directo.
- **`web/index.html`**: pestaña `#tab-calendar` tras `#tab-map`; `<section id="calendar-view">` tras `#map-view` (cabecera con título, toolbar ◀/HOY/▶, `#calendar-status[role=status]`, rejilla `#cal-grid[role=grid]` y panel `#calendar-day` con `#calendar-events[aria-live=polite]` + formulario); `<script src="js/calendar.js">` entre `map.js` y `app.js`. **CSP intacta** (sin red, sin inline styles ni scripts).
- **`web/js/services.js`**: `setView()` acepta `"calendar"` — toggle `body.view-calendar` y bloque `aria-pressed`/`is-active` de `#tab-calendar`; comentario de `currentView` actualizado a `chat | services | gemini | map | calendar`. El resto intacto.
- **`web/js/app.js`**: `boot()` llama a `window.JarvisCalendar.init()` con guard tras `JarvisMap.init()`.
- **CSS — `web/css/theme.css`**: bloque "Apartado 8 — Vista CALENDARIO" al final (tras la media query del mapa): `#calendar-view` oculto por defecto, `body.view-calendar #layout{display:none}` y `#calendar-view` a flex; rejilla `.cal-cell`/`.cal-weekday`/`.cal-dot` sobre `#050a14` con acentos `#00b3ff`/`#00e5ff`; panel de eventos y formulario con focus `#00b3ff`; media query 900 px apila cabecera y cuerpo. Solo clases: CSP intacta.
- **Alcance**: chat OpenCode, vistas SERVICIOS/GEMINI/MAPA, voz y orquestación de modelos sin cambios. Python no se toca (`py_compile` no aplica). Sin dependencias nuevas.
- **Verificación**: `node --check` de `calendar.js`, `services.js` y `app.js` OK; balance de llaves de `theme.css` OK (363/363, 2 178 líneas). Pendiente prueba manual: abrir la pestaña CALENDARIO, navegar entre meses, añadir/borrar eventos y recargar para confirmar la persistencia en `localStorage`.
- **Limitaciones**: los eventos son locales del navegador (no se sincronizan entre dispositivos ni con el backend); si el navegador bloquea `localStorage` (modo privado estricto), la vista funciona en memoria y el estado lo informa `#calendar-status`.

## Cambio 2026-12-15 — Modo ciberseguridad con LoRA (apartado 9)

**Objetivo:** permitir arrancar el orquestador (`qwen4-orquestador`, :8080) con el adaptador LoRA de ciberseguridad `Qwen4-35B-A3B-Cyber-LoRA.gguf` mediante un conmutador, sin alterar el arranque por defecto.

- **`config.py`**: nueva sección "Modo ciberseguridad" con `LORA_CYBER: Path` (`D:\IA\modelos\Adaptadores\Qwen4-35B-A3B-Cyber-LoRA.gguf`, presente, ~71 MB) y `CYBER_SECURITY_MODE: bool` conmutado por la variable de entorno `JARVIS_CYBER_MODE` (`1`/`true`/`yes`/`on` activan; ausente u otro valor desactiva). El `ServiceConfig` del orquestador pasa a `extra_args=("--lora", str(LORA_CYBER))` cuando el modo está activo y el archivo existe; `build_command()` no se toca (ya expande `extra_args`). Si falta el `.gguf`, el modo se ignora silenciosamente y el orquestador arranca sin LoRA.
- **`main.py`**: `--check` informa del estado del modo y, si está activo, valida que el LoRA exista (`[FAIL]` si no); el comando impreso por el orquestador refleja el `--lora` cuando procede.
- **Alcance**: `qwen-rapido`, consola IA, frontend y registro de servicios sin cambios. Sin dependencias nuevas. No hay toggle en la UI: la conmutación es por variable de entorno al lanzar la aplicación (mínimo cambio suficiente para el apartado).
- **Verificación**: `py_compile` de `config.py` y `main.py` OK; `main.py --check` → "RESULTADO: TODO CORRECTO" en ambos estados: con `JARVIS_CYBER_MODE` sin definir el comando del orquestador sale sin `--lora` (`[INFO] modo ciberseguridad desactivado`) y con `JARVIS_CYBER_MODE=1` el comando incluye `--lora D:\IA\modelos\Adaptadores\Qwen4-35B-A3B-Cyber-LoRA.gguf` (`[OK] modo ciberseguridad activo — LoRA`).
- **Limitaciones / pendiente**: no se ha lanzado llama-server con el LoRA real (los puertos 8080/8081 estaban ocupados durante la verificación); pendiente prueba manual de que el modelo carga con `--lora` y que el rendimiento en 16 GB de VRAM es aceptable.

## Cambio 2026-12-16 — Orquestación de modelos visión/imagen (apartado 10a)

**Objetivo:** registrar los servicios de visión (SmolVLM2) e imagen (SD1.5/ComfyUI) en el registro de servicios y crear la API `vision_orchestrator.py` que los enciende/apaga bajo demanda, liberando `qwen-rapido` para no saturar los 16 GB de VRAM. Solo backend: los endpoints de la consola (10b) y el frontend (10c) quedan pendientes.

- **`config.py`**: sección "Visión y generación de imágenes" con `MODEL_VISION` (`SmolVLM2-2.2B-Instruct-Q4_K_M.gguf`), `MODEL_VISION_MMPROJ` (`SmolVLM2-2.2B-Instruct-mmproj-f16.gguf`), `SD_MODEL_PATH` (`v1-5-pruned-emaonly-fp16.safetensors`), `COMFYUI_DIR` (override `JARVIS_COMFYUI_DIR`), `PORT_VISION=8082`, `PORT_COMFYUI=8188` y `VISION_STARTUP_TIMEOUT=120`; más `VISION_SERVICE: ServiceConfig` definido aparte de `SERVICES` (puerto 8082, alias `vision`, `-ngl 99 -c 4096`, `extra_args=("--mmproj", …)`) para que la visión NO arranque automáticamente con la app.
- **`service_registry.py`**: campo `available: bool = True` en `ServiceEntry` (si `False`, `start_service()` lanza `ServiceError` con mensaje de ruta de instalación); meta VRAM ampliada (`vision 2 GB`, `comfyui 4 GB`); nueva `comfyui_entry()` (argv `python <COMFYUI_DIR>/main.py --port 8188`, `auto_start=False`, `available=COMFYUI_DIR.is_dir()`); `build_default_entries()` devuelve `SERVICES + VISION_SERVICE + comfyui_entry()`; `get_status()` expone `"available"` para que el frontend pueda mostrar el estado de instalación.
- **`vision_orchestrator.py`** (nuevo, 156 líneas): clase `VisionOrchestrator(registry=None)` sobre el registro global. API: `activate_vision(timeout=None)` / `activate_image(timeout=None)` (liberan `qwen-rapido` si está activo, arrancan el servicio y sondeo `state_of()` hasta `running` con `_POLL_INTERVAL=0.4`; `ServiceError` si el servicio no existe, `available=False`, entra en `error` o agota `timeout` — por defecto `VISION_STARTUP_TIMEOUT`); `restore(relaunch_rapido=True)` (detiene `comfyui` y `vision` — parados no son error — y relanza `qwen-rapido` best-effort); idempotente con `threading.RLock`. Solo stdlib; no lanza procesos por su cuenta.
- **`main.py`**: `--check` valida los 3 modelos de visión/imagen (`[FAIL]` si faltan), informa con `[INFO]` si ComfyUI no está instalado (no es fallo), y smoke tests de `build_default_entries()` (debe contener `qwen4-orquestador`, `qwen-rapido`, `vision`, `comfyui`) y del import de `VisionOrchestrator`. El assert de nombres de `ServiceManager` sigue pasando porque recibe solo `SERVICES`.
- **Supuestos**: `D:\Repositorios\proyecto-ia\ComfyUI` no existe aún → la entrada `comfyui` se registra con `available=False` y `--check` lo informa sin fallar (instalar ComfyUI queda fuera del alcance, por instrucción). Los tres modelos `.gguf`/`.safetensors` sí existen en `D:\IA\modelos`.
- **Verificación**: `py_compile` de `config.py`, `service_registry.py`, `vision_orchestrator.py` y `main.py` OK; `main.py --check` → "RESULTADO: TODO CORRECTO" (puertos 8080/8081 ocupados por instancias en ejecución → `[INFO]`, esperado); script de pruebas con mocks (`MockRegistry`) en `%TEMP%\opencode`: 9/9 OK (`activate_vision`, idempotencia, servicio no disponible, estado `error`, timeout, `restore`, `restore` silencioso ante fallos, servicio inexistente, entradas reales: puerto 8082 + `--mmproj` en `vision`, `comfyui` `available=False`).
- **Pendiente (10b/10c)**: endpoints de visión en `console_window.py` (`/api/vision/*` cableando el orquestador en hilo de trabajo) y frontend (botones/pestaña de visión e imagen). No tocaron `services.py`, `console_window.py` ni `web/js`.

## Cambio 2026-12-16 — Endpoints de visión en la consola (apartado 10b)

**Objetivo:** exponer en la consola IA los tres endpoints HTTP que cablean `VisionOrchestrator` (`GET /api/vision/status`, `POST /api/vision/activate`, `POST /api/vision/restore`) reutilizando el guard de token fail-closed existente, sin bloquear el hilo del servidor HTTP. Solo backend: el frontend (10c) queda pendiente.

- **`console_window.py`** (único archivo tocado):
  - Constante `_VISION_SERVICE_IDS = frozenset({SERVICE_RAPIDO, SERVICE_VISION, SERVICE_COMFYUI})` junto a `_LOOPBACK_ADDRS`.
  - Property `_vision` en `_ServicesAPIHandler`: construye el `VisionOrchestrator` perezosamente y lo cachea en `self.server._vision_orchestrator` (compartido entre handlers del mismo `_FrontendServer`, ya que el orquestador es idempotente con `RLock`).
  - `do_GET` despacha `/api/vision/status` → JSON `{ok:true, services:[{id, name, state, available, …}]}` solo con las 3 entradas de visión (proyección de `registry.get_status()`), 404 JSON para rutas desconocidas bajo `/api/vision/`.
  - `do_POST` despacha `/api/vision/activate` (cuerpo opcional `{"kind": "vision"|"image"}`; ausente/`"vision"` → `activate_vision()`, `"image"` → `activate_image()`, otro valor → 400) y `/api/vision/restore`. Ambas arrancan en un `threading.Thread(daemon=True)` para no bloquear la respuesta: el arranque asíncrono devuelve 200 con `state:"starting"` (el sondeo del orquestador puede tardar hasta `VISION_STARTUP_TIMEOUT=120` s); si el servicio destino existe pero `available=False` (p. ej. ComfyUI sin instalar) devuelve 503 directo, sin mapearlo por `_service_error` (que lo convertiría en 409).
  - JSON corrupto o no-objeto → 400; `ServiceError` → mapeo existente (404/409/500). Todo bajo el guard `_authorized()` (loopback exento, 401 desde IP remota sin token).
- **Supuestos**: la activación es idempotente por diseño del orquestador (si ya hay un hilo arrancando, el segundo `activate_*` también devuelve 200 `starting`/`running`); las respuestas de arranque son 200 (no 202) para simplificar el frontend 10c.
- **Verificación**: `py_compile` de `console_window.py` OK; `main.py --check` → "RESULTADO: TODO CORRECTO" (incluye `[INFO] ComfyUI no instalado`); smoke test sin GUI con `FakeRegistry` en `%TEMP%\opencode` (servidor ligado a `0.0.0.0` con token, peticiones `urllib`): **10/10 OK** — 401 sin token desde IP LAN; `GET status` 200 con las 3 entradas; 400 JSON roto; 400 kind inválido; 503 image con `available=False`; 200 idempotente con servicio `running`; 200 `starting` con servicio `STARTING`; 200 `starting` + arranque en hilo (el hilo lanza `vision` y para `qwen-rapido`, y el estado se refleja en el siguiente `GET status`); 200 `restore` con efectos en hilo; 404 ruta `/api/vision/desconocida`. Nota: la consola debe lanzarse con `PYTHONIOENCODING=utf-8` en Windows (consola cp1252).
- **Pendiente (10c)**: frontend (botones/pestaña de visión e imagen en `web/js`). No se ha instalado ComfyUI (fuera de alcance).

## Cambio 2026-12-17 — Arranque de la sesión de mejoras: Fase 0 y diagnóstico de T9 (MAPA)

**Objetivo:** arrancar la nueva sesión de mejoras (9 apartados), cerrar la Fase 0 (mapa de referencia del repositorio) y diagnosticar el reporte "API Key Required" en la vista MAPA.

- **Inicio de sesión de mejoras — 9 apartados**: calendario+IA; modo ciber orquestador con LoRA; visión/generación de imágenes SmolVLM2 + SD1.5; timestamps de mensajes; autoenvío de voz; subagentes; Tailscale; Gemini; y mapa (T9).
- **Fase 0 completada — `REPO_MAP.md` (nuevo)**: mapa de referencia del repositorio para no re-analizarlo en cada sesión: árbol de directorios y resumen de cada módulo (`main.py`, `config.py`, `service_registry.py`, `vision_orchestrator.py`, `ai_console/`, `web/`, `docs/`, build/dist…), actualizado tras el análisis del 2026-12-17.
- **T9 (MAPA) diagnosticado — "API Key Required" no existe en el proyecto**: búsqueda exhaustiva (código fuente, `git log --all -S`, bytes del exe `dist_v2\JarvisPro_v2.exe`, `.venv` y `docs\`) → 0 coincidencias. La vista MAPA ya es 100 % sin API keys: Leaflet 1.9.4 vendorizado + tiles CARTO dark (`dark_all`, subdominios `abcd`) + Nominatim (búsqueda) + OSRM (ruteo), todos endpoints públicos y gratuitos. El único origen real de mensajes de clave es la vista GEMINI ("SIN CONFIGURAR · define GEMINI_API_KEY o instala la CLI de Gemini") y un aviso de llama.cpp en `logs\qwen-rapido.log`, ajenos al mapa.
- **Fix defensivo — `web/js/map.js`**: nuevo contador `tileErrors` y listeners en la capa de tiles: `tileerror` muestra una sola vez en `#map-status` "Sin conexión con los servidores de tiles (CARTO) · revisa la red" (`.is-err` vía `setStatus(msg, true)`); `tileload` resetea el contador. Cambio mínimo, sin tocar HTML/CSS/Python; el mensaje no menciona keys porque el problema es de red, no de autenticación.
- **Hallazgo — exe obsoleto**: `build_v2\JarvisPro_v2\Analysis-00.toc` muestra que `dist_v2\JarvisPro_v2.exe` solo empaqueta `theme.css`, `index.html`, `app.js` y `voice_hooks.js`; no incluye `map.js`, `services.js`, `gemini.js`, `calendar.js` ni `vendor/leaflet` (ni siquiera tiene la pestaña MAPA). `JarvisPro_v2.spec` ya incluye todo `web/` en `datas`, así que basta recompilar con `build_exe.ps1` — **pendiente de recompilación al final de la sesión**.
- **Verificación**: `node --check` de `map.js` OK; `.venv\Scripts\python.exe src\jarvis_pro\main.py --check` → exit 0, "RESULTADO: TODO CORRECTO" (orquestador y rápido con puertos 8080/8081 ocupados → `[INFO]`, esperado; modelos de visión/imagen y ComfyUI presentes). Pendiente prueba manual: abrir MAPA con el exe recompilado y comprobar carga de tiles y el aviso de red cuando no hay conexión.

## Cambio 2026-12-17 — T8 Gemini: soporte .env añadido

**Objetivo:** permitir configurar `GEMINI_API_KEY` (y el resto de claves opcionales) de forma persistente mediante un archivo `.env` en la raíz del repo, además de la variable de entorno del sistema, sin añadir dependencias.

- **`config.py`**: nuevo loader minimalista `_load_dotenv(path=DOTENV_PATH)` ejecutado al inicio de la lectura de configuración (antes de leer `JARVIS_CONSOLE_*`, `GEMINI_API_KEY`, `JARVIS_CYBER_MODE`, `JARVIS_COMFYUI_DIR`). Lee `D:\Repositorios\proyecto-ia\.env` línea a línea (UTF-8 con BOM tolerante, `errors="ignore"`): ignora vacías y comentarios `#`, acepta `KEY=VAL` y `KEY="VAL"` (también comillas simples), y carga en `os.environ` **solo** claves no definidas todavía → prioridad: entorno real > `.env`. Si el archivo no existe o es ilegible, se ignora silenciosamente (comportamiento idéntico al anterior). expone `DOTENV_PATH` y `_REPO_ROOT` para trazabilidad.
- **`.gitignore`**: añadida la entrada `.env` (bloque "Secretos locales").
- **`.env.example`** (nuevo): plantilla con `GEMINI_API_KEY=` y comentadas las claves opcionales conocidas (`JARVIS_CONSOLE_HOST/PORT/TOKEN`, `JARVIS_CYBER_MODE`, `JARVIS_COMFYUI_DIR`), con instrucciones de copia y recordatorio de que el `.env` real no se sube.
- **`gemini_bridge.py`**: el mensaje 503 pasa a "Gemini no configurado: define GEMINI_API_KEY (variable de entorno o archivo .env en la raíz del repo) o instala la CLI de Gemini".
- **`web/js/gemini.js`**: los dos mensajes de "sin configurar" (estado `SIN CONFIGURAR · …` y el atajo local del burbuja de error) reflejan ahora las dos opciones (variable de entorno o `.env`).
- **Verificación**: `py_compile` de `config.py` y `gemini_bridge.py` OK; `node --check gemini.js` OK; prueba con `.env` temporal (`GEMINI_API_KEY=falsa-123`, `JARVIS_CONSOLE_TOKEN="abc 456"`, comentario y línea sin `=`) → `config.GEMINI_API_KEY == 'falsa-123'` y con `JARVIS_CONSOLE_TOKEN=REAL` en el entorno real la prioridad es del entorno (`'REAL'`, el `.env` no pisa); sin `.env` → `GEMINI_API_KEY == ''` (comportamiento anterior intacto). `.env` de prueba borrado tras la prueba. `main.py --check` → exit 0, "RESULTADO: TODO CORRECTO".
- **Pendiente**: prueba manual con una `GEMINI_API_KEY` real desde `.env`; la recompilación del exe (`build_exe.ps1`) sigue pendiente al final de la sesión.

## Cambio 2026-12-17 — T4: hora (HH:MM) junto a cada mensaje del chat

**Objetivo:** mostrar la hora de cada mensaje (usuario y asistente) bajo el texto de su burbuja en el chat de la Consola IA, con estética HUD discreta (mono pequeña, `--text-dim`) y sin rediseñar nada más.

- **`web/js/app.js`** — tres helpers nuevos junto a `addBubble`: `extractMessageTime(info)` (extrae el tiempo persistido de `info.time` del historial de OpenCode: epoch ms en número u objeto `{created, completed}`; `null` si no hay), `formatClock(ms)` (epoch ms → `"HH:MM"` 24 h con cero a la izquierda; sin ms usa la hora actual) y `attachBubbleTime(b, ms)` (añade `<span class="bubble-time">` al final de la burbuja; idempotente). `assistantBubble(messageId)` acepta ahora un segundo parámetro opcional `timeMs`.
- **Puntos de llamada**: turno nuevo (`sendPrompt`) → hora del cliente; `loadHistory` (usuario y asistente) → `extractMessageTime(info)` con fallback automático a la hora del cliente si el historial no trae tiempo; SSE en vivo (`message.part.delta`, `message.part.updated`) → hora del cliente al crear la burbuja (no hay tiempo persistido disponible en esos eventos). Las burbujas de sistema/error/detenida quedan fuera del cambio, como estaba planificado.
- **Compatibilidad con markdown**: `applyMarkdown`/`queueMarkdownRender` solo tocan `b.textEl`, y la hora es un span hermano → el re-render del streaming no borra la hora. `voice_hooks.js` consulta `#chat-log .bubble-assistant .bubble-text` → sin impacto.
- **`web/css/theme.css`** — nueva regla `.bubble-time` tras `.bubble-assistant`: `display:block; margin-top:4px; font-family:var(--mono); font-size:10px; line-height:1; color:var(--text-dim); text-align:right`. No toca el layout de burbujas ni el modo móvil.
- **Verificación**: `node --check` de `app.js` OK; `.venv\Scripts\python.exe src\jarvis_pro\main.py --check` → exit 0, "RESULTADO: TODO CORRECTO". Pendiente prueba manual: abrir la Consola IA y comprobar la hora en mensajes nuevos, tras cambiar de sesión (historial) y durante el streaming.
- **Supuesto**: el historial de OpenCode puede no incluir `info.time` en todas las versiones; en ese caso se muestra la hora del cliente al repoblar (decisión tomada: nunca omitir la hora para no dejar burbujas sin timestamp).

## Cambio 2026-12-17 — Autoenvío de voz: el dictado se envía solo al detectar el silencio

**Objetivo:** en la Consola IA, cuando el STT devuelve la transcripción (fin de dictado = retorno de `stt_listen(STT_TIMEOUT_S)`, la detección de silencio la hace el backend), insertarla en el compositor y enviarla automáticamente reutilizando `sendPrompt()` de `app.js`, con un interruptor "AUTOENVÍO" persistido como escape hatch y sin envíos vacíos. Solo frontend: `voice.py`, `console_window.py` y `app.js` sin tocar.

- **`web/js/voice_hooks.js`**:
  - Nueva constante `LS_AUTOSEND_KEY = "jarvis.voice_auto_send"` y estado `autoSend = true` (activo por defecto), con `loadAutoSendPreference()` / `persistAutoSendPreference(enabled)` sobre `localStorage` (mismo patrón tolerante a bloqueos que `jarvis.tts_enabled`: `try/catch`, valor ausente o ilegible → `true`).
  - Nuevo helper `autoSendCheckbox()` (`$("chk-auto-send")`) y `sendViaComposer()`: despacha `new Event("submit", { bubbles: true, cancelable: true })` sobre `#composer` (el handler de `bindUi()` en `app.js` hace `preventDefault()` y llama a `sendPrompt()`); fallback a `$("btn-send").click()` solo si el composer no existe y el botón no está deshabilitado. Así se reutiliza `sendPrompt()` completo (guard de vacío, de busy y `orchBlocked` conservando el texto) sin exponer nada desde `app.js`.
  - `startListening()` reescrito: si `stt_listen()` devuelve texto vacío/no se escuchó nada → toast "No se escuchó nada; inténtalo de nuevo" y `return` (nunca envío vacío); si hay texto → `insertIntoInput(text)` y, con `autoSend` activo, toast "Dictado enviado" + `sendViaComposer()`; con autoenvío desactivado, toast "Dictado capturado" dejando el texto para revisión manual.
  - `renderMicButton()` actualiza el tooltip; `init()` carga la preferencia, sincroniza `#chk-auto-send.checked` y añade el listener `change` (persiste y muestra toast "Autoenvío de voz activado" / "…desactivado: el texto queda para revisión").
- **`web/index.html`**: dentro de `.composer-actions`, antes del botón `#btn-mic`, nuevo `<label class="auto-send-toggle">` con `<input type="checkbox" id="chk-auto-send" checked>` y `<span>AUTOENVÍO</span>` (tooltip explicativo; `checked` por defecto en el markup, coherente con el default de la preferencia).
- **`web/css/theme.css`**: bloque `.auto-send-toggle` nuevo tras `.mic-btn` (estilo ghost compacto con `--mono`, hover `--glow`, `input { accent-color: var(--accent); cursor: pointer; }`); no afecta a `.mic-btn` ni al layout del compositor.
- **Supuestos**: el fin de dictado es el retorno de `stt_listen(STT_TIMEOUT_S)` (Vosk/sounddevice ya cierra por silencio); `insertIntoInput()` añade el dictado al texto ya escrito y el autoenvío manda el contenido combinado; `app.js` no expone `sendPrompt` (`window.Jarvis` solo tiene `setRingState`), por eso el dispatch de `submit` en vez de una llamada directa.
- **Verificación**: `node --check` de `voice_hooks.js` OK; `.venv\Scripts\python.exe src\jarvis_pro\main.py --check` → exit 0, "RESULTADO: TODO CORRECTO". Sin cambios en Python, por lo que no se tocaron `voice.py`, `console_window.py` ni dependencias.
- **Pendiente**: prueba manual con pywebview — dictado real que se envíe solo al callar el micrófono, toggle AUTOENVÍO persistiendo tras recargar, y caso "no se escuchó nada" sin enviar. La recompilación del exe (`build_exe.ps1`) sigue pendiente al final de la sesión (los 9 apartados de la sesión de mejoras están cerrados salvo subagentes, Tailscale y el propio mapa en frontend).

## Cambio 2026-12-17 — T1a: calendario con backend

**Objetivo:** pasar el calendario de la Consola IA de persistencia local en `localStorage` a un store JSON thread-safe en disco con endpoints REST en la consola, de modo que los eventos sean persistentes y accesibles desde el backend (preparando la integración futura con el orquestador).

- **Nuevo `src\jarvis_pro\ai_console\calendar_store.py`**: store JSON thread-safe en `%APPDATA%\JarvisPro\calendar.json` con operaciones `list`/`add`/`update`/`delete` y errores tipados vía `CalendarError`.
- **`console_window.py`**: endpoints `GET`/`POST /api/calendar/events` y `PUT`/`DELETE /api/calendar/events/<id>`, con la protección de token existente y nuevos `do_PUT`/`do_DELETE` en el handler.
- **`web\js\calendar.js`**: migrado de `localStorage` a la API REST; migración única de eventos legacy (`"jarvis.calendar.events"` → POST uno a uno), espejo offline en `localStorage["jarvis.calendar.mirror"]` con aviso `is-err`; `theme.css` con `#calendar-status.is-err`.
- **Verificación**: `node --check calendar.js` OK; `main.py --check` → exit 0.
- **Pendiente**: integración con el orquestador (la IA aún no puede consultar el calendario porque no existe mecanismo de tools en el repo) y rediseño HUD de la pestaña (T1b).

## Cambio 2026-12-17 — T1b: rediseño HUD pestaña CALENDARIO

**Objetivo:** rediseñar la pestaña calendario de la Consola IA al estilo HUD azul-negro/cian del resto de la interfaz, sustituyendo los hex hardcodeados por variables del tema.

- **`theme.css` (bloque Apartado 8, ≈lín. 1960-2304)**: rediseño completo de la pestaña calendario al estilo HUD azul-negro/cian: `#calendar-main` con esquinas técnicas `::before`/`::after`, `#calendar-head` como barra HUD con filete cian, `#calendar-status` con filete `var(--ok)` (`is-err` ámbar `var(--warn)`), celdas con hover/transición, hoy destacado con `var(--glow)`, día seleccionado con relleno cian y glow, `.cal-dot` cian, panel del día con filas `.cal-event` (hora cian mono, borde izquierdo `var(--accent)`), inputs con focus cian, `#calendar-add` cian. Sin morado; hex hardcodeados sustituidos por variables. No se tocó `index.html` ni `calendar.js`.
- **Verificación**: `main.py --check` exit 0.

## Cambio 2026-12-17 — T2: modo ciberseguridad con LoRA

**Objetivo:** añadir un modo ciberseguridad conmutable sin recompilar que arranca el orquestador con el adaptador LoRA ciber ya existente en disco.

- **Modo NORMAL/CIBER conmutable sin recompilar**: `JARVIS_CYBER_MODE=1` (1/true/yes/on) o flag CLI `--cyber` (pre-parse en `main.py` antes de importar config).
- En modo ciber, el servidor `call-server` del orquestador arranca con `--lora "D:\IA\modelos\Adaptadores\Qwen4-35B-A3B-Cyber-LoRA.gguf"` (LoRA ya existente, no se descarga). Si falta el fichero: aviso por stderr (`config.py`) y continuación en modo normal.
- **`service_registry.py`**: campo `cyber_mode` en `ServiceEntry` derivado de `"--lora" in command`, expuesto en `get_status()`. `services.js`: badge "CIBER" en `buildCard`/`updateCard`.
- `.env.example` ya documentaba `JARVIS_CYBER_MODE`.
- **Verificación**: `py_compile` OK; `--check` y `--cyber --check` exit 0 (comando con `--lora` confirmado).

## Cambio 2026-12-17 — T3d: subagentes de opencode (explorer, file-operator, general, vision-analyst, image-generator)

**Objetivo:** crear 5 subagentes globales de opencode en `C:\Users\ethan\.config\opencode\agents\` con frontmatter restringido al schema permitido y `mode: subagent`, sin tocar los agentes existentes.

- **`explorer.md`**: exploración de solo lectura; `model: llamacpp-sub/qwen-rapido`, `permission: edit: deny, bash: deny`.
- **`file-operator.md`**: operaciones de ficheros; `permission: edit: allow, bash: ask`.
- **`general.md`**: agente genérico; sin `model` ni `permission` (usa los valores por defecto). Sobrescribe deliberadamente al built-in "general".
- **`vision-analyst.md`**: análisis de imágenes; `model: google/gemini-2.0-flash` (requiere autenticación de Google / `GEMINI_API_KEY`, documentado en el cuerpo del agente), `permission: edit: deny, bash: ask`.
- **`image-generator.md`**: generación de imágenes vía ComfyUI (`http://127.0.0.1:8188`, clon en `D:\Repositorios\proyecto-ia\ComfyUI`), estilo HUD azul-negro/cian; `permission: edit: allow, bash: ask`.
- **`opencode.jsonc`**: sin cambios; el proveedor `llamacpp-sub` con el modelo `qwen-rapido` ya existía.
- **Verificación**: los 5 ficheros existen; `opencode.jsonc` válido (`ConvertFrom-Json`); frontmatter comprobado con script node (`FRONTMATTER: TODO OK`, sin campos inválidos ni `prompt:` en frontmatter).
- **Pendiente**: reiniciar opencode para que los agentes surtan efecto.

## Cambio 2026-12-17 — T5a: backend de visión y generación de imágenes

**Objetivo:** exponer visión (SmolVLM2 multimodal, puerto 8082) y generación de imágenes (ComfyUI SD1.5, puerto 8188) como servicios gestionados bajo demanda desde el registro, con fachada HTTP `/api/vision/*` en la Consola IA, sin descargar modelos ni tocar el frontend (T5b).

- **`src\jarvis_pro\vision_orchestrator.py` (nuevo)**: arranque/parada bajo demanda de `vision` (llama-server con `--mmproj`, 8082) y `comfyui` (8188); libera VRAM del rápido tras cada uso; sondea `port_open()` con `_POLL_INTERVAL=0.4` y `VISION_STARTUP_TIMEOUT`.
- **`src\jarvis_pro\ai_console\console_window.py`**: endpoints `/api/vision/status` (snapshot de `qwen-rapido`/`vision`/`comfyui`), `/api/vision/activate` (kind `vision`|`image` → 400 kind inválido, 404 desconocido, 503 no disponible), `/api/vision/restore` (detiene los temporales y relanza `qwen-rapido` best-effort en hilo), `/api/vision/analyze` (`{"image_path": ...}` → `state: "processing"`, 409 si ya hay un análisis en curso), `/api/vision/generate` (salida en `COMFYUI_DIR/output`) y `GET /api/vision/output/<nombre>`; errores tipados vía `GeminiError`/`ServiceError`.
- **`src\jarvis_pro\service_registry.py`**: entradas `vision` y `comfyui` en `build_default_entries()` (ambas `auto_start=False`); campo `image_model` en `ServiceEntry` — data-driven en `entries_from_configs` (`"--mmproj" in command`, mismo patrón que `cyber_mode`) y explícito en `comfyui_entry`; expuesto en `get_status()` junto a `cyber_mode`. Snapshot confirmado: `qwen4-orquestador`/`qwen-rapido` → `image_model=False`; `vision`/`comfyui` → `True`.
- **Verificación**: `py_compile` de `service_registry.py`, `vision_orchestrator.py` y `console_window.py` OK; `main.py --check` exit 0 (`RESULTADO: TODO CORRECTO`, `build_default_entries: ['comfyui', 'qwen-rapido', 'qwen4-orquestador', 'vision']`).
- **Pendiente (T5b)**: frontend — pestaña/servicios en la Consola IA que consuma `/api/vision/*` y muestre el indicador VISIÓN/IMAGEN a partir del nuevo campo `image_model` del snapshot.

## Cambio 2026-12-17 — T5b: frontend de visión (pestaña VISIÓN + badge IMAGEN)
- Objetivo: exponer en la consola web el backend de visión/generación ya existente (/api/vision/*).
- Ficheros: web\js\vision.js (NUEVO, IIFE window.JarvisVision: sondeo de status cada 5 s, activate/restore de SmolVLM2 (:8082) y ComfyUI (:8188), analizar imagen con previsualización y prompt opcional, generar imagen con salida vía /api/vision/output/<nombre>, errores en español con .is-err, reanudación de jobs en curso); web\index.html (#tab-vision, sección #vision-view con 3 paneles, <script src="js/vision.js"> antes de app.js); web\css\theme.css (bloque "Apartado 10c (T5b) — Vista VISIÓN", 174 líneas al final, variables del tema, sin morado); web\js\services.js (badge "IMAGEN" .svc-badge-img reactivo a svc.image_model en buildCard/updateCard; vista "vision" en currentView/setView con body.view-vision); web\js\app.js (JarvisVision.init() en boot tras JarvisCalendar).
- Contratos consumidos: GET /api/vision/status; POST /api/vision/activate {kind:"vision"|"comfyui"}; POST /api/vision/restore; POST /api/vision/analyze; POST /api/vision/generate {prompt}; GET /api/vision/output/<nombre>.
- Verificación: node --check OK en vision.js, services.js, app.js; .venv\Scripts\python.exe src\jarvis_pro\main.py --check → exit 0.
- Pendiente: prueba manual en navegador (activar servicios, analizar imagen real, generar imagen).

## Cambio 2026-12-17 — T7: acceso móvil por Tailscale

- **Tailscale 1.106.6** instalado vía winget (binario en `C:\Program Files\Tailscale\tailscale.exe`).
- **Guía creada** en `docs\ACCESO_MOVIL.md`: acceso a la consola web desde el móvil sin abrir puertos a internet (login en PC con `tailscale up`, IP tailnet con `tailscale ip -4`, app Tailscale en el móvil, URL `http://100.x.y.z:PUERTO/?token=...`).
- **Verificación de puerto web usada**: `src\jarvis_pro\config.py` — `CONSOLE_PORT` lee `JARVIS_CONSOLE_PORT` (por defecto `0` = efímero; la guía recomienda fijar uno, p. ej. `8765`) e `CONSOLE_HOST` lee `JARVIS_CONSOLE_HOST` (por defecto `127.0.0.1`); token remoto vía `JARVIS_CONSOLE_TOKEN` (header `X-Jarvis-Token` o query `?token=`).
- **Pendiente**: ejecutar `tailscale up` con la cuenta del usuario.

## Cambio 2026-12-17 — Toggle "Modo CIBER" del orquestador en la Consola IA
- **`web\js\services.js`**: switch `.svc-cyber-row` (input oculto accesible + track/thumb) solo en la tarjeta del orquestador (`isOrchestrator`: id `qwen-rapido` o puerto 8080), badge `CIBER` propio en esa tarjeta sincronizado desde `/api/cyber/status` (fuente autoritativa; el badge genérico `svc.cyber_mode` se omite en el orquestador); `loadCyberStatus()` en cada `poll()` de la vista servicios, `toggleCyber()` con estado en vuelo (`cyberBusy`, input deshabilitado), espera de reinicio (`waitForOrchestrator`: 1,5 s × 20 intentos sobre `orchestrator_running`) y nota de estado/error `.svc-cyber-note` (auto-oculta a 4 s en error).
- **`web\css\theme.css`**: bloque "Modo CIBER" al final (~95 líneas): switch con variables del tema (`--accent`, `--accent-soft`, `--glow`, `--panel-2`, `--border`, `--text-dim`, `--err`, `--mono`), estados `:checked`/`:focus-visible`/`:disabled`, sin hex hardcodeados.
- **Contratos consumidos**: `GET /api/cyber/status` (`{ok, cyber, lora, orchestrator_running}`) y `POST /api/cyber/toggle` (`{action:"toggle"}` → `{ok, cyber, restarting}`). Sin cambios en backend.
- **Verificación**: `node --check services.js` OK; llaves de `theme.css` balanceadas (415/415). Pendiente: prueba manual en navegador.

## Cambio 2026-12-17 — Markdown en burbujas del usuario y previsualización en vivo del compositor
- **`web\js\app.js`**: `addBubble(cls, text, asMarkdown)` aplica `renderMarkdown`+`applyMarkdown` cuando se pide (asistente y ahora también usuario); las burbujas `bubble-user` de `loadHistory()` y `sendPrompt()` pasan a `asMarkdown=true`. Nuevo bloque "previsualización markdown compositor": constantes `MD_PREVIEW_LS_KEY`/`MD_PREVIEW_DEBOUNCE_MS`, `mdPreviewEnabled()`, `updateMdPreview()` (renderiza `#md-preview-body` con `md-render`; fallback `textContent` si `renderMarkdown` falla), `queueMdPreview()` (debounce 200 ms) y `toggleMdPreview()` (persiste preferencia en localStorage). `sendPrompt()` limpia el input con `updateMdPreview()`; `resumeFromStop()` restaura el prompt y refresca la vista previa; `bindUi()` sincroniza el botón `#btn-md-preview` (`is-active`+`aria-pressed` desde localStorage) y el listener `input` llama a `autoGrow()`+`queueMdPreview()`.
- **`web\index.html`**: botón `#btn-md-preview` ("MD", `ghost-btn md-toggle`, `aria-pressed="false"`) en `.composer-actions` junto a AUTOENVÍO/MIC; panel `#md-preview.md-preview.hidden` con cabecera "MD PREVIEW" y cuerpo `#md-preview-body.md-render`, dentro de `<form id="composer">` tras las acciones.
- **`web\css\theme.css`**: comentario del bloque markdown actualizado (usuario también lleva `.md-render`); bloque final "Markdown: burbujas usuario + previsualización composer": `code`/`pre` de `.bubble-user .md-render` con `var(--panel)`+`var(--accent-soft)`, `#composer { flex-wrap: wrap; }`, `.md-toggle.is-active` con `--glow`/`--accent`, `.md-preview` (fila completa `flex: 1 0 100%`, `max-height: 220px`, scroll), `.md-preview-head` y `#md-preview-body` (pre-wrap como fallback, normal con `.md-render`). Sin hex hardcodeados.
- **Verificación**: `node --check app.js` OK; llaves de `theme.css` balanceadas. Pendiente: prueba manual en navegador (toggle MD, historial con markdown, reanudación).

---

## Iteración dic-2026-b — Sesión 2026-12-17 (correcciones UI y accesos)

Sesión enfocada en 7 incidencias reportadas por el usuario. Registro actualizado al cerrar cada tarea.

| # | Tarea | Estado | Notas |
|---|-------|--------|-------|
| 1 | Panel CALENDARIO: clic no responde | Completada 2026-12-17 | Fix en web/js/calendar.js: bindEvents() no registraba listener de #tab-calendar; añadido con patrón setView("calendar") igual que map/gemini. Verificación estática (node --check OK); falta confirmación manual del usuario. Detectado además: #tab-vision tiene el mismo bug (sin listener de clic). |
| 2 | Modo CIBER debe ir con el orquestador, no con el modelo rápido | Completada 2026-12-17 | Fix en web/js/services.js: isOrchestrator() matcheaba también "qwen-rapido"; ahora solo "qwen4-orquestador"/puerto 8080. Switch y badge CIBER quedan solo en la tarjeta del orquestador. node --check OK; falta confirmación manual del usuario. |
| 3 | Panel de visión: inaccesible | Completada 2026-12-17 | Fix en web/js/vision.js: faltaba listener de clic en #tab-vision; añadido con patrón setView("vision") igual que calendario/mapa/gemini. node --check OK; falta confirmación manual del usuario. |
| 4 | Acceso desde móvil vía Tailscale | Completada 2026-12-17 (config) | Creado .env con JARVIS_CONSOLE_HOST=0.0.0.0, PORT=8765 y TOKEN aleatorio; config.py ya carga .env automáticamente; Tailscale activo (PC 100.83.113.127, iPhone en tailnet). Falta paso manual del usuario: reiniciar Jarvis Pro, permitir firewall (red privada) y abrir en el móvil http://100.83.113.127:8765/?token=<token del .env>. |
| 5 | Consola Gemini muestra "SIN CONFIGURAR · define GEMINI_API_KEY o instala la CLI" | Completada 2026-12-18 · GEMINI_API_KEY añadida por el usuario al .env; el 404 inicial se debió a que Google retiró gemini-2.5-flash para usuarios nuevos. Fix en src/jarvis_pro/config.py:128: GEMINI_MODEL → 'gemini-3.5-flash-lite' (verificado 200 OK con prueba real). Pendiente opcional: los nodos Gemini de ComfyUI (comfy_api_nodes/nodes_gemini.py) y el agente vision-analyst.md aún referencian modelos retirados. | |
| 6 | Vista de Mapa pide API Key pese a diseño sin API keys (gratis/ligero) | Verificada 2026-12-17 | No requiere fix: el mapa ya usa Leaflet 1.9.4 vendorizado + tiles CARTO/Nominatim/OSRM sin API key; la cadena 'API Key Required' no existe en el código (diagnóstico previo en PROGRESO.md línea ~368). Si el usuario sigue viéndola, es caché del navegador o build obsoleto. |
| 7 | Imágenes generadas con ComfyUI no se muestran en la consola | Completada 2026-12-17 | Fix en web/js/vision.js: los pollers (L259, L349) cortaban con result:null durante 'processing' (guard `!== undefined` → ahora `!= null` + check de estado done/error); además showGenerated (L337) adjunta ?token= a la URL de /api/vision/output/... para acceso remoto (el backend ya acepta query token en _authorized(), console_window.py L513-516). node --check OK. |

Nota: se creó REPO_MAP.md (versión inicial) para no re-analizar el repo completo en futuras sesiones.

## Cambio 2026-12-18 — Diagnóstico: acceso remoto (Tailscale) falla al crear sesión

**Objetivo:** diagnosticar por qué desde el móvil (vía Tailscale) la Consola IA no puede crear la sesión de OpenCode, y dejar fijado el plan de fix.

- **Síntoma:** desde el móvil vía Tailscale (`http://100.83.113.127:8765/?token=…` y `https://ethan.tail4b5acf.ts.net/?token=…`) al chatear aparece `"No se pudo crear la sesión en OpenCode (Failed to fetch)"`; en cambio, encender/apagar modelos remotamente sí funciona.
- **Causa raíz:** el frontend (`web/js/app.js`, función `getBase()`) habla directo con OpenCode usando la URL absoluta del meta `opencode-base` (`__OPENCODE_BASE__` → `http://127.0.0.1:{puerto}`); desde el móvil `127.0.0.1` es el propio móvil, así que `POST /session`, `/session/{id}/prompt_async` y el EventSource fallan. Los `/api/*` (estado y encendido/apagado de modelos) sí funcionan porque se sirven desde el servidor HTTP de la consola (mismo origen, puerto 8765).
- **Restricciones detectadas:** cambiar `JARVIS_CONSOLE_HOST` a `100.83.113.127` rompió la consola local (pywebview carga `http://127.0.0.1:{puerto_web}`); además `opencode serve` sigue bind-eado a `127.0.0.1` (decisión de seguridad) y la CSP solo permite `connect-src 'self' __OPENCODE_BASE__`.
- **Plan de fix (en curso):**
  1. Proxy inverso `/opencode/*` en el servidor HTTP de la consola (`console_window.py`) hacia `http://127.0.0.1:{puerto_opencode}`, con streaming SSE y la misma auth por token que `/api/*` (loopback exento).
  2. Frontend con URLs relativas same-origin (`/opencode/…`); actualizar CSP (`connect-src 'self'`) y `getBase()`/`FALLBACK_BASE` en `app.js`.
  3. Mantener `opencode serve` bind-eado a `127.0.0.1`.
  4. Verificar local + remoto y actualizar CHANGELOG/docs.
- **Estado:** diagnóstico completado; **implementado 2026-12-20** (T1-T4, ver abajo).

---

## Cambio 2026-12-20 — Acceso remoto real: proxy inverso, sesión global única y sincronización en tiempo real

**Objetivo:** implementar el plan de fix del diagnóstico 2026-12-18 (T1-T4) para que la Consola IA funcione de forma remota (Tailscale) con una única sesión global sincronizada entre dispositivos.

### T1 — Proxy inverso `/opencode/*` (fix del diagnóstico 2026-12-18)

- `console_window.py` (`_FrontendServer`): `_OPENCODE_PREFIX = "/opencode"`; `/opencode/session` → `/session` (`target = parsed.path[len(_OPENCODE_PREFIX):] or "/"`).
- Reenvío a `http://127.0.0.1:{puerto}` con streaming SSE real (flush por chunk), strip de cabeceras hop-by-hop y de cookies/token del upstream; `_is_opencode_path()` se enruta primero en `do_GET`.
- El upstream se inyecta solo desde Python (`OpenCodeServer.base_url`) → sin SSRF; `opencode serve` sigue bind-eado a `127.0.0.1`.
- Errores: `_service_error()` mapea "Servicio desconocido" → 404, errores de lanzamiento → 500, resto → 409; upstream caído → 502/503; petición chunked → 411 (`_reject_chunked`).

### T2 — Frontend same-origin + CSP endurecida

- `app.js`: `getBase()` = `window.location.origin + "/opencode"`; `opencodeFetch()` con `X-Jarvis-Token` y `credentials: "same-origin"`.
- Sin trazas de `FALLBACK_BASE`/`opencode-base`/`__OPENCODE_BASE__` en `src/jarvis_pro` (grep 2026-12-20: sin matches); solo quedan las metas dinámicas `server-pid` y `context-limit`.
- CSP en `web/index.html:6`: `default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: https://*.basemaps.cartocdn.com; connect-src 'self' https://api.open-meteo.com https://nominatim.openstreetmap.org https://router.project-osrm.org`.

### T3 — Sesión global única (store + manager)

- `session_store.py` (180 líneas): store persistente en `%APPDATA%\JarvisPro\active_session.json` (`config.ACTIVE_SESSION_PATH`); escritura atómica (mkstemp + `os.replace` tras `flush`/`os.fsync`); esquema inválido → cuarentena a `<nombre>.corrupt.<timestamp>`; caché protegida con `RLock`.
- `session_manager.py` (308 líneas): `SSE_HEARTBEAT_S = 20.0`, `_SUBSCRIBER_MAXSIZE = 16`; `create_session()` idempotente (`secrets.token_hex(16)`, `revision: 1`; fallo de persistencia → 500); `activate_session(session_id, expected_revision=None)` con control optimista (`SessionConflictError` → 409); `stream_events` emite `session.active.changed` + heartbeat y hace `unsubscribe` en `finally`; `get_default_manager()` con doble comprobación bajo `_DEFAULT_MANAGER_LOCK`.

### T4 — Endpoints de sesión, gate 409 y sincronización en tiempo real

- Endpoints: `GET /api/session/state` (500 "Error interno al leer la sesión global."), `POST /api/session/new` (idempotente), `PUT /api/session/active` (cuerpo inválido → 400; conflicto → 409 `{"ok": False, "error": "session_conflict", ...}`), `GET /api/session/events` (SSE).
- Gate de prompts (`_session_gate_denied()` + `_SESSION_PROMPT_RE`): solo `POST/PUT/PATCH/DELETE` de prompt (`/session/<id>/prompt`, `/prompt_async`); fail-open si no hay sesión activa o la lectura falla. Se aplica en `_proxy()` tras la auth y antes del relay.
- `app.js`: guard anti-stale `sessionGeneration`, `syncSessionSelector()`, `clearActiveSession()` ("Sin sesión activa. Pulsa NUEVA SESIÓN para empezar."), `adoptGlobalSession()`/`applyGlobalSessionState()`, `loadSessionState()` nunca auto-crea sesión, reconexión SSE con backoff exponencial (1 s → 30 s, aviso único), `handleEvent` procesa `message.part.delta`.

**Verificación** (automática, 2026-12-20):
- `py_compile` OK en los 4 módulos; `node --check web/js/app.js` OK.
- `python main.py --check` → `RESULTADO: TODO CORRECTO` (exit 0); `git diff --check` limpio.
- Revisión línea a línea del código sin hallazgos.

**Pendiente:** validación manual multi-dispositivo por Tailscale; commit de los cambios.
