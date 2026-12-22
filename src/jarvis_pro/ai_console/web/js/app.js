/* =====================================================================
   Jarvis Pro — Consola IA · lógica de la UI
   Chat nativo conectado al servidor OpenCode local (sesión HTTP + SSE)
   y anillo "Cortana" de contexto en canvas.
   ===================================================================== */

(function () {
  "use strict";

  /* ------------------------------------------------------ acceso remoto */

  // Token de acceso para peticiones same-origin (acceso móvil/Tailscale).
  // Se toma de ?token=... y se recuerda en sessionStorage para que las
  // recargas no pierdan el acceso. Solo se adjunta a peticiones del propio
  // origen (el puente local de console_window.py); a orígenes externos no se
  // les filtra el token. services.js y gemini.js delegan en fetchJson cuando
  // está disponible (ver sus funciones api()).
  window.JarvisAuth = (function () {
    var token = null;
    try {
      token = new URLSearchParams(window.location.search).get("token");
      if (token) {
        sessionStorage.setItem("jarvis_token", token);
      } else {
        token = sessionStorage.getItem("jarvis_token");
      }
    } catch (e) {
      // sessionStorage no disponible: el token queda solo en memoria.
    }

    // Equivalente a api() de services.js/gemini.js (mismo contrato
    // {ok, ...} / {ok:false, error}), con el header X-Jarvis-Token cuando
    // la petición es del mismo origen y hay token.
    function fetchJson(url, opts) {
      opts = opts || {};
      var sameOrigin = new URL(url, window.location.href).origin ===
        window.location.origin;
      if (token && sameOrigin) {
        opts = Object.assign({}, opts, {
          headers: Object.assign({}, opts.headers, { "X-Jarvis-Token": token })
        });
      }
      return fetch(url, opts).then(function (res) {
        return res.json().then(function (data) {
          if (!res.ok || data.ok === false) {
            throw new Error(data.error || ("HTTP " + res.status));
          }
          return data;
        }, function () {
          throw new Error("HTTP " + res.status);
        });
      });
    }

    return {
      token: function () { return token; },
      fetchJson: fetchJson
    };
  })();

  /* ------------------------------------------------------- constantes */

  // Límite de contexto real del modelo: lo inyecta console_window.py desde
  // SERVICES.context (config.py) en la meta <context-limit>. Si la meta
  // falta o conserva el placeholder __CONTEXT_LIMIT__, se usa el valor por
  // defecto del orquestador.
  var CONTEXT_LIMIT = readMetaInt("context-limit", 32768);
  var MAX_LOG_ENTRIES = 200;
  var SCROLL_THRESHOLD = 80;                 // px para "estar al fondo"
  var WEATHER_INTERVAL_MS = 10 * 60 * 1000; // refresco cada 10 minutos
  var RING_CSS = 180;            // lado en px del canvas #context-ring
  var RING_C = 90;               // centro del anillo (RING_CSS / 2)
  var RING_R = 78;               // radio del anillo de contexto
  var RING_LW = 10;              // grosor de línea del anillo
  var RAIL_MIN_W = 220;          // ancho mínimo del rail izquierdo (px)
  var RAIL_MAX_W = 420;          // ancho máximo del rail izquierdo (px)

  // Gate de salud del orquestador: sondeo same-origin al puente local
  // (console_window.py), que a su vez sondea /health de llama-server.
  var ORCH_HEALTH_URL = "/api/orchestrator/health";
  var ORCH_POLL_MS = 3000;       // refresco del sondeo cada 3 s

  // Tarea 4: sesión activa global compartida entre ventanas (pywebview y
  // navegadores vía Tailscale). Endpoints same-origin del backend
  // (console_window.py); nunca URLs absolutas para no cruzar origins.
  var SESSION_STATE_URL = "/api/session/state";
  var SESSION_ACTIVE_URL = "/api/session/active";
  var SESSION_EVENTS_URL = "/api/session/events";
  var SESSION_RECONNECT_MIN_MS = 1000;   // primer reintento del canal SSE
  var SESSION_RECONNECT_MAX_MS = 30000; // techo del backoff exponencial

  /* ------------------------------------------------------------ estado */

  var sessionId = null;
  var busy = false;
  var ringState = "idle";        // idle | thinking | responding | stopped
  var ringCtx = null;            // contexto 2D del canvas #context-ring
  var ringRaf = null;            // id de requestAnimationFrame del anillo
  var ringColors = { accent: "#00b3ff", warn: "#ffb300", border: "#123055" };
  var streamStarted = false;
  var lastSnapshot = { input: 0, output: 0, reasoning: 0, cacheRead: 0, total: 0, percent: 0, exact: true };
  var bubbles = {};              // messageId -> { el, textEl, text }
  var messageRoles = {};        // messageId -> "user" | "assistant" | ...
  var sseWarned = false;
  var sseConnected = false;      // el canal SSE está abierto ahora mismo
  var sseFailed = false;         // hubo un fallo de SSE en el turno/rail actual
  var uptimeTimer = null;        // setInterval del cronómetro de sesión
  var uptimeStart = null;        // Date de inicio de la sesión actual
  var pendingPermission = null;  // { id, title, desc } del permiso abierto
  var railTasks = {};            // clave -> { el, labelEl, spinnerEl, textEl, tokensEl, done }
  var subagentSessions = [];     // sessionIDs de subagentes vistos (task)
  var mainAgentItem = null;      // fila jerárquica del orquestador en #rail-activity
  var subagentTimer = null;      // refresco diferido de subagentes
  var weatherTimer = null;
  var weatherLogged = false;
  var clockTimer = null;          // setInterval del reloj/fecha de la sidebar
  var currentAssistantId = null; // messageId de la burbuja asistente en curso
  var abortedByUser = false;     // el usuario pulsó DETENER en el turno actual
  // Fase 7: detención manual con indicador y reanudación.
  var manualAbortPending = false;  // el usuario pulsó DETENER; falta confirmar por SSE
  var lastUserPrompt = "";         // último prompt enviado (para el botón REANUDAR)
  var stoppedIndicatorEl = null;   // burbuja "generación detenida" en el chat (null si no hay)
  var contextUpdatedThisTurn = false; // message.updated trajo tokens en este turno
  // Estado de la estimación viva del turno (Fase 3.2): base de tokens reales al
  // empezar el turno, caracteres acumulados desde entonces y flags de control.
  var ctxTurnBase = 0;
  var ctxTurnChars = 0;
  var ctxTurnActive = false;      // la estimación ~chars/4 está alimentando el panel
  var ctxExactThisTurn = false;   // métricas reales llegaron durante el turno
  var MD_THROTTLE_MS = 100;      // throttle de re-render markdown durante el streaming
  var mdRenderState = {};        // messageId -> { timer, last } del throttle de markdown
  var agentRegistry = {};        // agentId -> { id, nombre, tipo, prompt, estado, informe, tokens }
  var selectedAgentId = null;    // agentId seleccionado en el rail (inspector abierto)
  var INSPECTOR_THROTTLE_MS = 300; // throttle del repintado en vivo del inspector
  var inspectorThrottleAt = 0;   // timestamp del último repintado en vivo del inspector
  // Fase 3.3: compactación de contexto. El servidor avisa (session.compacted /
  // message.summarized); ctxCompactedThisSession queda reservado para la Fase 4
  // y ctxCompactedLoggedAt deduplica el aviso de ACTIVIDAD (mínimo 5 s entre avisos).
  var CTX_COMPACTED_DEDUP_MS = 5000;
  var ctxCompactedThisSession = false;
  var ctxCompactedLoggedAt = 0;

  // Gate del orquestador (sesión 2026-12-15): el composer queda bloqueado
  // mientras el sondeo no reporte state "operational". Fail-closed: arranca
  // bloqueado hasta el primer sondeo.
  var orchBlocked = true;
  var orchState = null;          // último state visto: operational | loading | down
  var orchTimer = null;          // setInterval del sondeo de salud
  var orchLoggedAt = 0;          // dedupe del aviso de bloqueo en sendPrompt

  // Panel Actividad plegable (apartado 6): la preferencia se persiste en
  // localStorage; si el navegador la bloquea, se ignora sin error.
  var ACTIVITY_LS_KEY = "jarvis.activity.collapsed";

  // Previsualización markdown del compositor (toggle "MD"): la preferencia se
  // persiste en localStorage; si el navegador la bloquea, se ignora sin error.
  var MD_PREVIEW_LS_KEY = "jarvis.composer.mdpreview";
  var MD_PREVIEW_DEBOUNCE_MS = 200;

  // Tarea 4: estado de la sesión global (fuente de verdad: backend).
  var sessionState = null;             // último objeto de estado leído
  var sessionGeneration = 0;          // contador anti-stale de adopciones
  var sessionEs = null;               // EventSource del canal de sesión
  var sessionEventsStarted = false;   // guard anti-duplicado de conexión
  var sessionReconnectAttempts = 0;   // intentos consecutivos de reconexión
  var sessionReconnectTimer = null;   // timer pendiente del backoff
  var sessionBannerEl = null;         // banner "sin sesión" (idempotente)
  var sessionEventsWarned = false;    // log de caída del canal, una vez

  /* ------------------------------------------------------------ helpers */

  function $(id) { return document.getElementById(id); }

  function getBase() {
    return window.location.origin + "/opencode";
  }

  // Única vía hacia la API de OpenCode: ruta same-origin /opencode/* (proxy
  // inverso servido por console_window.py), cookie jarvis_session y header
  // X-Jarvis-Token. No llamar a fetch/getBase directamente para la API.
  function opencodeFetch(path, options) {
    options = options || {};

    var headers = Object.assign(
        {},
        options.headers || {}
    );

    var token = window.JarvisAuth &&
        window.JarvisAuth.token();

    if (token) {
        headers["X-Jarvis-Token"] = token;
    }

    return fetch(getBase() + path, Object.assign(
        {},
        options,
        {
            headers: headers,
            credentials: "same-origin"
        }
    )).then(function (res) {
        // 401 = token caducado/cambiado: recargar una sola vez para que la
        // página revalide credenciales (la cookie jarvis_session ya no vale).
        if (res.status === 401 &&
            !sessionStorage.getItem("jarvis.auth401.reload")) {
            try {
                sessionStorage.setItem("jarvis.auth401.reload", "1");
            } catch (e) { /* sessionStorage no disponible: seguimos sin recarga */ }
            window.location.reload();
        }
        return res;
    });
  }

  // Tarea 4: fetch same-origin para los endpoints /api/session/* con el
  // token de JarvisAuth. URL relativa siempre (nunca absolute) para no
  // cruzar origins en despliegues Tailscale. En 401 fuerza un reload
  // único (mismo patrón que opencodeFetch) para re-autenticar.
  function sessionFetch(path, options) {
    var opts = options || {};
    var headers = Object.assign({}, opts.headers);
    try {
      if (window.JarvisAuth && typeof window.JarvisAuth.token === "function") {
        var token = window.JarvisAuth.token();
        if (token) { headers["X-Jarvis-Token"] = token; }
      }
    } catch (e) { /* sin token: el backend responderá 401 y se recarga */ }
    var init = Object.assign({}, opts, { headers: headers, credentials: "same-origin" });
    return fetch(window.location.origin + path, init).then(function (res) {
      if (res.status === 401) {
        try {
          if (!sessionStorage.getItem("jarvis.auth401.reload")) {
            sessionStorage.setItem("jarvis.auth401.reload", "1");
            window.location.reload();
          }
        } catch (e2) { /* storage no disponible: continuar */ }
      }
      return res;
    });
  }

  // Lee una meta entera positiva; si falta, no es un entero o conserva su
  // placeholder (__...__), devuelve el fallback.
  function readMetaInt(name, fallback) {
    var meta = document.querySelector('meta[name="' + name + '"]');
    var raw = meta ? (meta.getAttribute("content") || "").trim() : "";
    var n = parseInt(raw, 10);
    return (isFinite(n) && n > 0) ? n : fallback;
  }

  function log(message) {
    var list = $("activity-log");
    if (!list) return;
    var li = document.createElement("li");
    var now = new Date();
    var ts = now.toTimeString().slice(0, 8);
    var span = document.createElement("span");
    span.className = "ts";
    span.textContent = "[" + ts + "]";
    li.appendChild(span);
    li.appendChild(document.createTextNode(message));
    list.insertBefore(li, list.firstChild);
    while (list.children.length > MAX_LOG_ENTRIES) {
      list.removeChild(list.lastChild);
    }
  }

  function notify(message) { log(message); }

  /* ---------------------------------------- panel Actividad plegable */

  // Lee la preferencia guardada; devuelve null si no existe (o si
  // localStorage está bloqueado) para aplicar el valor por defecto según
  // el ancho de pantalla en initActivityPanel().
  function readActivityPref() {
    try {
      var raw = window.localStorage.getItem(ACTIVITY_LS_KEY);
      if (raw === "1") { return true; }
      if (raw === "0") { return false; }
    } catch (e) { /* localStorage bloqueado: se ignora */ }
    return null;
  }

  // Aplica el estado plegado al panel #activity-panel (clase .collapsed +
  // caret ▸/▾ del botón #activity-toggle) y persiste la preferencia solo
  // cuando el usuario conmuta a mano (persist = true).
  function setActivityCollapsed(collapsed, persist) {
    var panel = $("activity-panel");
    var caret = $("activity-caret");
    if (panel) { panel.classList.toggle("collapsed", collapsed); }
    if (caret) { caret.textContent = collapsed ? "▸" : "▾"; }
    if (persist) {
      try { window.localStorage.setItem(ACTIVITY_LS_KEY, collapsed ? "1" : "0"); }
      catch (e) { /* localStorage bloqueado: se ignora */ }
    }
  }

  // Estado inicial: preferencia guardada; si no hay, plegado en pantallas
  // <= 768 px (móvil) y desplegado en el resto.
  function initActivityPanel() {
    var pref = readActivityPref();
    if (pref === null) { pref = window.innerWidth <= 768; }
    setActivityCollapsed(pref, false);
  }

  function isPinned() {
    var el = $("chat-log");
    if (!el) return true;
    return el.scrollTop + el.clientHeight >= el.scrollHeight - SCROLL_THRESHOLD;
  }

  function scrollBottom() {
    var el = $("chat-log");
    if (el) { el.scrollTop = el.scrollHeight; }
  }

  /* ------------------------------------------------ burbujas de chat */

  // Crea la burbuja con textContent plano. Las burbujas del asistente y del
  // usuario se re-renderizan después como markdown seguro vía applyMarkdown()
  // (bandera asMarkdown); el resto de roles queda plano.
  function addBubble(cls, text, asMarkdown) {
    var logEl = $("chat-log");
    var div = document.createElement("div");
    div.className = "bubble " + cls;
    var span = document.createElement("span");
    span.className = "bubble-text";
    span.textContent = text || "";
    div.appendChild(span);
    if (logEl) { logEl.appendChild(div); }
    scrollBottom();
    var b = { el: div, textEl: span, text: text || "" };
    if (asMarkdown) { applyMarkdown(b, b.text); }
    return b;
  }

  function addSystemBubble(text) { return addBubble("bubble-system", text); }
  function addErrorBubble(text) { return addBubble("bubble-error", text); }

  /* ------------------------------------------------ timestamps de burbujas */

  // Extrae el tiempo persistido de un mensaje del historial de OpenCode
  // (info.time: epoch ms en número, u objeto { created, completed }).
  // Devuelve null si no hay tiempo disponible.
  function extractMessageTime(info) {
    if (!info || !info.time) return null;
    if (typeof info.time === "number") return info.time;
    if (typeof info.time === "object") return info.time.created || info.time.completed || null;
    return null;
  }

  // Epoch ms -> "HH:MM" (24 h, cero a la izquierda). Sin ms usa la hora actual.
  function formatClock(ms) {
    var d = new Date(ms || Date.now());
    var hh = d.getHours();
    var mm = d.getMinutes();
    return (hh < 10 ? "0" : "") + hh + ":" + (mm < 10 ? "0" : "") + mm;
  }

  // Añade la hora (span .bubble-time) al final de una burbuja ya creada.
  // Idempotente: si la burbuja ya tiene hora, no hace nada.
  function attachBubbleTime(b, ms) {
    if (!b || !b.el || b.el.querySelector(".bubble-time")) return;
    var span = document.createElement("span");
    span.className = "bubble-time";
    span.textContent = formatClock(ms);
    b.el.appendChild(span);
  }

  // Devuelve la burbuja del asistente para `messageId`, creándola si no existe.
  // timeMs opcional: tiempo persistido del mensaje; si falta, hora del cliente.
  function assistantBubble(messageId, timeMs) {
    if (bubbles[messageId]) return bubbles[messageId];
    var b = addBubble("bubble-assistant", "");
    attachBubbleTime(b, timeMs);
    bubbles[messageId] = b;
    messageRoles[messageId] = "assistant";
    return b;
  }

  /* --------------------------------------------------- markdown asistente */

  // Markdown -> HTML seguro. Usa marked + DOMPurify (vendor, ya cargados en
  // index.html). DOMPurify con perfiles por defecto bloquea <script>,
  // atributos on* y URLs javascript:. Devuelve null si faltan las librerías:
  // el llamador cae al comportamiento anterior (textContent plano).
  function renderMarkdown(text) {
    if (!window.marked || !window.DOMPurify) return null;
    try {
      var html = window.marked.parse(text || "", { gfm: true, breaks: true });
      return window.DOMPurify.sanitize(html, { USE_PROFILES: { html: true } });
    } catch (e) {
      return null;
    }
  }

  // Pinta el texto de una burbuja como markdown (o plano si no hay librerías).
  // Lo usan las burbujas del asistente y las del usuario; el resto de roles
  // siguen con textContent puro.
  function applyMarkdown(b, text) {
    var html = renderMarkdown(text);
    if (html === null) {
      b.textEl.classList.remove("md-render");
      b.textEl.textContent = text || "";
    } else {
      b.textEl.classList.add("md-render");
      b.textEl.innerHTML = html;
    }
  }

  /* ------------------------------------- previsualización markdown compositor */

  var mdPreviewTimer = null;

  function mdPreviewEnabled() {
    try {
      return window.localStorage.getItem(MD_PREVIEW_LS_KEY) === "1";
    } catch (e) {
      return false; // localStorage bloqueado: previsualización desactivada
    }
  }

  // Repinta el panel #md-preview desde #chat-input. Solo visible si el toggle
  // "MD" está activo y hay contenido; si marked/purify no están disponibles
  // cae a texto plano (mismo criterio que applyMarkdown).
  function updateMdPreview() {
    var panel = $("md-preview");
    var body = $("md-preview-body");
    var input = $("chat-input");
    if (!panel || !body || !input) { return; }
    var raw = input.value || "";
    if (!mdPreviewEnabled() || !raw.trim()) {
      panel.classList.add("hidden");
      return;
    }
    var html = renderMarkdown(raw);
    if (html === null) {
      body.classList.remove("md-render");
      body.textContent = raw;
    } else {
      body.classList.add("md-render");
      body.innerHTML = html;
    }
    panel.classList.remove("hidden");
  }

  // Debounce (~200ms): evita repintar en cada pulsación de tecla.
  function queueMdPreview() {
    if (mdPreviewTimer) { clearTimeout(mdPreviewTimer); }
    mdPreviewTimer = setTimeout(function () {
      mdPreviewTimer = null;
      updateMdPreview();
    }, MD_PREVIEW_DEBOUNCE_MS);
  }

  // Alterna el toggle "MD": persiste la preferencia y repinta el panel.
  function toggleMdPreview() {
    var next = !mdPreviewEnabled();
    var btn = $("btn-md-preview");
    if (btn) {
      btn.classList.toggle("is-active", next);
      btn.setAttribute("aria-pressed", next ? "true" : "false");
    }
    try {
      window.localStorage.setItem(MD_PREVIEW_LS_KEY, next ? "1" : "0");
    } catch (e) { /* localStorage bloqueado: estado solo de esta sesión */ }
    updateMdPreview();
  }

  // Re-render throttled (~100ms) para el streaming: los deltas llegan muy
  // seguido y repintar innerHTML en cada uno penaliza. El render final del
  // turno usa applyMarkdown directo (resyncLastAssistant / message.part.updated),
  // así que el contenido queda completo al terminar.
  function queueMarkdownRender(messageId) {
    var b = bubbles[messageId];
    if (!b) return;
    var st = mdRenderState[messageId] || (mdRenderState[messageId] = { timer: null, last: 0 });
    if (st.timer) { clearTimeout(st.timer); st.timer = null; }
    var elapsed = Date.now() - st.last;
    if (elapsed >= MD_THROTTLE_MS) {
      st.last = Date.now();
      applyMarkdown(b, b.text);
      return;
    }
    st.timer = setTimeout(function () {
      st.timer = null;
      st.last = Date.now();
      applyMarkdown(b, b.text);
    }, MD_THROTTLE_MS - elapsed);
  }

  /* ------------------------------------------------------- anillo/ring */

  function setRing(state) {
    ringState = state;
    applyHudState(state);
  }

  // Actualiza clases del núcleo del rail y del disco Cortana.
  // #rail-core solo reconoce is-idle / is-thinking / is-stopped en el CSS,
  // por eso "responding" se mapea a "is-thinking" allí; #cortana-disc sí
  // tiene los cuatro estados (is-idle / is-thinking / is-responding / is-stopped).
  function applyHudState(state) {
    var core = $("rail-core");
    var disc = $("cortana-disc");
    if (core) {
      core.className = (state === "responding") ? "is-thinking" : ("is-" + state);
    }
    if (disc) {
      disc.className = "is-" + state;
    }
  }

  // Lee los colores del tema desde las variables CSS de :root.
  function cacheRingColors() {
    var cs = window.getComputedStyle(document.documentElement);
    function pick(name, fallback) {
      var v = cs.getPropertyValue(name);
      return (v && v.trim()) ? v.trim() : fallback;
    }
    ringColors.accent = pick("--accent", "#00b3ff");
    ringColors.warn = pick("--warn", "#ffb300");
    ringColors.border = pick("--border", "#123055");
  }

  function initContextRing() {
    var canvas = $("context-ring");
    if (!canvas || !canvas.getContext) return;
    ringCtx = canvas.getContext("2d");
    if (!ringCtx) return;
    // Escala por devicePixelRatio para que el trazo se vea nítido.
    var dpr = window.devicePixelRatio || 1;
    canvas.width = RING_CSS * dpr;
    canvas.height = RING_CSS * dpr;
    canvas.style.width = RING_CSS + "px";
    canvas.style.height = RING_CSS + "px";
    ringCtx.scale(dpr, dpr);
    cacheRingColors();
    drawContextRing(0);
    startRingLoop();
  }

  function drawContextRing(ts) {
    if (!ringCtx) return;
    var ctx = ringCtx;
    ctx.clearRect(0, 0, RING_CSS, RING_CSS);

    // Pista completa del anillo
    ctx.beginPath();
    ctx.arc(RING_C, RING_C, RING_R, 0, Math.PI * 2);
    ctx.strokeStyle = ringColors.border;
    ctx.lineWidth = RING_LW;
    ctx.stroke();

    // Arco de progreso según el contexto ocupado
    var pct = lastSnapshot.percent || 0;
    if (pct > 0) {
      var draw = Math.min(1, pct);
      var color = (pct >= 0.85) ? ringColors.warn : ringColors.accent;
      var alpha = 1;
      if (ringState === "idle") {
        // Pulso suave ("respiración") cuando el HUD está en reposo
        alpha = 0.75 + 0.25 * (0.5 + 0.5 * Math.sin((ts || 0) / 600));
      }
      ctx.beginPath();
      ctx.arc(RING_C, RING_C, RING_R, -Math.PI / 2, -Math.PI / 2 + draw * Math.PI * 2);
      ctx.strokeStyle = color;
      ctx.globalAlpha = alpha;
      ctx.lineWidth = RING_LW;
      ctx.lineCap = "round";
      ctx.stroke();
      ctx.globalAlpha = 1;
    }
  }

  function ringFrame(ts) {
    drawContextRing(ts);
    ringRaf = window.requestAnimationFrame(ringFrame);
  }

  function startRingLoop() {
    if (ringRaf != null || !ringCtx || document.hidden) return;
    ringRaf = window.requestAnimationFrame(ringFrame);
  }

  function stopRingLoop() {
    if (ringRaf != null) {
      window.cancelAnimationFrame(ringRaf);
      ringRaf = null;
    }
  }

  /* ------------------------------------------------- cronómetro sesión */

  function pad2(n) { return (n < 10 ? "0" : "") + n; }

  function tickUptime() {
    var el = $("session-uptime");
    if (!el || !uptimeStart) return;
    var secs = Math.max(0, Math.floor((Date.now() - uptimeStart) / 1000));
    var h = Math.floor(secs / 3600);
    var m = Math.floor((secs % 3600) / 60);
    var s = secs % 60;
    el.textContent = pad2(h) + ":" + pad2(m) + ":" + pad2(s);
  }

  function startUptime() {
    if (uptimeTimer) { clearInterval(uptimeTimer); uptimeTimer = null; }
    uptimeStart = new Date();
    tickUptime();
    uptimeTimer = setInterval(tickUptime, 1000);
  }

  /* ----------------------------------------------------- reloj y fecha */

  function tickClock() {
    var now = new Date();
    var tEl = $("clock-time");
    var dEl = $("clock-date");
    if (tEl) {
      tEl.textContent = pad2(now.getHours()) + ":" + pad2(now.getMinutes()) + ":" + pad2(now.getSeconds());
    }
    if (dEl) {
      // Fecha en español con mayúscula inicial: "Domingo, 13 de diciembre de 2026"
      var s = now.toLocaleDateString("es-ES", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
      dEl.textContent = s.charAt(0).toUpperCase() + s.slice(1);
    }
  }

  function startClock() {
    if (clockTimer) { clearInterval(clockTimer); clockTimer = null; }
    tickClock();
    clockTimer = setInterval(tickClock, 1000);
  }

  function shortId(id) {
    if (!id) return "";
    return String(id).slice(0, 8);
  }

  /* ------------------------------------------------- modal de permisos */

  // Construye la descripción del permiso con saltos de línea (#perm-desc
  // tiene white-space: pre-wrap, así que \n se renderiza correctamente).
  function buildPermissionDesc(props) {
    var lines = [];
    if (!props) {
      lines.push("Sin detalles adicionales.");
      return lines.join("\n");
    }
    var patterns = props.patterns || props.pattern || props.permission;
    if (patterns) {
      if (Object.prototype.toString.call(patterns) === "[object Array]") {
        lines.push("Patrones: " + patterns.join(", "));
      } else {
        lines.push("Patrones: " + patterns);
      }
    }
    var md = props.metadata || {};
    if (md.command) lines.push("Comando: " + md.command);
    var filePath = md.filePath || md.file_path || md.path;
    if (filePath) lines.push("Ruta: " + filePath);
    if (md.url) lines.push("URL: " + md.url);
    if (!lines.length) lines.push("Sin detalles adicionales.");
    return lines.join("\n");
  }

  function setPermButtonsEnabled(enabled) {
    var ids = ["perm-once", "perm-always", "perm-reject"];
    for (var i = 0; i < ids.length; i++) {
      var btn = $(ids[i]);
      if (btn) btn.disabled = !enabled;
    }
  }

  function openPermissionModal(props) {
    var modal = $("perm-modal");
    if (!modal) return;
    var id = (props && (props.id || props.permissionID || props.requestID)) || null;
    pendingPermission = {
      id: id,
      title: (props && props.title) ? String(props.title) : "PERMISO REQUERIDO",
      desc: buildPermissionDesc(props)
    };
    var titleEl = $("perm-title");
    var descEl = $("perm-desc");
    if (titleEl) titleEl.textContent = pendingPermission.title;
    if (descEl) descEl.textContent = pendingPermission.desc;
    setPermButtonsEnabled(true);
    // El CSS abre el modal con .is-open; el atributo hidden se quita como
    // salvaguarda (ver comentario en index.html).
    modal.hidden = false;
    modal.classList.add("is-open");
    log("Permiso solicitado: " + pendingPermission.title);
  }

  function closePermissionModal() {
    var modal = $("perm-modal");
    pendingPermission = null;
    if (!modal) return;
    modal.classList.remove("is-open");
    modal.hidden = true;
  }

  function replyPermission(reply) {
    if (!pendingPermission || !pendingPermission.id) {
      closePermissionModal();
      return;
    }
    var id = pendingPermission.id;
    setPermButtonsEnabled(false);
    opencodeFetch("/permission/" + encodeURIComponent(id) + "/reply", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reply: reply })
    })
      .then(function (res) {
        if (!res.ok) { throw new Error("HTTP " + res.status); }
        closePermissionModal();
        log("Permiso " + shortId(id) + " respondido: " + reply);
      })
      .catch(function (err) {
        setPermButtonsEnabled(true);
        var descEl = $("perm-desc");
        if (descEl) {
          descEl.textContent = descEl.textContent + "\n\nError al responder: " + err.message;
        }
        log("Error al responder permiso: " + err.message);
      });
  }

  /* ------------------------------------------------------ rail izquierdo */

  // Arrastre de #rail-resize: cambia --rail-w (el grid de #layout lo respeta).
  function bindRailResize() {
    var handle = $("rail-resize");
    if (!handle) return;
    var dragging = false;

    function onMove(ev) {
      if (!dragging) return;
      var w = ev.clientX;
      if (w < RAIL_MIN_W) w = RAIL_MIN_W;
      if (w > RAIL_MAX_W) w = RAIL_MAX_W;
      document.documentElement.style.setProperty("--rail-w", w + "px");
    }

    function onUp() {
      if (!dragging) return;
      dragging = false;
      document.body.style.removeProperty("user-select");
      document.body.style.removeProperty("cursor");
      document.removeEventListener("mousemove", onMove);
      document.removeEventListener("mouseup", onUp);
    }

    handle.addEventListener("mousedown", function (ev) {
      dragging = true;
      document.body.style.userSelect = "none";
      document.body.style.cursor = "col-resize";
      document.addEventListener("mousemove", onMove);
      document.addEventListener("mouseup", onUp);
      ev.preventDefault();
    });
  }

  // Recorta un texto para mostrarlo en una línea del rail (sin inventar nada).
  function clipText(s, max) {
    s = (s == null) ? "" : String(s).trim();
    if (!s) return "";
    return s.length > max ? s.slice(0, max) + "…" : s;
  }

  // Crea el <button class="rail-item"> con spinner, label, texto de tarea y
  // tokens (el spinner se anima solo con CSS; el JS solo lo crea o lo retira).
  function buildRailItem(key, label) {
    var btn = document.createElement("button");
    btn.className = "rail-item";
    btn.type = "button";
    var spinner = document.createElement("span");
    spinner.className = "rail-item-spinner";
    var body = document.createElement("span");
    body.className = "rail-item-body";
    var labelEl = document.createElement("span");
    labelEl.className = "rail-item-label";
    labelEl.textContent = label;
    var textEl = document.createElement("span");
    textEl.className = "rail-item-text";
    textEl.textContent = "—"; // sin texto de tarea conocido todavía (estado honesto)
    body.appendChild(labelEl);
    body.appendChild(textEl);
    var tokensEl = document.createElement("span");
    tokensEl.className = "rail-item-tokens rail-tokens"; // Fase 3.4: tokens por agente
    tokensEl.textContent = ""; // los pone storeAgentTokens (Fase 3.4)
    tokensEl.style.fontFamily = "var(--mono)";
    tokensEl.style.color = "var(--text-dim)";
    btn.appendChild(spinner);
    btn.appendChild(body);
    btn.appendChild(tokensEl);
    // La selección del rail pasa por el inspector: se identifica al agente por
    // su id de agente/sesión (atributo data-agent); sin él, se usa la clave.
    btn.addEventListener("click", function () {
      selectAgent(btn.getAttribute("data-agent") || key);
    });
    return { el: btn, labelEl: labelEl, spinnerEl: spinner, textEl: textEl,
             tokensEl: tokensEl, done: false, label: label, detail: "" };
  }

  function markRailTaskDone(key) {
    var task = railTasks[key];
    if (!task || task.done) return;
    task.done = true;
    if (task.spinnerEl && task.spinnerEl.parentNode) {
      task.spinnerEl.parentNode.removeChild(task.spinnerEl);
    }
  }

  // Fila jerárquica del agente principal (orquestador), primera de la lista.
  // Texto de tarea = último prompt del usuario; tokens = contexto real que
  // reporta message.updated (updateContext). Sin datos, "—".
  function ensureMainAgentItem() {
    if (mainAgentItem) return mainAgentItem;
    var row = document.createElement("div");
    row.className = "rail-item rail-item-main";
    var dot = document.createElement("span");
    dot.className = "rail-item-dot";
    var body = document.createElement("span");
    body.className = "rail-item-body";
    var labelEl = document.createElement("span");
    labelEl.className = "rail-item-label";
    labelEl.textContent = "ORQUESTADOR";
    var textEl = document.createElement("span");
    textEl.className = "rail-item-text";
    textEl.textContent = "—";
    body.appendChild(labelEl);
    body.appendChild(textEl);
    var tokensEl = document.createElement("span");
    tokensEl.className = "rail-item-tokens";
    tokensEl.textContent = "—";
    row.appendChild(dot);
    row.appendChild(body);
    row.appendChild(tokensEl);
    // El orquestador se selecciona con la sesión activa en ese momento
    row.addEventListener("click", function () {
      if (sessionId) { selectAgent(sessionId); }
    });
    mainAgentItem = { el: row, labelEl: labelEl, textEl: textEl, tokensEl: tokensEl };
    return mainAgentItem;
  }

  // Reconstruye #rail-activity: primero la fila del orquestador y después
  // las tareas de subagentes de railTasks (lista pequeña).
  function syncRailActivity() {
    var host = $("rail-activity");
    if (!host) return;
    host.innerHTML = "";
    host.appendChild(ensureMainAgentItem().el);
    for (var key in railTasks) {
      if (!railTasks.hasOwnProperty(key)) continue;
      host.appendChild(railTasks[key].el);
    }
  }

  // Al hacer clic en una tarea del rail se muestra el detalle en el chat.
  // Se conserva definida (uso anterior del rail); la selección actual pasa
  // por selectAgent().
  function showSubagentDetail(key) {
    var task = railTasks[key];
    if (!task) return;
    addSystemBubble("Subagente " + task.label + "\n" + (task.detail || "Sin detalles adicionales."));
  }

  /* ---------------------------------------------------- inspector de agentes */

  // Devuelve la entrada del registro de agentes para agentId; si no existía,
  // la crea con datos vacíos (el inspector nunca falla por falta de registro).
  function ensureAgentEntry(agentId, nombre, tipo) {
    if (!agentRegistry[agentId]) {
      agentRegistry[agentId] = {
        id: agentId,
        nombre: nombre || "Agente",
        tipo: tipo || "subagente",
        prompt: "",
        estado: "",
        informe: "",
        tokens: null
      };
    }
    return agentRegistry[agentId];
  }

  // Registra al agente principal (ORQUESTADOR) con la sesión activa y marca su
  // fila del rail con data-agent. Se llama al crear y al cambiar de sesión.
  function registerMainAgent() {
    if (!sessionId) return;
    var item = ensureMainAgentItem();
    item.el.setAttribute("data-agent", sessionId);
    ensureAgentEntry(sessionId, "ORQUESTADOR", "principal");
  }

  // Pinta un bloque del inspector con markdown seguro (o texto plano si faltan
  // marked/DOMPurify), igual que applyMarkdown pero por id de elemento.
  function fillInspectorBlock(id, text) {
    var el = $(id);
    if (!el) return;
    var html = renderMarkdown(text);
    if (html === null) {
      el.classList.remove("md-render");
      el.textContent = text;
    } else {
      el.classList.add("md-render");
      el.innerHTML = html;
    }
  }

  // Fase 3.4: estado del inspector con tokens. Prioridad: tokens reales del
  // registro (input + cacheRead + output); el orquestador sin tokens propios
  // cae al snapshot estimado del panel (prefijado con "~"). El "\n" se
  // renderiza como salto de línea (marked.breaks), sin HTML crudo.
  function estadoConTokens(entry) {
    var txt = entry.estado || "Inactivo";
    var tokensTxt = "";
    if (entry.tokens && entry.tokens.total > 0) {
      tokensTxt = fmtTokens(entry.tokens.total) + " tok";
    } else if (entry.tipo === "principal" && lastSnapshot.total > 0 && !lastSnapshot.exact) {
      tokensTxt = "~" + fmtTokens(lastSnapshot.total) + " tok";
    }
    return tokensTxt ? txt + "\n" + tokensTxt : txt;
  }

  // Rellena el bloque "estado" del inspector con estadoConTokens.
  function fillInspectorEstado(entry) {
    fillInspectorBlock("inspector-estado", estadoConTokens(entry));
  }

  // Abre (y despliega) el inspector con los datos registrados del agente. Si
  // el agente no estaba en el registro, lo crea como subagente con datos
  // vacíos y valores por defecto honestos.
  function openInspector(agentId) {
    var panel = $("agent-inspector");
    if (!panel) return;
    var entry = agentRegistry[agentId];
    if (!entry) {
      // hereda el nombre de la tarea del rail si existe; si no, genérico
      var task = railTasks[agentId];
      entry = ensureAgentEntry(agentId, task ? task.label : "Subagente", "subagente");
    }
    panel.hidden = false;
    panel.classList.remove("is-collapsed");
    var toggle = $("agent-inspector-toggle");
    if (toggle) { toggle.textContent = "▾"; }
    var title = $("agent-inspector-title");
    if (title) { title.textContent = "INSPECTOR — " + entry.nombre; }
    fillInspectorBlock("inspector-orden", entry.prompt || "Sin orden registrada");
    fillInspectorEstado(entry);
    fillInspectorBlock("inspector-informe", entry.informe || "Sin informe todavía");
  }

  // Selección de un agente del rail: limpia .is-selected de todos los items,
  // marca el elegido y abre su inspector.
  function selectAgent(agentId) {
    if (!agentId) return;
    var items = document.querySelectorAll(".rail-item");
    for (var i = 0; i < items.length; i++) {
      items[i].classList.remove("is-selected");
      if (items[i].getAttribute("data-agent") === agentId) {
        items[i].classList.add("is-selected");
      }
    }
    selectedAgentId = agentId;
    openInspector(agentId);
  }

  // Cierra el inspector y deja el rail sin selección.
  function closeInspector() {
    var panel = $("agent-inspector");
    if (panel) { panel.hidden = true; }
    var items = document.querySelectorAll(".rail-item");
    for (var i = 0; i < items.length; i++) {
      items[i].classList.remove("is-selected");
    }
    selectedAgentId = null;
  }

  // Recorta un texto largo (informe/estado en vivo) a ~2000 caracteres
  // conservando el INICIO y marcando el corte con "…".
  function truncateInforme(text) {
    var s = text || "";
    if (s.length <= 2000) return s;
    return s.slice(0, 2000) + "…";
  }

  // Estado en vivo para el inspector: últimos ~120 caracteres del texto en
  // streaming, con prefijo "~" cuando el turno sigue parcial.
  function liveStatusFromText(text, parcial) {
    var s = (text || "").trim();
    if (!s) return "";
    if (s.length > 120) s = "…" + s.slice(s.length - 120);
    return parcial ? "~" + s : s;
  }

  // Concatena delta nuevo al informe de un agente conservando la COLA de los
  // últimos 2000 caracteres (el informe en vivo siempre muestra lo más
  // reciente del trabajo del subagente).
  function appendInforme(entry, add) {
    entry.informe = (entry.informe + (add || "")).slice(-2000);
  }

  // Repinta el inspector SOLO si está visible y hay agente seleccionado:
  // título, orden, estado e informe desde el registro (fuente única de verdad).
  function refreshInspector() {
    var panel = $("agent-inspector");
    if (!panel || panel.hidden || !selectedAgentId) return;
    var entry = agentRegistry[selectedAgentId];
    if (!entry) return;
    var title = $("agent-inspector-title");
    if (title) { title.textContent = "INSPECTOR — " + entry.nombre; }
    fillInspectorBlock("inspector-orden", entry.prompt || "Sin orden registrada");
    fillInspectorEstado(entry);
    fillInspectorBlock("inspector-informe", entry.informe || "Sin informe todavía");
  }

  // Versión con throttle (INSPECTOR_THROTTLE_MS) para los deltas del
  // streaming; force=true repinta aunque no haya pasado el throttle.
  function refreshInspectorThrottled(force) {
    var now = Date.now();
    if (!force && now - inspectorThrottleAt < INSPECTOR_THROTTLE_MS) return;
    inspectorThrottleAt = now;
    refreshInspector();
  }

  // Actualiza en vivo la entrada del orquestador mientras trabaja: solo si
  // sigue en "Trabajando…" (no pisa el estado final ya escrito).
  function updateMainAgentLive(text, parcial) {
    if (!sessionId || !agentRegistry[sessionId]) return;
    var entry = agentRegistry[sessionId];
    if (entry.estado !== "Trabajando…") return;
    entry.estado = liveStatusFromText(text, parcial) || "Trabajando…";
    refreshInspectorThrottled(false);
  }

  // Actualiza en vivo un subagente: solo entradas tipo "subagente" que siguen
  // en "Trabajando…" (o sin estado, aún sin primera actualización). Los delta
  // acumulan cola; los snapshots reemplazan el informe.
  function updateSubagentLive(agentId, text, parcial) {
    var entry = agentRegistry[agentId];
    if (!entry || entry.tipo !== "subagente") return;
    if (entry.estado && entry.estado !== "Trabajando…") return;
    if (parcial) {
      appendInforme(entry, text);
      entry.estado = "Trabajando…";
      refreshInspectorThrottled(false);
    } else {
      entry.informe = truncateInforme(text);
      entry.estado = "Trabajando…";
      refreshInspectorThrottled(false);
    }
    // Fase 3.4: el subagente pasa a "Trabajando…" → enciende la luz DELEGANDO
    updateDelegatingLight();
  }

  // Fase 3.4: guarda los tokens de un agente (message.updated trae info.tokens
  // para principal y subagentes) y refresca su fila del rail + el inspector.
  // total = input + cacheRead + output (consumo real del agente; difiere del
  // panel de contexto, que muestra input + cacheRead como "ocupado").
  function storeAgentTokens(agentId, tokens) {
    if (!agentId || !tokens) return;
    var entry = agentRegistry[agentId] || ensureAgentEntry(agentId, "", "subagente");
    var cacheRead = (tokens.cache && tokens.cache.read) ? tokens.cache.read : 0;
    entry.tokens = {
      input: tokens.input || 0,
      output: tokens.output || 0,
      cacheRead: cacheRead,
      total: (tokens.input || 0) + cacheRead + (tokens.output || 0)
    };
    updateAgentRailTokens(agentId);
    refreshInspectorThrottled(false);
  }

  // Refresca la fila del rail de un agente con sus tokens guardados; si la fila
  // no está en el rail (p. ej. el orquestador, que va por otro camino), se omite.
  function updateAgentRailTokens(agentId) {
    var entry = agentRegistry[agentId];
    if (!entry || !entry.tokens) return;
    for (var key in railTasks) {
      if (!railTasks.hasOwnProperty(key)) continue;
      var task = railTasks[key];
      if (task.el.getAttribute("data-agent") !== agentId) continue;
      if (task.tokensEl) {
        task.tokensEl.textContent = fmtTokens(entry.tokens.total) + " tok";
      }
    }
  }

  // Comprueba vía GET /session si los subagentes siguen ocupados; cuando
  // todos terminan, marca las tareas del rail como finalizadas.
  function refreshSubagents() {
    if (!subagentSessions.length) return;
    opencodeFetch("/session")
      .then(function (res) {
        if (!res.ok) { throw new Error("HTTP " + res.status); }
        return res.json();
      })
      .then(function (sessions) {
        var list = sessions || [];
        var allDone = true;
        for (var i = 0; i < list.length; i++) {
          var s = list[i];
          if (!s || !s.id) continue;
          if (subagentSessions.indexOf(s.id) === -1) continue;
          var st = (s.status && s.status.type) ? s.status.type : "";
          if (st === "busy" || st === "running") { allDone = false; }
        }
        if (allDone) {
          for (var key in railTasks) {
            if (railTasks.hasOwnProperty(key)) markRailTaskDone(key);
          }
          subagentSessions = [];
        } else {
          // aún hay subagentes ocupados: reprogramar el refresco (debounce 2 s)
          scheduleSubagentRefresh();
        }
      })
      .catch(function () {
        // el rail no es crítico; se reintenta tras el debounce
        scheduleSubagentRefresh();
      });
  }

  // Refresco diferido (debounce simple) para no martillar GET /session.
  function scheduleSubagentRefresh() {
    if (subagentTimer) return;
    subagentTimer = setTimeout(function () {
      subagentTimer = null;
      refreshSubagents();
    }, 2000);
  }

  // Procesa una parte "tool" de message.part.updated: solo interesa "task".
  function handleToolPart(part) {
    if (!part || part.tool !== "task") return;
    var key = "task:" + (part.id || part.callID || "anon");
    var st = part.state || {};
    var label = st.title || "Subagente";
    var detail = st.output || st.text || "";
    if (detail && typeof detail !== "string") {
      try { detail = JSON.stringify(detail); } catch (e) { detail = String(detail); }
    }
    if (detail.length > 800) { detail = detail.slice(0, 800) + "…"; }
    if (!detail) { detail = "Sin detalles adicionales."; }
    var sid = part.sessionID || null;
    if (sid && subagentSessions.indexOf(sid) === -1) { subagentSessions.push(sid); }
    if (!railTasks[key]) {
      railTasks[key] = buildRailItem(key, label);
      syncRailActivity();
    }
    var task = railTasks[key];
    task.label = label;
    task.detail = detail;
    task.labelEl.textContent = label;
    // Texto de la tarea visible sin clic: prompt/description del tool "task".
    var taskText = "";
    if (st.input && typeof st.input === "object") {
      taskText = st.input.prompt || st.input.description || "";
    }
    if (!taskText) { taskText = st.description || ""; }
    task.textEl.textContent = clipText(taskText, 140) || "—";
    // Registro para el inspector: el subagente se identifica por su sesión;
    // sin sessionID todavía, se usa la clave del task.
    var agentId = sid || key;
    task.el.setAttribute("data-agent", agentId);
    var entry = ensureAgentEntry(agentId, label, "subagente");
    entry.prompt = taskText;
    updateDelegatingLight(); // Fase 3.4: refresca la luz DELEGANDO tras el registro
    var done = (st.status === "completed" || st.status === "error");
    if (done) {
      markRailTaskDone(key);
    } else {
      scheduleSubagentRefresh();
    }
  }

  /* ------------------------------------------------ sesiones (rail/topbar) */

  function loadSessions() {
    // Tarea 4: se devuelve la promesa para poder encadenarla en boot() y
    // repoblar el selector solo después de leer el estado global.
    return opencodeFetch("/session")
      .then(function (res) {
        if (!res.ok) { throw new Error("HTTP " + res.status); }
        return res.json();
      })
      .then(function (sessions) {
        var sel = $("session-list");
        if (!sel) return;
        sel.innerHTML = "";
        var list = sessions || [];
        if (!list.length) {
          var empty = document.createElement("option");
          empty.value = "";
          empty.textContent = "Sin sesiones";
          sel.appendChild(empty);
          return;
        }
        for (var i = 0; i < list.length; i++) {
          var s = list[i];
          if (!s || !s.id) continue;
          var opt = document.createElement("option");
          opt.value = s.id;
          var title = s.title || ("Sesión " + shortId(s.id));
          opt.textContent = title + " (" + shortId(s.id) + ")";
          if (s.id === sessionId) opt.selected = true;
          sel.appendChild(opt);
        }
      })
      .catch(function (err) {
        log("Error al cargar sesiones: " + err.message);
      });
  }

  // Fase 4: reset del panel AGENTES/TAREAS al crear o cambiar de sesión. Se
  // vacían el registro y las tareas de subagentes y se reconstruye el rail,
  // de modo que solo queda la fila del orquestador hasta el primer turno.
  function resetAgentRail() {
    agentRegistry = {};
    railTasks = {};
    subagentSessions = [];
    syncRailActivity(); // reconstruye el rail: únicamente la fila principal
  }

  // Fase 4: restaura una fila del rail para una parte "tool" task del
  // historial. Misma estructura que handleToolPart, pero ya en estado final:
  // sin spinner, sin luz DELEGANDO y sin sondear subagentSessions (la tarea
  // ya terminó; el registro queda listo para el inspector).
  function restoreRailTask(part) {
    var key = "task:" + (part.id || part.callID || "anon");
    if (railTasks[key]) return; // ya restaurada en esta sesión
    var st = part.state || {};
    var label = st.title || "Subagente";
    var detail = st.output || st.text || "";
    if (detail && typeof detail !== "string") {
      try { detail = JSON.stringify(detail); } catch (e) { detail = String(detail); }
    }
    if (detail.length > 800) { detail = detail.slice(0, 800) + "…"; }
    if (!detail) { detail = "Sin detalles adicionales."; }
    var taskText = "";
    if (st.input && typeof st.input === "object") {
      taskText = st.input.prompt || st.input.description || "";
    }
    if (!taskText) { taskText = st.description || ""; }
    railTasks[key] = buildRailItem(key, label);
    var task = railTasks[key];
    task.label = label;
    task.detail = detail;
    task.labelEl.textContent = label;
    task.textEl.textContent = clipText(taskText, 140) || "—";
    var sid = part.sessionID || null;
    var agentId = sid || key;
    task.el.setAttribute("data-agent", agentId);
    var entry = ensureAgentEntry(agentId, label, "subagente");
    entry.prompt = taskText;
    entry.estado = "Finalizado"; // estado honesto: la tarea del historial terminó
    entry.informe = truncateInforme(detail);
    markRailTaskDone(key); // sin spinner: tarea ya finalizada
  }

  // Fase 4: repuebla #chat-log y el rail con el historial de la sesión al
  // cambiar de sesión: GET /session/{id}/message. Los mensajes del usuario y
  // los del asistente se pintan como markdown (bubble-user / bubble-assistant).
  // messageRoles y bubbles quedan poblados para que el SSE
  // posterior encamine los deltas a la burbuja correcta; currentAssistantId
  // apunta al último mensaje del asistente. Los "task" del historial se
  // restauran en estado final (restoreRailTask), sin luces ni sondeo.
  function loadHistory(reqSessionId) {
    if (!reqSessionId) return;
    opencodeFetch("/session/" + reqSessionId + "/message")
      .then(function (res) {
        if (!res.ok) { throw new Error("HTTP " + res.status); }
        return res.json();
      })
      .then(function (msgs) {
        if (reqSessionId !== sessionId) return; // el usuario cambió de sesión mientras cargaba
        var list = msgs || [];
        var lastUserText = "";
        var lastAssistantText = "";
        var lastAssistantId = null;
        var lastTokens = null; // tokens reales del último mensaje del asistente
        for (var i = 0; i < list.length; i++) {
          var m = list[i] || {};
          var info = m.info || {};
          var parts = m.parts || [];
          var role = info.role || "";
          if (!role) continue;
          if (info.id) { messageRoles[info.id] = role; }
          // Texto completo reconstruido desde las parts type === "text".
          var text = "";
          for (var j = 0; j < parts.length; j++) {
            var p = parts[j];
            if (p && p.type === "text") { text += (p.text || ""); }
          }
          if (role === "user") {
            var ub = addBubble("bubble-user", text, true);
            attachBubbleTime(ub, extractMessageTime(info)); // historial: tiempo persistido o cliente
            if (info.id) { bubbles[info.id] = ub; }
            if (text) { lastUserText = text; }
          } else if (role === "assistant") {
            if (text) {
              var b = info.id ? assistantBubble(info.id, extractMessageTime(info)) : addBubble("bubble-assistant", "");
              if (!info.id) { attachBubbleTime(b, extractMessageTime(info)); }
              b.text = text;
              applyMarkdown(b, text); // render final del mensaje histórico
              lastAssistantText = text;
            }
            if (info.id) { lastAssistantId = info.id; }
            // Mismo campo de tokens que message.updated / resyncLastAssistant,
            // para restaurar el panel de contexto al cambiar de sesión.
            if (info.tokens || m.tokens) { lastTokens = info.tokens || m.tokens; }
          }
          // Partes "task": restaurar la fila del subagente en el rail.
          for (var k = 0; k < parts.length; k++) {
            var tp = parts[k];
            if (tp && tp.type === "tool" && tp.tool === "task") { restoreRailTask(tp); }
          }
        }
        currentAssistantId = lastAssistantId;
        // Fila del orquestador: último prompt del usuario e informe del último
        // turno (mismo criterio de estado final que resyncLastAssistant).
        var main = ensureMainAgentItem();
        var mainE = agentRegistry[reqSessionId];
        if (lastUserText) {
          main.textEl.textContent = clipText(lastUserText, 140);
          if (mainE && mainE.tipo === "principal") { mainE.prompt = lastUserText; }
        }
        if (lastAssistantText && mainE && mainE.tipo === "principal") {
          mainE.informe = truncateInforme(lastAssistantText);
          if (!mainE.estado) { mainE.estado = "Completado"; }
        }
        // Corrección 2026-12-14: restaurar el panel de contexto con los tokens
        // reales del historial; sin esto el panel arranca en 0 tras switchSession
        // (resetContextPanel) y la próxima estimación parte de una base falsa.
        // El reseteo sigue ocurriendo solo en /clean (cleanChat) y sesión nueva.
        if (lastTokens) {
          updateContext(lastTokens);
          if (!busy) { setRing("idle"); } // restaurar historial no es un turno activo
        }
      })
      .catch(function (err) {
        log("Aviso: no se pudo cargar el historial de la sesión (" + err.message + ")");
        addErrorBubble("No se pudo cargar el historial de la sesión: " + err.message);
      });
  }

  // Cambia la sesión activa y reinicia la vista del chat. El cronómetro
  // (#session-uptime) es de la aplicación, NO se reinicia aquí.
  function switchSession(id) {
    if (!id || id === sessionId) return;
    sessionId = id;
    resetAgentRail(); // los subagentes de la sesión anterior desaparecen del rail
    closeInspector(); // no se muestran datos de la sesión anterior
    registerMainAgent(); // el orquestador pasa a ser la nueva sesión activa
    var logEl = $("chat-log");
    if (logEl) { logEl.innerHTML = ""; }
    bubbles = {};
    messageRoles = {};
    currentAssistantId = null;
    abortedByUser = false;
    manualAbortPending = false; // Fase 7: la detención no sobrevive al cambio de sesión
    removeStoppedIndicator();   // Fase 7: la burbuja "detenida" era de la sesión anterior
    lastUserPrompt = "";        // Fase 7: no se ofrece reanudar el prompt de otra sesión
    contextUpdatedThisTurn = false;
    resetContextPanel();
    closePermissionModal(); // el modal de permisos no sobrevive al cambio de sesión
    log("Sesión cambiada: " + sessionId);
    loadHistory(id); // Fase 4: repuebla el chat y el rail con el historial de la sesión
    updateRailState();
  }

  // Estado compacto de conexión en #rail-state.
  function updateRailState() {
    var el = $("rail-state");
    if (!el) return;
    if (sseConnected) {
      el.textContent = "SSE OK";
    } else if (sseFailed) {
      el.textContent = "SSE desconectado";
    } else {
      el.textContent = "Conectando…";
    }
  }

  /* ---------------------------------------------------------- contexto */

  // Formato español: 12345 -> "12.345" y 0.376 -> "37,6%"
  function fmtInt(n) { return Number(n || 0).toLocaleString("es-ES"); }
  function fmtPct(p) { return (Math.round(p * 1000) / 10).toFixed(1).replace(".", ",") + "%"; }

  function resetContextPanel() {
    lastSnapshot = { input: 0, output: 0, reasoning: 0, cacheRead: 0, total: 0, percent: 0, exact: true };
    ctxTurnBase = 0;
    ctxTurnChars = 0;
    ctxTurnActive = false;
    ctxExactThisTurn = false;
    ctxCompactedThisSession = false; // Fase 3.3: nuevo ciclo de sesión/turno
    ctxCompactedLoggedAt = 0;
    // Fase 3.4: las luces de estado arrancan apagadas al resetear la vista.
    // resetContextPanel lo llaman switchSession y createSession (y cleanChat),
    // así que las tres vías quedan cubiertas con esta única inserción.
    setLight("light-compacting", false);
    setLight("light-delegating", false);
    var el;
    // Estilo OpenCode: "usados / disponibles (porcentaje)"
    el = $("context-tokens"); if (el) el.textContent = "0 / " + fmtInt(CONTEXT_LIMIT) + " tokens (0,0%)";
    el = $("context-pct"); if (el) el.textContent = "0%";
    el = $("context-fill"); if (el) el.style.width = "0%";
    el = $("context-note"); if (el) el.textContent = "Sin datos todavía";
    // El indicador del compositor vuelve a estar oculto
    renderComposerTokens(0, true);
    // La fila del orquestador del rail vuelve a su estado inicial honesto
    if (mainAgentItem) {
      if (mainAgentItem.textEl) { mainAgentItem.textEl.textContent = "—"; }
      if (mainAgentItem.tokensEl) { mainAgentItem.tokensEl.textContent = "—"; }
    }
  }

  // Notación abreviada para el indicador vivo: 1234 -> "1,2k" (estilo es-ES)
  function fmtTokens(n) {
    n = Number(n || 0);
    if (n < 1000) return String(n);
    return (n / 1000).toFixed(1).replace(".", ",") + "k";
  }

  // tokens: { input, cache: { read }, output, reasoning, ... } (formato message.info de OpenCode)
  function updateContext(tokens) {
    if (!tokens) return;
    var input = tokens.input || 0;
    var cacheRead = (tokens.cache && tokens.cache.read) ? tokens.cache.read : 0;
    var used = input + cacheRead; // el contexto ocupado real incluye lo cacheado leído
    var pct = used / CONTEXT_LIMIT;
    lastSnapshot = {
      input: input,
      output: tokens.output || 0,
      reasoning: tokens.reasoning || 0,
      cacheRead: cacheRead,
      total: used,
      percent: pct,
      exact: true
    };
    // Métricas reales a mitad de turno: la estimación viva se reconcilia aquí
    // y pasa a ser la fuente fiable hasta el próximo prompt.
    if (ctxTurnActive) {
      ctxTurnBase = used;
      ctxTurnChars = 0;
      ctxTurnActive = false;
      ctxExactThisTurn = true;
    }

    var el;
    el = $("context-tokens"); if (el) el.textContent = fmtInt(used) + " / " + fmtInt(CONTEXT_LIMIT) + " tokens (" + fmtPct(pct) + ")";
    el = $("context-pct"); if (el) el.textContent = Math.round(pct * 100) + "%";
    el = $("context-fill"); if (el) el.style.width = Math.min(100, pct * 100) + "%";
    el = $("context-note");
    if (el) {
      if (used === 0) { el.textContent = "Sin datos todavía"; }
      else if (pct < 0.5) { el.textContent = "Contexto holgado"; }
      else if (pct < 0.85) { el.textContent = "Contexto en uso"; }
      else { el.textContent = "Contexto alto"; }
    }
    // Tokens reales del contexto en la fila del orquestador del rail
    if (mainAgentItem && mainAgentItem.tokensEl) {
      mainAgentItem.tokensEl.textContent = fmtInt(used) + " tok";
    }
    // Indicador vivo del compositor: valor exacto (sin "~")
    renderComposerTokens(used, true);
    setRing(pct < 0.85 ? "idle" : "responding");
  }

  /* ------------------------------------------- Fase 3.3: compactación de contexto */

  // El servidor avisa de la compactación (session.compacted / session.compact /
  // message.summarized). Solo interesa la sesión activa. ctxCompactedThisSession
  // queda reservado para la Fase 4 (no se consume aún). Si el evento trae tokens
  // nuevos, reconcilia el panel vía updateContext. El aviso en ACTIVIDAD se
  // deduplica con CTX_COMPACTED_DEDUP_MS.
  function handleCompactionEvent(data, props) {
    var sid = props.sessionID ||
      (props.properties && props.properties.sessionID) ||
      (data && data.sessionID) || null;
    if (sid && sessionId && sid !== sessionId) return;
    ctxCompactedThisSession = true;
    // Fase 3.4: luz COMPACTANDO encendida hasta el idle de la sesión activa.
    // Sin temporizador de 60s: el apagado lo hacen session.idle/session.status
    // idle y el reset de sesión (resetContextPanel).
    setLight("light-compacting", true);
    var tokens = props.tokens ||
      (props.info && props.info.tokens) ||
      (data && data.tokens) || null;
    if (tokens) {
      updateContext(tokens);
      contextUpdatedThisTurn = true;
    }
    var now = Date.now();
    if (now - ctxCompactedLoggedAt >= CTX_COMPACTED_DEDUP_MS) {
      ctxCompactedLoggedAt = now;
      log("Sesión compactada — contexto resumido por el servidor");
    }
  }

  /* --------------------------------------- Fase 3.4: luces de estado (topbar) */

  // Enciende/apaga una luz del topbar (#light-compacting / #light-delegating)
  // con la clase is-active y refresca la visibilidad del contenedor.
  function setLight(id, on) {
    var el = $(id);
    if (!el) return;
    if (on) { el.classList.add("is-active"); } else { el.classList.remove("is-active"); }
    actualizarVisibilidadLuces();
  }

  // El contenedor #status-lights solo se muestra si hay al menos una luz activa
  // (la clase .hidden del CSS se quita/pone; no se toca el atributo hidden).
  function actualizarVisibilidadLuces() {
    var cont = $("status-lights");
    if (!cont) return;
    var any = cont.querySelector(".status-light.is-active");
    if (any) { cont.classList.remove("hidden"); } else { cont.classList.add("hidden"); }
  }

  // Luz DELEGANDO: encendida si hay al menos un subagente registrado en
  // "Trabajando…". Se llama tras cada cambio de estado de subagente.
  function updateDelegatingLight() {
    var n = 0;
    for (var aid in agentRegistry) {
      if (!agentRegistry.hasOwnProperty(aid)) continue;
      var a = agentRegistry[aid];
      if (a.tipo === "subagente" && a.estado === "Trabajando…") { n++; }
    }
    setLight("light-delegating", n > 0);
  }

  /* ------------------------------------------- estimación viva (Fase 3.2) */

  // Arranca la estimación del turno: parte de la base real previa (el contexto
  // NO se resetea al enviar, Fase 3.1) y cuenta caracteres con ~chars/4.
  function startContextEstimate(promptChars) {
    ctxTurnBase = lastSnapshot.total || 0;
    ctxTurnChars = promptChars || 0;
    ctxTurnActive = true;
    ctxExactThisTurn = false;
    renderContextEstimate();
  }

  // Suma caracteres recibidos en streaming y refresca el panel estimado
  function bumpContextEstimate(nChars) {
    if (!ctxTurnActive) return;
    ctxTurnChars += (nChars || 0);
    renderContextEstimate();
  }

  // Pinta el panel CONTEXTO con el valor estimado (marcado con "~"); las métricas
  // reales llegan por message.updated / resyncLastAssistant y reconcilian via updateContext.
  function renderContextEstimate() {
    var est = ctxTurnBase + Math.ceil(ctxTurnChars / 4);
    var pct = CONTEXT_LIMIT > 0 ? est / CONTEXT_LIMIT : 0;
    lastSnapshot = {
      input: lastSnapshot.input,
      output: lastSnapshot.output,
      reasoning: lastSnapshot.reasoning,
      cacheRead: lastSnapshot.cacheRead,
      total: est,
      percent: pct,
      exact: false
    };
    var el;
    el = $("context-tokens"); if (el) el.textContent = "~" + fmtInt(est) + " / " + fmtInt(CONTEXT_LIMIT) + " tokens (" + fmtPct(pct) + ")";
    el = $("context-pct"); if (el) el.textContent = Math.round(pct * 100) + "%";
    el = $("context-fill"); if (el) el.style.width = Math.min(100, pct * 100) + "%";
    el = $("context-note"); if (el) el.textContent = "Estimando… (métricas reales al terminar el turno)";
    if (mainAgentItem && mainAgentItem.tokensEl) {
      mainAgentItem.tokensEl.textContent = "~" + fmtTokens(est) + " tok";
    }
    renderComposerTokens(est, false);
  }

  // Indicador vivo junto al compositor (#composer-tokens se crea desde JS:
  // no existe en index.html). Estilos inline con variables del tema, sin CSS nuevo.
  function renderComposerTokens(used, exact) {
    var el = $("composer-tokens");
    if (!el) return;
    if (!used) { el.style.display = "none"; return; }
    el.style.display = "";
    el.textContent = (exact ? "" : "~") + fmtTokens(used) + " tok";
    el.title = exact
      ? "Tokens de contexto reales"
      : "Tokens estimados (~chars/4); se reconcilian al terminar el turno";
  }

  // Crea el indicador como primer hijo de .composer-actions (antes de /clean)
  function initComposerTokens() {
    if ($("composer-tokens")) return;
    var actions = document.querySelector(".composer-actions");
    if (!actions) return;
    var el = document.createElement("span");
    el.id = "composer-tokens";
    el.style.fontFamily = "var(--mono)";
    el.style.fontSize = "11px";
    el.style.color = "var(--text-dim)";
    el.style.alignSelf = "center";
    el.style.whiteSpace = "nowrap";
    el.style.letterSpacing = "0.5px";
    el.style.display = "none";
    actions.insertBefore(el, actions.firstChild);
  }

  /* ------------------------------------------------------------ busy/UI */

  function setBusy(b) {
    busy = !!b;
    var input = $("chat-input");
    var btnSend = $("btn-send");
    var btnAbort = $("btn-abort");
    var railStop = $("rail-stop");
    var state = $("session-state");
    var dot = $("session-dot");

    if (input) { input.disabled = busy; }
    if (btnSend) { btnSend.disabled = busy; }
    if (btnAbort) { btnAbort.disabled = !busy; }
    // rail-stop: mismo criterio que btn-abort; evita abortCurrent en reposo y un
    // manualAbortPending huérfano que el próximo error real clasificaría mal
    if (railStop) { railStop.disabled = !busy; }
    // "DETENIDO" solo si el usuario pulsó DETENER; apagado normal de turno → "LISTO"
    if (state) { state.textContent = busy ? "PENSANDO…" : (abortedByUser ? "DETENIDO" : "LISTO"); }
    if (dot) { dot.className = busy ? "dot dot-on" : "dot dot-off"; }
    if (busy) {
      setRing("thinking");
    } else if (!streamStarted) {
      setRing("idle");
    }
    if (!busy) { streamStarted = false; }
  }

  /* ----------------------------------------------------------- sesión */

  // PID real del proceso OpenCode: lo inyecta console_window.py en la meta
  // <server-pid> (propiedad OpenCodeServer.pid). Si la meta falta o conserva
  // el placeholder __SERVER_PID__, se muestra "PID —" (estado honesto).
  function renderServerPid() {
    var el = $("session-pid");
    if (!el) return;
    var pid = readMetaInt("server-pid", 0);
    el.textContent = pid > 0 ? "PID " + pid : "PID —";
  }

  function createSession() {
    // Tarea 4: invalidar adopciones asíncronas en vuelo antes de crear sesión.
    bumpSessionGeneration();
    opencodeFetch("/session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({})
    })
      .then(function (res) {
        if (!res.ok) { throw new Error("HTTP " + res.status); }
        return res.json();
      })
      .then(function (data) {
        sessionId = (data && data.id) ? data.id : null;
        // reset visual: solo la vista, sin tocar nada del servidor
        var logEl = $("chat-log");
        if (logEl) { logEl.innerHTML = ""; }
        bubbles = {};
        messageRoles = {};
        currentAssistantId = null;
        abortedByUser = false;
        manualAbortPending = false; // Fase 7: sesión nueva, sin detención pendiente
        removeStoppedIndicator();   // Fase 7: la vista se vacía; la burbuja no sobrevive
        lastUserPrompt = "";        // Fase 7: sin prompt previo que reanudar
        contextUpdatedThisTurn = false;
        resetContextPanel();
        resetAgentRail(); // Fase 4: rail AGENTES/TAREAS limpio; solo el principal
        closeInspector(); // el inspector no muestra datos de la sesión anterior
        if (sessionId) {
          log("Sesión creada: " + sessionId);
          registerMainAgent(); // registra al orquestador con la sesión nueva
          startUptime(); // cronómetro de sesión en #session-uptime
          loadSessions(); // refrescar el selector del rail con la sesión nueva
          // Tarea 4: vincular la sesión creada como sesión global activa.
          // hideSessionBanner quita el aviso si la UI estaba en "sin sesión".
          hideSessionBanner();
          linkGlobalSession(sessionId);
        } else {
          log("Aviso: /session respondió sin id");
        }
      })
      .catch(function (err) {
        log("Error creando sesión: " + err.message);
        addErrorBubble("No se pudo crear la sesión en OpenCode (" + err.message + ").");
      });
  }

  /* ------------------------------------------------------ prompt/abort */

  function sendPrompt() {
    var input = $("chat-input");
    var text = input ? (input.value || "").trim() : "";
    if (!text || busy) return;
    if (orchBlocked) {
      // Orquestador no operativo: no se envía y el texto se conserva en el
      // textarea (el vaciado ocurre más abajo). Aviso con dedupe de 5 s.
      var now = Date.now();
      if (now - orchLoggedAt > CTX_COMPACTED_DEDUP_MS) {
        orchLoggedAt = now;
        log("Orquestador no operativo: mensaje no enviado; se conserva en el compositor.");
      }
      return;
    }
    if (!sessionId) {
      addErrorBubble("No hay sesión activa; espera a que se cree o pulsa NUEVA SESIÓN.");
      return;
    }

    attachBubbleTime(addBubble("bubble-user", text, true)); // turno nuevo: hora del cliente
    if (input) { input.value = ""; autoGrow(); updateMdPreview(); }
    currentAssistantId = null;
    abortedByUser = false;
    lastUserPrompt = text;      // Fase 7: recordamos el prompt para el botón REANUDAR
    manualAbortPending = false; // Fase 7: turno nuevo; una detención anterior ya no aplica
    removeStoppedIndicator();   // Fase 7: el indicador "detenida" desaparece al reenviar
    contextUpdatedThisTurn = false;
    // Nuevo turno: el rail de actividad arranca limpio y la fila del
    // orquestador muestra el prompt que acaba de enviar el usuario
    railTasks = {};
    subagentSessions = [];
    var main = ensureMainAgentItem();
    main.textEl.textContent = clipText(text, 140) || "—";
    // Fase 3.1: el panel de contexto NO se resetea al enviar; la estimación viva
    // (~chars/4) arranca desde la base real previa y se reconcilia al terminar el turno.
    startContextEstimate(text.length);
    // Registro en vivo del orquestador: prompt del turno y estado "Trabajando…"
    var mainEntry = ensureAgentEntry(sessionId, "ORQUESTADOR", "principal");
    mainEntry.prompt = text;
    mainEntry.estado = "Trabajando…";
    mainEntry.informe = "";
    syncRailActivity();
    setBusy(true);
    refreshInspector(); // si el inspector del orquestador está abierto, refleja el turno nuevo

    // Modelo y agente los decide el servidor con su config por defecto.
    opencodeFetch("/session/" + sessionId + "/prompt_async", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ parts: [{ type: "text", text: text }] })
    })
      .then(function (res) {
        // Tarea 4: el gate de sesión del backend rechaza (409) turnos cuya
        // sesión no coincide con la sesión global activa. Se notifica y se
        // sincroniza con la realidad; no se lanza error genérico ni se
        // reenvía el turno automáticamente.
        if (res.status === 409) {
          return res.json().catch(function () { return null; }).then(function (data) {
            var msg = (data && data.message) || "La sesión global activa es distinta a la de este turno.";
            log("Aviso: turno rechazado por el gate de sesión: " + msg);
            addErrorBubble(msg);
            setBusy(false);
            var me = agentRegistry[sessionId];
            if (me && me.estado === "Trabajando…") { me.estado = "Inactivo"; }
            refreshInspector();
            loadSessionState(); // sincroniza la UI con la sesión global real
          });
        }
        if (!res.ok) { throw new Error("HTTP " + res.status); }
        scrollBottom();
      })
      .catch(function (err) {
        setBusy(false);
        // El turno no arrancó: el orquestador vuelve a su estado en reposo
        var me = agentRegistry[sessionId];
        if (me && me.estado === "Trabajando…") { me.estado = "Inactivo"; }
        refreshInspector();
        addErrorBubble("Error al enviar el mensaje: " + err.message);
        log("Error al enviar: " + err.message);
      });
  }

  function abortCurrent() {
    if (!sessionId) return;
    abortedByUser = true; // para que el apagado muestre "DETENIDO" y no "LISTO"
    manualAbortPending = true; // Fase 7: el próximo session.error/session.idle es por nuestra detención
    setRing("stopped"); // el anillo pasa a estado detenido hasta el próximo turno
    closePermissionModal(); // tras detener, ningún permiso queda pendiente
    opencodeFetch("/session/" + sessionId + "/abort", { method: "POST" })
      .catch(function (err) { log("Error al detener: " + err.message); });
    // el cuerpo (200 / JSON true) se ignora: el estado real llega por SSE
  }

  /* ------------------------------------- detención/reanudación manual (Fase 7) */

  // Burbuja centrada "⏹ Generación detenida manualmente" con botón REANUDAR.
  // Deduplica: si el indicador ya está en el chat, no se crea otro (puede llegar
  // tanto session.error de abort como session.status idle después de DETENER).
  function showStoppedIndicator() {
    if (stoppedIndicatorEl && stoppedIndicatorEl.parentNode) return;
    var b = addBubble("bubble-stopped", "⏹ Generación detenida manualmente");
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "stopped-resume-btn";
    btn.textContent = "REANUDAR";
    if (lastUserPrompt) {
      btn.addEventListener("click", resumeFromStop);
    } else {
      btn.disabled = true; // sin prompt previo no hay nada que reanudar
      btn.title = "No hay prompt previo para reanudar";
    }
    b.el.appendChild(btn);
    stoppedIndicatorEl = b.el;
    scrollBottom();
  }

  function removeStoppedIndicator() {
    if (stoppedIndicatorEl && stoppedIndicatorEl.parentNode) {
      stoppedIndicatorEl.parentNode.removeChild(stoppedIndicatorEl);
    }
    stoppedIndicatorEl = null;
  }

  // Reenvía el último prompt en la misma sesión reutilizando el flujo existente:
  // sendPrompt resetea el estado de detención, retira el indicador y el anillo
  // vuelve a "thinking" vía setBusy(true).
  function resumeFromStop() {
    if (!lastUserPrompt || busy || !sessionId) return;
    manualAbortPending = false;
    removeStoppedIndicator();
    addSystemBubble("↻ Reanudando…");
    var input = $("chat-input");
    if (input) { input.value = lastUserPrompt; autoGrow(); updateMdPreview(); }
    sendPrompt();
  }

  function cleanChat() {
    // "/clean" no existe como comando en OpenCode v1.19.6; acuerdo con el
    // usuario: limpiar solo la vista, sesión y contexto intactos en el servidor.
    var logEl = $("chat-log");
    if (logEl) { logEl.innerHTML = ""; }
    bubbles = {};
    messageRoles = {};
    currentAssistantId = null;
    removeStoppedIndicator(); // Fase 7: la vista se vacía; el indicador no sobrevive
    // Fase 3.1: "/clean" sí resetea el panel local (el contexto del servidor se
    // mantiene intacto; el próximo message.updated restaurará los valores reales)
    resetContextPanel();
    log("Vista de chat limpiada (/clean local; sesión intacta en el servidor)");
  }

  /* ------------------------------------------------ sesión global (Tarea 4) */

  // Tarea 4: la sesión activa global vive en el backend (session_manager) y
  // se sincroniza entre ventanas (pywebview y navegadores vía Tailscale).
  // bumpSessionGeneration invalida cualquier adopción asíncrona en vuelo: al
  // cambiar de sesión, las promesas anteriores detectan que su generación ya
  // no es la vigente y se descartan sin tocar la UI.
  function bumpSessionGeneration() {
    sessionGeneration++;
    return sessionGeneration;
  }

  // Refleja sessionId en el selector #session-list sin forzar cambios de
  // sesión (el cambio real pasa siempre por activateGlobalSession).
  function syncSessionSelector() {
    var sel = $("session-list");
    if (!sel) return;
    if (sessionId) { sel.value = sessionId; }
    // Si el id aún no está entre las opciones, el navegador deja el selector
    // sin selección; loadSessions repoblará la lista y marcará la activa.
  }

  // Banner "sin sesión activa": la única acción posible es explícita
  // (NUEVA SESIÓN). Se construye con CSSOM mediante asignaciones individuales
  // a el.style.* porque la CSP del index.html solo permite style-src 'self'
  // (nada de cssText ni atributos style con contenido arbitrario).
  function showSessionBanner(message) {
    var logEl = $("chat-log");
    if (!logEl || !logEl.parentNode) return;
    if (sessionBannerEl && sessionBannerEl.parentNode) {
      var msgEl = sessionBannerEl.querySelector(".session-banner-msg");
      if (msgEl && message) { msgEl.textContent = message; }
      return; // ya visible: solo se actualiza el mensaje
    }
    var el = document.createElement("div");
    el.id = "session-banner";
    el.setAttribute("role", "alert");
    el.style.display = "flex";
    el.style.alignItems = "center";
    el.style.gap = "12px";
    el.style.margin = "12px";
    el.style.padding = "10px 14px";
    el.style.border = "1px solid #ffb300";
    el.style.borderRadius = "8px";
    el.style.background = "rgba(255, 179, 0, 0.08)";
    el.style.color = "#ffb300";
    el.style.fontSize = "13px";
    var span = document.createElement("span");
    span.className = "session-banner-msg";
    span.textContent = message || "Sin sesión activa.";
    el.appendChild(span);
    var btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = "NUEVA SESIÓN";
    btn.style.background = "transparent";
    btn.style.border = "1px solid #ffb300";
    btn.style.borderRadius = "6px";
    btn.style.color = "#ffb300";
    btn.style.padding = "6px 12px";
    btn.style.cursor = "pointer";
    btn.style.fontSize = "13px";
    btn.addEventListener("click", function () {
      hideSessionBanner();
      createSession();
    });
    el.appendChild(btn);
    logEl.parentNode.insertBefore(el, logEl);
    sessionBannerEl = el;
    log("Aviso: " + (message || "sin sesión activa"));
  }

  function hideSessionBanner() {
    if (sessionBannerEl && sessionBannerEl.parentNode) {
      sessionBannerEl.parentNode.removeChild(sessionBannerEl);
    }
    sessionBannerEl = null;
  }

  // Sin sesión global: se limpia la UI local. NO se llama a createSession():
  // la creación es una acción explícita del usuario (banner o botón NUEVA
  // SESIÓN). Nota: el cronómetro #session-uptime no se detiene aquí porque
  // no existe stopUptime(); se documenta en el informe de la tarea.
  function clearActiveSession() {
    sessionId = null;
    sessionState = null;
    bumpSessionGeneration();
    resetAgentRail();
    closeInspector();
    var logEl = $("chat-log");
    if (logEl) { logEl.innerHTML = ""; }
    bubbles = {};
    messageRoles = {};
    currentAssistantId = null;
    abortedByUser = false;
    manualAbortPending = false; // la detención no sobrevive a la pérdida de sesión
    removeStoppedIndicator();
    lastUserPrompt = "";
    contextUpdatedThisTurn = false;
    resetContextPanel();
    closePermissionModal();
    updateRailState();
    syncSessionSelector();
    showSessionBanner("Sin sesión activa. Pulsa NUEVA SESIÓN para empezar.");
  }

  // Adopta la sesión global activada en otra ventana: mismo reset que
  // switchSession, más arranque del cronómetro local y sincronización del
  // selector. bumpSessionGeneration descarta cualquier adopción anterior.
  function adoptGlobalSession(id) {
    bumpSessionGeneration();
    sessionId = id;
    resetAgentRail(); // los subagentes de la sesión anterior desaparecen
    closeInspector();
    registerMainAgent(); // el orquestador pasa a ser la nueva sesión activa
    var logEl = $("chat-log");
    if (logEl) { logEl.innerHTML = ""; }
    bubbles = {};
    messageRoles = {};
    currentAssistantId = null;
    abortedByUser = false;
    manualAbortPending = false;
    removeStoppedIndicator();
    lastUserPrompt = "";
    contextUpdatedThisTurn = false;
    resetContextPanel();
    closePermissionModal();
    hideSessionBanner();
    startUptime(); // cronómetro de sesión en #session-uptime
    log("Sesión global adoptada: " + id);
    loadHistory(id); // repuebla chat y rail con el historial de la sesión
    updateRailState();
    syncSessionSelector();
  }

  // Aplica el estado global recibido (SSE o GET). El listener SSE no lleva
  // guard de generación: el JS es monohilo y no hay await entre leer el
  // evento y aplicar el estado; la protección anti-stale real vive en
  // linkGlobalSession/adoptGlobalSession.
  function applyGlobalSessionState(state) {
    sessionState = state && typeof state === "object" ? state : null;
    var nextId = sessionState && sessionState.session_id ? sessionState.session_id : null;
    if (!nextId) { clearActiveSession(); return; }
    if (nextId === sessionId) { syncSessionSelector(); return; }
    adoptGlobalSession(nextId);
  }

  // Lee el estado global al arrancar (y tras un 409 del gate). Sin sesión:
  // clearActiveSession pinta el banner; nunca se auto-crea sesión.
  function loadSessionState() {
    return sessionFetch(SESSION_STATE_URL)
      .then(function (res) {
        if (!res.ok) { throw new Error("HTTP " + res.status); }
        return res.json();
      })
      .then(function (data) {
        applyGlobalSessionState(data && data.state ? data.state : null);
      })
      .catch(function (err) {
        log("Aviso: no se pudo leer la sesión global (" + err.message + ").");
      });
  }

  // Vincula la sesión global con una sesión OpenCode recién creada:
  // PUT /api/session/active {session_id, expected_revision}. El backend
  // responde 409 si ya hay otra sesión activa (o la revisión va obsoleta).
  function linkGlobalSession(id) {
    var gen = sessionGeneration;
    var body = { session_id: id };
    if (sessionState && sessionState.revision != null) {
      body.expected_revision = sessionState.revision;
    }
    return sessionFetch(SESSION_ACTIVE_URL, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    }).then(function (res) {
      return res.json().catch(function () { return null; }).then(function (data) {
        if (res.ok) {
          if (data && data.state) { sessionState = data.state; }
          syncSessionSelector();
          return true;
        }
        if (res.status === 409) {
          var msg = (data && data.message) || "Ya hay otra sesión activa en otra ventana.";
          log("Aviso: la activación fue rechazada por el gate de sesión: " + msg);
          addErrorBubble(msg);
          // Se sincroniza con la realidad (adoptar la global vigente o el
          // banner si quedó invalidada) en vez de dejar la UI en una sesión
          // que el gate rechazaría en el primer prompt.
          loadSessionState();
          return false;
        }
        var msg2 = (data && data.message) || ("HTTP " + res.status);
        log("Aviso: no se pudo vincular la sesión global (" + msg2 + ").");
        return false;
      });
    }).then(function (ok) {
      // Anti-stale: si entre medias el usuario creó otra sesión o cambió la
      // global, esta respuesta ya no aplica (la generación cambió).
      if (gen !== sessionGeneration) { return false; }
      if (ok) { hideSessionBanner(); }
      return ok;
    }).catch(function (err) {
      log("Aviso: error de red al vincular la sesión global (" + err.message + ").");
      return false;
    });
  }

  // Cambio de sesión desde el selector #session-list: PUT /api/session/active
  // con la revisión conocida. 409 = otra ventana activó otra sesión: se
  // notifica y se revierte el selector al estado global conocido, sin volver
  // a leer estado para no entrar en bucles de adopción.
  function activateGlobalSession(id) {
    if (!id) {
      // No existe ruta HTTP para invalidar la sesión global
      // (invalidate_session no tiene endpoint): solo se desmarca el selector;
      // el backend seguirá exigiendo sesión hasta que otra ventana cree una.
      syncSessionSelector();
      return;
    }
    if (id === sessionId) { syncSessionSelector(); return; }
    var body = { session_id: id };
    if (sessionState && sessionState.revision != null) {
      body.expected_revision = sessionState.revision;
    }
    sessionFetch(SESSION_ACTIVE_URL, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    }).then(function (res) {
      return res.json().catch(function () { return null; }).then(function (data) {
        if (res.ok) {
          if (data && data.state) { sessionState = data.state; }
          adoptGlobalSession(id);
          return;
        }
        if (res.status === 409) {
          var msg = (data && data.message) || "Ya hay otra sesión activa en otra ventana.";
          log("Aviso: la activación fue rechazada por el gate de sesión: " + msg);
          addErrorBubble(msg);
          syncSessionSelector(); // revierte el selector al estado conocido
          return;
        }
        var msg2 = (data && data.message) || ("HTTP " + res.status);
        log("Aviso: no se pudo activar la sesión global (" + msg2 + ").");
        syncSessionSelector();
      });
    }).catch(function (err) {
      log("Aviso: error de red al activar la sesión global (" + err.message + ").");
      syncSessionSelector();
    });
  }

  // Canal SSE de sesión global, independiente del canal /event de OpenCode.
  // Guard anti-duplicado: si ya se abrió (o está en curso), no se crea otro.
  function connectSessionEvents() {
    if (sessionEventsStarted) { return; }
    sessionEventsStarted = true;
    openSessionEvents();
  }

  function openSessionEvents() {
    if (sessionReconnectTimer) {
      clearTimeout(sessionReconnectTimer);
      sessionReconnectTimer = null;
    }
    var url = SESSION_EVENTS_URL;
    try {
      // EventSource no permite headers custom: el token va en la query string
      // (aceptado por _authorized() del backend). Riesgo documentado: puede
      // quedar registrado en logs del proxy/servidor.
      if (window.JarvisAuth && typeof window.JarvisAuth.token === "function") {
        var token = window.JarvisAuth.token();
        if (token) { url += "?token=" + encodeURIComponent(token); }
      }
    } catch (e) { /* sin token: el canal fallará con 401 y reintentará */ }
    var es = new EventSource(url, { withCredentials: true });
    sessionEs = es;
    es.addEventListener("open", function () {
      sessionReconnectAttempts = 0;
      sessionEventsWarned = false;
      log("Canal de sesión global conectado.");
    });
    es.addEventListener("session.active.changed", function (evt) {
      var state = null;
      try {
        var payload = JSON.parse(evt.data || "{}");
        state = payload && payload.state ? payload.state : null;
      } catch (e) { return; } // payload ilegible: se ignora este evento
      applyGlobalSessionState(state);
    });
    es.onerror = function () {
      // Se toma el control del reintento: se cierra este EventSource y se
      // reconecta con backoff acotado (evita el bucle nativo tras 401).
      if (sessionEs === es) {
        es.close();
        sessionEs = null;
      }
      scheduleSessionReconnect();
    };
  }

  function scheduleSessionReconnect() {
    if (sessionReconnectTimer) { return; }
    var delay = Math.min(
      SESSION_RECONNECT_MAX_MS,
      SESSION_RECONNECT_MIN_MS * Math.pow(2, sessionReconnectAttempts)
    );
    sessionReconnectAttempts++;
    if (!sessionEventsWarned) {
      sessionEventsWarned = true;
      log("Aviso: canal de sesión global caído; se reconectará.");
    }
    sessionReconnectTimer = setTimeout(function () {
      sessionReconnectTimer = null;
      openSessionEvents();
    }, delay);
  }

  /* --------------------------------------------------------- eventos SSE */

  function handleEvent(evt) {
    var data;
    try { data = JSON.parse(evt.data); } catch (e) { return; }
    if (!data || !data.type) return;
    var props = data.properties || {};

    switch (data.type) {

      case "message.part.delta": {
        // Evento real (v1.19.6): properties {sessionID, messageID, partID, field, delta}
        // Deltas de subagentes registrados: alimentan el inspector en vivo y
        // salen antes del filtro de sesión activa (sus deltas no pasan por el chat).
        var dsid = props.sessionID || null;
        if (dsid && agentRegistry[dsid] && agentRegistry[dsid].tipo === "subagente") {
          if (props.field === "text") { updateSubagentLive(dsid, props.delta || "", true); }
        }
        if (props.sessionID && sessionId && props.sessionID !== sessionId) return;
        if (props.field !== "text") return; // reasoning y demás: no van a la burbuja
        var dId = props.messageID || props.partID || currentAssistantId || "current";
        // Filtro de rol estricto: solo texto del asistente llega al chat. Si el rol
        // aún es desconocido (message.updated no ha llegado), no se crea burbuja:
        // evita duplicar la burbuja optimista del usuario. resyncLastAssistant
        // cubre el render completo al final del turno.
        if (messageRoles[dId] !== "assistant") return;
        if (!bubbles[dId]) {
          currentAssistantId = dId; // fija el ID para el fallback de message.part.updated
          assistantBubble(dId);
        }
        var db = bubbles[dId];
        db.text += (props.delta || "");
        bumpContextEstimate((props.delta || "").length); // estimación viva de tokens (Fase 3.2)
        queueMarkdownRender(dId); // throttle: evita repintar innerHTML por cada delta
        updateMainAgentLive(db.text, true); // estado en vivo del orquestador en el inspector
        if (!streamStarted) { streamStarted = true; setRing("responding"); }
        if (isPinned()) { scrollBottom(); }
        break;
      }

      case "message.part.updated": {
        // Filtro defensivo a nivel de properties (algunas variantes traen sessionID aquí)
        var usid = props.sessionID || (data && data.sessionID) || null;
        // Snapshot de texto de un subagente registrado: reemplaza el informe en
        // vivo del inspector (fuente fiable); sale antes del filtro de sesión.
        var up0 = props.part || {};
        if (usid && up0.type === "text" && agentRegistry[usid] && agentRegistry[usid].tipo === "subagente") {
          updateSubagentLive(usid, up0.text || "", false);
        }
        if (usid && sessionId && usid !== sessionId) return;
        // Evento real (v1.19.6): properties {sessionID, part, time}; el ID va en part.messageID
        var upart = props.part || {};
        var uId = upart.messageID || props.messageID || currentAssistantId;
        if (upart.sessionID && sessionId && upart.sessionID !== sessionId) return;
        // Las partes "tool" alimentan el rail (subagentes), no el chat
        if (upart.type === "tool") { handleToolPart(upart); return; }
        if (upart.type !== "text") return;
        if (!uId) return;
        // Filtro de rol estricto: solo texto del asistente llega a la burbuja.
        // Rol desconocido (message.updated aún no llegó): no crear burbuja para
        // no duplicar la optimista del usuario; la burbuja del asistente se crea
        // cuando message.updated registra el rol o vía resyncLastAssistant.
        if (messageRoles[uId] !== "assistant") return;
        currentAssistantId = uId;
        var ub = assistantBubble(uId);
        ub.text = upart.text || "";
        applyMarkdown(ub, ub.text); // render completo: parte actualizada = snapshot fiable
        updateMainAgentLive(ub.text, false); // estado en vivo del orquestador (snapshot fiable)
        if (isPinned()) { scrollBottom(); }
        break;
      }

      case "session.status": {
        // Filtro defensivo: estados de sesiones no activa no tocan el estado local
        var ssid = props.sessionID ||
          (props.properties && props.properties.sessionID) ||
          (data && data.sessionID) || null;
        if (ssid && sessionId && ssid !== sessionId) return;
        // v1.19.6: properties.status es objeto {type:"busy"|"idle"} (se admite string legado)
        var st = props.status;
        var stType = (typeof st === "string") ? st : (st && st.type);
        if (stType === "busy") { setBusy(true); }
        else if (stType === "idle") {
          // Fase 3.4: vía fiable de fin de turno → apaga la luz COMPACTANDO
          setLight("light-compacting", false);
          finishTurn();
        }
        break;
      }

      case "session.idle": {
        // Filtro defensivo: id de sesiones no activa se ignora en silencio
        var isid = props.sessionID ||
          (props.properties && props.properties.sessionID) ||
          (data && data.sessionID) || null;
        if (isid && sessionId && isid !== sessionId) {
          // Fase 3.4: idle de un subagente registrado → refresca la luz DELEGANDO
          if (agentRegistry[isid] && agentRegistry[isid].tipo === "subagente") {
            updateDelegatingLight();
          }
          return;
        }
        // Fase 3.4: fin de turno de la sesión activa → apaga la luz COMPACTANDO
        setLight("light-compacting", false);
        // Legado: casi no se emite en v1.19.6; session.status idle es la vía fiable.
        finishTurn();
        break;
      }

      case "session.error": {
        // ID de sesión extraído de forma defensiva (varía según variante del payload)
        var errSid = props.sessionID ||
          (props.properties && props.properties.sessionID) ||
          (data && data.sessionID) || null;
        // Error de una sesión no activa: no se pinta en el chat, solo aviso discreto
        if (errSid && sessionId && errSid !== sessionId) {
          log("Evento de error de sesión " + shortId(errSid) + " ignorado (sesión no activa)");
          return;
        }
        setBusy(false);
        // v1.19.6: el error viene anidado en properties.error = {name, data:{message,…}}
        // (schema del binario de OpenCode); props.name / props.data planos son la
        // variante legada. Se leen ambas formas para no volver a perder el nombre.
        var errObj = (props.error && typeof props.error === "object") ? props.error : null;
        var errData = (errObj && errObj.data) || props.data || null;
        var name = props.name || (errObj && errObj.name) || (errData && errData.name) || "ErrorSinNombre";
        var msg = (errData && errData.message) || (errData && errData.detail) || "";
        // Firma combinada nombre+mensaje: la pista de "abort" puede estar en cualquiera
        // de los dos (p. ej. name="MessageAbortedError", data.message="Aborted").
        var abortSig = name + " " + msg;
        // Fase 7: detención manual confirmada por SSE: sin burbuja de error ni
        // traceback; el anillo se queda detenido y aparece el indicador con REANUDAR.
        // manualAbortPending NO se resetea aquí: si luego llega session.status idle,
        // finishTurn debe seguir viendo la detención y mantener el anillo "stopped".
        if (manualAbortPending && /abort/i.test(abortSig)) {
          setRing("stopped"); // setBusy(false) lo dejó en "idle"; lo devolvemos a "stopped"
          showStoppedIndicator();
          log("Detención manual (" + name + ")");
          break;
        }
        // Un error real prevalece sobre una detención pendiente: traceback visible
        manualAbortPending = false;
        setRing("idle");
        if (name === "MessageAbortedError" || /abort/i.test(abortSig)) {
          addSystemBubble("Respuesta detenida");
          log("Respuesta detenida (session.error)");
          break;
        }
        // Traceback legible: campos conocidos del error + mensaje/detalle
        var lines = ["Error de sesión: " + name];
        if (msg) { lines.push("Mensaje: " + msg); }
        var tb = [];
        if (errData) {
          if (errData.name) { tb.push("name: " + errData.name); }
          if (errData.code) { tb.push("code: " + errData.code); }
          if (errData.stack) { tb.push("stack: " + String(errData.stack).slice(0, 400)); }
        }
        if (tb.length) {
          lines.push("Traceback:\n" + tb.join("\n"));
        } else {
          // Respaldo: volcado JSON del objeto de error (o del payload completo)
          // recortado a ~800 caracteres
          var dumpTarget = errObj || errData || props;
          var dump;
          try { dump = JSON.stringify(dumpTarget, null, 2); }
          catch (e) { dump = String(dumpTarget); }
          if (dump.length > 800) { dump = dump.slice(0, 800) + "…"; }
          lines.push("Traceback:\n" + dump);
        }
        var text = lines.join("\n");
        // .bubble-text tiene white-space: pre-wrap: el traceback multilínea se lee bien
        addErrorBubble(text);
        // Registro resumido de una línea en ACTIVIDAD (el detalle completo va al chat)
        log("Error de sesión (" + name + "): " + (msg || "sin detalle") + " — traceback en el chat");
        break;
      }

      case "message.updated": {
        // msid/info se extraen ANTES del filtro de sesión activa: los tokens de
        // subagentes también alimentan rail/inspector (Fase 3.4), igual que los
        // deltas de message.part.delta salen antes del filtro.
        var msid = props.sessionID ||
          (props.properties && props.properties.sessionID) ||
          (data && data.sessionID) || null;
        var info = props.info || {};
        if (msid && info.tokens) { storeAgentTokens(msid, info.tokens); }
        // Filtro defensivo: mensajes de sesiones no activa no alteran roles ni contexto
        if (msid && sessionId && msid !== sessionId) return;
        // Registro de roles (guarda defensiva): evita duplicar burbuja en mensajes de usuario
        if (info.id && info.role) { messageRoles[info.id] = info.role; }
        if (info.role !== "assistant") return;
        if (info.tokens) { updateContext(info.tokens); contextUpdatedThisTurn = true; }
        break;
      }

      case "permission.asked": {
        // El agente pide permiso (bash, edit, etc.): modal para decidir.
        openPermissionModal(props);
        break;
      }

      case "permission.replied": {
        // Permiso resuelto (por nosotros u otro cliente): cerrar el modal.
        var rid = props.id || props.permissionID || props.requestID;
        if (!pendingPermission || !pendingPermission.id || pendingPermission.id === rid) {
          closePermissionModal();
        }
        break;
      }

      // Fase 3.3: compactación de contexto. Nombres de evento candidatos de
      // OpenCode (varían según versión): se cubren los tres por si acaso.
      case "session.compacted":
      case "session.compact":
      case "message.summarized": {
        handleCompactionEvent(data, props);
        break;
      }

      // step-start / step-finish: ignorar en esta fase.
      default:
        break;
    }
  }

  // Fin de turno normal (session.status idle / session.idle legado): apaga el
  // estado "PENSANDO…" y resincroniza la última respuesta desde el servidor,
  // cubriendo deltas SSE perdidos y tokens que message.updated no haya traído.
  function finishTurn() {
    setBusy(false);
    if (manualAbortPending) {
      // Fase 7: el turno terminó por detención manual (session.status idle sin
      // session.error de abort, o este llegó antes): el anillo se queda detenido
      // y se ofrece el indicador con REANUDAR. showStoppedIndicator deduplica.
      setRing("stopped");
      showStoppedIndicator();
    } else {
      setRing("idle");
    }
    // Cierre de fichas: subagentes que sigan "Trabajando…" pasan a "Finalizado";
    // si nunca llegaron deltas ni snapshot, el informe queda honesto.
    for (var aid in agentRegistry) {
      if (!agentRegistry.hasOwnProperty(aid)) continue;
      var a = agentRegistry[aid];
      if (a.tipo === "subagente" && a.estado === "Trabajando…") {
        a.estado = "Finalizado";
        if (!a.informe) { a.informe = "Sin informe detallado disponible"; }
      }
    }
    // Fase 3.4: ya no queda ningún subagente "Trabajando…" → apaga DELEGANDO
    updateDelegatingLight();
    refreshInspector();
    // Fase 3.2: cierra la estimación viva del turno; si message.updated no trajo
    // tokens, resyncLastAssistant los pedirá y updateContext reconcilia el panel.
    ctxTurnActive = false;
    resyncLastAssistant();
    // El rail NO se limpia aquí: los subagentes siguen visibles con su estado
    // final; el rail se reinicia en sendPrompt (inicio del siguiente turno).
    refreshSubagents();
    // Fase 12: si la lectura en voz alta está activa, voice_hooks lee la última
    // burbuja del asistente. Si el turno terminó por detención manual, no se
    // habla (speakable=false). Guard por si voice_hooks.js no está cargado.
    if (window.VoiceHooks && typeof window.VoiceHooks.onTurnEnd === "function") {
      window.VoiceHooks.onTurnEnd(!manualAbortPending);
    }
  }

  function resyncLastAssistant() {
    if (!sessionId) return;
    opencodeFetch("/session/" + sessionId + "/message")
      .then(function (res) {
        if (!res.ok) { throw new Error("HTTP " + res.status); }
        return res.json();
      })
      .then(function (msgs) {
        if (!msgs || !msgs.length) return;
        // Último mensaje del asistente: { info: {...}, parts: [...] }
        var last = null;
        for (var i = msgs.length - 1; i >= 0; i--) {
          var m = msgs[i] || {};
          var info = m.info || {};
          if (info.role === "assistant") { last = { info: info, parts: m.parts || [] }; break; }
        }
        if (!last) return;
        // Texto completo reconstruido desde las parts type === "text".
        var fullText = "";
        for (var j = 0; j < last.parts.length; j++) {
          var p = last.parts[j];
          if (p && p.type === "text") { fullText += (p.text || ""); }
        }
        var b = bubbles[last.info.id];
        if (!b || b.text !== fullText) {
          b = assistantBubble(last.info.id);
          b.text = fullText;
          applyMarkdown(b, fullText); // render final del turno desde el texto resincronizado
          if (isPinned()) { scrollBottom(); }
        }
        // Cierre del registro del orquestador: informe final y estado "Completado"
        // (si seguía en vivo o en "Trabajando…"; un estado final previo no se pisa).
        var mainE = agentRegistry[sessionId];
        if (mainE && mainE.tipo === "principal" &&
            (mainE.estado === "Trabajando…" || (mainE.estado || "").charAt(0) === "~")) {
          mainE.informe = truncateInforme(fullText);
          mainE.estado = "Completado";
          refreshInspector(); // fuerza el repintado del cierre del turno
        }
        // Fallback de tokens si message.updated no trajo ninguno este turno.
        if (!contextUpdatedThisTurn) {
          var tokens = (last.info && last.info.tokens) || last.tokens;
          if (tokens) { updateContext(tokens); }
        }
      })
      .catch(function (err) {
        log("Aviso: no se pudo resincronizar la respuesta (" + err.message + ")");
      });
  }

  function connectEvents() {
    var base = getBase();
    var es;
    try {
      es = new EventSource(base + "/event");
    } catch (e) {
      sseFailed = true;
      updateRailState();
      log("Aviso: no se pudo abrir el canal SSE (" + e.message + ")");
      return;
    }
    es.onopen = function () {
      sseConnected = true;
      sseFailed = false;
      sseWarned = false;
      updateRailState();
    };
    es.onmessage = handleEvent;
    es.onerror = function () {
      sseConnected = false;
      sseFailed = true;
      updateRailState();
      if (!sseWarned) {
        sseWarned = true;
        log("Aviso: conexión SSE interrumpida; el navegador intentará reconectar");
      }
    };
  }

  /* ------------------------------------------------------------- clima */

  var WMO_CODES = {
    0:  ["☀", "Despejado"],
    1:  ["🌤", "Poco nuboso"],
    2:  ["⛅", "Parcialmente nuboso"],
    3:  ["☁", "Nublado"],
    45: ["🌫", "Niebla"],
    48: ["🌫", "Niebla con escarcha"],
    51: ["🌦", "Llovizna ligera"],
    53: ["🌦", "Llovizna"],
    55: ["🌧", "Llovizna intensa"],
    56: ["🌧", "Llovizna helada"],
    57: ["🌧", "Llovizna helada intensa"],
    61: ["🌧", "Lluvia ligera"],
    63: ["🌧", "Lluvia"],
    65: ["🌧", "Lluvia intensa"],
    66: ["🌧", "Lluvia helada"],
    67: ["🌧", "Lluvia helada intensa"],
    71: ["🌨", "Nevada ligera"],
    73: ["🌨", "Nevada"],
    75: ["🌨", "Nevada intensa"],
    77: ["🌨", "Granos de nieve"],
    80: ["🌦", "Chubascos ligeros"],
    81: ["🌦", "Chubascos"],
    82: ["🌧", "Chubascos fuertes"],
    85: ["🌨", "Chubascos de nieve"],
    86: ["🌨", "Chubascos de nieve fuertes"],
    95: ["⛈", "Tormenta"],
    96: ["⛈", "Tormenta con granizo"],
    99: ["⛈", "Tormenta con granizo fuerte"]
  };

  var WEATHER_URL = "https://api.open-meteo.com/v1/forecast" +
    "?latitude=40.42&longitude=-3.70" +
    "&current=temperature_2m,weather_code,wind_speed_10m";

  function renderWeather(data) {
    var icon = $("weather-icon");
    var temp = $("weather-temp");
    var desc = $("weather-desc");
    var meta = $("weather-meta");
    var note = $("weather-note");

    if (!data || !data.current) {
      if (icon) icon.textContent = "···";
      if (temp) temp.textContent = "--";
      if (desc) desc.textContent = "Sin datos";
      if (meta) meta.textContent = "viento — · sensación —";
      if (note) note.textContent = "sin datos";
      if (!weatherLogged) {
        weatherLogged = true;
        log("Clima: sin datos (Open-Meteo no disponible)");
      }
      return;
    }

    var c = data.current;
    var code = c.weather_code;
    var mapped = WMO_CODES[code] || ["···", "Tiempo variable"];
    var now = new Date();

    if (icon) icon.textContent = mapped[0];
    if (temp) {
      temp.textContent = (typeof c.temperature_2m === "number")
        ? Math.round(c.temperature_2m) + "°C" : "--";
    }
    if (desc) desc.textContent = mapped[1];
    if (meta) {
      var wind = (typeof c.wind_speed_10m === "number")
        ? Math.round(c.wind_speed_10m) + " km/h" : "—";
      meta.textContent = "viento " + wind + " · sensación —";
    }
    if (note) {
      note.textContent = "actualizado " + now.toTimeString().slice(0, 5);
    }
    if (!weatherLogged) {
      weatherLogged = true;
      log("Clima: " + mapped[1] + ", " + (typeof c.temperature_2m === "number" ? Math.round(c.temperature_2m) + "°C" : "--"));
    }
  }

  function loadWeather() {
    fetch(WEATHER_URL)
      .then(function (res) {
        if (!res.ok) { throw new Error("HTTP " + res.status); }
        return res.json();
      })
      .then(renderWeather)
      .catch(function () { renderWeather(null); });
  }

  /* --------------------------------------------------------------- UI */

  function autoGrow() {
    var input = $("chat-input");
    if (!input) return;
    input.style.height = "auto";
    input.style.height = input.scrollHeight + "px"; // el CSS pone el max-height
  }

  function bindUi() {
    var form = $("composer");
    var input = $("chat-input");
    var btnSend = $("btn-send");
    var btnAbort = $("btn-abort");
    var btnClean = $("btn-clean");
    var btnNew = $("btn-new-session");

    // Indicador vivo de tokens junto al compositor (Fase 3.2): se crea aquí,
    // no existe en index.html
    initComposerTokens();

    if (form) {
      form.addEventListener("submit", function (e) {
        e.preventDefault();
        sendPrompt();
      });
    }
    if (btnSend) {
      btnSend.addEventListener("click", function (e) {
        e.preventDefault();
        sendPrompt();
      });
    }
    if (btnAbort) { btnAbort.addEventListener("click", abortCurrent); }
    if (btnClean) { btnClean.addEventListener("click", cleanChat); }
    if (btnNew) { btnNew.addEventListener("click", createSession); }

    // Toggle "MD": previsualización markdown en vivo bajo el compositor.
    // Sincroniza el estado inicial desde localStorage (si existe).
    var btnMd = $("btn-md-preview");
    if (btnMd) {
      var mdOn = mdPreviewEnabled();
      btnMd.classList.toggle("is-active", mdOn);
      btnMd.setAttribute("aria-pressed", mdOn ? "true" : "false");
      btnMd.addEventListener("click", toggleMdPreview);
    }

    // Left rail: limpieza, parada y selector de sesión
    var railClean = $("rail-clean");
    var railStop = $("rail-stop");
    var selSession = $("session-list");
    if (railClean) { railClean.addEventListener("click", cleanChat); }
    if (railStop) { railStop.addEventListener("click", abortCurrent); }
    if (selSession) {
      selSession.addEventListener("change", function () {
        // Tarea 4: el selector pasa por el gate de sesión global
        // (PUT /api/session/active con expected_revision). Ante 409 se
        // notifica y se revierte el selector sin volver a leer estado.
        activateGlobalSession(selSession.value);
      });
    }

    // Modal de permisos: una vez / siempre / rechazar
    var permOnce = $("perm-once");
    var permAlways = $("perm-always");
    var permReject = $("perm-reject");
    if (permOnce) { permOnce.addEventListener("click", function () { replyPermission("once"); }); }
    if (permAlways) { permAlways.addEventListener("click", function () { replyPermission("always"); }); }
    if (permReject) { permReject.addEventListener("click", function () { replyPermission("reject"); }); }

    // Inspector de agentes: plegar/desplegar y cerrar (una sola vez, en bindUi)
    var inspToggle = $("agent-inspector-toggle");
    var inspClose = $("agent-inspector-close");
    if (inspToggle) {
      inspToggle.addEventListener("click", function () {
        var panel = $("agent-inspector");
        if (!panel) return;
        var collapsed = panel.classList.toggle("is-collapsed");
        inspToggle.textContent = collapsed ? "▸" : "▾";
      });
    }
    if (inspClose) { inspClose.addEventListener("click", closeInspector); }

    // Panel Actividad: plegar/desplegar el log unificado (misma receta que
    // el inspector: toggle de clase + caret, con preferencia persistida).
    var actToggle = $("activity-toggle");
    if (actToggle) {
      actToggle.addEventListener("click", function () {
        var panel = $("activity-panel");
        var collapsed = !panel || !panel.classList.contains("collapsed");
        setActivityCollapsed(collapsed, true);
      });
    }

    if (input) {
      input.addEventListener("keydown", function (e) {
        if (e.key === "Enter" && !e.shiftKey) {
          e.preventDefault();
          sendPrompt();
        }
      });
      input.addEventListener("input", function () { autoGrow(); queueMdPreview(); });
    }
    setBusy(false); // estado inicial: LISTO, textarea y ENVIAR activos
  }

  /* ------------------------------------------- gate del orquestador */

  // Aplica el resultado del sondeo de /api/orchestrator/health al banner
  // #orch-banner y al bloqueo del composer. Fail-closed: cualquier estado
  // distinto de "operational" (incluido un payload inválido) bloquea.
  function applyOrchHealth(data) {
    var state = (data && (data.state === "operational" || data.state === "loading"))
      ? data.state : "down";
    var banner = $("orch-banner");
    var textEl = $("orch-banner-text");
    var input = $("chat-input");
    var btnSend = $("btn-send");

    if (banner) {
      banner.classList.remove("orch-banner-loading", "orch-banner-down");
      if (state === "operational") {
        banner.classList.add("hidden");
      } else {
        banner.classList.remove("hidden");
        banner.classList.add(state === "loading" ? "orch-banner-loading" : "orch-banner-down");
        if (textEl) {
          textEl.textContent = (state === "loading")
            ? "ORQUESTADOR NO OPERATIVO — ESPERANDO MODELO"
            : "ORQUESTADOR NO OPERATIVO — SERVICIO DETENIDO";
        }
      }
    }

    var wasBlocked = orchBlocked;
    orchBlocked = (state !== "operational");
    orchState = state;

    // El bloqueo manda sobre busy: si hay un turno en curso, setBusy()
    // reactivará el composer al terminar y aquí no se pisa.
    if (input) { input.disabled = orchBlocked || busy; }
    if (btnSend) { btnSend.disabled = orchBlocked || busy; }

    if (orchBlocked && !wasBlocked) {
      log(state === "loading"
        ? "Orquestador cargando modelo: composer bloqueado hasta que esté operativo."
        : "Orquestador no disponible: composer bloqueado.");
    } else if (!orchBlocked && wasBlocked) {
      log("Orquestador operativo: composer desbloqueado.");
    }
  }

  function checkOrchestrator() {
    // fetchJson adjunta X-Jarvis-Token: el sondeo same-origin al puente local
    // también se protege cuando la consola se abre desde un dispositivo remoto.
    window.JarvisAuth.fetchJson(ORCH_HEALTH_URL, { cache: "no-store" })
      .then(applyOrchHealth)
      .catch(function () {
        // Sin puente local, red rota, 401 (token ausente/inválido) o 500
        // (orquestador sin configurar): fail-closed a "down".
        applyOrchHealth({ state: "down" });
      });
  }

  function startOrchPoller() {
    if (orchTimer) { clearInterval(orchTimer); }
    checkOrchestrator();
    orchTimer = setInterval(checkOrchestrator, ORCH_POLL_MS);
  }

  /* ------------------------------------------------------------- boot */

  function boot() {
    bindUi();
    initActivityPanel(); // restaura el estado plegado del log de actividad
    bindRailResize();
    initContextRing();
    renderServerPid();
    // Tarea 4: se lee la sesión global activa (GET /api/session/state) sin
    // auto-creación. Si hay sesión vigente se adopta; si no, clearActiveSession
    // pinta el banner con la acción explícita NUEVA SESIÓN. El selector se
    // repuebla después para reflejar la sesión global.
    loadSessionState()
      .then(function () { return loadSessions(); })
      .then(function () { syncSessionSelector(); })
      .catch(function () {
        // loadSessionState ya registró el aviso y dejó la UI coherente.
      });
    connectEvents();
    connectSessionEvents(); // Tarea 4: canal SSE de sesión global (independiente del canal /event)
    loadWeather(); // el HTML muestra el panel de clima "actualizando…"
    if (weatherTimer) { clearInterval(weatherTimer); }
    weatherTimer = setInterval(loadWeather, WEATHER_INTERVAL_MS);
    startClock(); // reloj y fecha en la sidebar derecha
    // Gate de salud del orquestador: banner + bloqueo del composer hasta que
    // llama-server responda /health con el modelo listo.
    startOrchPoller();
    // Fase 10: panel de servicios y vista SERVICIOS · LOGS (js/services.js).
    // Se inicializa aquí para no tocar el resto del boot; si el script no
    // está cargado (página antigua), se omite sin efecto.
    if (window.JarvisServices && typeof window.JarvisServices.init === "function") {
      window.JarvisServices.init();
    }
    // Fase 12: controles de voz (micrófono STT + interruptor TTS, js/voice_hooks.js).
    // Se inicializa aquí con el mismo patrón que services.js: si el script no
    // está cargado (página antigua), se omite sin efecto.
    if (window.VoiceHooks && typeof window.VoiceHooks.init === "function") {
      window.VoiceHooks.init();
    }
    // Apartado 4: vista Gemini con acceso restringido a D:\Repositorios
    // (js/gemini.js). Mismo patrón de carga mínima: si el script no está
    // cargado (página antigua), se omite sin efecto.
    if (window.JarvisGemini && typeof window.JarvisGemini.init === "function") {
      window.JarvisGemini.init();
    }
    // Apartado 7: vista MAPA con Leaflet (js/map.js). Leaflet no se carga con
    // un <script> estático: map.js inyecta vendor/leaflet/ de forma perezosa la
    // primera vez que se abre la pestaña. Mismo patrón de carga mínima: si el
    // script no está cargado (página antigua), se omite sin efecto.
    if (window.JarvisMap && typeof window.JarvisMap.init === "function") {
      window.JarvisMap.init();
    }
    // Apartado 8: vista CALENDARIO con eventos (js/calendar.js). Todo en el
    // frontend (localStorage), sin dependencias externas. Mismo patrón de
    // carga mínima: si el script no está cargado (página antigua), se omite.
    if (window.JarvisCalendar && typeof window.JarvisCalendar.init === "function") {
      window.JarvisCalendar.init();
    }
    // Vista VISIÓN (js/vision.js). Mismo patrón de carga mínima: si el script
    // no está cargado (página antigua), se omite sin efecto.
    if (window.JarvisVision && typeof window.JarvisVision.init === "function") {
      window.JarvisVision.init();
    }
    // Pausar el anillo cuando la pestaña no está visible (ahorra rAF/CPU)
    document.addEventListener("visibilitychange", function () {
      if (document.hidden) { stopRingLoop(); } else { startRingLoop(); }
    });
  }

  // API pública para voice_hooks.js: window.Jarvis.setRingState("idle"|...)
  window.Jarvis = { setRingState: setRing };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();