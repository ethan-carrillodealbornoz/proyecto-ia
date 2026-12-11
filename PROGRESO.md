# PROGRESO — Jarvis Pro · Consola IA embebida (OpenCode)

Documento de progreso del desarrollo. Fecha: 2026-12-08.

---

## Fase 0 – Análisis

- **Stack**: Python 3.14 + tkinter. Aplicación "Jarvis Pro" (`src/jarvis_pro/`), panel de
  control local para servidores llama.cpp con HUD futurista.
- **Situación inicial de OpenCode**: se lanzaba como proceso externo con
  `OPENCODE_COMMAND = ("cmd.exe", "/k", "opencode")` definido en `config.py`, a través de
  `ai_launcher.open_ai()` (Popen con consola nueva, `CREATE_NEW_CONSOLE`). El botón
  "ABRIR IA" en `ui/window.py` invocaba esa función.
- **Build system**: inexistente previamente (sin `pyproject.toml` ni empaquetado).

## Fase 1 – Investigación

- **API de tokens/contexto de OpenCode**: no se documenta una API estable de
  tokens/contexto en la TUI de OpenCode. Se investigó sin encontrar un endpoint confirmado.
- **Decisión de diseño del panel de contexto**:
  - **Modo ESTIMADO (por defecto)**: heurística sobre el tráfico del PTY
    (bytes/4 como estimación de tokens, con decaimiento temporal configurable).
    Límite configurable vía `OPENCODE_CONTEXT_LIMIT` (por defecto 32768).
  - **Modo API (opcional)**: sondeo periódico a `OPENCODE_API_URL` si se configura
    (URL **sin confirmar** en la documentación de OpenCode; se deja como hook opcional).

## Fase 2 – Implementación

### Nuevo paquete `src/jarvis_pro/ai_console/`

| Fichero | Descripción |
|---|---|
| `__init__.py` | Paquete `ai_console`. |
| `console_window.py` | Ventana de la consola IA con **pywebview + WebView2**: carga el frontend local `web/index.html`, expone la API JS (`send_input`, `send_command`, `resize`, `get_status`, `stop_session`, `restart_session`) y gestiona ciclo de vida/cierre. |
| `pty_bridge.py` | Bridge de terminal con **pywinpty/ConPTY**: spawn de OpenCode (`resolve_argv` convierte `/k` → `/c`), lectura asíncrona con flush periódico, `setwinsize`, `is_alive()` y parada limpia. |
| `context_tracker.py` | Tracker de contexto: modo ESTIMADO por defecto (suma `len(data)/4` con decaimiento) y modo API opcional por sondeo. |
| `web/index.html` | Frontend local (CSP `default-src 'self'`, sin CDN). |
| `web/css/theme.css` | Estilos futuristas. |
| `web/js/app.js` | Lógica del frontend: terminal xterm.js, addon-fit, HUD, log de actividad, polling de estado. |
| `web/js/voice_hooks.js` | Hooks de voz **comentados / no-op** (`window.VoiceHooks.setRingState()`): reservados para integración futura de voz. |
| `web/vendor/` | Assets **localizados** (sin CDN): `xterm.js` (5.5.0), `xterm.css`, `addon-fit.js` (0.10.0). |

### UI de la consola

- **Paleta** azul/negro/cian exclusivamente (`--bg #050a14`, `--accent #00b3ff`,
  `--glow #00e5ff`, etc.); tipografía monospace (`Consolas`).
- **Anillo "Cortana"** animado en canvas con estados `idle` / `thinking` / `responding`.
- **Panel de contexto** (barra de uso, modo ESTIMADO/API, límite).
- **Estado de sesión**: PID, uptime, botones DETENER / REINICIAR.
- **Log de actividad** y **accesos rápidos**: `/models`, `/help`, `clear`, `/new` + input libre.

### Integración en la app existente

