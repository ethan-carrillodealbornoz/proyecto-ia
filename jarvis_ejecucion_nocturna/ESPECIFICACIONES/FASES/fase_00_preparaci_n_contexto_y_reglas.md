# FASE 00 — PREPARACIÓN, CONTEXTO Y REGLAS DE EJECUCIÓN

## Objetivo
Establecer el marco operativo, las restricciones de seguridad y el estado inicial de Git antes de iniciar cualquier auditoría o modificación en **Jarvis Pro**.

## Contexto del Proyecto
- **Proyecto:** Jarvis Pro (Local Multi-Agent AI Harness).
- **Repositorio:** `https://github.com/ethan-carrillodealbornoz/proyecto-ia`
- **Entorno habitual:** Windows, Python, aplicación de escritorio, OpenCode, `llama.cpp` (backend Vulkan cuando está disponible), modelos locales cuantizados, ComfyUI, consola web integrada y acceso remoto privado vía Tailscale.
- **Raíz del proyecto:** Identificar mediante Git y el directorio de trabajo actual (habitualmente `D:\Repositorios\proyecto-ia`). No asumir ninguna ruta si no existe.

## Arquitectura a Preservar
- **Jarvis Pro:** integración de la aplicación, interfaz y administración de servicios.
- **OpenCode:** orquestación de agentes y capacidades existentes.
- **llama.cpp:** inferencia de modelos compatibles.
- **ComfyUI:** integración especializada.

No construir una segunda arquitectura de gestión de procesos, sesiones, agentes o herramientas cuando ya exista un componente responsable.

## Reglas de Ejecución (Obligatorias)
1. **Investigar antes de modificar:**
   - Identificar rama actual y commit.
   - Comprobar `git status` y cambios locales existentes.
   - Leer `AGENTS.md`, `README.md`, `REPO_MAP.md` y `docs/`.
   - Inspeccionar configuración, dependencias y tests disponibles.
   - Consultar Graphify si existe un grafo válido.
2. **Preservar trabajo previo:** No sobrescribir, descartar ni revertir cambios ajenos al objetivo.
3. **No confiar ciegamente en auditorías anteriores:** Verificar cada hallazgo previo contra el estado real antes de actuar.
4. **Uso de agentes especializados:** Delegar con objetivo concreto, archivos permitidos, archivos prohibidos y criterios de aceptación. No permitir ediciones simultáneas sobre los mismos archivos.

## Restricciones de Seguridad y Operaciones
**NO debes:**
- Hacer `commit`, `push` ni publicar releases.
- Reescribir el historial Git ni ejecutar `git reset --hard` o `git clean`.
- Eliminar datos de sesiones, modelos locales ni la instalación de ComfyUI.
- Cambiar reglas reales de Windows Firewall ni abrir puertos públicos.
- Modificar la configuración global de OpenCode fuera del repositorio.
- Instalar o descargar modelos ni dependencias nuevas sin evaluar su necesidad.
- Modificar credenciales reales de servicios sin verificar su impacto.

## Criterio de Aceptación
- [ ] Raíz real, rama, commit y estado de Git documentados.
- [ ] Cambios locales previos identificados y preservados.