# Acceso remoto y red

## 1. Objetivo

Describir el acceso a la consola desde el equipo local y desde dispositivos remotos.

## 2. Dirección de escucha

La configuración auditada anteriormente utilizaba `0.0.0.0` como valor predeterminado para permitir conexiones desde otras interfaces. Esto permite escuchar en todas las interfaces disponibles; no limita el acceso a Tailscale por sí mismo.

No cambiar el host sin probar el acceso móvil y comprender las interfaces de red utilizadas.

## 3. Modelo de acceso recomendado

```mermaid
flowchart TD
    PHONE[Dispositivo remoto] --> VPN[Red privada Tailscale]
    VPN --> FW[Firewall del equipo]
    FW --> SERVICE[Servicio de consola]
    LOCAL[Cliente local] --> SERVICE
    SERVICE --> AUTH[Autenticacion]
    AUTH --> PROXY[Proxy Jarvis]
    PROXY --> OC[OpenCode]
```

El diagrama es una política recomendada, no una prueba de que el firewall esté configurado correctamente.

## 4. Controles

- No publicar el puerto de la consola en Internet.
- Restringir mediante firewall las interfaces y orígenes permitidos.
- Utilizar autenticación fuerte y tokens con suficiente entropía.
- No incluir tokens en URLs cuando exista una alternativa.
- No registrar cabeceras de autorización ni cookies.
- Mantener OpenCode accesible solo desde el proxy o los orígenes necesarios.
- Revisar CORS, Origin, Host y validación de sesiones.
- Revisar límites de tamaño, rate limiting y timeouts.

## 5. Cookies y transporte

Para cookies de sesión, evaluar:
- `HttpOnly`.
- `SameSite`.
- `Secure`, según el esquema HTTPS realmente utilizado.
- `Path` y `Domain` mínimos.
- Caducidad y rotación.

No habilitar `Secure` a ciegas si el cliente utiliza HTTP, porque el navegador puede dejar de enviar la cookie. La solución adecuada es definir y probar el modelo TLS y acceso remoto.

## 6. SSE y WebSocket

Si se utilizan SSE o WebSocket:
- Documentar el mecanismo de autenticación.
- Evitar credenciales en query strings.
- Redactar URLs completas en logs.
- Comprobar reconexión y autorización.
- Limitar orígenes y validar el contexto de la conexión.

EventSource estándar no permite configurar libremente cabeceras personalizadas; si el proyecto utiliza SSE, documentar el mecanismo real sin exponer tokens.

## 7. Pruebas de red

Validar desde:
- El propio equipo.
- Otro equipo en la LAN.
- Un dispositivo conectado por Tailscale.
- Una red externa sin VPN, para confirmar que no existe exposición accidental.

Registrar resultados sin publicar IP privadas ni tokens.
