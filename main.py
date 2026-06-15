"""SpeakIn."""
import sys
import ctypes

# Tell Windows we handle DPI ourselves so it does NOT scale/blur our window.
# Must be called BEFORE tkinter is imported or Tk() is created.
try:
    # Per-monitor v2 (Windows 10 1703+) — самый точный режим
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import tkinter as tk
from config import (WIN_W, WIN_H, finalize_font, SETTINGS,
                    load_settings, apply_theme, apply_bg_theme)
from app import SpeakInApp


def main():
    # Загружаем сохранённые настройки ДО создания UI
    load_settings()
    apply_theme(SETTINGS["theme"])
    apply_bg_theme(SETTINGS["bg_theme"])

    root = tk.Tk()
    root.withdraw()                  # hide immediately — no flash
    root.configure(bg="#0c0c0f")
    finalize_font(root)              # pick best font now that Tk exists

    # Получаем реальный DPI монитора и сообщаем его tkinter.
    # Без этого tkinter считает DPI=96 → шрифты выглядят размыто на 125-200%.
    try:
        dpi = ctypes.windll.user32.GetDpiForSystem()
        if dpi and dpi != 96:
            root.tk.call("tk", "scaling", dpi / 72.0)
    except Exception:
        pass

    # Устанавливаем иконку (в заголовок и таскбар)
    import os as _os
    _icon_path = _os.path.join(_os.path.dirname(__file__), "icon_new.ico")
    if not _os.path.exists(_icon_path):
        _icon_path = _os.path.join(_os.path.dirname(__file__), "icon.ico")
    if _os.path.exists(_icon_path):
        try:
            root.iconbitmap(_icon_path)
        except Exception:
            try:
                from PIL import Image, ImageTk
                _icon_img = Image.open(_icon_path).resize((32, 32), Image.LANCZOS)
                _icon_ph  = ImageTk.PhotoImage(_icon_img)
                root.iconphoto(True, _icon_ph)
            except Exception:
                pass

    # Предзагружаем модели в фоне — чтобы первое распознавание не тормозило
    from stt_backends import warm_up_whisper, warm_up_punctuator
    warm_up_whisper()       # Whisper: загружает нейросеть если выбран Whisper-бэкенд
    warm_up_punctuator()    # Пунктуатор: всегда нужен (Google + Whisper оба используют)

    app = SpeakInApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)

    root.resizable(False, False)
    root.update_idletasks()
    x = (root.winfo_screenwidth()  - WIN_W) // 2
    y = (root.winfo_screenheight() - WIN_H) // 2
    root.geometry(f"{WIN_W}x{WIN_H}+{x}+{y}")
    root.deiconify()                 # show fully-built window

    # pystray and keyboard lib can send SIGINT to the main thread on Windows.
    try:
        root.mainloop()
    except KeyboardInterrupt:
        app.on_close()


if __name__ == "__main__":
    main()
