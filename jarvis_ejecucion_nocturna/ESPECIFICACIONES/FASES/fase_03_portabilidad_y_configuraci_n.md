# FASE 03 — PORTABILIDAD Y CONFIGURACIÓN

## Objetivo
Eliminar dependencias de rutas personales o configuraciones específicas de la máquina del desarrollador.

## Rutas a Auditar
- Ejecutable `llama.cpp` y directorios de modelos (orquestador y worker).
- Directorio de ComfyUI.
- Directorios de datos, logs y cachés.
- Configuración, scripts y archivos `.spec`.

## Estándares de Resolución
Resolver rutas mediante (en orden):
1. Configuración existente.
2. Variables de entorno.
3. Directorios del proyecto cuando proceda.
4. Directorios de usuario adecuados en Windows (`pathlib`).

## Configuración y `.env.example`
- Definir para cada parámetro: valor predeterminado, variable de entorno, validación, comportamiento si falta, mensaje de error y si es obligatorio u opcional.
- Evitar múltiples fuentes de verdad.
- No sobrescribir `.env` ni configuraciones personales.
- Actualizar `.env.example` solo con nombres de variables reales y placeholders seguros.

## Empaquetado (`JarvisPro_v2.spec`)
- Verificar que no depende de un entorno virtual o ruta fija.
- Comprobar archivos de datos, imports ocultos, assets, rutas de salida, compatibilidad Windows y no inclusión accidental de modelos o datos personales.
- No declarar la compilación validada si no se ha ejecutado.