/* =====================================================================
   Jarvis Pro — Apartado 4 · Vista Gemini (acceso restringido a
   D:\Repositorios). Habla con el puente /api/gemini del propio
   _ServicesAPIHandler (mismo origen): estado de configuración y
   preguntas con ruta opcional dentro del directorio permitido.
   Se carga antes que app.js y expone window.JarvisGemini.init().
   ===================================================================== */

(function () {
  "use strict";

  /* ------------------------------------------------------- constantes */

  var ASK_TIMEOUT_MS = 130000; // margen sobre el timeout interno del backend

  /* ------------------------------------------------------------ estado */

  var busy = false;            // hay una petición /api/gemini/ask en vuelo
  var lastStatus = null;       // último snapshot de GET /api/gemini/status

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

  /* ------------------------------------------------- burbujas del chat */

  function addBubble(role, text) {
    var log = $("gemini-log");
    if (!log) { return null; }
    var bubble = el("div", "gm-bubble gm-" + role);
    bubble.appendChild(el("div", "gm-role", role === "user" ? "TÚ" : "GEMINI"));
    bubble.appendChild(el("div", "gm-text", text));
    log.appendChild(bubble);
    log.scrollTop = log.scrollHeight; // siempre al último mensaje
    return bubble;
  }

  /* -------------------------------------------------- estado / status */

  function renderStatus(st) {
    lastStatus = st;
    var box = $("gemini-status");
    var send = $("gemini-send");
    if (!box) { return; }
    box.classList.remove("is-ok", "is-err");
    if (!st.api_key && !st.cli) {
      // Sin clave ni CLI: se informa, pero el botón queda operativo para que
      // el backend devuelva el 503 con el mensaje exacto de configuración.
      box.textContent = "SIN CONFIGURAR · define GEMINI_API_KEY (variable de entorno o archivo .env en la raíz del repo) o instala la CLI de Gemini";
      box.classList.add("is-err");
    } else {
      var backends = [];
      if (st.api_key) { backends.push("API"); }
      if (st.cli) { backends.push("CLI"); }
      box.textContent = "LISTO · " + backends.join("/") + " · modelo " + st.model +
                        " · raíz " + st.allowed_root;
      box.classList.add("is-ok");
    }
    if (send) { send.disabled = false; }
  }

  function refreshStatus() {
    api("/api/gemini/status").then(renderStatus).catch(function (err) {
      var box = $("gemini-status");
      if (box) {
        box.textContent = "ERROR DE ESTADO · " + err.message;
        box.classList.remove("is-ok");
        box.classList.add("is-err");
      }
    });
  }

  /* ------------------------------------------------------- preguntar */

  function sendPrompt() {
    var input = $("gemini-input");
    var pathInput = $("gemini-path");
    if (busy || !input) { return; }
    var prompt = input.value.trim();
    if (!prompt) { return; }
    if (lastStatus && !lastStatus.api_key && !lastStatus.cli) {
      // Atajo local: ni API ni CLI configuradas → mismo mensaje que el 503.
      addBubble("user", prompt);
      addBubble("err", "Gemini no configurado: define GEMINI_API_KEY (variable de entorno o archivo .env en la raíz del repo) o instala la CLI de Gemini");
      input.value = "";
      return;
    }

    var path = pathInput ? pathInput.value.trim() : "";
    var body = { prompt: prompt };
    if (path) { body.path = path; }

    addBubble("user", prompt);
    input.value = "";
    busy = true;
    var send = $("gemini-send");
    if (send) { send.disabled = true; send.textContent = "…"; }
    var pending = addBubble("pending", "Pensando…");

    apiTimeout("/api/gemini/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    }, ASK_TIMEOUT_MS).then(function (data) {
      if (pending && pending.parentNode) { pending.parentNode.removeChild(pending); }
      addBubble("gm", (data.text || "(respuesta vacía)") +
                      (data.backend ? "\n\n— backend: " + data.backend : ""));
    }).catch(function (err) {
      if (pending && pending.parentNode) { pending.parentNode.removeChild(pending); }
      addBubble("err", err.message);
    }).then(function () {
      busy = false;
      if (send) { send.disabled = false; send.textContent = "ENVIAR"; }
      input.focus();
    });
  }

  /* -------------------------------------------------------------- init */

  function init() {
    if (!$("gemini-view")) { return; } // página sin la vista Gemini: no hacer nada

    // La pestaña GEMINI conmuta la vista usando el setView de services.js
    // (carga mínima: se reutiliza la conmutación body.view-* + tabs).
    var tabGemini = $("tab-gemini");
    if (tabGemini) {
      tabGemini.addEventListener("click", function () {
        if (window.JarvisServices && typeof window.JarvisServices.setView === "function") {
          window.JarvisServices.setView("gemini");
        }
      });
    }

    var form = $("gemini-form");
    if (form) {
      form.addEventListener("submit", function (ev) {
        ev.preventDefault();
        sendPrompt();
      });
    }

    // Enter envía; Shift+Enter inserta salto de línea.
    var input = $("gemini-input");
    if (input) {
      input.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" && !ev.shiftKey) {
          ev.preventDefault();
          sendPrompt();
        }
      });
    }

    refreshStatus();
  }

  // API pública: la invoca app.js desde boot() (carga mínima y explícita).
  window.JarvisGemini = {
    init: init,
    refreshStatus: refreshStatus
  };
})();