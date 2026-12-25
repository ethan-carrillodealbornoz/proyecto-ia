# FASE 11 — .gitignore Y LIMPIEZA DE PUBLICACIÓN

## Objetivo
Asegurar que ningún secreto, dato privado ni artefacto local quede expuesto en el repositorio.

## Auditoría de `.gitignore`
Proteger adecuadamente:
- `.env` y configuraciones privadas (preservando explícitamente `.env.example`).
- Secretos, certificados y claves privadas.
- Entornos virtuales, cachés, logs, temporales y artefactos de compilación.
- Datos de sesiones locales y modelos que no deban publicarse.

## Revisión de Archivos Versionados
- Recordar que añadir una regla a `.gitignore` no elimina archivos ya versionados.
- Revisar capturas, informes, dumps, bases de datos y documentación con datos personales.
- No ejecutar eliminaciones masivas ni reescribir el historial Git automáticamente.