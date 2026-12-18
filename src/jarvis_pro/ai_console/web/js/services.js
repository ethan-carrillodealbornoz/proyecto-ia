/* =====================================================================
   Jarvis Pro — Fase 10 · Servicios locales y visor de logs
   Panel lateral compacto + vista "SERVICIOS · LOGS" conmutables con la
   consola de chat. Habla con el puente /api/services del propio
   _FrontendServer (mismo origen): listado, start/stop, swap y logs.
   Se carga antes que app.js y expone window.JarvisServices.init().
   ===================================================================== */

(function () {
  "use strict";

  /* ------------------------------------------------------- constantes */

  var POLL_MS = 3000;        // refresco de estado y de logs
  var LOG_TAIL = 200;        // líneas pedidas al visor de logs
  var TOAST_MS = 4000;       // duración del aviso de error
  var SCROLL_THRESHOLD = 40; // px para "estar al fondo" del visor de logs

  // Estado → etiqueta y clase del badge (mismos estados que el registro).
  var STATE_META = {
    stopped:  { label: "DETENIDO",   cls: "st-stopped" },
    starting: { label: "ARRANCANDO", cls: "st-starting" },
    running:  { label: "ACTIVO",     cls: "st-running" },
    stopping: { label: "DETENIENDO", cls: "st-stopping" },
    error:    { label: "ERROR",      cls: "st-error" }
  };

  /* ------------------------------------------------------------ estado */

  var services = [];          // último snapshot de GET /api/services
  var cardEls = {};           // id -> tarjeta de la vista Servicios · Logs
  var quickEls = {};          // id -> fila del panel lateral compacto
  var selectedId = null;      // servicio cuyo log se muestra
  var pollTimer = null;
  var logsTimer = null;
  var toastTimer = null;
  var currentView = "chat";   // chat | services | gemini | map | calendar | vision

  // Estado del "Modo CIBER" del orquestador (GET/POST /api/cyber/*).
  var cyberState = null;      // último snapshot de GET /api/cyber/status
  var cyberBusy = false;      // toggle en vuelo o reinicio del orquestador
  var cyberNoteTimer = null;
  var cyberWaitTimer = null;
  var cyberWaitTries = 0;
  var orchCardEl = null;      // tarjeta del orquestador en la vista Servicios

  /* ------------------------------------------------------------ helpers */

  function $(id) { return document.getElementById(id); }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text !== undefined && text !== null) { node.textContent = String(text); }
    return node;
  }

  // Fetch JSON con manejo uniforme del contrato {ok, ...} / {ok:false, error}.
  // Si app.js ya definió window.JarvisAuth (consola cargada desde un
  // dispositivo remoto), se delega en su fetchJson para adjuntar
  // X-Jarvis-Token; el fallback conserva el comportamiento original.
  function api(path, opts) {
    if (window.JarvisAuth && window.JarvisAuth.fetchJson) {
      return window.JarvisAuth.fetchJson(path, opts);
    }
    return fetch(path, opts).then(function (res) {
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

  function toast(msg) {
    var box = $("svc-toast");
    if (!box) { return; }
    box.textContent = msg;
    box.classList.remove("hidden");
    if (toastTimer) { clearTimeout(toastTimer); }
    toastTimer = setTimeout(function () { box.classList.add("hidden"); }, TOAST_MS);
  }

  function byId(id) {
    for (var i = 0; i < services.length; i++) {
      if (services[i].id === id) { return services[i]; }
    }
    return null;
  }

  /* -------------------------------------------------- tarjetas de servicio */

  function buildCard(svc) {
    var card = el("div", "svc-card");
    card.dataset.svcId = svc.id;

    var head = el("div", "svc-card-head");
    head.appendChild(el("span", "svc-card-name", svc.name));
    head.appendChild(el("span", "svc-badge", ""));
    card.appendChild(head);

    var meta = el("div", "svc-card-meta");
    meta.appendChild(el("span", "svc-card-port", "puerto " + (svc.port || "—")));
    if (svc.category) { meta.appendChild(el("span", "svc-card-cat", svc.category)); }
    // Indicador NORMAL/CIBER (apartado 9): el orquestador con LoRA de
    // ciberseguridad cargado muestra "CIBER" junto a su categoría. En la
    // tarjeta del orquestador el badge lo gobierna /api/cyber/status (más
    // abajo se crea .svc-cyber-badge), así que aquí se omite para que no
    // se dupliquen ni se contradigan.
    if (svc.cyber_mode && !isOrchestrator(svc)) { meta.appendChild(el("span", "svc-card-cat", "CIBER")); }
    // Píldora IMAGEN: servicios con capacidad de visión (image_model === true).
    if (svc.image_model) { meta.appendChild(el("span", "svc-badge svc-badge-img", "IMAGEN")); }
    if (svc.vram_estimate) { meta.appendChild(el("span", "svc-card-vram", "~" + svc.vram_estimate + " VRAM")); }
    card.appendChild(meta);

    var pid = el("div", "svc-card-pid");
    card.appendChild(pid);

    var err = el("div", "svc-card-error hidden");
    card.appendChild(err);

    // Modo CIBER: switch solo en la tarjeta del orquestador (llama-server :8080).
    // El badge "CIBER" de esta tarjeta lo gobierna /api/cyber/status, la fuente
    // autoritativa (svc.cyber_mode se omite en buildCard para no duplicarlo).
    if (isOrchestrator(svc)) {
      orchCardEl = card;
      meta.appendChild(el("span", "svc-card-cat svc-cyber-badge hidden", "CIBER"));
      var cyberRow = el("div", "svc-cyber-row");
      var cyberLabel = el("label", "svc-cyber-switch");
      var cyberInput = document.createElement("input");
      cyberInput.type = "checkbox";
      cyberInput.className = "svc-cyber-input";
      cyberInput.setAttribute("role", "switch");
      cyberInput.setAttribute("aria-label", "Modo CIBER del orquestador");
      cyberInput.addEventListener("change", function (e) {
        e.stopPropagation();
        toggleCyber(cyberInput);
      });
      var cyberTrack = el("span", "svc-cyber-track");
      cyberTrack.appendChild(el("span", "svc-cyber-thumb"));
      cyberLabel.appendChild(cyberInput);
      cyberLabel.appendChild(cyberTrack);
      cyberLabel.appendChild(el("span", "svc-cyber-text", "MODO CIBER"));
      cyberRow.appendChild(cyberLabel);
      cyberRow.appendChild(el("span", "svc-cyber-note hidden"));
      card.appendChild(cyberRow);
    }

    var actions = el("div", "svc-card-actions");
    var btnStart = el("button", "hud-btn svc-btn", "INICIAR");
    btnStart.type = "button";
    btnStart.addEventListener("click", function (e) { e.stopPropagation(); act("start", svc.id); });
    var btnStop = el("button", "hud-btn hud-btn-danger svc-btn", "DETENER");
    btnStop.type = "button";
    btnStop.addEventListener("click", function (e) { e.stopPropagation(); act("stop", svc.id); });
    var btnSwap = el("button", "hud-btn svc-btn", "INTERCAMBIAR");
    btnSwap.type = "button";
    btnSwap.title = "Detiene el servicio activo y arranca este";
    btnSwap.addEventListener("click", function (e) {
      e.stopPropagation();
      var running = runningServiceId();
      if (!running) { return; }
      act("swap", svc.id, running);
    });
    var btnLogs = el("button", "ghost-btn svc-btn", "LOGS");
    btnLogs.type = "button";
    btnLogs.addEventListener("click", function (e) { e.stopPropagation(); selectService(svc.id); });
    actions.appendChild(btnStart);
    actions.appendChild(btnStop);
    actions.appendChild(btnSwap);
    actions.appendChild(btnLogs);
    card.appendChild(actions);

    card.addEventListener("click", function () { selectService(svc.id); });
    return card;
  }

  // Actualización por diff: solo se tocan texto/clases que cambian.
  function updateCard(card, svc) {
    var meta = STATE_META[svc.state] || { label: String(svc.state || "?").toUpperCase(), cls: "st-stopped" };
    var badge = card.querySelector(".svc-badge");
    if (badge.textContent !== meta.label || badge.className !== "svc-badge " + meta.cls) {
      badge.textContent = meta.label;
      badge.className = "svc-badge " + meta.cls;
    }
    var pidEl = card.querySelector(".svc-card-pid");
    var pidText = svc.pid ? ("PID " + svc.pid) : "";
    if (pidEl.textContent !== pidText) { pidEl.textContent = pidText; }
    var errEl = card.querySelector(".svc-card-error");
    var errText = svc.error || "";
    if (errText && errEl.textContent !== errText) { errEl.textContent = errText; }
    errEl.classList.toggle("hidden", !errText);

    // Píldora IMAGEN reactiva: se añade/quita según svc.image_model.
    var metaEl = card.querySelector(".svc-card-meta");
    var imgBadge = card.querySelector(".svc-badge-img");
    if (svc.image_model && !imgBadge) {
      imgBadge = el("span", "svc-badge svc-badge-img", "IMAGEN");
      metaEl.appendChild(imgBadge);
    } else if (!svc.image_model && imgBadge) {
      metaEl.removeChild(imgBadge);
    }

    var buttons = card.querySelectorAll(".svc-btn"); // INICIAR, DETENER, INTERCAMBIAR
    var bStart = buttons[0], bStop = buttons[1], bSwap = buttons[2];
    bStart.classList.toggle("hidden", svc.state !== "stopped" && svc.state !== "error");
    bStart.disabled = svc.state === "starting" || svc.state === "stopping";
    bStop.classList.toggle("hidden", svc.state !== "running");
    bStop.disabled = svc.state === "stopping";
    bSwap.classList.toggle("hidden", !(svc.state === "stopped" && runningServiceId()));
    card.classList.toggle("is-selected", svc.id === selectedId);
  }

  function buildQuickRow(svc) {
    var row = el("div", "svc-quick-row");
    row.dataset.svcId = svc.id;
    row.title = "Ver detalle y logs en la vista SERVICIOS · LOGS";

    var info = el("button", "svc-quick-info", "");
    info.type = "button";
    info.appendChild(el("span", "svc-badge", ""));
    info.appendChild(el("span", "svc-quick-name", svc.name));
    info.addEventListener("click", function () {
      setView("services");
      selectService(svc.id);
    });
    row.appendChild(info);

    var actions = el("span", "svc-quick-actions");
    var btnStart = el("button", "svc-quick-btn", "▶");
    btnStart.type = "button";
    btnStart.title = "Iniciar";
    btnStart.addEventListener("click", function (e) { e.stopPropagation(); act("start", svc.id); });
    var btnStop = el("button", "svc-quick-btn svc-quick-stop", "■");
    btnStop.type = "button";
    btnStop.title = "Detener";
    btnStop.addEventListener("click", function (e) { e.stopPropagation(); act("stop", svc.id); });
    var btnSwap = el("button", "svc-quick-btn", "⇄");
    btnSwap.type = "button";
    btnSwap.title = "Detener el servicio activo y arranca este";
    btnSwap.addEventListener("click", function (e) {
      e.stopPropagation();
      var running = runningServiceId();
      if (running) { act("swap", svc.id, running); }
    });
    actions.appendChild(btnStart);
    actions.appendChild(btnStop);
    actions.appendChild(btnSwap);
    row.appendChild(actions);
    return row;
  }

  function updateQuickRow(row, svc) {
    var meta = STATE_META[svc.state] || { label: "?", cls: "st-stopped" };
    var badge = row.querySelector(".svc-badge");
    if (badge.textContent !== meta.label) { badge.textContent = meta.label; }
    if (badge.className !== "svc-badge " + meta.cls) { badge.className = "svc-badge " + meta.cls; }
    var buttons = row.querySelectorAll(".svc-quick-btn"); // ▶, ■, ⇄
    buttons[0].classList.toggle("hidden", svc.state !== "stopped" && svc.state !== "error");
    buttons[1].classList.toggle("hidden", svc.state !== "running");
    buttons[2].classList.toggle("hidden", !(svc.state === "stopped" && runningServiceId()));
    row.classList.toggle("is-selected", svc.id === selectedId);
  }

  function runningServiceId() {
    for (var i = 0; i < services.length; i++) {
      if (services[i].state === "running") { return services[i].id; }
    }
    return null;
  }

  /* ------------------------------------------------ renderizado (diff) */

  function render(list) {
    // Acepta tanto el payload {ok, services:[...]} de /api/services como un
    // array directo, para no propagar un TypeError si se pasa el payload.
    services = (list && list.services) || (Array.isArray(list) ? list : []);
    var listWrap = $("services-list");
    var quickWrap = $("services-quick");
    if (!listWrap || !quickWrap) { return; }

    // Al recibir el primer snapshot se retira el aviso "sin servicios".
    var emptyMsg = quickWrap.querySelector(".svc-quick-empty");
    if (emptyMsg && services.length) { emptyMsg.remove(); }
    var cardEmpty = listWrap.querySelector(".svc-card-empty");
    if (cardEmpty && services.length) { cardEmpty.remove(); }

    var seen = {};
    services.forEach(function (svc) {
      seen[svc.id] = true;
      var card = cardEls[svc.id];
      if (!card) {
        card = buildCard(svc);
        cardEls[svc.id] = card;
        listWrap.appendChild(card);
      }
      updateCard(card, svc);

      var row = quickEls[svc.id];
      if (!row) {
        row = buildQuickRow(svc);
        quickEls[svc.id] = row;
        quickWrap.appendChild(row);
      }
      updateQuickRow(row, svc);
    });

    // Retirar tarjetas/filas de servicios que ya no existen.
    Object.keys(cardEls).forEach(function (id) {
      if (!seen[id]) {
        if (orchCardEl === cardEls[id]) { orchCardEl = null; }
        cardEls[id].remove(); delete cardEls[id];
      }
    });
    Object.keys(quickEls).forEach(function (id) {
      if (!seen[id]) { quickEls[id].remove(); delete quickEls[id]; }
    });

    // Si el servicio seleccionado desaparece, se limpia el visor.
    if (selectedId && !byId(selectedId)) {
      selectedId = null;
      stopLogsTimer();
      setLogsText("Servicio ya no disponible.", "");
    }
  }

  /* ------------------------------------------------------------- logs */

  function setLogsText(text, metaText) {
    var pre = $("svc-logs");
    var metaEl = $("svc-logs-meta");
    if (pre) { pre.textContent = text; }
    if (metaEl) { metaEl.textContent = metaText || ""; }
  }

  function loadLogs() {
    if (!selectedId) { return; }
    var svc = byId(selectedId);
    if (!svc) { return; }
    var pre = $("svc-logs");
    var nearBottom = true;
    if (pre) {
      nearBottom = pre.scrollHeight - pre.scrollTop - pre.clientHeight < SCROLL_THRESHOLD;
    }
    api("/api/services/logs?id=" + encodeURIComponent(selectedId) + "&tail=" + LOG_TAIL)
      .then(function (data) {
        var lines = data.lines || [];
        setLogsText(lines.length ? lines.join("\n") : "(sin líneas de log todavía)",
          svc.name + " · " + (STATE_META[svc.state] ? STATE_META[svc.state].label : svc.state) +
          " · " + lines.length + " líneas");
        if (pre && nearBottom) { pre.scrollTop = pre.scrollHeight; }
      })
      .catch(function (err) { toast("Logs: " + err.message); });
  }

  function selectService(id) {
    selectedId = id;
    Object.keys(cardEls).forEach(function (sid) { cardEls[sid].classList.toggle("is-selected", sid === id); });
    Object.keys(quickEls).forEach(function (sid) { quickEls[sid].classList.toggle("is-selected", sid === id); });
    loadLogs();
    startLogsTimer();
  }

  function startLogsTimer() {
    stopLogsTimer();
    if (!selectedId) { return; }
    logsTimer = setInterval(function () {
      if (document.hidden || currentView !== "services") { return; }
      loadLogs();
    }, POLL_MS);
  }

  function stopLogsTimer() {
    if (logsTimer) { clearInterval(logsTimer); logsTimer = null; }
  }

  /* ---------------------------------------------------------- acciones */

  function act(kind, id, otherId) {
    var path, opts;
    if (kind === "swap") {
      path = "/api/services/swap";
      opts = {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ stop: otherId, start: id })
      };
    } else {
      path = "/api/services/" + encodeURIComponent(id) + "/" + kind;
      opts = { method: "POST" };
    }
    api(path, opts)
      .then(function () { poll(); if (selectedId) { loadLogs(); } })
      .catch(function (err) { toast("No se pudo completar la acción: " + err.message); });
  }

  /* ------------------------------------------------ modo CIBER (orquestador) */

  // El orquestador es "qwen4-orquestador" (_ORQUESTADOR_NAME en
  // console_window.py, llama-server :8080). "qwen-rapido" (SERVICE_RAPIDO en
  // vision_orchestrator.py, :8081) es el modelo rápido y NO lleva el switch
  // CIBER; el puerto 8080 queda como respaldo por si el id cambia.
  function isOrchestrator(svc) {
    return svc.id === "qwen4-orquestador" || Number(svc.port) === 8080;
  }

  function showCyberNote(msg, isErr) {
    if (!orchCardEl) { return; }
    var note = orchCardEl.querySelector(".svc-cyber-note");
    if (!note) { return; }
    if (cyberNoteTimer) { clearTimeout(cyberNoteTimer); cyberNoteTimer = null; }
    note.textContent = msg;
    note.classList.toggle("is-err", !!isErr);
    note.classList.remove("hidden");
    if (isErr) {
      cyberNoteTimer = setTimeout(function () {
        note.classList.add("hidden");
        cyberNoteTimer = null;
      }, TOAST_MS);
    }
  }

  function clearCyberNote() {
    if (cyberNoteTimer) { clearTimeout(cyberNoteTimer); cyberNoteTimer = null; }
    if (!orchCardEl) { return; }
    var note = orchCardEl.querySelector(".svc-cyber-note");
    if (note) { note.classList.add("hidden"); note.classList.remove("is-err"); }
  }

  function loadCyberStatus() {
    if (cyberBusy) { return; } // el bucle de reinicio gestiona el estado en vuelo
    api("/api/cyber/status").then(function (data) {
      cyberState = data;
      applyCyberState();
    }).catch(function () { /* sin cambios: se conserva el último estado conocido */ });
  }

  function applyCyberState() {
    if (!cyberState || !orchCardEl || !document.contains(orchCardEl)) { return; }
    var cyber = !!cyberState.cyber;
    var input = orchCardEl.querySelector(".svc-cyber-input");
    var badge = orchCardEl.querySelector(".svc-cyber-badge");
    if (input && !cyberBusy) { input.checked = cyber; }
    if (badge) { badge.classList.toggle("hidden", !cyber); }
  }

  function toggleCyber(input) {
    if (cyberBusy) { return; }
    var prev = !input.checked; // el evento change ya invierte el checkbox
    cyberBusy = true;
    input.disabled = true;
    showCyberNote("reiniciando…", false);
    api("/api/cyber/toggle", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "toggle" })
    }).then(function (data) {
      if (data && typeof data.cyber === "boolean") {
        cyberState = { cyber: data.cyber, orchestrator_running: !data.restarting };
        input.checked = data.cyber;
        var badge = orchCardEl && orchCardEl.querySelector(".svc-cyber-badge");
        if (badge) { badge.classList.toggle("hidden", !data.cyber); }
      }
      if (data && data.restarting) { waitForOrchestrator(); }
      else { finishCyberToggle(); }
      poll();
    }).catch(function (err) {
      input.checked = prev;
      finishCyberToggle();
      showCyberNote(err.message || "no se pudo conmutar", true);
    });
  }

  function finishCyberToggle() {
    cyberBusy = false;
    if (orchCardEl) {
      var input = orchCardEl.querySelector(".svc-cyber-input");
      if (input) { input.disabled = false; }
    }
    clearCyberNote();
  }

  // Espera a que el orquestador vuelva a estar operativo tras un toggle con
  // reinicio: sondeo cada 1,5 s hasta 20 intentos (30 s) antes de rendirse.
  function waitForOrchestrator() {
    cyberWaitTries = 0;
    if (cyberWaitTimer) { clearInterval(cyberWaitTimer); cyberWaitTimer = null; }
    cyberWaitTimer = setInterval(function () {
      cyberWaitTries++;
      api("/api/cyber/status").then(function (data) {
        cyberState = data;
        if (data.orchestrator_running || cyberWaitTries >= 20) {
          clearInterval(cyberWaitTimer); cyberWaitTimer = null;
          finishCyberToggle();
          applyCyberState();
          poll();
        }
      }).catch(function () {
        if (cyberWaitTries >= 20) {
          clearInterval(cyberWaitTimer); cyberWaitTimer = null;
          finishCyberToggle();
          showCyberNote("no se pudo confirmar el reinicio", true);
        }
      });
    }, 1500);
  }

  /* ------------------------------------------------------------- vista */

  function setView(name) {
    if (name === "services" || name === "gemini" || name === "map" || name === "calendar" || name === "vision") { currentView = name; }
    else { currentView = "chat"; }
    document.body.classList.toggle("view-services", currentView === "services");
    document.body.classList.toggle("view-gemini", currentView === "gemini");
    document.body.classList.toggle("view-map", currentView === "map");
    document.body.classList.toggle("view-calendar", currentView === "calendar");
    document.body.classList.toggle("view-vision", currentView === "vision");
    var tabChat = $("tab-chat");
    var tabServices = $("tab-services");
    var tabGemini = $("tab-gemini");
    var tabMap = $("tab-map");
    var tabCalendar = $("tab-calendar");
    var tabVision = $("tab-vision");
    if (tabChat) {
      tabChat.classList.toggle("is-active", currentView === "chat");
      tabChat.setAttribute("aria-pressed", currentView === "chat" ? "true" : "false");
    }
    if (tabServices) {
      tabServices.classList.toggle("is-active", currentView === "services");
      tabServices.setAttribute("aria-pressed", currentView === "services" ? "true" : "false");
    }
    if (tabGemini) {
      tabGemini.classList.toggle("is-active", currentView === "gemini");
      tabGemini.setAttribute("aria-pressed", currentView === "gemini" ? "true" : "false");
    }
    if (tabMap) {
      tabMap.classList.toggle("is-active", currentView === "map");
      tabMap.setAttribute("aria-pressed", currentView === "map" ? "true" : "false");
    }
    if (tabCalendar) {
      tabCalendar.classList.toggle("is-active", currentView === "calendar");
      tabCalendar.setAttribute("aria-pressed", currentView === "calendar" ? "true" : "false");
    }
    if (tabVision) {
      tabVision.classList.toggle("is-active", currentView === "vision");
      tabVision.setAttribute("aria-pressed", currentView === "vision" ? "true" : "false");
    }
    if (currentView === "services") {
      poll();
      if (selectedId) { loadLogs(); startLogsTimer(); }
    } else {
      stopLogsTimer();
    }
  }

  /* ----------------------------------------------------------- polling */

  function poll() {
    if (document.hidden) { return; }
    api("/api/services").then(render).catch(function (err) {
      toast("Servicios: " + err.message);
    });
    if (currentView === "services") { loadCyberStatus(); }
  }

  /* -------------------------------------------------------------- init */

  function init() {
    if (!$("services-view")) { return; } // página sin la vista nueva: no hacer nada

    var tabChat = $("tab-chat");
    var tabServices = $("tab-services");
    if (tabChat) { tabChat.addEventListener("click", function () { setView("chat"); }); }
    if (tabServices) { tabServices.addEventListener("click", function () { setView("services"); }); }

    // Pausa del polling cuando la pestaña no está visible (ahorra peticiones).
    document.addEventListener("visibilitychange", function () {
      if (!document.hidden) {
        poll();
        if (currentView === "services" && selectedId) { loadLogs(); }
      }
    });

    if (pollTimer) { clearInterval(pollTimer); }
    pollTimer = setInterval(poll, POLL_MS);
    poll();
  }

  // API pública: la invoca app.js desde boot() (carga mínima y explícita).
  window.JarvisServices = {
    init: init,
    refresh: poll,
    setView: setView,
    select: selectService
  };
})();