- `ui/window.py`: `_open_ai()` ahora abre la **consola embebida** si
  `AI_CONSOLE_EMBEDDED` y las deps están disponibles; si falta `webview`/`winpty`,
  hace **fallback a la consola cmd clásica** (`ai_launcher.open_ai()`, intacto como
  fallback). Cierre best-effort de la consola en `_on_close()`.
- `config.py`: añade `AI_CONSOLE_EMBEDDED` (True), `AI_CONSOLE_SIZE` ((1280, 800)),
  `OPENCODE_API_URL` (None) y `OPENCODE_CONTEXT_LIMIT` (32768).

### Decisiones técnicas relevantes

- **Fix `isalive()`**: en pywinpty 3.x `isalive` es un **método** →
  `bool(pty.isalive())` (antes se trataba como atributo).
- **Workaround de hilo para `webview.start`**: pywebview 6.2.1 exige hilo llamado
  `"MainThread"` y `winforms.py` llama a `signal.signal()` (que solo funciona en el hilo
  principal real). Solución: `_run_webview_loop()` renombra el hilo daemon a
  `"MainThread"` y envuelve `signal.signal` con un wrapper `try/except ValueError`
  temporal (restaurado en `finally`). WinForms crea su propio hilo STA para el message
  loop, por lo que el hilo llamador no necesita ser STA.
- **Assets vendorizados** localmente en `web/vendor/` (sin CDN, apto para empaquetado
  offline y CSP estricta).
- **Hooks de voz** comentados / no-op: la integración de voz queda preparada pero no
  implementada.

## Entorno y pruebas

- **`.venv` local** (`D:\Repositorios\proyecto-ia\.venv`) con:
  - `pywebview 6.2.1`
  - `pywinpty 3.1.2`
  - `pyinstaller 6.22.3`
  - `pyinstaller-hooks-contrib 2026.11`
  - `bottle 0.13.5`
- **Pruebas ejecradas**:
  - `py_compile` de todos los módulos → **OK**.
  - `python src/jarvis_pro/main.py --check` → **RESULTADO: TODO CORRECTO**.
  - Smoke test del paquete `ai_console` (10 checks: imports, `resolve_argv`, bridge,
    contexto, ventana) → **10/10 OK**.
  - Prueba GUI de la consola embebida (abrir, mantener 6 s, cerrar, callback, parada del
    bridge) → **6/6 OK**.
  - Arranque real de `main.py` (GUI viva 12 s, stdout/stderr limpios) → **OK**.
  - Integración `JarvisWindow → Abrir IA → consola embebida → cierre` →
    **4/4 OK, `RESULTADO: TODO OK`**.
- **Cómo probar**:
  ```
  D:\Repositorios\proyecto-ia\.venv\Scripts\python.exe src\jarvis_pro\main.py
  ```
  y pulsar el botón **ABRIR IA**.

## Fase 3 – HECHA: empaquetado con PyInstaller

- **Build** (desde `D:\Repositorios\proyecto-ia`, usa el `.venv` local):
  ```
  .\build_exe.ps1              # build final --onefile --windowed
  .\build_exe.ps1 -Console    # build de depuración con consola adjunta (--check visible)
  ```
  El script genera `JarvisPro.spec` y añade: el frontend `web/` como
  `jarvis_pro\ai_console\web` (`--add-data`, lo resuelve `_resolve_web_dir()` vía
  `sys._MEIPASS`), los binarios nativos de pywinpty (`_winpty.pyd`, `conpty.dll`,
  `winpty.dll`) y los agentes `winpty-agent.exe` / `OpenConsole.exe` en `winpty/`
  (`--collect-binaries` + `--add-binary`).
- **Resultado**: `dist\JarvisPro.exe` (**~19,2 MB**), onefile + windowed,
  PyInstaller 6.22.3.
- **Verificación de arranque real** (2026-12-08): lanzado con `Start-Process`; tras
  12 s seguían vivos el bootloader (PID 18240) y la app (PID 11272, ventana
  «Jarvis Pro v1.0.0 - Panel de control local»). Cierre limpio con
  `CloseMainWindow()` → **0 procesos JarvisPro.exe restantes**. Sin crash al arrancar.
