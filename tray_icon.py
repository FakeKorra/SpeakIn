"""Системный трей для SpeakIn (Windows, pystray)."""

import threading
from PIL import Image, ImageDraw


def _make_icon(color: str = "#7c6aef", size: int = 64) -> Image.Image:
    """Рисует круглый значок с микрофоном."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Фон — круг
    d.ellipse([0, 0, size - 1, size - 1], fill=color)
    # Тело микрофона
    mx = size // 2
    body_w, body_h = size // 6, size // 3
    bx0 = mx - body_w
    bx1 = mx + body_w
    by0 = size // 5
    by1 = by0 + body_h
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=body_w, fill="white")
    # Дуга подставки
    arc_pad = size // 6
    arc_y0  = by0 + body_h // 2
    arc_y1  = arc_y0 + body_h // 2 + 2
    d.arc([arc_pad, arc_y0, size - arc_pad, arc_y1],
          start=0, end=180, fill="white", width=max(2, size // 20))
    # Стойка
    stem_x = mx
    stem_y0 = arc_y1 - 1
    stem_y1 = by1 + size // 6
    d.line([stem_x, stem_y0, stem_x, stem_y1],
           fill="white", width=max(2, size // 20))
    # Основание
    base_w = size // 5
    d.line([stem_x - base_w, stem_y1, stem_x + base_w, stem_y1],
           fill="white", width=max(2, size // 20))
    return img


class TrayIcon:
    """
    Управляет значком в системном трее.

    Использование:
        tray = TrayIcon(show_cb=app.show_window, quit_cb=app.quit)
        tray.start()          # запустить в фоне
        ...
        tray.stop()           # остановить перед выходом
    """

    def __init__(self, show_cb, quit_cb, accent: str = "#7c6aef"):
        self._show_cb  = show_cb
        self._quit_cb  = quit_cb
        self._accent   = accent
        self._icon     = None
        self._thread   = None

    def start(self):
        try:
            import pystray
        except ImportError:
            print("[tray] pystray не установлен — трей недоступен")
            return

        icon_img = _make_icon(self._accent)

        import i18n as _i18n
        menu = pystray.Menu(
            pystray.MenuItem(_i18n.t("tray_show"), self._on_show, default=True),
            pystray.MenuItem(_i18n.t("tray_quit"), self._on_quit),
        )
        self._icon = pystray.Icon("SpeakIn", icon_img, "SpeakIn", menu)
        self._thread = threading.Thread(target=self._icon.run, daemon=True)
        self._thread.start()

    def stop(self):
        if self._icon:
            try:
                self._icon.stop()
            except Exception:
                pass

    def update_color(self, accent: str):
        """Перерисовать иконку с новым цветом акцента."""
        self._accent = accent
        if self._icon:
            try:
                self._icon.icon = _make_icon(accent)
            except Exception:
                pass

    # ── обработчики меню ──────────────────────────────────────────────────────
    def _on_show(self, icon, item):
        self._show_cb()

    def _on_quit(self, icon, item):
        self._quit_cb()
