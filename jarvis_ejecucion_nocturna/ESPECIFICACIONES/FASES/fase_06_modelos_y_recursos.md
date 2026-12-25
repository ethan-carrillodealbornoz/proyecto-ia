# FASE 06 — MODELOS Y RECURSOS

## Objetivo
Auditar y estabilizar la gestión de `llama.cpp` y los modelos locales sin alterar arbitrariamente los parámetros de inferencia del usuario.

## Aspectos a Verificar
- Ejecutable, versión y backend (Vulkan / CPU / CUDA según aplique).
- Parámetros de lanzamiento, ruta del modelo, contexto configurado y **contexto efectivo por slot**.
- GPU offload, caché KV, concurrencia (`n_slots`), RAM y VRAM.
- Readiness y liberación de recursos al detener.

## Reglas de Gestión
- El gestor de modelos debe ser la única autoridad sobre inicio y parada.
- Evitar procesos duplicados o huérfanos.
- No cargar todos los modelos al iniciar Jarvis Pro.
- El fallo de un modelo opcional no debe impedir el funcionamiento del resto de la aplicación.
- Documentar límites medidos diferenciándolos de estimaciones de memoria.