- **Assets web empaquetados (confirmado)**: `pyi-archive_viewer -l -b` sobre el exe
  lista `jarvis_pro\ai_console\web\index.html`, `css\theme.css`, `js\app.js`,
  `js\voice_hooks.js` y el vendor de xterm completo (`vendor\xterm.js`,
  `vendor\xterm.css`, `vendor\addon-fit.js`).
- **Limitaciones reales del modo onefile**:
  - Arranque **más lento** que el modo carpeta: el exe se descomprime a
    `%TEMP%\_MEIxxxx` en cada ejecución.
  - Posible **aviso de SmartScreen/antivirus** al no estar el exe firmado.
  - Requiere **WebView2 runtime** instalado y **OpenCode en el PATH** del usuario
    (mismos requisitos que la ejecución desde el `.venv`).
  - Nota: el workaround de hilo (`_run_webview_loop`) y el vendor de assets son
    compatibles con onefile (no se usa subproceso externo).

## Limitaciones

- **Contexto ESTIMADO** salvo que se configure `OPENCODE_API_URL` (API de OpenCode sin
  confirmar).
- **Renderizado TUI/ConPTY** verificado solo con pruebas básicas; **pendiente prueba real
  con OpenCode** en uso interactivo.
- **Voz solo preparada**: hooks (`voice_hooks.js`, `setRingState`) son no-op; integración
  futura.
- **WebView2 requiere el runtime de Edge** (preinstalado en Windows 11).
- **OpenCode debe estar en el PATH** del usuario (instalado vía npm en
  `%APPDATA%\npm`).

## Fase 4 – HECHA (2026-12-09): fix del contador de contexto al 100% al crear la instancia

- **Síntoma**: al abrir la consola IA el anillo del panel derecho marcaba de
  inmediato `100% usado (32768/32768)`.
- **Causa raíz**: `ContextTracker.feed()` contaba `len(data)/4` sobre la salida
  **cruda** del PTY. La TUI de OpenCode vuelca al arrancar un banner grande y
  redibuja pantalla completa con secuencias ANSI (CSI/OSC, cursor, colores):
  miles de bytes que no son texto real, y con `limit=32768` bastaban ~128 KB de
  salida para saturar la estimación. El decaimiento (`DECAY_TAU=120 s`) lo bajaba
  lentamente, pero el arranque parecía siempre "contexto lleno".
- **Cambios**:
  - `src/jarvis_pro/ai_console/context_tracker.py`:
    - Nuevas regex `_ANSI_RE` (CSI, OSC y escapes de dos bytes) y `_CTRL_RE`
      (controles residuales); `feed()` limpia la salida antes de contar, de modo
      que solo se estiman caracteres de texto útil (`texto/4`).
    - Nuevo método público `reset()`: pone la estimación a 0 y notifica a la UI.
    - Docstrings actualizados (ya no es "bytes/4" sino "texto útil/4").
  - `src/jarvis_pro/ai_console/console_window.py`: `_restart_session()` usa
    `tracker.reset()` en vez de tocar atributos privados (`_used`/`_last_update`);
    se retira el import de `time` (ya sin uso).
  - `web/index.html` y `web/js/app.js`: texto de `#context-note` pasa a
    «Modo estimado (texto útil/4, decaimiento 120 s)» (sin cambios de estructura
    ni de IDs).
- **Verificación** (Python 3.14 del `.venv`, headless):
  - Smoke test del tracker: banner ANSI simulado (>2 KB con CSI/OSC/controles) →
    **1,1 %** (antes: saturación); texto útil sigue sumando (~500 tokens por
    2000 chars); `reset()` → 0 % con notificación al callback → **OK**.
  - `py_compile` de `context_tracker.py`, `console_window.py` y `pty_bridge.py`
    → **OK**.
