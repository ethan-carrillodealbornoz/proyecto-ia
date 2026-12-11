"""Ventana principal del panel Jarvis Pro (tkinter con diseño custom).

La UI encola todos los callbacks provenientes de los hilos de los servicios
mediante ``root.after``, de modo que tkinter solo se toca desde el hilo principal.
"""

from __future__ import annotations

import threading
import tkinter as tk
from typing import Callable, Dict, Optional

from .. import __app_name__, __version__
from ..ai_launcher import AILaunchError, open_ai
from ..config import AI_CONSOLE_EMBEDDED, SERVICES, ServiceConfig
from ..services import ServiceManager, ServiceState
from . import styles as S
from .widgets import FuturisticButton, LogPanel, StatusIndicator


class ServiceCard(tk.Frame):
    """Tarjeta de un servicio: indicador, nombre, puerto y botón iniciar/detener."""

    def __init__(self, master, cfg: ServiceConfig, fonts: dict,
                 on_start: Callable[[str], None],
                 on_stop: Callable[[str], None],
                 on_error: Callable[[str], None] = lambda msg: None,
                 **kwargs):
        super().__init__(master, bg=S.COLORS["panel"],
                         highlightbackground=S.COLORS["border"],
                         highlightthickness=1, **kwargs)
        self.cfg = cfg
        self._on_start = on_start
        self._on_stop = on_stop
        self._on_error = on_error

        self.indicator = StatusIndicator(self, fonts=fonts)
        self.indicator.pack(side=tk.LEFT, padx=(14, 12), pady=20)

        info = tk.Frame(self, bg=S.COLORS["panel"])
        info.pack(side=tk.LEFT, fill=tk.Y)
        tk.Label(info, text=cfg.name, bg=S.COLORS["panel"],
                 fg=S.COLORS["text"], font=fonts["heading"],
                 anchor="w").pack(fill=tk.X, pady=(12, 0))
        tk.Label(info, text=f"puerto {cfg.port}  ·  alias {cfg.alias}",
                 bg=S.COLORS["panel"], fg=S.COLORS["text_dim"],
                 font=fonts["small"], anchor="w").pack(fill=tk.X)

        self.state_label = tk.Label(self, text="DETENIDO", bg=S.COLORS["panel"],
                                    fg=S.COLORS["stopped"], font=fonts["status"])
        self.state_label.pack(side=tk.LEFT, padx=(24, 12))

        self.btn = FuturisticButton(self, text="INICIAR", kind="primary",
                                    width=120, height=32, fonts=fonts,
                                    command=self._on_click)
        self.btn.pack(side=tk.RIGHT, padx=14, pady=16)

        self._state: Optional[ServiceState] = None

    def _on_click(self) -> None:
        try:
            if self._state in (ServiceState.RUNNING, ServiceState.STARTING):
                self._on_stop(self.cfg.name)
            else:
                self._on_start(self.cfg.name)
        except Exception as exc:  # ServiceError u otros: mostrar en el log
            self._on_error(str(exc))

    def set_state(self, state: ServiceState, detail: str = "") -> None:
        self._state = state
        self.indicator.set_state(state.value)
        labels = {
            ServiceState.STOPPED: ("DETENIDO", "stopped", "INICIAR", "primary"),
            ServiceState.STARTING: ("ARRANCANDO…", "starting", "…", "ghost"),
            ServiceState.RUNNING: ("EN EJECUCIÓN", "ok", "DETENER", "danger"),
            ServiceState.ERROR: ("ERROR", "error", "REINTENTAR", "primary"),
        }
        text, color_key, btn_text, btn_kind = labels[state]
        self.state_label.configure(text=text, fg=S.COLORS[color_key])
        self.btn.set_text(btn_text)
        self.btn.set_kind(btn_kind)
        self.btn.set_enabled(state != ServiceState.STARTING)


