# FASE 01 — AUDITORÍA DEL ESTADO REAL

## Objetivo
Construir un inventario verificable del repositorio antes de modificar código, documentación o configuraciones.

## Elementos a Inspeccionar
1. Estructura real del repositorio.
2. Punto de entrada de la aplicación (`main.py` y alternativos).
3. Módulos y responsabilidades (`src/jarvis_pro/`, `config.py`, `console_window.py`, `opencode_server.py`, `session_manager.py`, `session_store.py`, frontend bajo `web/` si existe).
4. Dependencias Python (`requirements.txt`, `pyproject.toml`).
5. Configuración (`.env.example`, `.gitignore`).
6. Integraciones externas y gestión de procesos.
7. Persistencia, autenticación y comunicación remota.
8. Gestión de modelos.
9. Pruebas automatizadas.
10. Archivos de empaquetado (`JarvisPro_v2.spec`, scripts de construcción).
11. Documentación (`AGENTS.md`, `README.md`, `REPO_MAP.md`, `PROGRESO.md`, `CHANGELOG.md`, `docs/`).
12. Archivos generados, licencias y componentes de terceros.

## Hallazgos Previos a Verificar
- Token de acceso remoto incluido en URLs que pueden llegar a los logs.
- Uso de `0.0.0.0` como dirección de escucha.
- Dependencia de rutas absolutas locales y portabilidad de `JarvisPro_v2.spec`.
- Comando de ejecución del `README.md` y completitud de `requirements.txt`.
- Desactualización de `REPO_MAP.md`, marcadores `[POR VERIFICAR]` en `docs/` y Graphify.
- Invalidación incompleta de la sesión global y garantías reales de recuperación.
- Descripción pública que afirma ser "100 % local".
- Política incompleta de `.gitignore` y de distribución de ComfyUI.
- Cobertura insuficiente de pruebas automatizadas.

## Entregable Interno
Tabla de hallazgos con:
- **Hallazgo** | **Archivo y línea** | **Evidencia** | **Riesgo** | **Corrección propuesta** | **Prueba necesaria**

Clasificación de prioridad:
- **P0:** Vulnerabilidad o riesgo crítico.
- **P1:** Defecto importante que compromete seguridad, instalación o funcionalidad.
- **P2:** Problema de calidad, documentación, mantenibilidad o validación.
- **P3:** Mejora opcional.

No dedicar tiempo a P2/P3 mientras existan defectos P0 o P1.