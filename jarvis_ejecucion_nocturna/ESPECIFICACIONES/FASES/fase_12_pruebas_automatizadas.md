# FASE 12 — PRUEBAS AUTOMATIZADAS

## Objetivo
Añadir pruebas específicas para los defectos corregidos usando el framework existente (sin dependencias innecesarias, sin credenciales reales ni APIs externas).

## Cobertura Mínima Requerida
- **Seguridad:** ausencia de tokens en logs/excepciones, rechazo de tokens inválidos, invalidación de sesiones, atributos de cookies y no exposición de OpenCode.
- **Configuración:** sin rutas personales, interpretación de variables de entorno, errores claros ante faltantes, compatibilidad Windows y preservación de configuración local.
- **Sesiones:** crear, seleccionar, desvincular, recuperar, recargar tras desvincular, recuperar tras reiniciar, corrupción de persistencia y ausencia de duplicados al reconectar.
- **Servicios:** inicio, readiness, error de inicio, parada, reintentos, ausencia de procesos huérfanos y gestión de recursos.
- **Consola remota:** acceso local, autenticación, dispositivo autorizado, desconexión, reconexión, SSE y rechazo de clientes no autorizados.