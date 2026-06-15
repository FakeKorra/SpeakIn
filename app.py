"""Главный класс приложения — shell с боковым меню и роутингом страниц."""

import threading
import time
import tkinter as tk

# Lightweight imports only — heavy ones are deferred to background thread
from config import C, SETTINGS
import i18n

# Deferred (imported lazily or in background):
#   pyperclip, speech_recognition, tagger, tray_icon, hotkey_mgr, sounds, stt_backends


# Элементы бокового меню: (icon, i18n_key, page_id)
NAV = [
    ("🎙", "nav_record",   "home"),
    ("📋", "nav_history",  "history"),
    ("⚙",  "nav_settings", "settings"),
    ("❓", "nav_help",     "help"),
]


class SpeakInApp:

    def __init__(self, root: tk.Tk):
        self.root    = root
        self.root.title("SpeakIn")
        self.root.configure(bg=C["bg"])

        # ── Lazy imports (run in background to not block UI) ─────────────────
        # Import lightweight deps synchronously
        from widgets import apply_ttk_style
        from recorder import Recorder
        from history import History
        from pages import HomePage, HistoryPage, SettingsPage, HelpPage
        from overlay import MiniOverlay

        apply_ttk_style()
        i18n.set_lang(SETTINGS.get("ui_language", "Русский"))

        self._recorder   = Recorder()
        self.history     = History()
        self._current    = "home"
        self._anim_i     = 0
        self._rec_start  = None
        self._cancelled  = False
        self._overlay    = MiniOverlay(root)
        self._overlay.set_audio_source(lambda: self._recorder.audio_level)

        # Store page classes for _build
        self._PageClasses = (HomePage, HistoryPage, SettingsPage, HelpPage)

        self._build()
        # Применяем сохранённый язык интерфейса сразу после построения UI
        saved_lang = SETTINGS.get("ui_language", "Русский")
        if saved_lang != "Русский":
            i18n.set_lang(saved_lang)
            self.refresh_all_lang()
        self.show_page("home")
        self._anim_loop()

        # Heavy background init — doesn't block window appearance
        threading.Thread(target=self._bg_init, daemon=True).start()

    def _bg_init(self):
        """Load heavy modules and start services after UI is visible."""
        import hotkey_mgr as _hk
        from tray_icon import TrayIcon as _TrayIcon
        from stt_backends import warm_up_whisper as _wu
        import sounds as _sounds
        import pyperclip as _pc  # noqa: F401 — preload

        # Store refs on self so other methods can use them
        self._hotkey_mgr = _hk
        self._sounds     = _sounds

        # TrayIcon
        self._tray = _TrayIcon(
            show_cb=self._show_window,
            quit_cb=self._quit,
            accent=C.get("accent", "#7c6aef"),
        )
        self._tray.start()

        # Hotkey
        combo = SETTINGS.get("hotkey", "ctrl+shift+space")
        if combo:
            _hk.register(combo, lambda: self.root.after(0, self.toggle_recording))

        # Whisper warm-up
        _wu()

    # ══════════════════════════════════════════════════════════════════════════
    #  ПОСТРОЕНИЕ ОБОЛОЧКИ
    # ══════════════════════════════════════════════════════════════════════════
    def _build(self):
        outer = tk.Frame(self.root, bg=C["bg"])
        outer.pack(fill="both", expand=True)

        # Боковое меню
        self._sidebar = self._make_sidebar(outer)
        self._sidebar.pack(side="left", fill="y")

        # Граница — через highlightthickness (не создаёт отдельный виджет)
        self._sidebar.config(
            highlightthickness=1,
            highlightbackground=C["border"],
            highlightcolor=C["border"],
        )

        # Область страниц
        self._area = tk.Frame(outer, bg=C["bg"])
        self._area.pack(side="left", fill="both", expand=True)

        # Создаём все страницы
        HomePage, HistoryPage, SettingsPage, HelpPage = self._PageClasses
        self.pages = {
            "home":     HomePage(self._area, self),
            "history":  HistoryPage(self._area, self),
            "settings": SettingsPage(self._area, self),
            "help":     HelpPage(self._area, self),
        }

    def _make_sidebar(self, parent) -> tk.Frame:
        sb = tk.Frame(parent, bg=C["side"], width=68)
        sb.pack_propagate(False)

        # Отступ сверху (логотип убран)
        self._sidebar_spacer = tk.Frame(sb, bg=C["side"], height=16)
        self._sidebar_spacer.pack()

        # Навигация
        self._nav_frames = {}
        for icon, label, pid in NAV:
            wrap = tk.Frame(sb, bg=C["side"], cursor="hand2")
            wrap.pack(fill="x", pady=2)

            icon_lbl = tk.Label(wrap, text=icon, font=("Segoe UI", 14),
                                bg=C["side"], fg=C["side_icon"], pady=4)
            icon_lbl.pack()

            txt_lbl = tk.Label(wrap, text=i18n.t(label), font=("Segoe UI", 7),
                               bg=C["side"], fg=C["side_icon"])
            txt_lbl.pack(pady=(0, 4))

            self._nav_frames[pid] = (wrap, icon_lbl, txt_lbl)

            wrap.bind("<Button-1>", lambda e, p=pid: self.show_page(p))
            for w in (icon_lbl, txt_lbl):
                w.bind("<Button-1>", lambda e, p=pid: self.show_page(p))
                w.bind("<Enter>",    lambda e, ww=wrap, il=icon_lbl, tl=txt_lbl:
                           (ww.config(bg=C["side_item"]),
                            il.config(bg=C["side_item"], fg=C["text"]),
                            tl.config(bg=C["side_item"], fg=C["text"])))
                w.bind("<Leave>",    lambda e, p=pid, ww=wrap, il=icon_lbl, tl=txt_lbl:
                           self._nav_leave(p, ww, il, tl))
            wrap.bind("<Enter>",    lambda e, ww=wrap, il=icon_lbl, tl=txt_lbl:
                         (ww.config(bg=C["side_item"]),
                          il.config(bg=C["side_item"], fg=C["text"]),
                          tl.config(bg=C["side_item"], fg=C["text"])))
            wrap.bind("<Leave>",    lambda e, p=pid, ww=wrap, il=icon_lbl, tl=txt_lbl:
                         self._nav_leave(p, ww, il, tl))

        return sb

    def _nav_leave(self, pid, wrap, icon_lbl, txt_lbl):
        active = pid == self._current
        bg  = C["side_act"]  if active else C["side"]
        fg  = C["side_iact"] if active else C["side_icon"]
        wrap.config(bg=bg)
        icon_lbl.config(bg=bg, fg=fg)
        txt_lbl.config(bg=bg, fg=fg)

    def _highlight_nav(self, active_pid: str):
        for pid, (wrap, icon_lbl, txt_lbl) in self._nav_frames.items():
            if pid == active_pid:
                wrap.config(bg=C["side_act"])
                icon_lbl.config(bg=C["side_act"], fg=C["side_iact"])
                txt_lbl.config(bg=C["side_act"], fg=C["side_iact"])
            else:
                wrap.config(bg=C["side"])
                icon_lbl.config(bg=C["side"], fg=C["side_icon"])
                txt_lbl.config(bg=C["side"], fg=C["side_icon"])

    def _refresh_sidebar(self):
        self._sidebar.configure(
            bg=C["side"],
            highlightbackground=C["border"],
            highlightcolor=C["border"],
        )
        if hasattr(self, "_sidebar_spacer"):
            self._sidebar_spacer.configure(bg=C["side"])
        self._highlight_nav(self._current)

    def show_page(self, page_id: str):
        self._current = page_id
        for pid, frame in self.pages.items():
            frame.pack_forget()
        self.pages[page_id].pack(fill="both", expand=True)
        self._highlight_nav(page_id)
        if page_id == "history":
            self.pages["history"].refresh()

    def rebuild_pages(self):
        """Destroy and recreate all pages (needed after bg theme change)."""
        from widgets import _ALL_TOGGLES
        _ALL_TOGGLES.clear()
        for frame in self.pages.values():
            frame.destroy()
        # Update window and area backgrounds
        self.root.configure(bg=C["bg"])
        self._area.configure(bg=C["bg"])
        self._refresh_sidebar()
        HomePage, HistoryPage, SettingsPage, HelpPage = self._PageClasses
        self.pages = {
            "home":     HomePage(self._area, self),
            "history":  HistoryPage(self._area, self),
            "settings": SettingsPage(self._area, self),
            "help":     HelpPage(self._area, self),
        }
        self.show_page(self._current)

    # ══════════════════════════════════════════════════════════════════════════
    #  ЗАПИСЬ (TOGGLE)
    # ══════════════════════════════════════════════════════════════════════════
    def _register_hotkey(self):
        pass  # hotkey registered in _bg_init after import

    def toggle_recording(self):
        if self._recorder.is_recording:
            self._stop()
        else:
            self._start()

    def _start(self):
        # Capture the window that currently has focus BEFORE overlay appears
        self._cancelled = False
        self._overlay.capture_target()
        self._rec_start = time.monotonic()
        self._recorder.start()
        home = self.pages["home"]
        home.set_rec_state(recording=True)
        home.set_status("recording")
        self._overlay.show_recording()
        import sounds; sounds.play_start()

    def _stop(self):
        home = self.pages["home"]
        home.set_rec_disabled(True)      # shows cancel button
        home.set_status("recognizing")
        self._overlay.show_recognizing()
        threading.Thread(target=self._transcribe, daemon=True).start()

    def cancel_recording(self):
        """Cancel current recording or recognition — no text produced."""
        if self._recorder.is_recording:
            self._recorder.cancel()
        self._cancelled = True
        import sounds; sounds.play_cancel()
        home = self.pages["home"]
        home.set_rec_disabled(False)
        home.set_rec_state(recording=False)
        home.set_status("ready")
        self._overlay.close()

    def _transcribe(self):
        try:
            audio = self._recorder.stop()
            if self._cancelled:
                return
            if audio is None:
                if not self._cancelled:
                    self.root.after(0, lambda: self._finish_err(i18n.t("err_no_audio")))
                return

            # If Whisper model is still loading, show a clear status
            from stt_backends import get_backend
            backend = get_backend()
            if backend.name == "whisper" and getattr(backend, 'is_loading', False):
                self.root.after(0, lambda: self.pages["home"].set_status(
                    "recognizing", f"⏳ {i18n.t('status_loading_model')}"))

            lang = self.pages["home"].get_lang_code()
            text = self._recorder.transcribe(audio, lang)
            if self._cancelled:
                return
            self.root.after(0, lambda: self._finish_ok(text, lang))
        except Exception as e:
            if not self._cancelled:
                import speech_recognition as _sr
                if isinstance(e, _sr.UnknownValueError):
                    self.root.after(0, lambda: self._finish_err(i18n.t("err_no_speech")))
                elif isinstance(e, _sr.RequestError):
                    self.root.after(0, lambda: self._finish_err(i18n.t("err_no_internet")))
                else:
                    # Show full error message — especially important for OpenAI errors
                    # (wrong key, no balance, no internet, etc.) — shown in UI dialog
                    msg = str(e)
                    self.root.after(0, lambda m=msg: self._finish_err_detailed(m))

    def _finish_ok(self, text: str, lang: str):
        import datetime as _dt
        home = self.pages["home"]
        home.set_rec_disabled(False)
        home.set_rec_state(recording=False)

        # Extract voice tags BEFORE inserting text
        duration = (time.monotonic() - self._rec_start) if self._rec_start else None
        from tagger import extract_voice_tags, auto_tags
        clean_text, vtags = extract_voice_tags(text)
        atags = auto_tags(clean_text) if SETTINGS.get("auto_tag", True) else []

        home.insert_text(clean_text)
        # Store metadata on the page for use in _export
        home.last_meta = {
            "recorded_at": _dt.datetime.now(),
            "duration_sec": duration,
            "voice_tags": vtags,
            "auto_tags": atags,
            "lang": lang,
        }

        import sounds; sounds.play_done()

        if SETTINGS["auto_copy"]:
            import pyperclip; pyperclip.copy(home.get_text())
            home.set_status("ready", f"✅  {i18n.t('status_done_copied')}  ({len(clean_text.split())} {i18n.t('stats_words')})")
        else:
            home.set_status("ready", f"✅  {i18n.t('status_done')}  ({len(clean_text.split())} {i18n.t('stats_words')})")

        self.history.add(clean_text, lang)
        home.bump_counter()
        auto_paste = SETTINGS.get("auto_paste", False)
        self._overlay.show_done(clean_text, auto_paste=auto_paste)

        if SETTINGS["continuous_mode"]:
            self.root.after(300, self._start)

    def _finish_err(self, msg: str):
        home = self.pages["home"]
        home.set_rec_disabled(False)
        home.set_rec_state(recording=False)
        home.set_status("error", f"✕  {msg}")
        self._overlay.show_error(msg)

    def _finish_err_detailed(self, msg: str):
        """Show a detailed error — e.g. OpenAI key issues — in a popup dialog."""
        home = self.pages["home"]
        home.set_rec_disabled(False)
        home.set_rec_state(recording=False)
        # Short version in status bar (first line only)
        short = msg.split("\n")[0][:80]
        home.set_status("error", f"✕  {short}")
        self._overlay.show_error(short)
        # Full message in a dialog so user knows exactly what to do
        import tkinter.messagebox as _mb
        import i18n as _i18n
        _mb.showerror(_i18n.t("err_dialog_title"), msg, parent=self.root)

    # ══════════════════════════════════════════════════════════════════════════
    #  АНИМАЦИЯ
    # ══════════════════════════════════════════════════════════════════════════
    def _anim_loop(self):
        if self._recorder.is_recording:
            base = i18n.t("status_recording")
            dots = [f"⬤  {base} ·", f"⬤  {base} ··", f"⬤  {base} ···"]
            self.pages["home"].statusbar.set("recording", dots[self._anim_i % 3])
            self._anim_i += 1
        self.root.after(500, self._anim_loop)

    def refresh_all_lang(self):
        """Update all page text and sidebar labels after language change."""
        for pid, page in self.pages.items():
            if hasattr(page, "refresh_lang"):
                page.refresh_lang()
        nav_keys = {
            "home":     "nav_record",
            "history":  "nav_history",
            "settings": "nav_settings",
            "help":     "nav_help",
        }
        for pid, (wrap, icon_lbl, txt_lbl) in self._nav_frames.items():
            txt_lbl.config(text=i18n.t(nav_keys[pid]))

    def on_close(self):
        """Вызывается при нажатии X — сворачивает в трей."""
        self.root.withdraw()

    def _show_window(self):
        self.root.after(0, self._do_show_window)

    def _do_show_window(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def _quit(self):
        self.root.after(0, self._do_quit)

    def _do_quit(self):
        try:
            import hotkey_mgr; hotkey_mgr.unregister_all()
        except Exception:
            pass
        try:
            self._recorder.close()
        except Exception:
            pass
        try:
            self._overlay.destroy()
        except Exception:
            pass
        try:
            self._tray.stop()
        except Exception:
            pass
        self.root.destroy()