- **Notas**:
  - La TUI redibuja pantalla en cada interacción; parte de ese texto se sigue
    contando (limitación inherente al modo estimado, atenuada por el decaimiento).
    El modo API (`OPENCODE_API_URL`) sigue siendo la vía precisa.
  - Pendiente: rebuild de `dist\JarvisPro.exe` con `build_exe.ps1` para incluir
    este fix en el empaquetado.

## Fase 5 – HECHA (2026-12-09): panel de clima de Madrid en la columna derecha

- **Objetivo**: mostrar el clima actual de Madrid (datos reales) en el panel
  lateral, entre el bloque de contexto y el de actividad.
- **Fuente**: API pública **Open-Meteo** (`https://api.open-meteo.com/v1/forecast`),
  sin API key. Endpoint validado con `Invoke-RestMethod` (respuesta JSON con
  `temperature_2m`, `weather_code`, `wind_speed_10m`, `apparent_temperature` y
  hora local `Europe/Madrid`).
- **Decisión de arquitectura**: fetch **desde el frontend** (no vía Python),
  ampliando la CSP del `index.html`:
  `connect-src 'self'` → `connect-src 'self' https://api.open-meteo.com`.
  Es el cambio mínimo: no toca IDs ni estructura existente. La página se carga
  con `file://` (origen `null`) y Open-Meteo responde
  `Access-Control-Allow-Origin: *`, por lo que CORS no bloquea en WebView2;
  solo hacía falta la CSP.
- **Cambios**:
  - `web/index.html`: CSP ampliada + nuevo bloque `#weather-panel` (icono,
    temperatura, descripción, viento/sensación y nota de actualización) entre
    `#context-panel` y `#activity-panel`.
  - `web/css/theme.css`: estilos del panel de clima reutilizando las variables
    del tema (`--glow`, `--text`, `--text-dim`, `--panel`).
  - `web/js/app.js`: módulo de clima dentro del IIFE — `WEATHER_URL`,
    mapa `WMO_CODES` (códigos WMO → icono Unicode + descripción en español),
    `renderWeather()`, `refreshWeather()` con `fetch` y manejo de errores,
    `setInterval` de **10 minutos** lanzado en `boot()` (con guarda contra
    doble arranque). En fallo de red muestra «sin datos · sin conexión»
    (degradación elegante, sin errores ruidosos). Primera actualización
    queda registrada en el log de actividad.
- **Verificación**:
  - Endpoint probado con `Invoke-RestMethod` → JSON correcto (2026-12-09).
  - `node --check js/app.js` → **sintaxis OK**.
  - Pendiente: prueba visual en la ventana real (no lanzada la GUI en esta fase).
- **Notas**:
  - No se introducen dependencias nuevas; iconos Unicode sin assets externos.
  - Si se reinstala/rebuilda el exe con `build_exe.ps1`, los cambios web se
    empaquetan automáticamente (`web/` entra vía `--add-data`).

## Fase 6 – HECHA (2026-12-10): chat nativo core (opción B) — consola IA sobre `OpenCodeServer`

> Numeración: el enunciado de la tarea pedía «Fase 3», pero esa etiqueta ya
> la ocupa «Fase 3 – HECHA: empaquetado con PyInstaller» y el documento
> llega hasta la Fase 5; se apénda como Fase 6 para no duplicar numeración.

- **Objetivo**: la ventana de la consola IA deja de ser una terminal
  xterm/ConPTY y pasa a ser un **chat de burbujas nativo**: el frontend
  reescrito (`web/index.html` + `web/js/app.js`, chat sobre la API
  HTTP/SSE de OpenCode) se sirve contra un servidor embebido
  `opencode serve` gestionado por `OpenCodeServer` (`opencode_server.py`).
