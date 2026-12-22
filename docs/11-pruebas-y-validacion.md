# Pruebas y validación

## 1. Objetivo

Definir qué significa que una modificación está validada y evitar afirmaciones de pruebas no ejecutadas.

## 2. Niveles

- **Estáticas:** formato, lint, tipos, imports y análisis.
- **Unitarias:** funciones y clases aisladas.
- **Integración:** comunicación entre componentes.
- **Sistema:** arranque y flujos completos.
- **Seguridad:** autenticación, permisos, exposición de red y secretos.
- **Recuperación:** reinicios, desconexiones y restauración.
- **Manual:** interacción real con hardware, GPU o dispositivos.

## 3. Áreas críticas

| Área | Validación |
|---|---|
| Arranque | Iniciar desde entorno limpio |
| Servicios | Inicio, readiness, parada y ausencia de huérfanos |
| OpenCode | Conexión, delegación y errores |
| Sesiones | Persistencia y recuperación |
| Acceso remoto | Cliente local y dispositivo remoto autorizado |
| Modelos | Carga, inferencia y liberación de recursos |
| Seguridad | Tokens, cookies, firewall y logs |
| UI | Estados, errores y reconexión |

## 4. Criterios de aceptación

Una tarea se considera validada cuando:
- Se ejecutaron las pruebas relevantes.
- Se revisó el diff.
- No se introdujeron secretos.
- Se verificaron los flujos afectados.
- Se documentaron pruebas fallidas o no ejecutadas.
- Se identificaron limitaciones residuales.

## 5. Informe de pruebas

Usar este formato:

```text
Cambio:
Entorno:
Versión:
Pruebas ejecutadas:
Resultado:
Pruebas no ejecutadas:
Motivo:
Limitaciones:
Riesgos pendientes:
```

No afirmar que una prueba pasó si solo se inspeccionó el código o se ejecutó una comprobación parcial.
