/* =====================================================================
   Jarvis Pro — Consola IA · lógica de la UI
   Chat nativo conectado al servidor OpenCode local (sesión HTTP + SSE)
   y anillo "Cortana" de contexto en canvas.
   ===================================================================== */

(function () {
  "use strict";

  /* ------------------------------------------------------- constantes */

  var FALLBACK_BASE = "http://127.0.0.1:4096"; // si falta el <meta> base
  var CONTEXT_LIMIT = 32768;                  // límite real del modelo
  var MAX_LOG_ENTRIES = 200;
  var SCROLL_THRESHOLD = 80;                 // px para "estar al fondo"
  var WEATHER_INTERVAL_MS = 10 * 60 * 1000; // refresco cada 10 minutos
  var RING_CSS = 180;            // lado en px del canvas #context-ring
  var RING_C = 90;               // centro del anillo (RING_CSS / 2)
  var RING_R = 78;               // radio del anillo de contexto
  var RING_LW = 10;              // grosor de línea del anillo
  var RAIL_MIN_W = 220;          // ancho mínimo del rail izquierdo (px)
  var RAIL_MAX_W = 420;          // ancho máximo del rail izquierdo (px)

  /* ------------------------------------------------------------ estado */

  var sessionId = null;
  var busy = false;
  var ringState = "idle";        // idle | thinking | responding | stopped
  var ringCtx = null;            // contexto 2D del canvas #context-ring
  var ringRaf = null;            // id de requestAnimationFrame del anillo
  var ringColors = { accent: "#00b3ff", warn: "#ffb300", border: "#123055" };
  var streamStarted = false;
  var lastSnapshot = { input: 0, total: 0, percent: 0 };
  var bubbles = {};              // messageId -> { el, textEl, text }
  var messageRoles = {};        // messageId -> "user" | "assistant" | ...
  var sseWarned = false;
  var sseConnected = false;      // el canal SSE está abierto ahora mismo
  var sseFailed = false;         // hubo un fallo de SSE en el turno/rail actual
  var uptimeTimer = null;        // setInterval del cronómetro de sesión
  var uptimeStart = null;        // Date de inicio de la sesión actual
  var pendingPermission = null;  // { id, title, desc } del permiso abierto
  var railTasks = {};            // clave -> { el, labelEl, spinnerEl, done }
  var subagentSessions = [];     // sessionIDs de subagentes vistos (task)
  var subagentTimer = null;      // refresco diferido de subagentes
  var weatherTimer = null;
  var weatherLogged = false;
  var currentAssistantId = null; // messageId de la burbuja asistente en curso
  var abortedByUser = false;     // el usuario pulsó DETENER en el turno actual
  var contextUpdatedThisTurn = false; // message.updated trajo tokens en este turno

  /* ------------------------------------------------------------ helpers */

  function $(id) { return document.getElementById(id); }

  function getBase() {
    var meta = document.querySelector('meta[name="opencode-base"]');
    var base = meta ? (meta.getAttribute("content") || "").trim() : "";
    if (!base || base === "__OPENCODE_BASE__") { return FALLBACK_BASE; }
    while (base.charAt(base.length - 1) === "/") {
      base = base.slice(0, -1);
    }
    return base;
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

  // Siempre se usa textContent: el HTML de mensajes NUNCA se interpreta.
  function addBubble(cls, text) {
    var logEl = $("chat-log");
    var div = document.createElement("div");
    div.className = "bubble " + cls;
    var span = document.createElement("span");
    span.className = "bubble-text";
    span.textContent = text || "";
    div.appendChild(span);
    if (logEl) { logEl.appendChild(div); }
    scrollBottom();
    return { el: div, textEl: span, text: text || "" };
  }

  function addSystemBubble(text) { return addBubble("bubble-system", text); }
  function addErrorBubble(text) { return addBubble("bubble-error", text); }

  // Devuelve la burbuja del asistente para `messageId`, creándola si no existe.
  function assistantBubble(messageId) {
    if (bubbles[messageId]) return bubbles[messageId];
    var b = addBubble("bubble-assistant", "");
    bubbles[messageId] = b;
    messageRoles[messageId] = "assistant";
    return b;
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
    fetch(getBase() + "/permission/" + encodeURIComponent(id) + "/reply", {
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

  // Crea el <button class="rail-item"> con spinner y label (el spinner se
  // anima solo con CSS; el JS solo lo crea o lo retira al terminar).
  function buildRailItem(key, label) {
    var btn = document.createElement("button");
    btn.className = "rail-item";
    btn.type = "button";
    var spinner = document.createElement("span");
    spinner.className = "rail-item-spinner";
    var labelEl = document.createElement("span");
    labelEl.className = "rail-item-label";
    labelEl.textContent = label;
    btn.appendChild(spinner);
    btn.appendChild(labelEl);
    btn.addEventListener("click", function () { showSubagentDetail(key); });
    return { el: btn, labelEl: labelEl, spinnerEl: spinner, done: false,
             label: label, detail: "" };
  }

  function markRailTaskDone(key) {
    var task = railTasks[key];
    if (!task || task.done) return;
    task.done = true;
    if (task.spinnerEl && task.spinnerEl.parentNode) {
      task.spinnerEl.parentNode.removeChild(task.spinnerEl);
    }
  }

  // Reconstruye #rail-activity a partir de railTasks (lista pequeña).
  function syncRailActivity() {
    var host = $("rail-activity");
    if (!host) return;
    host.innerHTML = "";
    for (var key in railTasks) {
      if (!railTasks.hasOwnProperty(key)) continue;
      host.appendChild(railTasks[key].el);
    }
  }

  // Al hacer clic en una tarea del rail se muestra el detalle en el chat.
  function showSubagentDetail(key) {
    var task = railTasks[key];
    if (!task) return;
    addSystemBubble("Subagente " + task.label + "\n" + (task.detail || "Sin detalles adicionales."));
  }

  // Comprueba vía GET /session si los subagentes siguen ocupados; cuando
  // todos terminan, marca las tareas del rail como finalizadas.
  function refreshSubagents() {
    if (!subagentSessions.length) return;
    fetch(getBase() + "/session")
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
    var done = (st.status === "completed" || st.status === "error");
    if (done) {
      markRailTaskDone(key);
    } else {
      scheduleSubagentRefresh();
    }
  }

  /* ------------------------------------------------ sesiones (rail/topbar) */

  function loadSessions() {
    fetch(getBase() + "/session")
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

  // Cambia la sesión activa y reinicia la vista del chat. El cronómetro
  // (#session-uptime) es de la aplicación, NO se reinicia aquí.
  function switchSession(id) {
    if (!id || id === sessionId) return;
    sessionId = id;
    var logEl = $("chat-log");
    if (logEl) { logEl.innerHTML = ""; }
    bubbles = {};
    messageRoles = {};
    currentAssistantId = null;
    abortedByUser = false;
    contextUpdatedThisTurn = false;
    resetContextPanel();
    closePermissionModal(); // el modal de permisos no sobrevive al cambio de sesión
    log("Sesión cambiada: " + sessionId);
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

  function resetContextPanel() {
    lastSnapshot = { input: 0, total: 0, percent: 0 };
    var el;
    el = $("context-tokens"); if (el) el.textContent = "0 / " + CONTEXT_LIMIT + " tokens";
    el = $("context-pct"); if (el) el.textContent = "0%";
    el = $("context-fill"); if (el) el.style.width = "0%";
    el = $("context-note"); if (el) el.textContent = "Sin datos todavía";
  }

  // tokens: { input, cache: { read }, output, ... } (formato message.info de OpenCode)
  function updateContext(tokens) {
    if (!tokens) return;
    var input = tokens.input || 0;
    var cacheRead = (tokens.cache && tokens.cache.read) ? tokens.cache.read : 0;
    var used = input + cacheRead; // el contexto ocupado real incluye lo cacheado leído
    var pct = used / CONTEXT_LIMIT;
    lastSnapshot = { input: input, total: used, percent: pct };

    var el;
    el = $("context-tokens"); if (el) el.textContent = used + " / " + CONTEXT_LIMIT + " tokens";
    el = $("context-pct"); if (el) el.textContent = Math.round(pct * 100) + "%";
    el = $("context-fill"); if (el) el.style.width = Math.min(100, pct * 100) + "%";
    el = $("context-note");
    if (el) {
      if (used === 0) { el.textContent = "Sin datos todavía"; }
      else if (pct < 0.5) { el.textContent = "Contexto holgado"; }
      else if (pct < 0.85) { el.textContent = "Contexto en uso"; }
      else { el.textContent = "Contexto alto"; }
    }
    setRing(pct < 0.85 ? "idle" : "responding");
  }

  /* ------------------------------------------------------------ busy/UI */

  function setBusy(b) {
    busy = !!b;
    var input = $("chat-input");
    var btnSend = $("btn-send");
    var btnAbort = $("btn-abort");
    var state = $("session-state");
    var dot = $("session-dot");

    if (input) { input.disabled = busy; }
    if (btnSend) { btnSend.disabled = busy; }
    if (btnAbort) { btnAbort.disabled = !busy; }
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

  function createSession() {
    var base = getBase();
    fetch(base + "/session", {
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
        contextUpdatedThisTurn = false;
        resetContextPanel();
        if (sessionId) {
          log("Sesión creada: " + sessionId);
          startUptime(); // cronómetro de sesión en #session-uptime
          loadSessions(); // refrescar el selector del rail con la sesión nueva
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
    if (!sessionId) {
      addErrorBubble("No hay sesión activa; espera a que se cree o pulsa NUEVA SESIÓN.");
      return;
    }

    addBubble("bubble-user", text);
    if (input) { input.value = ""; autoGrow(); }
    currentAssistantId = null;
    abortedByUser = false;
    contextUpdatedThisTurn = false;
    // Nuevo turno: el rail de actividad arranca limpio
    railTasks = {};
    subagentSessions = [];
    syncRailActivity();
    setBusy(true);

    var base = getBase();
    // Modelo y agente los decide el servidor con su config por defecto.
    fetch(base + "/session/" + sessionId + "/prompt_async", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ parts: [{ type: "text", text: text }] })
    })
      .then(function (res) {
        if (!res.ok) { throw new Error("HTTP " + res.status); }
        scrollBottom();
      })
      .catch(function (err) {
        setBusy(false);
        addErrorBubble("Error al enviar el mensaje: " + err.message);
        log("Error al enviar: " + err.message);
      });
  }

  function abortCurrent() {
    if (!sessionId) return;
    abortedByUser = true; // para que el apagado muestre "DETENIDO" y no "LISTO"
    setRing("stopped"); // el anillo pasa a estado detenido hasta el próximo turno
    closePermissionModal(); // tras detener, ningún permiso queda pendiente
    var base = getBase();
    fetch(base + "/session/" + sessionId + "/abort", { method: "POST" })
      .catch(function (err) { log("Error al detener: " + err.message); });
    // el cuerpo (200 / JSON true) se ignora: el estado real llega por SSE
  }

  function cleanChat() {
    // "/clean" no existe como comando en OpenCode v1.19.6; acuerdo con el
    // usuario: limpiar solo la vista, sesión y contexto intactos en el servidor.
    var logEl = $("chat-log");
    if (logEl) { logEl.innerHTML = ""; }
    bubbles = {};
    messageRoles = {};
    currentAssistantId = null;
    log("Vista de chat limpiada (/clean local; sesión intacta en el servidor)");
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
        db.textEl.textContent = db.text;
        if (!streamStarted) { streamStarted = true; setRing("responding"); }
        if (isPinned()) { scrollBottom(); }
        break;
      }

      case "message.part.updated": {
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
        ub.textEl.textContent = ub.text;
        if (isPinned()) { scrollBottom(); }
        break;
      }

      case "session.status": {
        // v1.19.6: properties.status es objeto {type:"busy"|"idle"} (se admite string legado)
        var st = props.status;
        var stType = (typeof st === "string") ? st : (st && st.type);
        if (stType === "busy") { setBusy(true); }
        else if (stType === "idle") { finishTurn(); }
        break;
      }

      case "session.idle": {
        // Legado: casi no se emite en v1.19.6; session.status idle es la vía fiable.
        finishTurn();
        break;
      }

      case "session.error": {
        setBusy(false);
        setRing("idle");
        var name = props.name || "";
        var text;
        if (name === "MessageAbortedError") {
          text = "Respuesta detenida";
        } else {
          var detail = props.data && props.data.message ? props.data.message : "";
          text = "Error de sesión: " + (name || "desconocido") + (detail ? " — " + detail : "");
        }
        addSystemBubble(text);
        log(text);
        break;
      }

      case "message.updated": {
        var info = props.info || {};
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
    setRing("idle");
    resyncLastAssistant();
    // El rail NO se limpia aquí: los subagentes siguen visibles con su estado
    // final; el rail se reinicia en sendPrompt (inicio del siguiente turno).
    refreshSubagents();
  }

  function resyncLastAssistant() {
    if (!sessionId) return;
    fetch(getBase() + "/session/" + sessionId + "/message")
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
          b.textEl.textContent = fullText;
          if (isPinned()) { scrollBottom(); }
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

    // Left rail: limpieza, parada y selector de sesión
    var railClean = $("rail-clean");
    var railStop = $("rail-stop");
    var selSession = $("session-list");
    if (railClean) { railClean.addEventListener("click", cleanChat); }
    if (railStop) { railStop.addEventListener("click", abortCurrent); }
    if (selSession) {
      selSession.addEventListener("change", function () {
        switchSession(selSession.value);
      });
    }

    // Modal de permisos: una vez / siempre / rechazar
    var permOnce = $("perm-once");
    var permAlways = $("perm-always");
    var permReject = $("perm-reject");
    if (permOnce) { permOnce.addEventListener("click", function () { replyPermission("once"); }); }
    if (permAlways) { permAlways.addEventListener("click", function () { replyPermission("always"); }); }
    if (permReject) { permReject.addEventListener("click", function () { replyPermission("reject"); }); }

    if (input) {
      input.addEventListener("keydown", function (e) {
        if (e.key === "Enter" && !e.shiftKey) {
          e.preventDefault();
          sendPrompt();
        }
      });
      input.addEventListener("input", autoGrow);
    }
    setBusy(false); // estado inicial: LISTO, textarea y ENVIAR activos
  }

  /* ------------------------------------------------------------- boot */

  function boot() {
    bindUi();
    bindRailResize();
    initContextRing();
    createSession();
    connectEvents();
    loadWeather(); // el HTML muestra el panel de clima "actualizando…"
    if (weatherTimer) { clearInterval(weatherTimer); }
    weatherTimer = setInterval(loadWeather, WEATHER_INTERVAL_MS);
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