- **Reescritura de `console_window.py`** (único fichero de código modificado):
  - Nuevo flujo `open()`: (1) arrancar `OpenCodeServer(cwd=WORK_DIR)` de
    forma **síncrona** (devuelve cuando `GET /session` responde 200; puerto
    libre 4096-4196); si falla, lanza `AIConsoleError` con la cola de stderr
    del servidor → `ui/window.py` hace fallback a la consola clásica;
    (2) **copia temporal** de `web/` (`tempfile.mkdtemp`) sustituyendo el
    placeholder `__OPENCODE_BASE__` de `index.html` por
    `http://127.0.0.1:{puerto}` (cubre a la vez la CSP `connect-src` y la
    meta tag `opencode-base`); (3) `webview.create_window` sobre la copia
    con `file://` y `threading` para `webview.start()` (workaround de hilo
    `_run_webview_loop` intacto).
  - **CSP de la copia**: `connect-src 'self' http://127.0.0.1:{puerto}
    https://api.open-meteo.com` (resto de directivas idénticas al original).
  - **Cierre**: `events.closed` → `server.stop()` (taskkill del árbol) +
    `shutil.rmtree` de la copia temporal + callback `on_closed`. Si falla
    el arranque de la ventana, limpieza inmediata (sin procesos ni carpetas
    huérfanas).
  - **API pública preservada** (`ui/window.py` no cambia): `AIConsoleError`,
    `AIConsoleWindow(on_closed=...)`, `.open()` no bloqueante, `.close()`.
    Se elimina `_JsApi` y el `js_api` de la ventana: el frontend no llama a
    `window.pywebview` (comprobado con grep sobre `web/js/`).
  - `pty_bridge.py` y `context_tracker.py` quedan **sin uso** desde esta
    fase (se conservan en el repo; solo se comentan en el docstring de
    `console_window.py`). `voice_hooks.js` ya existía como stub no-op → no
    se creó nada nuevo.
- **Verificación** (Python 3.14 del `.venv`, headless, sin GUI):
  - `py_compile` de `console_window.py` y `opencode_server.py` → **OK**.
  - `node --check web/js/app.js` → **sintaxis OK**.
  - Smoke test headless (script temporal en `%TEMP%\opencode`, borrado
    después): copia temporal + sustitución de placeholder → **OK**;
    `OpenCodeServer.start()` real (pid, puerto 4096) + `GET /session` →
    **200**; `stop()` → `is_alive()=False` → **3/3 OK**.
  - **Pendiente**: prueba visual de la ventana real (enviar un mensaje al
    chat y ver la respuesta) y rebuild de `dist\JarvisPro.exe` con
    `build_exe.ps1`.
- **Notas**:
  - Sin dependencias nuevas. `ui/window.py` sigue gateando la consola
    embebida con `import winpty` (herencia de la fase anterior); ahora que
    no se usa ConPTY ese gate podría retirarse, pero se deja intacto para
    no tocar ficheros fuera del alcance de la tarea.

## Fase 7 – HECHA (2026-12-10): fix SSE del chat (streaming y respuesta final)

- **Objetivo**: corregir los handlers de eventos SSE de `web/js/app.js`
  que impedían ver el texto del asistente (ni el streaming ni la respuesta
  final). Cambio mínimo y focalizado; sin rediseño.
- **Causa raíz** (diagnosticada contra la API real de OpenCode v1.19.6):
  - `message.part.delta` se leía como `props.part.type/.text`, pero el
    evento real es `{sessionID, messageID, partID, field, delta}` →
    `dpart.type` quedaba `undefined` y el handler salía temprano: el
    streaming nunca se pintaba.
  - `message.part.updated` resolvía el ID desde `props.messageID`
    (inexistente; el evento real es `{sessionID, part, time}` y el ID va en
    `part.messageID`) → caía en `currentAssistantId`, que solo lo fijaba el
    handler muerto de deltas → `if(!uId) return;` descartaba el contenido
    final.
  - `session.idle` casi no se emite en v1.19.6; el fin de turno fiable es
    `session.status` con `properties.status.type === "idle"` (objeto, no
    string).
