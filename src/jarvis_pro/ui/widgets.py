"""Widgets personalizados con estética futurista (Canvas de tkinter puro).

Sin dependencias externas: botones con hover/press, indicadores de estado
con animación de pulso y panel de logs con colores por nivel.
"""

from __future__ import annotations

import tkinter as tk
from typing import Optional

from . import styles as S


# ---------------------------------------------------------------------------
# Botón futurista
# ---------------------------------------------------------------------------

class FuturisticButton(tk.Canvas):
    """Botón dibujado con Canvas: borde de acento, esquinas HUD y hover.

    :param kind: ``primary`` (cian), ``danger`` (rojo), ``success`` (verde)
        o ``ghost`` (borde tenue).
    """

    _KINDS = {
        "primary": ("accent", "accent_hover", "accent_pressed", "text_on_accent"),
        "danger": ("error", "#ff6b84", "#c92c48", "#ffffff"),
        "success": ("ok", "#6bffc4", "#00c47a", "#04121a"),
        "ghost": ("border", "accent_dim", "border", "text_dim"),
    }

    def __init__(self, master, text: str, command=None, kind: str = "primary",
                 width: int = S.BUTTON_MIN_WIDTH, height: int = S.BUTTON_HEIGHT,
                 fonts: Optional[dict] = None, **kwargs):
        super().__init__(master, width=width, height=height,
                         highlightthickness=0, bd=0, **kwargs)
        self._command = command
        self._kind = kind
        self._text = text
        self._enabled = True
        self._fonts = fonts or {}
        self.configure(bg=S.COLORS["bg"], width=width, height=height)
        self._rect = self.create_rectangle(
            1, 1, width - 1, height - 1, outline="", fill="", width=1)
        # Placeholders de las esquinas HUD: coords reales las fija _redraw().
        # create_line exige al menos 2 puntos (x1, y1, x2, y2).
        self._corners = [
            self.create_line(0, 0, 0, 0), self.create_line(width, 0, width, 0),
            self.create_line(0, height, 0, height), self.create_line(width, height, width, height),
        ]
        self._label = self.create_text(
            width / 2, height / 2, text=text,
            font=self._fonts.get("button"), fill="")
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self._redraw("normal")

    # -- pintado ------------------------------------------------------------

    @staticmethod
    def _resolve(color: str) -> str:
        """Resuelve una clave de la paleta o un color literal ``#rrggbb``.

        ``_KINDS`` mezcla ambas formas: ``primary``/``ghost`` usan claves y
        ``danger``/``success`` usan tonos literales no presentes en la paleta.
        """
        return S.COLORS[color] if color in S.COLORS else color

    def _colors(self, phase: str):
        base, hover, pressed, text = self._KINDS[self._kind]
        if not self._enabled:
            return S.COLORS["border"], S.COLORS["panel"], S.COLORS["text_dim"]
        mapping = {"normal": base, "hover": hover, "pressed": pressed}
        border = self._resolve(mapping[phase])
        fill = S.COLORS["panel"] if phase == "normal" else S.COLORS["panel_alt"]
        if self._kind == "primary":
            fill = S.COLORS["accent_dim"] if phase == "pressed" else S.COLORS["panel"]
        return border, fill, self._resolve(text)

    def _redraw(self, phase: str) -> None:
        w = int(self["width"])
        h = int(self["height"])
        border, fill, text_color = self._colors(phase)
        self.itemconfigure(self._rect, outline=border, fill=fill, width=2)
        self.itemconfigure(self._label, fill=text_color, text=self._text)
        # Esquinas HUD: pequeño acento en las cuatro esquinas.
        size = 8
        coords = [
            (0, size, 0, 0, size, 0),
            (w - size, 0, w, 0, w, size),
            (0, h - size, 0, h, size, h),
            (w - size, h, w, h, w, h - size),
        ]
        for line, c in zip(self._corners, coords):
            self.coords(line, *c)
            self.itemconfigure(line, fill=border, width=2)

    # -- eventos -------------------------------------------------------------

    def _on_enter(self, _event) -> None:
        if self._enabled:
            self._redraw("hover")

    def _on_leave(self, _event) -> None:
        if self._enabled:
            self._redraw("normal")

    def _on_press(self, event) -> None:
        if self._enabled:
            self._redraw("pressed")
            self._press_x, self._press_y = event.x, event.y

    def _on_release(self, event) -> None:
        if not self._enabled:
            return
        inside = (0 <= event.x <= int(self["width"])
                  and 0 <= event.y <= int(self["height"]))
        self._redraw("hover" if inside else "normal")
        if inside and self._command is not None:
            self._command()

    # -- API -----------------------------------------------------------------

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.configure(cursor="hand2" if enabled else "")
        self._redraw("normal")

    def set_text(self, text: str) -> None:
        self._text = text
        self.itemconfigure(self._label, text=text)

    def set_kind(self, kind: str) -> None:
        """Cambia el estilo (``primary``/``danger``/``success``/``ghost``)."""
        if kind not in self._KINDS:
            raise ValueError(f"kind desconocido: {kind}")
        self._kind = kind
        self._redraw("normal")


