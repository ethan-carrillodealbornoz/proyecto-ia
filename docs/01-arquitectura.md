# 01 — Arquitectura del proyecto

> **Nota de rutas:** `<RUTA_IA>` es un placeholder genérico que representa el directorio de trabajo del proyecto en el equipo local (ver glosario en el [README](../README.md)). El código del launcher (`<RUTA_IA>\jarvis_launcher.py`) y los modelos GGUF (`<RUTA_IA>\modelos`) viven fuera de este repositorio de documentación.

## Resumen

Proyecto de orquestación de agentes de IA **100 % local y gratuita** basado en:

- **OpenCode** como capa de orquestación, delegación y definición de agentes.
- **llama.cpp** con backend **Vulkan** como motor de inferencia local.
- Dos servidores `llama-server` en paralelo, cada uno con un modelo distinto.

## Componentes

| Componente | Rol | Puerto | Modelo | Alias |
|---|---|---|---|---|
| llama-server (orquestador) | Razonamiento, código, Git | 8080 | `Qwen4-35B-A3B-Q4_K_M.gguf` | `qwen4-orquestador` |
| llama-server (subagente) | Tareas rápidas, auditoría | 8081 | `Qwen3-8B-Q4_K_M.gguf` | `qwen-rapido` |
| OpenCode (CLI/UI) | Orquestación y delegación a subagentes | — | — | — |
| Jarvis Launcher (GUI tkinter) | Arranque/parada de servidores y OpenCode | — | — | — |
| Agentes `.md` | Subagentes con permisos aislados | — | — | — |

## Flujo de trabajo

```
┌─────────────┐      ┌────────────────────────────────────────┐
│             │─────▶│ llama-server :8080  Qwen4-35B-A3B     │  Orquestador
│  OpenCode   │      └────────────────────────────────────────┘
│  (UI / CLI) │      ┌────────────────────────────────────────┐
│             │─────▶│ llama-server :8081  Qwen3-8B          │  Subagente
└─────────────┘      └────────────────────────────────────────┘
```

- El **orquestador** (Qwen4-35B) delega tareas en **subagentes** definidos en archivos `.md`.
- Cada subagente tiene **permisos aislados** (`allow`/`deny` por recurso) y **sesión propia**, de modo que no contamina el historial del padre.
- Las tareas rápidas (auditoría, lecturas) se envían al modelo denso del puerto 8081.

## Launcher Jarvis (`<RUTA_IA>\jarvis_launcher.py`)

GUI en tkinter ("Jarvis Local - llama.cpp + OpenCode") que:

- Arranca los dos `llama-server` con `subprocess.Popen` (`CREATE_NO_WINDOW`, `stdout=PIPE`, `stderr=STDOUT`, `text=True`).
- Comprueba disponibilidad de puertos con `port_open()` (socket, timeout 0,5 s, `connect_ex(("127.0.0.1", port))`).
- Muestra logs en `scrolledtext.ScrolledText` (`log_box`) y estado en `lbl_status` ("Estado: Detenido").
- Botones: `btn_start`, `btn_opencode` ("Abrir OpenCode"), `btn_stop` ("Detener Todo", fondo `#da3633`).
- Espera a que ambos puertos respondan con `for _ in range(90)` y `port_open(8080) and port_open(8081)`.
- Cierra los procesos al salir (`root.protocol("WM_DELETE_WINDOW", self.on_close)`).

## Referencias

- Guía OpenCode V2: `https://ai.manz.dev/guides/text/opencode-orquestador/`
- Post X (Qwen4-35B-A3B local, ~44 tokens/s): `https://x.com/Oluwaphilemon1/status/2128818776996970599`

---

[PENDIENTE: confirmar tramos del fuente por truncamiento de lecturas: 1688–1789, 1834–1939, 1986–2049, 2118–2199, 2246–2349, 2364–2500, 2537–2649, 2670–2799, 2826–2841]