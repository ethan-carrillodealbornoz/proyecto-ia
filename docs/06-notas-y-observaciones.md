# 06 — Notas y observaciones

## Incidencias registradas en la fuente

### 1. OpenCode no usa el modelo local ("Big Pickle")

- En la UI inferior aparece **"Orquestador · Big Pickle"** (modelo remoto por defecto), no el Qwen4 local del puerto 8080.
- Solución: `/models` (o `ctrl+p` → model) y elegir `llamacpp-orq/qwen4-35b` (Qwen4 35B-A3B (Orquestador)).
- Verificación: `curl http://127.0.0.1:8080/v1/models`.
- Revisar logs `[8080]` en jarvis_launcher.exe (posible swapping por `-ngl 99` + `-c 32768`).
- **[PENDIENTE: el usuario indica "Ahí no aparece ningún Qwen"; diagnóstico sin resolver en la fuente]**

### 2. Error `ECONNREFUSED` tras delegación

- `Cannot connect to API: ECONNREFUSED: Unable to connect.` tras que el subagente completara **10 toolcalls en 5m 22s** y devolviera al Orquestador.
- Causa: servidor **8080 caído** (ventana de Jarvis Local cerrada / falta VRAM-RAM con ambos modelos cargados / proceso detenido).
- El Orquestador delegó la creación de **5 archivos `.md`** en `htb-obsidian` (no puede escribir él mismo).
- Comprobación: `dir "$env:USERPROFILE\.config\opencode\agents\"`.
- Se menciona la imagen `image_bc76e1.png` (no adjunta). [PENDIENTE: contenido de la imagen]

### 3. PyInstaller desde system32

- Ver detalle en `05-pasos-clave.md`, Fase 4.

## Revisión de agentes (estado descrito en la fuente)

| Archivo | Observación |
|---|---|
| `orquestador_2.md` | Delega en 6 subagentes; prohíbe `background: true`; pide datos clave. |
| `git-operator_2.md` | Permite `git *` y `gh *`, resto denegado; confirmación antes de acciones destructivas. |
| `repo-architect_2.md` | Presente en la revisión. |
| `tech-writer_2.md` | Contiene error tipográfico "con la comandos". |
| `security-auditor.md` | +4 archivos adjuntos. |
| `orquestador.md` / `git-operator.md` | Versiones previas. |

- Reparto: Qwen4-35B (8080) para razonamiento/código/Git; Qwen3-8B (8081) para tareas rápidas/auditoría.

## Nuevo agente propuesto: `consultor-de-tiempo.md`

- Ruta: `%USERPROFILE%\.config\opencode\agents\consultor-de-tiempo.md`, **UTF-8 sin BOM**.
- Frontmatter: `description`, `mode: subagent`, `model: llamacpp-sub/qwen-rapido`, `color: "#f59e0b"`, `steps: 10`, `permissions` (subagent/edit/write/shell → deny `"*"`).
- Cuerpo: "Eres un consultor de organización y gestión del tiempo." + sección `## Cómo trabajas`.
- **Nota:** `orquestador.md` tiene `subagent` en deny para `"*"` y solo allow explícito para `htb-obsidian` → añadir regla allow para el nuevo agente.

## Observación sobre la fuente

- `<FUENTE_NOTES>` (2841 líneas) contiene **bloques repetidos**: el código de `jarvis_launcher.py` aparece al menos 3 veces (~1790, ~1940, ~2200), además de salidas de ayuda de CLI y pegados de imágenes. La documentación no duplica esos bloques.

## Tramos del fuente sin verificar (truncamiento de lecturas)

- Rangos approximate sin lectura fiable: **1688–1789, 1834–1939, 1986–2049, 2118–2199, 2246–2349, 2364–2500, 2537–2649, 2670–2799, 2826–2841**.
- [PENDIENTE: relectura de esos tramos con el usuario o herramienta de lectura sin límite de tamaño]