# ---------------------------------------------------------------------------
# Indicador de estado con pulso
# ---------------------------------------------------------------------------

class StatusIndicator(tk.Canvas):
    """Círculo de estado: detenido (gris), arrancando (pulso cian),
    en ejecución (verde), error (rojo)."""

    _STATE_COLORS = {
        "stopped": "stopped",
        "starting": "starting",
        "running": "ok",
        "error": "error",
    }

    def __init__(self, master, size: int = S.INDICATOR_SIZE, fonts: Optional[dict] = None):
        super().__init__(master, width=size, height=size,
                         highlightthickness=0, bd=0, bg=S.COLORS["bg"])
        self._size = size
        self._state = "stopped"
        self._phase = 0.0
        self._pulse_job: Optional[str] = None
        self._halo = self.create_oval(1, 1, size - 1, size - 1,
                                      outline=S.COLORS["accent_dim"], width=1, fill="")
        self._dot = self.create_oval(size / 3, size / 3, size * 2 / 3, size * 2 / 3,
                                     outline="", width=0, fill=S.COLORS["stopped"])
        self.set_state("stopped")

    def set_state(self, state: str) -> None:
        """Establece el estado: ``stopped`` / ``starting`` / ``running`` / ``error``."""
        self._stop_pulse()
        self._state = state
        color = S.COLORS[self._STATE_COLORS.get(state, "stopped")]
        self.itemconfigure(self._dot, fill=color)
        self.itemconfigure(self._halo, outline=S.COLORS["accent_dim"])
        if state == "starting":
            self._pulse_job = self.after(S.PULSE_INTERVAL_MS, self._pulse_tick)

    def _pulse_tick(self) -> None:
        """Alterna tamaño/color del halo para simular un pulso HUD."""
        self._phase = (self._phase + 1) % 2
        size = self._size
        if self._phase == 0:
            inset = size * 0.15
            self.coords(self._halo, inset, inset, size - inset, size - inset)
            self.itemconfigure(self._halo, outline=S.COLORS["accent"])
        else:
            self.coords(self._halo, 1, 1, size - 1, size - 1)
            self.itemconfigure(self._halo, outline=S.COLORS["accent_dim"])
        self._pulse_job = self.after(S.PULSE_INTERVAL_MS, self._pulse_tick)

    def _stop_pulse(self) -> None:
        if self._pulse_job is not None:
            self.after_cancel(self._pulse_job)
            self._pulse_job = None

    def destroy(self) -> None:  # noqa: D102 - limpieza del pulso
        self._stop_pulse()
        super().destroy()


# ---------------------------------------------------------------------------
# Panel de logs
# ---------------------------------------------------------------------------

class LogPanel(tk.Frame):
    """Consola de logs en vivo con scroll y colores por nivel."""

    _LEVEL_TAGS = {
        "info": "log_info",
        "ok": "log_ok",
        "warn": "log_warn",
        "error": "log_error",
        "service": "log_service",
    }

    def __init__(self, master, fonts: Optional[dict] = None):
        super().__init__(master, bg=S.COLORS["log_bg"],
                         highlightbackground=S.COLORS["border"], highlightthickness=1)
        self._fonts = fonts or {}
        # height pequeño a propósito: el Text por defecto reserva 24 líneas
        # (~376 px) y desbordaba la ventana principal. Al ir empaquetado con
        # fill=BOTH + expand=True, el panel crece hasta llenar el espacio real.
        self._text = tk.Text(
            self, bg=S.COLORS["log_bg"], fg=S.COLORS["log_info"],
            insertbackground=S.COLORS["accent"], selectbackground=S.COLORS["accent_dim"],
            font=self._fonts.get("mono"), relief=tk.FLAT, wrap=tk.WORD,
            state=tk.DISABLED, padx=8, pady=6, spacing1=1, height=6,
        )
        scrollbar = tk.Scrollbar(
            self, command=self._text.yview, troughcolor=S.COLORS["bg"],
            bg=S.COLORS["panel"], activebackground=S.COLORS["accent_dim"],
        )
        self._text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self._text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        for tag_name, color_key in self._LEVEL_TAGS.items():
            self._text.tag_configure(tag_name, foreground=S.COLORS[color_key])

    def append(self, message: str, level: str = "info") -> None:
        """Añade una línea al log (thread-safe si se invoca vía ``after``)."""
        tag = self._LEVEL_TAGS.get(level, "log_info")
        self._text.configure(state=tk.NORMAL)
        self._text.insert(tk.END, message + "\n", tag)
        # Recorte para no crecer indefinidamente.
        lines = int(self._text.index(tk.END).split(".")[0])
        if lines > S.LOG_MAX_LINES:
            self._text.delete("1.0", f"{lines - S.LOG_MAX_LINES}.0")
        self._text.see(tk.END)
        self._text.configure(state=tk.DISABLED)