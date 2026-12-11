# 05 — Pasos clave

## Fase 1 — Motor de inferencia

1. Instalar dependencias y compilar llama.cpp con Vulkan (ver `02-configuracion.md`).
2. Descargar los GGUF del orquestador y del subagente (ver `03-modelos.md`).

## Fase 2 — Servidores `llama-server`

3. Arrancar el orquestador en el puerto **8080** (`Qwen4-35B-A3B`, alias `qwen4-orquestador`).
4. Arrancar el subagente en el puerto **8081** (`Qwen3-8B`, alias `qwen-rapido`).
5. Probar OpenCode contra ambos endpoints.

## Fase 3 — OpenCode y agentes

6. Instalar OpenCode (`irm https://opencode.ai/install.ps1 | iex` en Windows).
7. Crear `opencode.jsonc` con los dos providers (**UTF-8 sin BOM**).
8. Crear los agentes `.md` en `%USERPROFILE%\.config\opencode\agents\`.
9. Crear el agente `htb-obsidian.md` para la referencia Obsidian/HTB.

## Fase 4 — Launcher Jarvis

> **Actualización (v2, 2026-12-11):** el launcher actual es **Jarvis Pro**, con el código fuente en `src/jarvis_pro/` (dentro de este repositorio) y compilación mediante `.\build_exe.ps1` (PyInstaller `--onefile` → `dist_v2\JarvisPro_v2.exe`). Los pasos históricos de esta sección corresponden al launcher antiguo `jarvis_launcher.py` (movido a `D:\Repositorios\proyecto-ia_backup_legacy`).

10. Escribir `<RUTA_IA>\jarvis_launcher.py` (GUI tkinter que arranca/para los servidores y abre OpenCode).
11. Compilar con PyInstaller:

```powershell
cd <RUTA_IA>\
pyinstaller --onefile --windowed --distpath "$env:USERPROFILE\Desktop" <RUTA_IA>\jarvis_launcher.py
```

> **Error conocido:** si se ejecuta PyInstaller desde `C:\WINDOWS\system32` falla con
> `ERROR: Do not run pyinstaller from C:\WINDOWS\system32. cd to where your code is and run pyinstaller from there.`
> Solución: `cd <RUTA_IA>\` y volver a lanzar el comando.

12. Recompilación limpia: `pyinstaller --clean --onefile --windowed --distpath "$env:USERPROFILE\Desktop" <RUTA_IA>\jarvis_launcher.py`.

### Entorno de build registrado en la fuente

- PyInstaller 6.22.3 (contrib hooks 2026.10), Python 3.14.7 (conda), Platform `Windows-11-10.0.26300-SP0`, entorno `%USERPROFILE%\scoop\apps\miniconda3\current`, shared library `python314.dll`, `Target bytecode optimization level: 0`.

## Fase 5 — Apertura de OpenCode desde el launcher

- Fix de `open_opencode`: `["cmd.exe","/c","start","OpenCode","cmd.exe","/k","opencode"]` con `cwd=WORK_DIR` y `creationflags=subprocess.CREATE_NO_WINDOW`.
- Alternativa recomendada: `powershell.exe -NoExit -Command "opencode"`.

---

[PENDIENTE: confirmar tramos del fuente por truncamiento de lecturas (ver 06-notas-y-observaciones.md)]