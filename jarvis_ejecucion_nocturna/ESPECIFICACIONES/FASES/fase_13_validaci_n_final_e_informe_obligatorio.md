# FASE 13 — VALIDACIÓN FINAL E INFORME OBLIGATORIO

## Checklist de Validación Final
1. Revisar todos los `diffs`.
2. Ejecutar pruebas existentes y nuevas.
3. Comprobar sintaxis, análisis estático e imports.
4. Ejecutar `--check` si existe y comprobar arranque en el entorno disponible.
5. Comprobar empaquetado si es ejecutable.
6. Verificar coherencia de docs, `.gitignore`, ausencia de secretos y ausencia de rutas personales.
7. Validar diagramas Mermaid.
8. Consultar/actualizar Graphify incrementalmente si aplica (sin `--force`).
9. Solicitar revisión independiente a `code-reviewer` y `security-auditor` si están disponibles.

## Estructura del Informe Final Obligatorio
- **A. Resultado general** (estado real, defectos corregidos, pendientes, nivel de validación).
- **B. Cambios realizados** (tabla: Archivo | Cambio | Motivo | Resultado).
- **C. Seguridad** (sin incluir valores secretos).
- **D. Instalación y portabilidad**.
- **E. Sesiones y recuperación**.
- **F. Documentación** (lista actualizada).
- **G. Pruebas** (tabla con estados únicos: `PASS`, `FAIL`, `NOT RUN`, `BLOCKED`).
- **H. Riesgos pendientes**.
- **I. Estado Git** (confirmando que no se hizo commit ni push).
- **J. Veredicto:** elegir exactamente uno: `LISTO PARA PUBLICACIÓN`, `FUNCIONAL CON LIMITACIONES`, o `NO LISTO`.