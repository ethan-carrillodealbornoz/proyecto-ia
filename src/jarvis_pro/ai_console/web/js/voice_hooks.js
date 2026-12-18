/* =====================================================================
   Jarvis Pro — Consola IA · Fase 12: controles de voz (STT + TTS)

   Centraliza aquí toda la lógica de voz para que app.js solo exponga dos
   hooks: init() (desde boot()) y onTurnEnd(speakable) (desde finishTurn()).

   Contrato con el backend (console_window.py · VoiceAPI, pywebview js_api):
     voice_status()        -> {ok, tts_available, tts_enabled, stt_available}
     tts_speak(text)       -> {ok, queued}
     tts_stop()            -> {ok}
     tts_set_enabled(bool) -> {ok, enabled}
     stt_listen(timeout)   -> {ok, text|null}   (timeout en SEGUNDOS float)

   Ningún método lanza excepciones hacia JS (devuelven {ok:false, error}),
   pero se conserva .catch() por seguridad ante puentes rotos.
   ===================================================================== */

(function () {
  "use strict";

  /* --------------------------------------------------------- constantes */

  var STT_TIMEOUT_S = 6;          // stt_listen espera hasta 6 s de audio
  var MAX_SPEECH_CHARS = 1500;   // límite de texto leído por TTS (seguro)
  var TTS_READ_DELAY_MS = 450;   // da tiempo a resyncLastAssistant() a fijar el texto
  var LS_TTS_KEY = "jarvis.tts_enabled";
  var LS_AUTOSEND_KEY = "jarvis.voice_auto_send"; // autoenvío tras el silencio
  var TOAST_MS = 2600;           // propio; services.js usa el suyo (no interfieren:
                                 // comparten #svc-toast pero el último en hablar gana)
  var BRIDGE_RETRY_MS = 250;
  var BRIDGE_RETRY_MAX = 20;     // 20 × 250 ms = 5 s de espera del bridge

  /* ------------------------------------------------------------ estado */

  var api = null;                // window.pywebview.api (null fuera de pywebview)
  var ttsEnabled = false;
  var autoSend = true;           // autoenvío tras dictado (por defecto activo)
  var ttsAvailable = false;
  var sttAvailable = false;
  var listening = false;         // guard de escucha (el botón NO se deshabilita)
  var toastTimer = null;
  var lastReadBubble = null;     // última burbuja ya leída (anti-repetición)
  var bridgeReady = false;
  var bridgeAttempts = 0;
  var bridgeTimer = null;

  /* --------------------------------------------------------- utilidades */

  function $(id) { return document.getElementById(id); }

  // Llamada al puente con .catch() defensivo (VoiceAPI nunca lanza, pero
  // un bridge caído o una versión antigua sí puede romper la promesa).
  function bridge(method) {
    var args = Array.prototype.slice.call(arguments, 1);
    if (!api || typeof api[method] !== "function") {
      return Promise.resolve(null);
    }
    return Promise.resolve()
      .then(function () { return api[method].apply(api, args); })
      .catch(function () { return null; });
  }

  // Reutiliza #svc-toast (mismo elemento que services.js). Se muestra con la
  // clase .hidden quitada —igual que services.js toast()— y se añade .is-ok
  // para los avisos en verde (--ok). Timer propio: si ambos módulos avisan a
  // la vez, el último en mostrar gana y reinicia el temporizador.
  function toast(msg, ok) {
    var box = $("svc-toast");
    if (!box) { return; }
    box.textContent = msg;
    box.classList.remove("hidden");
    if (ok) { box.classList.add("is-ok"); } else { box.classList.remove("is-ok"); }
    if (toastTimer) { clearTimeout(toastTimer); }
    toastTimer = setTimeout(function () { box.classList.add("hidden"); }, TOAST_MS);
  }

  /* --------------------------------------------------- markdown -> voz */

  // stripMarkdown propio (sin dependencias): deja texto legible para TTS.
  // No cubre todos los casos de CommonMark; es suficiente para voz.
  function stripMarkdown(text) {
    var s = String(text == null ? "" : text);
    s = s.replace(/```[\s\S]*?```/g, " ");            // bloques de código
    s = s.replace(/`([^`]*)`/g, "$1");                // código inline
    s = s.replace(/!\[[^\]]*\]\([^)]*\)/g, " ");      // imágenes
    s = s.replace(/\[([^\]]*)\]\([^)]*\)/g, "$1");    // [texto](url) -> texto
    s = s.replace(/^\s*\|.*\|\s*$/gm, function (m) {  // filas de tabla: fuera los
      return m.replace(/\|/g, " ");                  // pipes, se conserva el texto
    });
    s = s.replace(/^\s{0,3}#{1,6}\s+/gm, "");        // encabezados
    s = s.replace(/^\s{0,3}>\s?/gm, "");             // citas
    s = s.replace(/^\s*[-*+]\s+/gm, "");             // listas - / * / +
    s = s.replace(/^\s*\d+\.\s+/gm, "");             // listas numeradas
    s = s.replace(/(\*\*|__)(.*?)\1/g, "$2");        // **negrita** / __negrita__
    s = s.replace(/(\*|_)(.*?)\1/g, "$2");           // *cursiva* / _cursiva_
    s = s.replace(/~~(.*?)~~/g, "$1");               // ~~tachado~~
    s = s.replace(/\n{2,}/g, ". ");                  // párrafos -> pausa
    s = s.replace(/\s+/g, " ").trim();
    return s;
  }

  // Recorta a MAX_SPEECH_CHARS cortando en límite de palabra y añade "…".
  function truncateForSpeech(text) {
    if (text.length <= MAX_SPEECH_CHARS) { return text; }
    var cut = text.slice(0, MAX_SPEECH_CHARS);
    var sp = cut.lastIndexOf(" ");
    if (sp > MAX_SPEECH_CHARS * 0.6) { cut = cut.slice(0, sp); }
    return cut + "…";
  }

  /* ------------------------------------------------------ botones de UI */

  function ttsButton() { return $("btn-tts-toggle"); }
  function micButton() { return $("btn-mic"); }
  function autoSendCheckbox() { return $("chk-auto-send"); }

  function renderTtsButton() {
    var btn = ttsButton();
    if (!btn) { return; }
    btn.textContent = ttsEnabled ? "VOZ ON" : "VOZ OFF";
    btn.setAttribute("aria-pressed", ttsEnabled ? "true" : "false");
    if (!ttsAvailable) {
      btn.classList.remove("is-on");
      btn.disabled = true;
      btn.title = "TTS no disponible en este equipo";
      return;
    }
    btn.disabled = false;
    btn.classList.toggle("is-on", ttsEnabled);
    btn.title = ttsEnabled
      ? "Las respuestas del asistente se leen en voz alta. Clic para silenciar."
      : "Activar lectura en voz alta de las respuestas del asistente.";
  }

  // El botón MIC nunca se deshabilita durante la escucha: .ghost-btn:disabled
  // aplicaría opacity .4 y apagaría el pulso .is-listening. El guard real es
  // la bandera `listening`.
  function renderMicButton() {
    var btn = micButton();
    if (!btn) { return; }
    btn.disabled = !sttAvailable;
    btn.textContent = listening ? "…" : "MIC";
    btn.classList.toggle("is-listening", listening);
    if (!sttAvailable) {
      btn.title = "STT no disponible en este equipo";
      return;
    }
    btn.title = "Dictar por voz (STT): el texto se inserta en el mensaje y se envía solo al terminar de hablar (con AUTOENVÍO activo)";
  }

  // Sin puente pywebview (navegador normal): ambos botones deshabilitados.
  function disableForNoBridge() {
    var t = ttsButton();
    var m = micButton();
    if (t) { t.disabled = true; t.title = "Requiere la ventana JARVIS (pywebview)"; }
    if (m) { m.disabled = true; m.title = "Requiere la ventana JARVIS (pywebview)"; }
  }

  /* ------------------------------------------------ preferencia persistida */

  function loadTtsPreference() {
    try {
      var v = window.localStorage.getItem(LS_TTS_KEY);
      if (v === "1") { return true; }
      if (v === "0") { return false; }
    } catch (e) { /* localStorage bloqueado: se ignora */ }
    return null;
  }

  function persistTtsPreference(enabled) {
    try { window.localStorage.setItem(LS_TTS_KEY, enabled ? "1" : "0"); } catch (e) { /* idem */ }
  }

  // Preferencia del autoenvío de voz: activado por defecto si no hay nada
  // guardado (o localStorage está bloqueado).
  function loadAutoSendPreference() {
    try {
      var v = window.localStorage.getItem(LS_AUTOSEND_KEY);
      if (v === "0") { return false; }
      if (v === "1") { return true; }
    } catch (e) { /* localStorage bloqueado: se ignora */ }
    return true;
  }

  function persistAutoSendPreference(enabled) {
    try { window.localStorage.setItem(LS_AUTOSEND_KEY, enabled ? "1" : "0"); } catch (e) { /* idem */ }
  }

  /* ------------------------------------------------- estado del backend */

  function fetchVoiceStatus() {
    bridge("voice_status").then(function (res) {
      if (!res || res.ok !== true) {
        // Bridge caído o método ausente (versión antigua): sin voz.
        disableForNoBridge();
        return;
      }
      ttsAvailable = res.tts_available === true;
      sttAvailable = res.stt_available === true;
      ttsEnabled = res.tts_enabled === true;
      // La preferencia guardada manda sobre el estado del backend (si TTS
      // existe), y se sincroniza de vuelta en el backend.
      var pref = loadTtsPreference();
      if (pref !== null && ttsAvailable && pref !== ttsEnabled) {
        ttsEnabled = pref;
        persistTtsPreference(pref);
        bridge("tts_set_enabled", pref).then(function (r) {
          if (!r || r.ok !== true) {
            toast("No se pudo aplicar la preferencia de voz");
          }
        });
      } else if (pref !== null && ttsAvailable) {
        persistTtsPreference(ttsEnabled);
      }
      renderTtsButton();
      renderMicButton();
      if (!ttsAvailable) {
        var t = ttsButton();
        if (t) { t.disabled = true; t.title = "TTS no disponible en este equipo"; }
      }
      if (!sttAvailable) {
        var m = micButton();
        if (m) { m.disabled = true; m.title = "STT no disponible en este equipo"; }
      }
    });
  }

  /* ----------------------------------------------------------- bridge */

  function onBridgeReady() {
    if (bridgeReady) { return; }
    if (!window.pywebview || !window.pywebview.api) { return; }
    bridgeReady = true;
    api = window.pywebview.api;
    if (bridgeTimer) { clearInterval(bridgeTimer); bridgeTimer = null; }
    fetchVoiceStatus();
  }

  function initBridge() {
    onBridgeReady(); // por si el bridge ya estaba listo
    if (bridgeReady) { return; }
    window.addEventListener("pywebviewready", onBridgeReady);
    bridgeTimer = setInterval(function () {
      bridgeAttempts++;
      onBridgeReady();
      if (bridgeReady || bridgeAttempts >= BRIDGE_RETRY_MAX) {
        clearInterval(bridgeTimer);
        bridgeTimer = null;
        if (!bridgeReady) { disableForNoBridge(); }
      }
    }, BRIDGE_RETRY_MS);
  }

  /* ------------------------------------------------------------- TTS */

  function toggleTts() {
    if (!ttsAvailable) {
      toast("TTS no disponible en este equipo");
      return;
    }
    ttsEnabled = !ttsEnabled;
    persistTtsPreference(ttsEnabled);
    renderTtsButton();
    if (!ttsEnabled) {
      // Silenciar de inmediato lo que estuviera sonando.
      bridge("tts_stop");
      toast("Lectura en voz alta desactivada");
    } else {
      bridge("tts_set_enabled", true);
      toast("Lectura en voz alta activada");
    }
  }

  function stopSpeaking() {
    bridge("tts_stop");
  }

  // Punto de entrada desde app.js finishTurn(): lee la última burbuja del
  // asistente si TTS está activo y el turno terminó sin detención manual.
  function onTurnEnd(speakable) {
    if (!ttsEnabled || !ttsAvailable) { return; }
    if (!speakable) { return; }
    setTimeout(function () {
      var texts = document.querySelectorAll("#chat-log .bubble-assistant .bubble-text");
      var span = texts.length ? texts[texts.length - 1] : null;
      if (!span) { return; }
      var bubble = span.closest ? span.closest(".bubble") : null;
      if (bubble && bubble === lastReadBubble) { return; } // ya leída
      var speech = truncateForSpeech(stripMarkdown(span.textContent || ""));
      if (!speech.trim()) { return; }
      lastReadBubble = bubble;
      bridge("tts_speak", speech);
    }, TTS_READ_DELAY_MS);
  }

  /* ------------------------------------------------------------- STT */

  function insertIntoInput(text) {
    var input = $("chat-input");
    if (!input) { return; }
    var cur = input.value;
    input.value = cur ? (cur + " " + text) : text;
    // Aviso a cualquier oyente del textarea (autoguardado, contadores, etc.).
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.focus();
    // El autoenvío (si está activo) lo decide startListening() justo después.
  }

  // Reutiliza la ruta de envío existente de app.js (handler "submit" de
  // #composer → sendPrompt()) sin duplicar lógica: sendPrompt ya gestiona
  // composer vacío, turno en curso (busy) y orquestador bloqueado —en este
  // último caso conserva el texto dictado en el textarea—.
  function sendViaComposer() {
    var form = $("composer");
    if (form && typeof form.dispatchEvent === "function") {
      form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
      return true;
    }
    var send = $("btn-send");
    if (send && !send.disabled) { send.click(); return true; }
    return false;
  }

  function startListening() {
    if (!sttAvailable) {
      toast("STT no disponible en este equipo");
      return;
    }
    if (listening) {
      toast("Ya estoy escuchando…");
      return;
    }
    listening = true;
    renderMicButton();
    bridge("stt_listen", STT_TIMEOUT_S).then(function (res) {
      listening = false;
      renderMicButton();
      // Guard de transcripción vacía: stt_listen devuelve ok:true con texto
      // null (o en blanco) cuando no se entendió nada → no se envía nada.
      var text = (res && res.ok === true) ? String(res.text || "").trim() : "";
      if (!text) {
        if (res && res.ok === true) {
          toast("No se escuchó nada; inténtalo de nuevo");
        } else {
          toast("No se pudo iniciar la escucha");
        }
        return;
      }
      insertIntoInput(text);
      if (autoSend) {
        // Fin de dictado (silencio/timeout del backend): envío automático.
        toast("Dictado enviado");
        sendViaComposer();
      } else {
        toast("Dictado capturado");
      }
    });
  }

  /* -------------------------------------------------------------- init */

  function init() {
    var tts = ttsButton();
    if (tts) { tts.addEventListener("click", toggleTts); }
    var mic = micButton();
    if (mic) { mic.addEventListener("click", startListening); }
    // Casilla AUTOENVÍO junto al MIC: persistida en localStorage, activada
    // por defecto. Si el markup no la trae (página antigua), se mantiene el
    // valor por defecto sin efecto visible.
    autoSend = loadAutoSendPreference();
    var chk = autoSendCheckbox();
    if (chk) {
      chk.checked = autoSend;
      chk.addEventListener("change", function () {
        autoSend = chk.checked;
        persistAutoSendPreference(autoSend);
        toast(autoSend
          ? "Autoenvío de voz activado"
          : "Autoenvío de voz desactivado: el texto queda para revisión");
      });
    }
    initBridge();
  }

  window.VoiceHooks = {
    init: init,
    onTurnEnd: onTurnEnd,
    stopSpeaking: stopSpeaking,
    // Conservado por compatibilidad: el anillo lo gestiona app.js (setRing).
    setRingState: function (state) {
      if (window.Jarvis && typeof window.Jarvis.setRingState === "function") {
        window.Jarvis.setRingState(state);
      }
    }
  };
})();