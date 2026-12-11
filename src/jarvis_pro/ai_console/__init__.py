"""Consola IA embebida de Jarvis Pro.

Ventana nativa (pywebview + WebView2) que sirve el frontend web (``web/``)
de un chat que habla con la API HTTP/SSE de ``opencode serve``
(:mod:`.opencode_server`).

La dependencia (``webview``) se importa de forma perezosa para que la app
principal siga arrancando si falta; en ese caso ``ui/window.py`` usa el
fallback clásico (consola cmd vía ``ai_launcher.open_ai``).
"""