- **Fix aplicado** (`web/js/app.js`, único fichero modificado):
  - `message.part.delta`: valida `props.sessionID` contra la sesión activa,
    pinta solo `props.field === "text"` acumulando `props.delta`, y usa
    `messageID`/`partID` como clave de burbuja; el primer delta fija
    `currentAssistantId`.
  - `message.part.updated`: resuelve el ID como `part.messageID` →
    `props.messageID` → `currentAssistantId`.
  - Fin de turno: `session.status` (idle) y `session.idle` (legado) llaman a
    `finishTurn()` → `setBusy(false)` + `setRing("idle")` +
    `resyncLastAssistant()`: hace `GET /session/{id}/message`, reconstruye
    el texto del último mensaje assistant desde sus parts `type === "text"`
    y reemplaza/repinta la burbuja si difiere o está vacía (cubre deltas
    perdidos).
  - Estado de sesión: el apagado normal muestra **«LISTO»**; **«DETENIDO»**
    solo si el usuario pulsó DETENER (flag `abortedByUser`, seteado en
    `abortCurrent()` y reseteado en `sendPrompt()`/`createSession()`). El
    estado inicial pasa a «LISTO».
  - Tokens (defensa adicional): flag `contextUpdatedThisTurn`; si
    `message.updated` no trajo tokens, `resyncLastAssistant()` los lee de
    `msg.info.tokens` o `msg.tokens` y llama a `updateContext()` (que ya
    suma `input + cache.read`).
- **Verificación**: `node --check web/js/app.js` → **sintaxis OK**.
  Pendiente: prueba visual en la ventana real (no lanzada la GUI en esta
  fase, por restricción de la tarea).
- **Pendiente (Fase 2 del encargo original)**: anillo visual Cortana —
  `window.Jarvis.setRingState` existe como hook (`voice_hooks.js`) pero el
  canvas `#context-ring` aún no se dibuja; `setRing()` ya lo invoca si se
  implementa. No tocar `index.html` en ese trabajo salvo necesidad.
- **Notas**:
  - Sin dependencias nuevas; sin cambios en `index.html`.
  - No hay ninguna referencia a `te_oigo.txt` en el repo (comprobado con
    grep); nada que reportar sobre ese fichero.

## FASE 2 — Rediseño HUD de la consola web (2026-12-11) — HECHA

- **Objetivo**: rediseñar el HUD de la consola web con layout de 3 columnas
  (rail izquierdo ajustable + chat + panel derecho), disco «Cortana» de
  estado, anillo de contexto en canvas y modal de permisos. Cubre el
  pendiente «Fase 2 del encargo original» (anillo visual Cortana) anotado al
  cierre de la Fase 7.
- **`web/index.html`**:
  - Layout a **3 columnas**; left rail `#left-rail` con `#rail-resize`
    (arrastre), `#rail-core` (núcleo HUD con clases de estado
    `.is-idle`/`.is-thinking`/`.is-stopped`), `#rail-state`,
    `#rail-activity` (lista «Pensando»/subagentes) y `#rail-actions`
    (`#rail-clean`, `#rail-stop`, `#session-list`).
  - Disco Cortana `#cortana-disc` sobre el chat (anillos concéntricos +
    núcleo): **visible desde el inicio pero atenuado/gris**; clases de estado
    `.is-idle`/`.is-thinking`/`.is-responding`/`.is-stopped`.
  - Modal de permisos `#perm-modal` (oculto por defecto, se abre con
    `.is-open`) con `#perm-title`, `#perm-desc` y botones
    `#perm-once`/`#perm-always`/`#perm-reject`.
  - **CSP y meta `opencode-base` intactos** (sin cambios de seguridad).
