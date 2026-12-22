# REPO_MAP — proyecto-ia (JarvisPro)

> Mapa estructural para no re-analizar el repo en cada sesión.
> Última actualización: 2026-12-20 (sesión dic-2026-c). Las descripciones marcadas con (?) son hipótesis pendientes de verificación.

## Estructura

```
proyecto-ia/
├── .env.example                  # Plantilla de variables de entorno (copiar a .env)
├── build_exe.ps1                # Script de build del ejecutable
├── build/ , build_v2/           # Salidas de build (ignorar)
├── dist/ , dist_v2/             # Distribuciones generadas (ignorar)
├── CHANGELOG.md                 # Historial de cambios
├── ComfyUI/                     # Instalación de ComfyUI (generación de imágenes, puerto 8188)
├── JarvisPro_v2.spec            # Spec de PyInstaller
├── LICENSE                      # Licencia
├── logs/                        # Logs de ejecución (llama-servers, ComfyUI, app)
├── PROGRESO.md                  # Registro vivo de la iteración actual
├── README.md                    # Documentación principal
├── requirements.txt             # Dependencias Python
├── docs/
│   ├── INDEX.md                 # Índice de documentación
│   ├── 01-arquitectura.md       # Arquitectura del sistema
│   ├── 02-configuracion.md      # Configuración
│   ├── 03-modelos.md            # Modelos de lenguaje
│   ├── 04-hardware.md           # Requisitos de hardware
│   ├── 05-pasos-clave.md        # Pasos clave de operación
│   ├── 06-notas-y-observaciones.md
│   └── ACCESO_MOVIL.md          # Guía de acceso móvil (Tailscale) (?)
└── src/
    └── jarvis_pro/
        ├── main.py              # Punto de entrada (?)
        ├── config.py            # Configuración (?)
        ├── services.py          # Registro de servicios (?)
        ├── service_registry.py  # Registro de servicios (?)
        ├── ai_launcher.py       # Lanzamiento de IA (?)
        ├── voice.py             # Voz (?)
        ├── vision_orchestrator.py  # Orquestación del modelo de visión (?)
        ├── models/              # Modelos (?)
        ├── ui/                  # Interfaz de usuario (?)
        └── ai_console/          # Consola de IA (app web local)
            ├── __init__.py
            ├── opencode_server.py   # Servidor backend de la consola (?)
            ├── console_window.py    # Ventana/lanche de la consola + proxy inverso /opencode/* + endpoints /api/session/* (verificado)
            ├── session_store.py     # Store persistente de la sesión global (escritura atómica + cuarentena)
            ├── session_manager.py   # Manager de la sesión global (bus SSE, control optimista)
            ├── calendar_store.py    # Persistencia del calendario (?)
            ├── gemini_bridge.py     # Puente con la API/CLI de Gemini (?)
            └── web/                 # Frontend servido por la consola
                ├── index.html       # UI principal (paneles: chat, calendario, visión, mapa, servicios...)
                ├── css/theme.css    # Tema (incluye modo CIBER?)
                ├── js/app.js        # Lógica principal de la UI
                ├── js/calendar.js   # Panel de calendario
                ├── js/gemini.js     # Consola/estado de Gemini (L92: "SIN CONFIGURAR")
                ├── js/map.js        # Vista de mapa con Leaflet vendorizado (L156: referencia a API Key)
                ├── js/services.js   # Panel de servicios
                ├── js/vision.js     # Panel de visión
                ├── js/voice_hooks.js# Hooks de voz
                └── vendor/          # Librerías vendorizadas (marked, purify, leaflet)
```

## Archivos modificados — sesión 2026-12-17

- src/jarvis_pro/ai_console/web/js/calendar.js (fix pestaña CALENDARIO)
- src/jarvis_pro/ai_console/web/js/services.js (fix isOrchestrator → solo qwen4-orquestador/:8080)
- src/jarvis_pro/ai_console/web/js/vision.js (fix pestaña VISIÓN + pollers imágenes ComfyUI + token en URL de imagen)
- .env (NUEVO, no versionado: JARVIS_CONSOLE_HOST=0.0.0.0, PORT=8765, TOKEN)
- PROGRESO.md (seguimiento de la iteración)

## Archivos modificados — sesión 2026-12-20

- src/jarvis_pro/ai_console/console_window.py (proxy inverso /opencode/*, cookie jarvis_session, endpoints /api/session/*, gate de prompts 409)
- src/jarvis_pro/ai_console/session_store.py (NUEVO: store persistente de la sesión global)
- src/jarvis_pro/ai_console/session_manager.py (NUEVO: manager de sesión global con bus SSE)
- src/jarvis_pro/ai_console/web/js/app.js (same-origin vía proxy, sincronización de sesión, anti-stale por generación, reconexión SSE con backoff)
- src/jarvis_pro/ai_console/web/index.html (CSP endurecida: connect-src 'self')
- src/jarvis_pro/config.py (ACTIVE_SESSION_PATH, autogeneración de CONSOLE_TOKEN)
- CHANGELOG.md / PROGRESO.md / README.md / docs/01-arquitectura.md / REPO_MAP.md (documentación del acceso remoto T1–T4)