# Monitorización y diagnóstico

## 1. Objetivo

Proporcionar información suficiente para detectar fallos y entender el estado del sistema sin registrar datos sensibles.

## 2. Estados operativos

Cada servicio debería exponer, cuando sea posible:
- Estado del proceso.
- Estado de disponibilidad/readiness.
- Último cambio de estado.
- Tiempo de respuesta.
- Último error.
- Dependencias no disponibles.

No confundir proceso iniciado con servicio preparado para recibir solicitudes.

## 3. Eventos recomendados

- Aplicación iniciada y cerrada.
- Servicio iniciado, preparado, degradado y detenido.
- Modelo cargado y descargado.
- Sesión creada, recuperada y finalizada.
- Agente iniciado y terminado.
- Herramienta invocada y resultado.
- Autorización solicitada y resuelta.
- Error y recuperación.

## 4. Redacción de logs

Antes de escribir un evento:
- Eliminar tokens y credenciales.
- Redactar cookies y cabeceras sensibles.
- Evitar URLs con query strings sensibles.
- Limitar contenido de prompts y archivos.
- Usar IDs de correlación.

## 5. Diagnóstico por capas

1. Aplicación de escritorio.
2. Registro y gestor de servicios.
3. Consola y frontend.
4. Proxy y autenticación.
5. OpenCode.
6. Agentes y herramientas.
7. Motor de inferencia.
8. Integraciones externas.

Comprobar primero la capa más próxima al síntoma y avanzar hacia dependencias.

## 6. Informe de diagnóstico

Un informe debe incluir:
- Fecha y versión.
- Componente afectado.
- Síntoma reproducible.
- Estado observado.
- Logs redactados.
- Pasos realizados.
- Resultado.
- Limitaciones.

Nunca adjuntar `.env`, tokens, cookies ni bases de datos de sesiones sin sanitizar.