class JarvisWindow(tk.Tk):
    """Ventana principal: HUD futurista con estado de servicios y logs en vivo."""

    def __init__(self, services=None):
        super().__init__()
        self.title(f"{__app_name__} v{__version__} — Panel de control local")
        self.geometry("860x620")
        self.minsize(720, 520)
        self.configure(bg=S.COLORS["bg"])

        self.fonts = S.resolve_fonts(self)
        self.services_cfg = list(services) if services else list(SERVICES)

        self._cards: Dict[str, ServiceCard] = {}
        self._console = None  # ventana de consola IA embebida (AIConsoleWindow)
        self._manager = ServiceManager(
            self.services_cfg, on_log=self._on_service_log,
            on_state=self._on_service_state,
        )

        self._build_header()
        self._build_controls()
        self._build_service_cards()
        self._build_log_panel()
        self._build_footer()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._set_global_status("SISTEMA EN LÍNEA · ESPERANDO SERVIDORES")

    # ------------------------------------------------------------- layout --

    def _build_header(self) -> None:
        header = tk.Frame(self, bg=S.COLORS["bg"])
        header.pack(fill=tk.X, padx=S.PADDING, pady=(S.PADDING, 4))

        title_box = tk.Frame(header, bg=S.COLORS["bg"])
        title_box.pack(side=tk.LEFT)
        tk.Label(title_box, text="J.A.R.V.I.S", bg=S.COLORS["bg"],
                 fg=S.COLORS["accent"], font=self.fonts["title"]).pack(anchor="w")
        tk.Label(title_box, text="PANEL DE CONTROL · LLAMA.CPP LOCAL",
                 bg=S.COLORS["bg"], fg=S.COLORS["text_dim"],
                 font=self.fonts["subtitle"]).pack(anchor="w")

        line = tk.Frame(header, bg=S.COLORS["accent_dim"], height=1)
        line.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=16)

    def _build_controls(self) -> None:
        bar = tk.Frame(self, bg=S.COLORS["bg"])
        bar.pack(fill=tk.X, padx=S.PADDING, pady=6)

        self.btn_start_all = FuturisticButton(
            bar, text="INICIAR TODO", kind="primary", fonts=self.fonts,
            command=self._start_all)
        self.btn_start_all.pack(side=tk.LEFT, padx=(0, 8))

        self.btn_stop_all = FuturisticButton(
            bar, text="DETENER TODO", kind="danger", fonts=self.fonts,
            command=self._stop_all)
        self.btn_stop_all.pack(side=tk.LEFT, padx=(0, 8))

        self.btn_open_ai = FuturisticButton(
            bar, text="ABRIR IA  ▸  OPENCODE", kind="success",
            width=210, fonts=self.fonts, command=self._open_ai)
        self.btn_open_ai.pack(side=tk.LEFT)

    def _build_service_cards(self) -> None:
        container = tk.Frame(self, bg=S.COLORS["bg"])
        container.pack(fill=tk.X, padx=S.PADDING, pady=4)
        for cfg in self.services_cfg:
            card = ServiceCard(
                container, cfg, self.fonts,
                on_start=self._manager.start, on_stop=self._manager.stop,
                on_error=lambda msg: self.log_panel.append(f"[global] {msg}", "error"))
            card.pack(fill=tk.X, pady=3)
            self._cards[cfg.name] = card

    def _build_log_panel(self) -> None:
        self.log_panel = LogPanel(self, fonts=self.fonts)
        self.log_panel.pack(fill=tk.BOTH, expand=True,
                            padx=S.PADDING, pady=(6, 4))

    def _build_footer(self) -> None:
        footer = tk.Frame(self, bg=S.COLORS["bg"])
        footer.pack(fill=tk.X, padx=S.PADDING, pady=(0, S.PADDING))
        self.global_status = tk.Label(
            footer, text="", bg=S.COLORS["bg"], fg=S.COLORS["accent"],
            font=self.fonts["status"], anchor="w")
        self.global_status.pack(side=tk.LEFT)
        tk.Label(footer, text=f"v{__version__}", bg=S.COLORS["bg"],
                 fg=S.COLORS["text_dim"], font=self.fonts["small"]).pack(side=tk.RIGHT)

    # -------------------------------------------------------- callbacks ----

    def _on_service_log(self, name: str, message: str) -> None:
        """Se invoca desde hilos de trabajo: encolar a la UI."""
        level = "info"
        if message.startswith("[ERROR]"):
            level = "error"
        elif message.startswith("[OK]"):
            level = "ok"
        self.after(0, self.log_panel.append, f"[{name}] {message}", level)

    def _on_service_state(self, name: str, state: ServiceState, detail: str) -> None:
        self.after(0, self._refresh_from_states, name, state, detail)

    def _refresh_from_states(self, name: str, state: ServiceState,
                             detail: str) -> None:
        card = self._cards.get(name)
        if card is not None:
            card.set_state(state, detail)
        self._update_global_status()
        if state == ServiceState.ERROR:
            self._set_global_status(f"ERROR EN {name.upper()}"
                                    + (f" · {detail}" if detail else ""))

    def _update_global_status(self) -> None:
        states = [self._manager.state_of(n) for n in self._manager.service_names]
        if all(s == ServiceState.RUNNING for s in states):
            self._set_global_status("TODOS LOS SERVIDORES OPERATIVOS")
        elif any(s == ServiceState.STARTING for s in states):
            self._set_global_status("ARRANCANDO SERVIDORES…")
        elif any(s == ServiceState.ERROR for s in states):
            return  # el error ya fijó el status con detalle
        else:
            self._set_global_status("SISTEMA EN LÍNEA · ESPERANDO SERVIDORES")

    def _set_global_status(self, text: str) -> None:
        self.global_status.configure(text=f"» {text}")

    # ---------------------------------------------------------- acciones ---

    def _start_all(self) -> None:
        for name in self._manager.service_names:
            try:
                self._manager.start(name)
            except Exception as exc:
                self.log_panel.append(f"[global] {exc}", "error")

    def _stop_all(self) -> None:
        # stop_all puede tardar unos segundos (terminate/kill): fuera del hilo UI.
        threading.Thread(target=self._manager.stop_all, daemon=True).start()

    def _open_ai(self) -> None:
        """Abre la consola IA: embebida si está habilitada, si no consola clásica."""
        if AI_CONSOLE_EMBEDDED and self._console is None:
            if self._try_open_embedded_console():
                return
        try:
            open_ai()
            self.log_panel.append("[ia] OpenCode abierto en una consola nueva.", "ok")
        except AILaunchError as exc:
            self.log_panel.append(f"[ia] {exc}", "error")

    def _try_open_embedded_console(self) -> bool:
        """Intenta abrir la consola IA embebida (pywebview + OpenCode).

        Devuelve True si la consola quedó abierta. Si falta la dependencia
        opcional (webview) devuelve False para usar el fallback de consola
        clásica; los errores reales de arranque se registran en el log y NO
        activan el fallback.
        """
        try:
            import webview  # noqa: F401
        except ImportError as exc:
            self.log_panel.append(
                f"[ia] Consola embebida no disponible ({exc}); "
                "uso consola clásica.", "info")
            return False

        try:
            from ..ai_console.console_window import AIConsoleError, AIConsoleWindow
        except ImportError as exc:
            self.log_panel.append(
                f"[ia] Consola embebida no disponible ({exc}); "
                "uso consola clásica.", "info")
            return False

        try:
            self._console = AIConsoleWindow(on_closed=self._on_console_closed)
            self._console.open()  # no bloqueante: webview.start va en hilo daemon
            self.log_panel.append(
                "[ia] Consola IA embebida abierta (OpenCode en WebView2).", "ok")
            return True
        except AIConsoleError as exc:
            self._console = None
            self.log_panel.append(f"[ia] {exc}", "error")
            return False

    def _on_console_closed(self) -> None:
        """Se invoca desde el hilo de pywebview al cerrar la consola IA."""
        self._console = None
        self.after(0, lambda: self.log_panel.append(
            "[ia] Consola IA cerrada.", "info"))

    def _on_close(self) -> None:
        if self._console is not None:
            try:
                self._console.close()
            except Exception:
                pass
        self._manager.stop_all()
        self.destroy()