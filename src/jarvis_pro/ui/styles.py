"""Tema y estilos futuristas (HUD Jarvis): paleta, tipografías y métricas.

Paleta: fondo azul-negro profundo con acentos cian (#00e5ff), inspirada en
las interfaces HUD de Iron Man / J.A.R.V.I.S.
"""

from tkinter import font as tkfont

# ---------------------------------------------------------------------------
# Paleta de colores
# ---------------------------------------------------------------------------

COLORS = {
    # Fondos
    "bg": "#050a14",          # fondo principal (azul-negro)
    "panel": "#0a1322",       # paneles/tarjetas
    "panel_alt": "#0d1a2e",   # tarjetas al pasar el ratón
    "border": "#123049",      # bordes sutiles
    "border_bright": "#00e5ff",
    # Acentos
    "accent": "#00e5ff",          # cian principal
    "accent_hover": "#4df0ff",    # cian al pasar el ratón
    "accent_pressed": "#00b8cc",  # cian pulsado
    "accent_dim": "#0e5866",      # cian apagado (bordes, glow)
    # Texto
    "text": "#cfeaf5",            # texto principal
    "text_dim": "#5f7f92",        # texto secundario
    "text_on_accent": "#04121a",  # texto sobre botón cian
    # Estados
    "ok": "#00ff9d",          # servicio en ejecución
    "starting": "#00e5ff",     # arrancando (animación de pulso)
    "error": "#ff3b5c",        # error
    "stopped": "#44606e",      # detenido (gris azulado)
    "warn": "#ffc400",
    # Logs
    "log_bg": "#04080f",
    "log_info": "#7fa6ba",
    "log_ok": "#00ff9d",
    "log_error": "#ff3b5c",
    "log_warn": "#ffc400",
    "log_service": "#00e5ff",
}

# ---------------------------------------------------------------------------
# Tipografías (se resuelven sobre el root en tiempo de ejecución)
# ---------------------------------------------------------------------------

_FONT_SPECS = {
    "title": ("Segoe UI", 20, "bold"),
    "subtitle": ("Consolas", 9),
    "heading": ("Segoe UI", 11, "bold"),
    "body": ("Segoe UI", 10),
    "button": ("Segoe UI", 10, "bold"),
    "small": ("Segoe UI", 9),
    "mono": ("Consolas", 9),
    "status": ("Consolas", 9, "bold"),
}


# Claves posicionales de cada spec: (family, size[, weight])
_FONT_SPEC_KEYS = ("family", "size", "weight")


def resolve_fonts(root) -> dict:
    """Devuelve un diccionario name -> tkfont.Font listo para usar."""
    return {name: tkfont.Font(root=root, **dict(zip(_FONT_SPEC_KEYS, spec)))
            for name, spec in _FONT_SPECS.items()}


# ---------------------------------------------------------------------------
# Métricas de layout
# ---------------------------------------------------------------------------

PADDING = 12
CARD_HEIGHT = 64
BUTTON_HEIGHT = 38
BUTTON_MIN_WIDTH = 150
INDICATOR_SIZE = 14
LOG_MAX_LINES = 3000
PULSE_INTERVAL_MS = 350