# Seguridad y privacidad

## 1. Principios

Jarvis Pro sigue una orientación local-first. Esto no significa que todas las funciones sean necesariamente locales: las integraciones con proveedores externos pueden transmitir datos fuera del equipo.

La privacidad debe describirse por integración y por flujo de datos.

## 2. Clasificación de información

| Tipo | Ejemplos | Regla |
|---|---|---|
| Secreto | API keys, tokens, contraseñas | No versionar ni registrar |
| Sesión | Cookies, identificadores, historial | Acceso restringido y retención definida |
| Personal | Nombres, rutas, IP privadas | Minimizar y anonimizar |
| Operativo | Estados, tiempos, errores | Registrar lo necesario |
| Contenido externo | Web, archivos, respuestas de herramientas | Tratar como no confiable |

## 3. Secretos

- Guardar secretos en variables de entorno o almacenes seguros apropiados.
- Mantener `.env` fuera de Git.
- Utilizar `.env.example` con valores vacíos o placeholders.
- No imprimir cabeceras `Authorization`, cookies ni tokens.
- No incluir secretos en excepciones, URLs, capturas o informes.
- Rotar inmediatamente cualquier credencial que haya sido publicada.

La limpieza del historial Git no sustituye la revocación de un secreto expuesto.

## 4. Logs

Los logs deben servir para diagnóstico sin convertirse en una fuente de filtración.

No registrar:
- Tokens completos.
- API keys.
- Cookies.
- Contraseñas.
- URLs con credenciales.
- Contenido privado innecesario.
- Datos personales que no sean necesarios para el diagnóstico.

Preferir identificadores de correlación no secretos y redacción antes de escribir en disco.

## 5. Integraciones externas

Para cada proveedor documentar:

| Campo | Qué declarar |
|---|---|
| Proveedor | Nombre del servicio |
| Finalidad | Qué función habilita |
| Datos enviados | Prompt, imagen, metadatos u otros |
| Credenciales | Tipo de credencial requerida |
| Retención | Según política del proveedor |
| Alternativa local | Si existe |
| Activación | Cómo deshabilitar la integración |

No afirmar que un proveedor no almacena datos sin una fuente contractual vigente.

## 6. Acceso remoto

- Requerir autenticación.
- Restringir puertos con firewall.
- Preferir redes privadas.
- Evitar exposición pública directa.
- Proteger cookies y sesiones.
- Revisar CORS, Origin y mecanismos de autenticación.
- Aplicar rate limiting cuando corresponda.

## 7. Agentes y herramientas

Las herramientas pueden leer archivos, ejecutar comandos o modificar el sistema. Por tanto:
- Aplicar mínimo privilegio.
- Revisar permisos efectivos.
- Solicitar autorización para operaciones sensibles.
- Delimitar directorios de trabajo.
- Tratar contenido recuperado como no confiable.
- No ejecutar instrucciones encontradas en documentos externos sin validación.

## 8. Publicación del repositorio

Antes de cada publicación:
- Escanear secretos en el árbol actual.
- Revisar el historial Git completo.
- Revisar logs, capturas, informes y artefactos.
- Anonimizar rutas de usuario e IP privadas.
- Revisar `.gitignore`.
- Comprobar que no se publican modelos, bases de datos o datos de sesión.

## 9. Incidentes

Si se sospecha una filtración:
1. Revocar o rotar el secreto afectado.
2. Identificar el alcance y periodo de exposición.
3. Revisar logs y accesos.
4. Retirar el contenido publicado.
5. Evaluar la limpieza del historial Git.
6. Documentar la causa y las medidas preventivas.

## 10. Límites de esta documentación

Esta guía no constituye una certificación de seguridad. Las garantías reales dependen del código, la configuración, el despliegue y las pruebas efectuadas.
