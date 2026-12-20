"""Janelas nativas (pywebview + WebView2) com a barra de título do Windows 11 na cor do app."""
from __future__ import annotations

import ctypes
import threading

from . import paths

TITLES = {"gerador": "Thumbnail AI", "studio": "Estúdio de treino · Thumbnail AI"}
SIZES = {"gerador": (1280, 820), "studio": (1240, 820)}
BG = "#1A1917"


def _colorref(hex_color: str) -> int:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return r | (g << 8) | (b << 16)


def _hwnd(window, title: str) -> int:
    try:
        return int(window.native.Handle.ToInt64())
    except Exception:
        pass
    try:
        return ctypes.windll.user32.FindWindowW(None, title) or 0
    except Exception:
        return 0


def style_titlebar(window, title: str) -> None:
    """Barra de título escura e na cor do fundo (Windows 11). Falha em silêncio em versões antigas."""
    hwnd = _hwnd(window, title)
    if not hwnd:
        return
    try:
        dwm = ctypes.windll.dwmapi
        one = ctypes.c_int(1)
        dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(one), 4)          # modo escuro
        for attr, color in ((35, BG), (34, "#2E2C28"), (36, "#B5B2A9")):  # legenda, borda, texto
            c = ctypes.c_int(_colorref(color))
            dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(c), 4)
    except Exception:
        pass


def _focus(window, title: str) -> None:
    try:
        window.restore()
        window.show()
    except Exception:
        pass
    hwnd = _hwnd(window, title)
    if hwnd:
        try:
            ctypes.windll.user32.SetForegroundWindow(hwnd)
        except Exception:
            pass


class WindowManager:
    def __init__(self, srv) -> None:
        self.srv = srv
        self.wins: dict = {}
        self._lock = threading.Lock()

    def open(self, app: str) -> None:
        import webview

        with self._lock:
            existing = self.wins.get(app)
            if existing is not None:
                _focus(existing, TITLES[app])
                return
            w, h = SIZES[app]
            win = webview.create_window(TITLES[app], self.srv.url(app), width=w, height=h, min_size=(960, 640),
                                        background_color=BG, text_select=True)
            self.wins[app] = win

        def on_closed():
            with self._lock:
                self.wins.pop(app, None)

        win.events.closed += on_closed
        win.events.shown += lambda: style_titlebar(win, TITLES[app])

    # ---- diálogos nativos (chamados pela API, fora da thread da interface) ----
    def _any(self):
        with self._lock:
            return self.wins.get("gerador") or next(iter(self.wins.values()), None)

    @staticmethod
    def _first(res):
        if not res:
            return None
        return res if isinstance(res, str) else res[0]

    def save_file(self, filename: str, directory: str) -> str | None:
        import webview

        win = self._any()
        if not win:
            return None
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "png"
        types = (f"{ext.upper()} image (*.{ext})", "All files (*.*)")
        return self._first(win.create_file_dialog(webview.FileDialog.SAVE, directory=directory, save_filename=filename, file_types=types))

    def pick_folder(self, directory: str) -> str | None:
        import webview

        win = self._any()
        if not win:
            return None
        return self._first(win.create_file_dialog(webview.FileDialog.FOLDER, directory=directory))


def run(ctx, srv, app: str, debug: bool = False) -> None:
    import webview

    wm = WindowManager(srv)
    ctx.open_window = wm.open
    ctx.dialogs = wm
    wm.open(app)
    webview.start(gui="edgechromium", debug=debug, private_mode=False, storage_path=str(paths.sub("webview")))
