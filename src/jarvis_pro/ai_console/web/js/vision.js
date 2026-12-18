/* =====================================================================
   Jarvis Pro — Vista Visión: estado de servicios (visión local y
   ComfyUI), análisis de imagen y generación con ComfyUI. Habla con el
   puente /api/vision del propio backend (mismo origen). Se carga antes
   que app.js y expone window.JarvisVision.init().
   ===================================================================== */

(function () {
  "use strict";

  /* ------------------------------------------------------- constantes */

  var POLL_MS = 5000;           // sondeo normal de GET /api/vision/status
  var FAST_POLL_MS = 1500;      // sondeo acelerado tras una acción
  var FAST_POLL_MAX_MS = 60000; // límite del sondeo acelerado (60 s)
  var GEN_TIMEOUT_MS = 300000;  // margen para análisis/generación lentos

  /* ------------------------------------------------------------ estado */

  var initialized = false;      // guard contra doble inicialización
  var pollTimer = null;         // intervalo de sondeo activo
  var fastPollStart = 0;        // marca temporal del sondeo acelerado
  var analyzing = false;        // hay un análisis en vuelo
  var generating = false;       // hay una generación en vuelo
  var genPollTimer = null;      // timeout del sondeo de jobs.generate
  var selectedFile = null;      // archivo elegido en #vision-file

  /* ------------------------------------------------------------ helpers */

  function $(id) { return document.getElementById(id); }

  // Fetch JSON con manejo uniforme del contrato {ok, ...} / {ok:false, error}.
  // Si app.js ya definió window.JarvisAuth (consola cargada desde un
  // dispositivo remoto), se delega en su fetchJson para adjuntar
  // X-Jarvis-Token; el fallback usa fetch con credenciales same-origin.
  function api(path, opts) {
    if (window.JarvisAuth && window.JarvisAuth.fetchJson) {
      return window.JarvisAuth.fetchJson(path, opts);
    }
    var merged = opts || {};
    if (!merged.credentials) { merged.credentials = "same-origin"; }
    return fetch(path, merged).then(function (res) {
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

  // Timeout manual: fetch nativo no tiene timeout y la CLI puede tardar.
  function apiTimeout(path, opts, ms) {
    return new Promise(function (resolve, reject) {
      var timer = setTimeout(function () {
        reject(new Error("Tiempo de espera agotado (" + Math.round(ms / 1000) + " s)"));
      }, ms);
      api(path, opts).then(function (data) {
        clearTimeout(timer);
        resolve(data);
      }, function (err) {
        clearTimeout(timer);
        reject(err);
      });
    });
  }

  function postJson(path, body) {
    return api(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {})
    });
  }

  /* ------------------------------------------------------ estado visual */

  function serviceLabel(state) {
    if (state === "active" || state === "ok" || state === "running" || state === "ready") {
      return "Activo";
    }
    if (state === "starting" || state === "starting_up" || state === "launching") {
      return "Arrancando";
    }
    if (state === "error" || state === "failed" || state === "err") {
      return "Error";
    }
    return "Inactivo";
  }

  function serviceIsOk(state) {
    return state === "active" || state === "ok" || state === "running" || state === "ready";
  }

  function serviceIsErr(state) {
    return state === "error" || state === "failed" || state === "err";
  }

  function setServiceBadge(id, state) {
    var node = $(id);
    if (!node) { return; }
    node.textContent = serviceLabel(state);
    node.className = serviceIsOk(state) ? "is-ok" : (serviceIsErr(state) ? "is-err" : "");
  }

  // Normaliza services: si viene como array, lo convierte por id.
  function normalizeServices(raw) {
    var services = raw || {};
    if (Object.prototype.toString.call(services) === "[object Array]") {
      var byId = {};
      for (var i = 0; i < services.length; i++) {
        var item = services[i] || {};
        var key = item.id || item.name || item.key || ("svc" + i);
        byId[key] = item;
      }
      services = byId;
    }
    return services;
  }

  function serviceState(services, names) {
    for (var i = 0; i < names.length; i++) {
      var svc = services[names[i]];
      if (svc && typeof svc === "object" && svc.state !== undefined) {
        return String(svc.state);
      }
      if (typeof svc === "string") { return svc; }
    }
    return "inactive";
  }

  function renderStatus(data) {
    var services = normalizeServices(data && data.services);
    var visionState = serviceState(services, ["vision", "local_vision", "local"]);
    var comfyState = serviceState(services, ["comfyui", "comfy"]);

    setServiceBadge("vision-state-vision", visionState);
    setServiceBadge("vision-state-comfyui", comfyState);

    var header = $("vision-status");
    if (header) {
      header.textContent = "Visión: " + serviceLabel(visionState) +
        " · ComfyUI: " + serviceLabel(comfyState);
    }

    var restoreBtn = $("vision-restore");
    if (restoreBtn) {
      // Visible solo si algún servicio necesita restauración.
      var needsRestore =
        serviceState(services, ["vision", "local_vision", "local"]).indexOf("restor") === 0 ||
        serviceState(services, ["comfyui", "comfy"]).indexOf("restor") === 0;
      restoreBtn.hidden = !needsRestore;
    }

    return { vision: visionState, comfyui: comfyState };
  }

  function anyStarting(states) {
    var keys = Object.keys(states);
    for (var i = 0; i < keys.length; i++) {
      if (serviceLabel(states[keys[i]]) === "Arrancando") { return true; }
    }
    return false;
  }

  function isJobRunning(job) {
    var state = String((job && job.state) || "");
    return state === "running" || state === "processing" || state === "queued";
  }

  /* ------------------------------------------------------------ sondeo */

  function applyInterval(ms) {
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
    pollTimer = setInterval(function () { pollOnce(); }, ms);
  }

  function pollOnce() {
    api("/api/vision/status").then(function (data) {
      var states = renderStatus(data);
      // Tras una acción, acelerar hasta que nada esté "Arrancando" o 60 s.
      if (fastPollStart) {
        if (!anyStarting(states) || (Date.now() - fastPollStart) >= FAST_POLL_MAX_MS) {
          fastPollStart = 0;
          applyInterval(POLL_MS);
        }
      }
      // Retomar sondeo automático de trabajos en marcha al cargar.
      var jobs = (data && data.jobs) || {};
      if (jobs.analyze && isJobRunning(jobs.analyze) && !analyzing) {
        resumeAnalyzePoll();
      }
      if (jobs.generate && isJobRunning(jobs.generate) && !generating) {
        resumeGeneratePoll();
      }
    }, function () {
      // Silencioso: el siguiente tick lo reintenta.
    });
  }

  function startFastPoll() {
    fastPollStart = Date.now();
    applyInterval(FAST_POLL_MS);
    pollOnce();
  }

  /* ----------------------------------------------------------- analizar */

  function setAnalyzeResult(text, isError) {
    var node = $("vision-analyze-result");
    if (!node) { return; }
    node.textContent = text || "";
    node.className = isError ? "is-err" : "";
  }

  function finishAnalyze() {
    analyzing = false;
    var btn = $("vision-analyze-btn");
    if (btn) {
      btn.disabled = false;
      btn.textContent = "Analizar";
    }
  }

  function buildAnalyzeOpts() {
    var promptNode = $("vision-analyze-prompt");
    var prompt = promptNode ? promptNode.value : "";
    if (!selectedFile) { return null; }
    // gemini.js usa File.path cuando está disponible (Electron); si no,
    // FormData adjunta el binario real.
    if (selectedFile.path) {
      return {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ file: selectedFile.path, prompt: prompt })
      };
    }
    var form = new FormData();
    form.append("file", selectedFile);
    form.append("prompt", prompt);
    return { method: "POST", body: form }; // FormData: sin Content-Type manual
  }

  function analyzeResultText(data) {
    if (data && data.text) { return String(data.text); }
    if (data && data.result) {
      return typeof data.result === "string" ? data.result : JSON.stringify(data.result);
    }
    return JSON.stringify(data);
  }

  function pollAnalyzeResult() {
    api("/api/vision/status").then(function (data) {
      var jobs = (data && data.jobs) || {};
      var job = jobs.analyze || {};
      var state = String(job.state || "");
      // El backend publica result=null mientras el trabajo está "processing":
      // el guard debe ignorar null/undefined y esperar a state done/error.
      if (state === "done" || state === "ok" || state === "completed" || job.result != null) {
        finishAnalyze();
        setAnalyzeResult(analyzeResultText(job.result != null ? job.result : job), false);
        return;
      }
      if (state === "error" || state === "failed") {
        finishAnalyze();
        setAnalyzeResult(job.error || "El análisis falló en el servidor.", true);
        return;
      }
      setTimeout(pollAnalyzeResult, FAST_POLL_MS);
    }, function () {
      finishAnalyze();
      setAnalyzeResult("No se pudo consultar el estado del análisis.", true);
    });
  }

  function resumeAnalyzePoll() {
    analyzing = true;
    var btn = $("vision-analyze-btn");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "Analizando…";
    }
    pollAnalyzeResult();
  }

  function onAnalyzeClick() {
    if (analyzing) { return; }
    if (!selectedFile) {
      setAnalyzeResult("Selecciona primero un archivo de imagen.", true);
      return;
    }
    analyzing = true;
    var analyzeBtn = $("vision-analyze-btn");
    if (analyzeBtn) {
      analyzeBtn.disabled = true;
      analyzeBtn.textContent = "Analizando…";
    }
    setAnalyzeResult("", false);
    apiTimeout("/api/vision/analyze", buildAnalyzeOpts(), GEN_TIMEOUT_MS).then(function (data) {
      var state = String((data && data.state) || "");
      if (state === "processing" || (data && data.status === 409)) {
        // El backend aceptó el trabajo: sondear hasta obtener el resultado.
        pollAnalyzeResult();
        return;
      }
      finishAnalyze();
      setAnalyzeResult(analyzeResultText(data), false);
    }, function (err) {
      finishAnalyze();
      setAnalyzeResult("Error al analizar: " + (err && err.message ? err.message : String(err)), true);
    });
  }

  /* ----------------------------------------------------------- generar */

  function setGenPath(text, isError) {
    var node = $("vision-gen-path");
    if (!node) { return; }
    node.textContent = text || "";
    node.className = isError ? "is-err" : "";
  }

  function finishGenerate() {
    generating = false;
    if (genPollTimer) { clearTimeout(genPollTimer); genPollTimer = null; }
    var btn = $("vision-gen-btn");
    if (btn) {
      btn.disabled = false;
      btn.textContent = "Generar";
    }
  }

  function showGenerated(data) {
    var filename = (data && (data.file || data.filename || data.path || data.name)) || "";
    var img = $("vision-gen-result");
    if (img && filename) {
      var url = "/api/vision/output/" + encodeURIComponent(filename) + "?t=" + Date.now();
      // Acceso remoto (no loopback): el backend acepta el token también como
      // query ?token=... (ver _authorized() en console_window.py). Las <img>
      // no pueden llevar header X-Jarvis-Token, así que se adjunta la query
      // usando el token que expone window.JarvisAuth (app.js).
      var token = window.JarvisAuth && window.JarvisAuth.token ? window.JarvisAuth.token() : null;
      if (token) { url += "&token=" + encodeURIComponent(token); }
      img.src = url;
      img.hidden = false;
    }
    setGenPath(filename ? ("Salida: " + filename) : "", false);
    finishGenerate();
  }

  function pollGenerateResult() {
    api("/api/vision/status").then(function (data) {
      var jobs = (data && data.jobs) || {};
      var job = jobs.generate || {};
      var state = String(job.state || "");
      // Mismo criterio que pollAnalyzeResult: ignorar result=null durante
      // "processing" y finalizar solo con state done/error.
      if (state === "done" || state === "ok" || state === "completed" || job.result != null) {
        showGenerated(job.result != null ? job.result : job);
        return;
      }
      if (state === "error" || state === "failed") {
        finishGenerate();
        setGenPath(job.error || "La generación falló en el servidor.", true);
        return;
      }
      genPollTimer = setTimeout(pollGenerateResult, FAST_POLL_MS);
    }, function () {
      finishGenerate();
      setGenPath("No se pudo consultar el estado de la generación.", true);
    });
  }

  function resumeGeneratePoll() {
    generating = true;
    var btn = $("vision-gen-btn");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "Generando…";
    }
    setGenPath("Generando…", false);
    pollGenerateResult();
  }

  function onGenerateClick() {
    if (generating) { return; }
    var promptNode = $("vision-gen-prompt");
    var prompt = promptNode ? promptNode.value : "";
    if (!prompt || !prompt.replace(/^\s+|\s+$/g, "")) {
      setGenPath("Escribe un prompt antes de generar.", true);
      return;
    }
    generating = true;
    var btn = $("vision-gen-btn");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "Generando…";
    }
    setGenPath("Generando…", false);
    postJson("/api/vision/generate", { prompt: prompt }).then(function (data) {
      var state = String((data && data.state) || "");
      if (state === "done" || state === "ok" || state === "completed" || (data && data.file)) {
        showGenerated(data);
        return;
      }
      // Aceptado como trabajo en segundo plano: sondear hasta state "done".
      pollGenerateResult();
    }, function (err) {
      finishGenerate();
      setGenPath("Error al generar: " + (err && err.message ? err.message : String(err)), true);
    });
  }

  /* ------------------------------------------------------ restauración */

  function onRestoreClick() {
    postJson("/api/vision/restore", {}).then(function () {
      startFastPoll();
    }, function (err) {
      setGenPath("Error al restaurar: " + (err && err.message ? err.message : String(err)), true);
    });
  }

  /* ------------------------------------------------------------- init */

  function activate(kind) {
    postJson("/api/vision/activate", { kind: kind }).then(function () {
      startFastPoll();
    }, function (err) {
      var header = $("vision-status");
      if (header) {
        header.textContent = "Error: " + (err && err.message ? err.message : String(err));
      }
    });
  }

  function init() {
    if (initialized) { return; }
    if (!$("vision-view")) { return; } // vista ausente: salir en silencio

    initialized = true;

    // La pestaña VISIÓN conmuta la vista usando el setView de services.js
    // (mismo patrón que la pestaña CALENDARIO en calendar.js).
    var tabVision = $("tab-vision");
    if (tabVision) {
      tabVision.addEventListener("click", function () {
        if (window.JarvisServices && typeof window.JarvisServices.setView === "function") {
          window.JarvisServices.setView("vision");
        }
      });
    }

    // Botones de activación y restauración.
    var btnVision = $("vision-btn-vision");
    if (btnVision) {
      btnVision.addEventListener("click", function () { activate("vision"); });
    }
    var btnComfy = $("vision-btn-comfyui");
    if (btnComfy) {
      btnComfy.addEventListener("click", function () { activate("comfyui"); });
    }
    var btnRestore = $("vision-restore");
    if (btnRestore) {
      btnRestore.addEventListener("click", onRestoreClick);
    }

    // Selección de archivo para análisis: muestra la vista previa.
    var fileInput = $("vision-file");
    if (fileInput) {
      fileInput.addEventListener("change", function () {
        var preview = $("vision-preview");
        selectedFile = (fileInput.files && fileInput.files[0]) || null;
        if (!preview) { return; }
        if (selectedFile) {
          try {
            preview.src = URL.createObjectURL(selectedFile);
          } catch (e) {
            preview.src = "";
          }
          preview.hidden = false;
        } else {
          preview.hidden = true;
        }
      });
    }

    var analyzeBtn = $("vision-analyze-btn");
    if (analyzeBtn) {
      analyzeBtn.addEventListener("click", onAnalyzeClick);
    }
    var genBtn = $("vision-gen-btn");
    if (genBtn) {
      genBtn.addEventListener("click", onGenerateClick);
    }

    // Sondeo inicial: una llamada inmediata y luego cada 5000 ms.
    pollOnce();
    applyInterval(POLL_MS);
  }

  /* ---------------------------------------------------------- expuesto */

  window.JarvisVision = { init: init };
})();