- **`web/css/theme.css`**:
  - `--rail-w: 220px`; grid de 3 columnas; estilos del rail; discos con
    keyframes `spin`, `spin-rev`, `pulse-soft`, `disc-breathe`,
    `disc-wave`; modal con `.hud-btn-ok`/`.hud-btn-err`; media query
    `<900px` (rail colapsa a 52 px y el panel lateral pasa debajo).
  - Paleta confirmada: `#050a14`/`#0a1220`/`#00b3ff`/`#0066ff`/`#00e5ff`/
    `#cfefff`/`#5d7f99`/`#00ffa3`/`#ffb300`/`#ff5470`; monospace
    `Consolas`; **sin morado y sin CDN**.
- **`web/js/app.js`** (587 → 1091 líneas, **ES5 puro**, sin dependencias
  externas):
  1. **Anillo de contexto** `#context-ring` dibujado en canvas 2D con
     `requestAnimationFrame`; se pausa con `visibilitychange`; sin datos se
     muestra gris / «Sin datos todavía».
  2. **Fix de duplicación de burbujas**: `messageRoles` se registra en
     `message.updated` y se usa como filtro en `message.part.delta` y
     `message.part.updated` → la burbuja «TÚ» aparece una sola vez.
  3. **Cronómetro** `#session-uptime` desde el arranque de sesión.
  4. **Permisos**: `permission.asked` abre el modal; los botones hacen
     `POST /permission/{id}/reply` con `once`/`always`/`reject`;
     `permission.replied` cierra el modal. Extracción **defensiva** del ID
     (`props.id || props.permissionID || props.requestID`).
  5. **Rail**: resize con *clamp* 220–420 px vía `--rail-w`; lista
     «Pensando»/subagentes clicable (detalle en la zona central);
     `#rail-state` de conexión; `#session-list` poblado vía `GET /session`.
  6. **Clases de estado** en `#rail-core`/`#cortana-disc`:
     `sendPrompt` → thinking/responding, `finishTurn` → idle,
     `abort` → stopped.
  7. **API pública** `window.Jarvis = { setRingState: setRing }` para
     `voice_hooks.js`.
  8. `refreshSubagents` con **reprogramación debounce** para que el spinner
     no quede girando.
- **Verificación**:
  - `node --check` sobre `app.js` y `voice_hooks.js` → **OK** (node
    v26.14.0).
  - `py_compile` sobre los `.py` del módulo `ai_console` → **OK** (sin
    cambios en Python en esta fase).
  - Smoke test: `main.py` arranca sin traceback (GUI tkinter «Jarvis Pro
    v1.0.0»). **Nota**: el servidor OpenCode NO arranca con `main.py`; solo
    se lanza al pulsar «ABRIR IA». Con helper externo usando las clases
    reales (`OpenCodeServer` + `_make_temp_frontend` + `_FrontendServer`):
    `OpenCode serve` en `127.0.0.1:4096` (`/session` → 200), frontend
    servido 200 (7367 bytes), `#left-rail`/`#cortana-disc`/`#perm-modal`
    presentes y `__OPENCODE_BASE__` sustituido. Procesos de prueba cerrados
    y puertos liberados.
- **Pendiente**:
  - Validación visual/manual del HUD con la ventana real abierta (arrastre
    del rail, modal de permisos con una petición real de herramienta,
    subagentes en ejecución).
  - Supuesto **no verificado**: nombres de campos del ID en
    `permission.asked` (se usa extracción defensiva
    `props.id || props.permissionID || props.requestID`).
  - El anillo `#context-ring` vive en el panel derecho; el disco Cortana
    central es **decorativo de estado**.
  - Nota de entorno: venv Python 3.14.7 vs sistema 3.12.10 (decidir
    entorno canónico).
  - Fases siguientes: **Fase 3** (rebuild de `dist\JarvisPro.exe` con
    `build_exe.ps1` + smoke test del exe) y **Fase 4** (limpieza de legado:
    `pty_bridge.py`, `context_tracker.py`, vendor xterm, gate winpty en
    `ui/window.py`, `requirements.txt`).
