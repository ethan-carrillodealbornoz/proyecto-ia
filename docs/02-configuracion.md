# 02 — Configuración

## 1. Instalación de llama.cpp

### Linux

```bash
sudo apt install -y build-essential cmake git libvulkan-dev glslc
git clone https://github.com/ggml-org/llama.cpp
cd llama.cpp
cmake -B build -DGGML_VULKAN=ON
cmake --build build --config Release -j 8
sudo cp build/bin/llama-server /usr/local/bin/
```

### Windows

- Descargue el zip `bin-win-vulkan-x64` desde `https://github.com/ggml-org/llama.cpp/releases` y descomprímalo en `<RUTA_IA>\llama\`.

## 2. Instalación de OpenCode

- **Linux / macOS:** `curl -fsSL https://opencode.ai/install | bash`
- **Windows:** `irm https://opencode.ai/install.ps1 | iex`

## 3. `opencode.jsonc` (esquema oficial)

> **Importante:** guardar en **UTF-8 sin BOM**. `Set-Content -Encoding UTF8` en PowerShell 5.1 añade BOM y rompe los parsers JSON/YAML. Usar:
>
> ```powershell
> $utf8NoBom = New-Object System.Text.UTF8Encoding $false
> [System.IO.File]::WriteAllText($ruta, $contenido, $utf8NoBom)
> ```

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "default_agent": "orquestador",
  "model": "llamacpp-orq/qwen4-35b",
  "provider": {
    "llamacpp-orq": {
      "npm": "@ai-sdk/openai-compatible",
      "options": {
        "baseURL": "http://127.0.0.1:8080/v1",
        "apiKey": "local"
      },
      "models": {
        "qwen4-35b": {
          "name": "Qwen4 35B-A3B (Orquestador)",
          "limit": { "context": 32768, "output": 8192 }
        }
      }
    },
    "llamacpp-sub": {
      "npm": "@ai-sdk/openai-compatible",
      "options": {
        "baseURL": "http://127.0.0.1:8081/v1",
        "apiKey": "local"
      },
      "models": {
        "qwen-rapido": {
          "name": "Qwen3 8B (Subagente)",
          "limit": { "context": 16384, "output": 4096 }
        }
      }
    }
  }
}
```

## 4. Directorio de agentes

- Ruta: `%USERPROFILE%\.config\opencode\agents\`
- Cada subagente es un archivo `.md` con frontmatter YAML (`description`, `mode`, `model`, `color`, `steps`, `permissions`).
- Ejemplo de permisos: `action: subagent|edit|write|shell`, `resource: "*"`, `effect: deny|allow`.

### Agente `htb-obsidian.md` (referencia Obsidian/HTB)

- Sección `concepto clave`, `comandos y sintaxis`, `aplicación práctica-notas de examen`, `relacionado con [[...]]`.
- Sustituir `D:/RUTA/A/TU/OBSIDIAN` por la ruta real del cofre.
- Restricciones: máximo 8 líneas de respuesta; prohibido pegar la nota completa.

## 5. Actualización segura de OpenCode

1. Copia de seguridad: copiar `%USERPROFILE%\.config\opencode\` a `<RUTA_IA>\backup-opencode-v1.19`.
2. Actualizar con `/update` dentro de OpenCode, o `opencode upgrade --major` en PowerShell (V2 normaliza `opencode.jsonc` y los `.md` de agents/).
3. Verificar: "Orquestador · Qwen4 35B-A3B" activo y delegación a `htb-obsidian` por el puerto 8081.

## 6. CLI `opencode` (comandos documentados en la fuente)

`completion`, `acp`, `mcp`, `[project]` (tui), `attach <url>`, `run [message..]`, `debug`, `providers` (alias `auth`), `agent`, `upgrade`, `uninstall`, `serve`, `web`, `models`, `stats`, `export`, `import`, `github`, `pr <number>`, `session`, `plugin` (alias `plug`), `db`.

Opciones: `-h/--help`, `-v/--version`, `--print-logs`, `--log-level`.