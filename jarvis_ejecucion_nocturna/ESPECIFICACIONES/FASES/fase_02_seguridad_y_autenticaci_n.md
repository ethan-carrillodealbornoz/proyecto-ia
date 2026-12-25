# FASE 02 — SEGURIDAD Y AUTENTICACIÓN

## Prioridad: MÁXIMA (P0 / P1)

## 1. Tokens en Logs y Autenticación por URL
- Auditar `access_url()`, `console_window.py`, `opencode_server.py`, middleware, handlers HTTP, logs del proxy/frontend, trazas de excepciones y URLs con `?token=`.
- **Corrección obligatoria:** Ningún token puede aparecer en logs, consola, mensajes de error, capturas, informes ni telemetría. Redactar query strings y cabeceras sensibles.
- Evaluar e implementar intercambio del token inicial por sesión autenticada (cookie protegida), eliminación inmediata del token de la URL visible y compatibilidad con `EventSource`/SSE sin romper el acceso móvil.
- Añadir pruebas que verifiquen la ausencia de credenciales en logs y errores.

## 2. Cookies
- Revisar atributos reales: `HttpOnly`, `SameSite`, `Secure`, `Path`, `Domain`, expiración, renovación e invalidación.
- Ajustar `Secure` al transporte real (no bloquear clientes HTTP si no aplica, ni desactivarlo sin evaluar impacto).
- No confiar en cabeceras de proxy inverso no verificadas.

## 3. Dirección de Escucha y Acceso Remoto
- Preservar el acceso remoto autorizado desde móvil vía Tailscale (no cambiar automáticamente `0.0.0.0` por `127.0.0.1`).
- Comprobar y separar si procede: dirección de escucha vs. dirección anunciada.
- Verificar puerto, detección de Tailscale, LAN, firewall y autenticación.
- Documentar reglas de Windows Firewall sin modificarlas automáticamente.

## 4. Protección de OpenCode
- Confirmar que OpenCode no queda expuesto directamente a la red.
- Verificar paso por proxy/mecanismo interno, autenticación, orígenes permitidos, CORS, `Host` y controles de acceso.

## 5. Escaneo de Secretos
- Inspeccionar árbol de trabajo, archivos versionados, `.env`, logs, capturas, docs, scripts e historial Git (con Gitleaks u otra herramienta ya instalada).
- No imprimir secretos completos: reportar archivo, ubicación, tipo y valor redactado.
- Si existe una credencial real expuesta: identificar servicio, método de revocación y documentar acciones pendientes. No reescribir historial Git.

## Criterio de Aceptación
- [ ] Cero tokens en logs o excepciones.
- [ ] OpenCode protegido tras el proxy.
- [ ] Acceso local y móvil (Tailscale) operativos.
- [ ] Escaneo de secretos documentado sin valores en claro.