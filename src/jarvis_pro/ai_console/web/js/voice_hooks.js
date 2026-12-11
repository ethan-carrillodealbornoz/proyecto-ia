/* =====================================================================
   Jarvis Pro — Consola IA · hooks de voz (reservado para futuro audio)
   Por ahora setRingState es un no-op para que app.js pueda invocar la
   transición de estado al activar el micro sin romper nada.
   ===================================================================== */

(function () {
  "use strict";

  /**
   * Cambia el estado visual del anillo Cortana.
   * @param {"idle"|"thinking"|"responding"} state
   */
  function setRingState(state) {
    // No-op intencionado: la transición la gestiona Jarvis.setRingState en
    // app.js. Este hook existe como punto de extensión para el futuro módulo
    // de audio (p. ej. reaccionar a eventos del reconocedor de voz).
    if (window.Jarvis && typeof window.Jarvis.setRingState === "function") {
      window.Jarvis.setRingState(state);
    }
  }

  /* ---------------------------------------------------- futuro módulo de voz --
  function startVoiceInput() {
    // 1. Abrir micro y comenzar reconocimiento.
    // 2. Al recibir texto, enviarlo a la sesión:
    //    window.pywebview.api.send_command(transcript)
    // 3. setRingState("responding") mientras llega la respuesta del PTY.
  }

  function stopVoiceInput() {
    // Detener la captura de audio y volver a "idle".
  }

  function onVoiceResponse(text) {
    // Callback del reconocedor: setRingState("thinking") y enviar el texto.
  }
  ------------------------------------------------------------------------ */

  window.VoiceHooks = {
    setRingState: setRingState
    // startVoiceInput: startVoiceInput,
    // stopVoiceInput: stopVoiceInput,
    // onVoiceResponse: onVoiceResponse,
  };
})();