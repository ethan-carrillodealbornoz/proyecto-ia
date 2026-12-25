# FASE 04 — INSTALACIÓN REPRODUCIBLE

## Objetivo
Garantizar que Jarvis Pro puede instalarse y ejecutarse de forma clara y reproducible en un entorno Windows limpio.

## Manifiestos y Dependencias
- Inspeccionar imports reales y entorno de ejecución (no inventar dependencias ni versiones).
- Separar claramente:
  - Dependencias principales.
  - Dependencias de desarrollo y compilación.
  - Integraciones opcionales.
  - Motores externos (OpenCode, llama.cpp, ComfyUI).
  - Modelos que el usuario debe obtener por separado.
- No instalar modelos grandes ni descargar servicios externos automáticamente.

## Punto de Entrada
- Verificar el punto de entrada real y el comando exacto de ejecución desde la raíz del proyecto.
- Si existe `--check`, describirlo estrictamente como comprobación de configuración (no validación total del sistema).

## Prueba de Instalación
- Si el entorno lo permite, probar en un entorno limpio sin alterar el Python global ni el entorno principal: instalación, importación, arranque, `--check` y manejo de errores cuando faltan servicios.
- Si no es posible, documentar exactamente qué queda sin comprobar.