- **Decisiones**:
  - Layout de 3 columnas con rail ajustable (decisión del usuario).
  - Modal centrado con 3 opciones de reply (`once`/`always`/`reject`).
  - El mensaje del usuario se pinta una sola vez (filtro `messageRoles`).
  - Disco visible pero atenuado desde el inicio.
  - JS **ES5 puro** sin dependencias externas (consistente con la CSP
    estricta y el empaquetado offline).

## FASE 4 — Limpieza de código legado (2026-12-11) — HECHA

- **Objetivo**: retirar el código muerto que quedó obsoleto tras la migración
  de la consola IA a chat nativo sobre `OpenCodeServer` (Fases 6 y 7) y el
  rediseño del HUD (FASE 2), dejando el repo sin ficheros, referencias ni
  dependencias muertas.
- **Cambios**:
  - **Eliminados**:
    - `ai_console/pty_bridge.py` y `ai_console/context_tracker.py` (sin uso
      desde la Fase 6: bridge ConPTY y estimación de contexto ya no se usan).
    - `ai_console/web/vendor/` completo: `xterm.js`, `xterm.css` y
      `addon-fit.js` (el frontend ya no usa terminal xterm).
  - `ui/window.py`: retirado el gate `import winpty` de
    `_try_open_embedded_console` (herencia de la Fase 6, ya sin ConPTY).
  - `config.py`: eliminadas las claves muertas `OPENCODE_API_URL` y
    `OPENCODE_CONTEXT_LIMIT`, y el import `Optional` (ya sin uso).
  - `JarvisPro.spec`: fuera las 2 líneas de binarios winpty y la llamada
    `collect_dynamic_libs('winpty')`.
  - Docstrings actualizados en `ai_console/__init__.py`,
    `console_window.py` y `opencode_server.py`.
- **Verificación**:
  - `py_compile` → **OK** en los 12 `.py` de `src/`.
  - Grep sin referencias rotas; queda **1 mención histórica intencionada** en
    el docstring de `console_window.py:3`.
  - Verificación estática: **no hay suite de tests**; deuda técnica
    registrada: falta cobertura de `AIConsoleWindow`/`OpenCodeServer`.
- **API pública**: las firmas de `AIConsoleWindow`, `OpenCodeServer` y
  `window.py` quedan **intactas**; se retiraron las dos claves muertas de
  `config.py`.
- **Pendiente/Notas**: deuda técnica registrada — falta cobertura de tests
  para `AIConsoleWindow`/`OpenCodeServer` (la verificación de esta fase es
  estática).

## FASE 3 — Rebuild del ejecutable v2 (2026-12-11) — HECHA (exe paralelo, instalación original intacta)

- **Objetivo**: construir un exe **nuevo** con el código mejorado en una ruta
  separada, de modo que se pueda volver siempre a la instalación actual si
  algo falla (decisión del usuario).
- **Cambios**:
  - Copia temporal `JarvisPro_v2.spec` (`name='JarvisPro_v2'`, mismas datas
    de `web/`).
  - Build con **PyInstaller del `.venv`**, workpath `build_v2`.
  - Resultado: `dist_v2\JarvisPro_v2.exe` — **18,043,701 bytes**
    (11/12/2026 18:49).
- **Verificación**:
  - **Smoke test**: exe lanzado; tras **>2 min** seguían vivos **4
    procesos**; logs a **0 bytes**; **sin traceback**. Procesos del test
    cerrados después.
  - **Instalación original intacta**: `dist\JarvisPro.exe` — 20,115,857
    bytes (08/12/2026 22:43), **sin cambios**.
- **Pendiente**:
  - Prueba **funcional manual** del exe v2 (ventana real, abrir consola IA).
  - Decidir más adelante si se reemplaza `dist\JarvisPro.exe` por el v2
    cuando se dé por estable.
- **Notas**:
  - El build previo a `dist\` quedó **bloqueado** por dos instancias viejas
    del exe en ejecución (PID 16016/21280); **no se cerraron** (autorización
    limitada a procesos del agente).