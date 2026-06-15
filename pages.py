"""Страницы приложения SpeakIn."""

import datetime, os, threading, urllib.parse, urllib.request, json
import tkinter as tk
from tkinter import filedialog
import pyperclip

from config import (C, SETTINGS, WIN_W, THEMES, BG_THEMES, UI_LANGUAGES,
                    apply_theme, apply_bg_theme, UI_FONT,
                    autostart_enabled, set_autostart,
                    get_today_count, increment_today_count,
                    save_settings)
from languages import get_names, get_code, LANGUAGES
from widgets import (FlatBtn, RoundedBtn, PillBtn, Toggle, SearchCombo, SliderBar,
                     make_scrollable, hsep, redraw_all_toggles)
import i18n
try:
    from PIL import Image as _PIL_Image, ImageDraw as _PIL_DrawMod, ImageTk as _PilTk
    _PIL_Draw = _PIL_DrawMod.Draw
    _PIL_LANCZOS = _PIL_Image.LANCZOS
    _PIL = True
except ImportError:
    _PIL = False
    _PIL_Image = _PIL_Draw = _PIL_DrawMod = _PilTk = None
    _PIL_LANCZOS = None

# Mapping: Russian theme names → i18n keys
_ACCENT_I18N = {
    "Синяя": "theme_blue", "Фиолетовая": "theme_violet", "Розовая": "theme_pink",
    "Красная": "theme_red", "Жёлтая": "theme_yellow", "Бирюзовая": "theme_teal",
}
_BG_I18N = {"Чёрная": "bg_black", "Серая": "bg_gray", "Светлая": "bg_light"}

def _hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

def _make_circle_img(color_hex, size=36, bg_hex=None, ring_hex=None, ring_w=3):
    """PIL: чёткий круг с опциональным кольцом. Возвращает PhotoImage."""
    S = 4  # supersampling
    SZ = size * S
    img = _PIL_Image.new("RGBA", (SZ, SZ), (0, 0, 0, 0))
    draw = _PIL_Draw(img)
    r, g, b = _hex_to_rgb(color_hex)
    if ring_hex:
        rr, rg, rb = _hex_to_rgb(ring_hex)
        draw.ellipse([0, 0, SZ-1, SZ-1], fill=(rr, rg, rb, 255))
        pad = ring_w * S
        draw.ellipse([pad, pad, SZ-1-pad, SZ-1-pad], fill=(r, g, b, 255))
    else:
        draw.ellipse([0, 0, SZ-1, SZ-1], fill=(r, g, b, 255))
    small = img.resize((size, size), _PIL_LANCZOS)
    bg_rgb = _hex_to_rgb(bg_hex) if bg_hex else (0, 0, 0)
    bg_img = _PIL_Image.new("RGB", (size, size), bg_rgb)
    bg_img.paste(small, mask=small.split()[3])
    return _PilTk.PhotoImage(bg_img)

def _make_arrow_img(open_: bool, color_hex, bg_hex, size=18):
    """PIL: чёткая стрелка (supersampled). Возвращает PhotoImage."""
    S = 4
    W = H = size * S
    img = _PIL_Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = _PIL_Draw(img)
    pad = 4 * S
    if open_:
        pts = [pad, H-pad, W-pad, H-pad, W//2, pad]
    else:
        pts = [pad, pad, W-pad, pad, W//2, H-pad]
    r, g, b = _hex_to_rgb(color_hex)
    draw.polygon(pts, fill=(r, g, b, 255))
    small = img.resize((size, size), _PIL_LANCZOS)
    bg_rgb = _hex_to_rgb(bg_hex)
    bg_img = _PIL_Image.new("RGB", (size, size), bg_rgb)
    bg_img.paste(small, mask=small.split()[3])
    return _PilTk.PhotoImage(bg_img)




# Target languages for translation (display name → ISO 639-1 code)
TRANSLATE_LANGS = [
    "English", "Русский", "Deutsch", "Français", "Español",
    "Italiano", "Português", "Polski", "Türkçe", "Українська",
    "中文", "日本語", "한국어", "العربية",
]
_TRANSLATE_CODES = {
    "English": "en", "Русский": "ru", "Deutsch": "de",
    "Français": "fr", "Español": "es", "Italiano": "it",
    "Português": "pt", "Polski": "pl", "Türkçe": "tr",
    "Українська": "uk", "中文": "zh", "日本語": "ja",
    "한국어": "ko", "العربية": "ar",
}

SIDE_W  = 70
PAD     = 12
BTN_H   = 36
BTN_GAP = 6


def _content_w():
    return WIN_W - SIDE_W - 1 - PAD * 2


# ══════════════════════════════════════════════════════════════════════════════
#  СТАТУС-БАР
# ══════════════════════════════════════════════════════════════════════════════
class StatusBar:
    """Inline status — lives inside the lang_row, not a separate bar."""
    def __init__(self, lang_row, bg):
        self._bg = bg
        self._dot = tk.Label(lang_row, text="●", font=(UI_FONT, 9),
                             fg="#38a169", bg=bg)
        self._dot.pack(side="right", padx=(4, 0))
        self._lbl = tk.Label(lang_row, text=i18n.t("status_ready"),
                             font=(UI_FONT, 9), fg=C["text2"], bg=bg)
        self._lbl.pack(side="right")
        self._stats = tk.Label(lang_row, text="",
                               font=(UI_FONT, 8), fg=C["text3"], bg=bg)
        self._stats.pack(side="right", padx=(0, 12))

    def set(self, state, extra=""):
        colors = {"ready": "#38a169", "recording": "#e53e3e",
                  "recognizing": "#d69e2e", "error": "#e53e3e"}
        keys   = {"ready": "status_ready", "recording": "status_recording",
                  "recognizing": "status_recognizing", "error": "status_error"}
        col  = colors.get(state, "#38a169")
        text = extra if extra else i18n.t(keys.get(state, "status_ready"))
        self._dot.config(fg=col)
        self._lbl.config(text=text,
                         fg=C["text"] if state != "ready" else C["text2"])

    def set_stats(self, text):
        self._stats.config(text=text)


# ══════════════════════════════════════════════════════════════════════════════
#  ГЛАВНАЯ
# ══════════════════════════════════════════════════════════════════════════════
class HomePage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        self._app = app
        self._ph_on = True
        self._ph_text = i18n.t("placeholder")
        self._util_btns: list[RoundedBtn] = []
        self.last_meta = None   # set by app._finish_ok
        self._build()

    def _build(self):
        # ── Строка 1: язык записи + статус-бар ──────────────────────────────────
        row0_card = tk.Frame(self, bg=C["bg"])
        row0_card.pack(fill="x", padx=PAD, pady=(10, 0))
        row0_card.columnconfigure(2, weight=1)

        self._lang_lbl = tk.Label(row0_card, text=i18n.t("lang_label"),
                                   font=(UI_FONT, 9), fg=C["text2"], bg=C["bg"],
                                   anchor="w", width=9)
        self._lang_lbl.grid(row=0, column=0, sticky="w")
        self._lang_var = tk.StringVar(value="Русский")
        _lang_combo = SearchCombo(row0_card, get_names(), self._lang_var, width=18, readonly=True)
        _lang_combo.grid(row=0, column=1, sticky="w", padx=(8, 0))

        lang_row = tk.Frame(row0_card, bg=C["bg"])
        lang_row.grid(row=0, column=2, sticky="e", padx=(8, 0))
        self.statusbar = StatusBar(lang_row, bg=C["bg"])

        # ── Строка 2: язык перевода + кнопка + счётчик ───────────────────────
        row1_card = tk.Frame(self, bg=C["bg"])
        row1_card.pack(fill="x", padx=PAD, pady=(6, 4))
        row1_card.columnconfigure(2, weight=1)

        self._tr_lbl = tk.Label(row1_card, text=i18n.t("translate_to"),
                                font=(UI_FONT, 9), fg=C["text2"], bg=C["bg"],
                                anchor="w", width=9)
        self._tr_lbl.grid(row=0, column=0, sticky="w")
        self._tr_lang_var = tk.StringVar(value="English")
        SearchCombo(row1_card, TRANSLATE_LANGS, self._tr_lang_var, width=18, readonly=True
                    ).grid(row=0, column=1, sticky="w", padx=(8, 8))

        tr_right = tk.Frame(row1_card, bg=C["bg"])
        tr_right.grid(row=0, column=2, sticky="e", padx=(8, 0))
        self._tr_btn = RoundedBtn(
            tr_right, i18n.t("btn_translate"), self._translate,
            bg=C["accent"], hover_bg=C["accent_h"],
            fg="#ffffff", radius=10, bw=90, bh=24,
            font=(UI_FONT, 9)
        )
        self._tr_btn.pack(side="left")
        self._counter_lbl = tk.Label(tr_right, text="",
                                     font=(UI_FONT, 9), fg=C["text3"], bg=C["bg"])
        self._counter_lbl.pack(side="left", padx=(12, 0))
        self._refresh_counter()

        # Кнопки — side="bottom" (пакуем ДО редактора)
        btn_zone = tk.Frame(self, bg=C["bg"])
        btn_zone.pack(fill="x", side="bottom", padx=PAD, pady=(6, 10))

        cw   = _content_w()
        half = (cw - BTN_GAP) // 2

        row1 = tk.Frame(btn_zone, bg=C["bg"])
        row1.pack(fill="x", pady=(0, BTN_GAP))

        self._rec_btn = RoundedBtn(
            row1, i18n.t("btn_record"), self._app.toggle_recording,
            bg=C["accent"], hover_bg=C["accent_h"],
            radius=14, bw=half, bh=BTN_H,
            font=(UI_FONT, 10, "bold")
        )
        self._rec_btn.pack(side="left")
        tk.Frame(row1, bg=C["bg"], width=BTN_GAP).pack(side="left")
        self._copy_btn = RoundedBtn(
            row1, i18n.t("btn_copy"), self._copy,
            bg=C["accent"], hover_bg=C["accent_h"],
            radius=14, bw=half, bh=BTN_H,
            font=(UI_FONT, 10, "bold")
        )
        self._copy_btn.pack(side="left")

        row2 = tk.Frame(btn_zone, bg=C["bg"])
        row2.pack(fill="x")
        util_w = (cw - 2 * BTN_GAP) // 3
        self._util_btns = []
        # btn_defs: index 0 = undo/cancel (dual-role), 1 = clear, 2 = save
        btn_defs = [("btn_undo", self._undo),
                    ("btn_clear", self._clear),
                    ("btn_save", self._export)]
        for i, (key, cmd) in enumerate(btn_defs):
            is_last = (i == len(btn_defs) - 1)
            b = RoundedBtn(row2, i18n.t(key), cmd,
                           bg=C["accent"], hover_bg=C["accent_h"],
                           fg="#ffffff", radius=12,
                           bw=util_w, bh=30,
                           font=(UI_FONT, 9, "bold"))
            b.pack(side="left", padx=(0, 0 if is_last else BTN_GAP))
            self._util_btns.append(b)
        # Keep reference to undo button for dual-role (undo ↔ cancel recording)
        self._undo_btn = self._util_btns[0]

        cont_f = tk.Frame(row2, bg=C["bg"])
        cont_f.pack(side="right")
        self._cont_lbl = tk.Label(cont_f, text=i18n.t("btn_continuous"),
                                   font=(UI_FONT, 8), fg=C["text3"], bg=C["bg"])
        self._cont_lbl.pack(side="left", padx=(0, 4))
        self._cont_var = tk.BooleanVar(value=SETTINGS["continuous_mode"])
        self._cont_var.trace_add("write",
            lambda *a: SETTINGS.update({"continuous_mode": self._cont_var.get()}))
        Toggle(cont_f, variable=self._cont_var, bg=C["bg"]).pack(side="left")

        # Редактор
        ed_outer = tk.Frame(self, bg=C["border"])
        ed_outer.pack(fill="both", expand=True, padx=PAD)

        self._txt = tk.Text(
            ed_outer,
            font=(UI_FONT, SETTINGS["font_size"]),
            bg=C["bg2"], fg=C["ph"],
            insertbackground=C["text"],
            selectbackground=C["sel"],
            selectforeground=C["text"],
            relief="flat", bd=0, wrap="word",
            padx=12, pady=10, undo=True, maxundo=100,
        )
        sb_txt = tk.Scrollbar(ed_outer, command=self._txt.yview,
                              bg=C["scroll"], troughcolor=C["bg2"])
        self._txt.configure(yscrollcommand=sb_txt.set)
        sb_txt.pack(side="right", fill="y")
        self._txt.pack(fill="both", expand=True, padx=1, pady=1)
        self._txt.insert("1.0", self._ph_text)
        # Пока плейсхолдер — виджет disabled: курсор не ставится, текст не выделяется
        self._txt.config(state="disabled", cursor="arrow")
        self._txt.bind("<Button-1>",   self._ph_click)
        self._txt.bind("<FocusOut>",   self._ph_restore)
        self._txt.bind("<KeyRelease>", lambda e: self._upd_stats())

    def refresh_lang(self):
        """Обновляет все подписи на текущем языке интерфейса."""
        self._ph_text = i18n.t("placeholder")
        self._lang_lbl.config(text=i18n.t("lang_label"))
        self._rec_btn.set_text(i18n.t("btn_record"))
        self._copy_btn.set_text(i18n.t("btn_copy"))
        keys = ["btn_undo", "btn_clear", "btn_save"]
        for b, key in zip(self._util_btns, keys):
            b.set_text(i18n.t(key))
        self._cont_lbl.config(text=i18n.t("btn_continuous"))
        self._tr_lbl.config(text=i18n.t("translate_to"))
        self._tr_btn.set_text(i18n.t("btn_translate"))
        self._refresh_counter()
        self.statusbar.set("ready")
        if self._ph_on:
            self._txt.config(state="normal")
            self._txt.delete("1.0", "end")
            self._txt.insert("1.0", self._ph_text)
            self._txt.config(state="disabled", cursor="arrow")

    def refresh_theme(self):
        self._rec_btn.set_colors(C["accent"], C["accent_h"])
        self._tr_btn.set_colors(C["accent"], C["accent_h"])
        self._copy_btn.set_colors(C["accent"], C["accent_h"])
        for b in self._util_btns:
            b.set_colors(C["accent"], C["accent_h"])

    def _ph_click(self, _=None):
        """Клик по области с плейсхолдером — активируем редактор."""
        if self._ph_on:
            self._ph_clear()
        self._txt.focus_set()

    def _ph_clear(self, _=None):
        if self._ph_on:
            self._txt.config(state="normal", cursor="xterm")
            self._txt.delete("1.0", "end")
            self._txt.config(fg=C["text"])
            self._ph_on = False

    def _ph_restore(self, _=None):
        if getattr(self._app, "_recorder", None) and self._app._recorder.is_recording:
            return  # не показывать плейсхолдер во время записи
        if not self._txt.get("1.0", "end-1c").strip():
            self._txt.config(state="normal")
            self._txt.delete("1.0", "end")
            self._txt.insert("1.0", self._ph_text)
            self._txt.config(fg=C["text3"], state="disabled", cursor="arrow")
            self._ph_on = True
            self.statusbar.set_stats("")

    def get_text(self):
        return "" if self._ph_on else self._txt.get("1.0", "end-1c").strip()

    def insert_text(self, text):
        self._ph_clear()
        cur = self._txt.get("1.0", "end-1c")
        self._txt.insert("end", (" " if cur and not cur.endswith("\n") else "") + text)
        self._txt.see("end")
        self._upd_stats()

    def _upd_stats(self):
        t = self.get_text()
        if t:
            w_lbl = i18n.t("stats_words")
            c_lbl = i18n.t("stats_chars")
            self.statusbar.set_stats(f"{len(t.split())} {w_lbl} · {len(t)} {c_lbl}")
        else:
            self.statusbar.set_stats("")

    def set_status(self, state, extra=""):
        self.statusbar.set(state, extra)

    def set_rec_state(self, recording):
        if recording:
            self._rec_btn.set_text(i18n.t("btn_stop"))
            self._rec_btn.set_colors(C["accent"], C["accent_h"])
            # Undo button becomes Cancel recording
            self._undo_btn.set_text(i18n.t("btn_cancel"))
            self._undo_btn.set_colors(C["accent"], C["accent_h"])
            self._undo_btn.set_command(self._app.cancel_recording)
        else:
            self._rec_btn.set_text(i18n.t("btn_record"))
            self._rec_btn.set_colors(C["accent"], C["accent_h"])
            # Restore undo button
            self._undo_btn.set_text(i18n.t("btn_undo"))
            self._undo_btn.set_colors(C["accent"], C["accent_h"])
            self._undo_btn.set_command(self._undo)

    def set_rec_disabled(self, val):
        if val:
            # Recognizing: rec_btn disabled, undo btn stays as Cancel
            self._rec_btn.set_text(i18n.t("btn_recognizing"))
            self._rec_btn.disable()
            self._undo_btn.set_text(i18n.t("btn_cancel"))
            self._undo_btn.set_colors(C["accent"], "#c53030")
            self._undo_btn.set_command(self._app.cancel_recording)
        else:
            self._rec_btn.enable()
            self._rec_btn.set_colors(C["accent"], C["accent_h"])

    def get_lang_code(self):
        return get_code(self._lang_var.get())

    def _copy(self):
        t = self.get_text()
        if not t:
            self.statusbar.set("error", i18n.t("status_nothing_copy")); return
        pyperclip.copy(t)
        self.statusbar.set("ready", f"{i18n.t('status_copied')} · {len(t.split())} w")

    def _undo(self):
        try: self._txt.edit_undo(); self._upd_stats()
        except tk.TclError: self.statusbar.set("ready", i18n.t("status_nothing_undo"))

    def _clear(self):
        self._txt.delete("1.0", "end")
        self._ph_restore()
        self.statusbar.set("ready")

    def _export(self):
        from tagger import format_metadata
        t = self.get_text()
        if not t:
            self.statusbar.set("error", i18n.t("status_nothing_save")); return
        ts   = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text", "*.txt"), ("All", "*.*")],
            initialfile=f"voice_{ts}.txt",
        )
        if path:
            content = t
            if SETTINGS.get("add_metadata", False) and self.last_meta:
                m = self.last_meta
                meta_block = format_metadata(
                    recorded_at=m["recorded_at"],
                    duration_sec=m.get("duration_sec"),
                    voice_tags=m.get("voice_tags", []),
                    auto_tags_list=m.get("auto_tags", []),
                    lang=m.get("lang", ""),
                )
                content = content + "\n\n" + meta_block
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            self.statusbar.set("ready", f"{i18n.t('status_saved')} {os.path.basename(path)}")

    def _refresh_counter(self):
        n = get_today_count()
        if n > 0:
            self._counter_lbl.config(text=f"{i18n.t('today_count')} {n}")
        else:
            self._counter_lbl.config(text="")

    def bump_counter(self):
        """Call after a successful recording to increment today's counter."""
        increment_today_count()
        self._refresh_counter()

    def _translate(self):
        text = self.get_text()
        if not text:
            return
        tgt_name = self._tr_lang_var.get()
        tgt_code = _TRANSLATE_CODES.get(tgt_name, "en")
        # Detect source from recording language code (e.g. "ru-RU" → "ru")
        rec_lang = get_code(self._lang_var.get()) if self._lang_var.get() else "auto"
        src_code = rec_lang.split("-")[0] if rec_lang and rec_lang != "auto" else "auto"
        if src_code == tgt_code:
            return
        self.statusbar.set("recognizing", i18n.t("translating"))
        threading.Thread(target=self._do_translate,
                         args=(text, src_code, tgt_code), daemon=True).start()

    def _do_translate(self, text, src, tgt):
        try:
            q = urllib.parse.quote(text[:500])  # MyMemory free limit
            url = f"https://api.mymemory.translated.net/get?q={q}&langpair={src}|{tgt}"
            with urllib.request.urlopen(url, timeout=10) as r:
                data = json.loads(r.read().decode())
            translated = data["responseData"]["translatedText"]
            self.after(0, lambda t=translated: self._apply_translation(t))
        except Exception as e:
            self.after(0, lambda: self.statusbar.set("error", i18n.t("translate_error")))
            print(f"[translate] {e}")

    def _apply_translation(self, translated):
        self._txt.config(state="normal", fg=C["text"])
        self._txt.delete("1.0", "end")
        self._txt.insert("1.0", translated)
        self._ph_on = False
        self.statusbar.set("ready")
        self._upd_stats()


# ══════════════════════════════════════════════════════════════════════════════
#  ИСТОРИЯ
# ══════════════════════════════════════════════════════════════════════════════
class HistoryPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        self._app = app
        self._build()

    def _build(self):
        # Table block with border — title + count in one header row
        outer = tk.Frame(self, bg=C["border"])
        outer.pack(fill="both", expand=True, padx=14, pady=10)
        inner_bg = tk.Frame(outer, bg=C["bg2"])
        inner_bg.pack(fill="both", expand=True, padx=1, pady=1)

        # Header row: title | [export][clear] | count
        hdr = tk.Frame(inner_bg, bg=C["bg3"], height=36)
        hdr.pack(fill="x"); hdr.pack_propagate(False)
        self._title_lbl = tk.Label(hdr, text=i18n.t("history_title"),
                                    font=(UI_FONT, 9, "bold"),
                                    fg=C["text"], bg=C["bg3"])
        self._title_lbl.pack(side="left", padx=12)

        self._count_lbl = tk.Label(hdr, text=i18n.t("history_no_entries"),
                                    font=(UI_FONT, 8), fg=C["text3"], bg=C["bg3"])
        self._count_lbl.pack(side="right", padx=12)

        btn_r = tk.Frame(hdr, bg=C["bg3"])
        btn_r.pack(side="right", padx=4)
        self._clr_btn = FlatBtn(btn_r, i18n.t("history_clear_all"), self._clear_all,
                                 bg=C["bg4"], hover_bg=C["accent"],
                                 fg=C["text2"], padx=6, pady=2, font=(UI_FONT, 8))
        self._clr_btn.pack(side="right", padx=(2, 0))
        self._exp_btn = FlatBtn(btn_r, i18n.t("history_export"), self._export_all,
                                 bg=C["bg4"], hover_bg=C["accent"],
                                 fg=C["text2"], padx=6, pady=2, font=(UI_FONT, 8))
        self._exp_btn.pack(side="right", padx=(0, 2))

        # Search bar — icon + entry with focus border
        self._search_ph_on = True          # set BEFORE trace fires
        self._search_var = tk.StringVar()

        search_wrap = tk.Frame(inner_bg, bg=C["border"], bd=0)
        search_wrap.pack(fill="x", padx=10, pady=(8, 0))
        self._search_border = search_wrap

        search_inner = tk.Frame(search_wrap, bg=C["bg3"])
        search_inner.pack(fill="both", expand=True, padx=1, pady=1)

        icon_lbl = tk.Label(search_inner, text="⌕", font=(UI_FONT, 11),
                            fg=C["text3"], bg=C["bg3"], cursor="xterm")
        icon_lbl.pack(side="left", padx=(8, 2))

        self._search_entry = tk.Entry(
            search_inner,
            textvariable=self._search_var,
            font=(UI_FONT, 9), bg=C["bg3"], fg=C["text3"],
            insertbackground=C["text"], relief="flat", bd=0,
            highlightthickness=0,
        )
        self._search_entry.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))
        self._search_entry.insert(0, i18n.t("history_search_ph"))

        def _focus_icon(_=None): self._search_focus_in()
        icon_lbl.bind("<Button-1>", lambda _: self._search_entry.focus_set())

        self._search_entry.bind("<FocusIn>",  self._search_focus_in)
        self._search_entry.bind("<FocusOut>", self._search_focus_out)
        self._search_var.trace_add("write", lambda *_: self._apply_filter())

        tk.Frame(inner_bg, bg=C["border"], height=1).pack(fill="x", pady=(8, 0))
        self._canvas, self._inner = make_scrollable(inner_bg, bg=C["bg2"])

    def _search_focus_in(self, _=None):
        self._search_border.config(bg=C["accent"])
        if self._search_ph_on:
            self._search_entry.delete(0, "end")
            self._search_entry.config(fg=C["text"])
            self._search_ph_on = False

    def _search_focus_out(self, _=None):
        self._search_border.config(bg=C["border"])
        if not self._search_var.get().strip():
            self._search_entry.config(fg=C["text3"])
            self._search_entry.delete(0, "end")
            self._search_entry.insert(0, i18n.t("history_search_ph"))
            self._search_ph_on = True

    def _apply_filter(self):
        if self._search_ph_on:
            return
        self._render_entries()

    def _render_entries(self):
        for w in self._inner.winfo_children():
            w.destroy()
        q = "" if self._search_ph_on else self._search_var.get().strip().lower()
        all_entries = self._app.history.all()
        if q:
            import re as _re
            def _norm(t): return _re.sub(r"\s+", " ", _re.sub(r"[^\w\s]", " ", t.lower())).strip()
            words = q.split()
            def _match(text):
                n = _norm(text)
                return all(w in n for w in words)
            entries = [e for e in all_entries if _match(e.text)]
        else:
            entries = all_entries
        count = len(all_entries)
        self._count_lbl.config(
            text=i18n.t("history_entries", n=count) if count else i18n.t("history_no_entries")
        )
        if not all_entries:
            tk.Label(self._inner, text=i18n.t("history_empty"),
                     font=(UI_FONT, 10), fg=C["text3"], bg=C["bg2"]
                     ).pack(pady=30)
        elif not entries:
            tk.Label(self._inner, text=i18n.t("history_no_match"),
                     font=(UI_FONT, 10), fg=C["text3"], bg=C["bg2"]
                     ).pack(pady=30)
        else:
            for i, e in enumerate(entries):
                self._row(e, i)
        self._canvas.update_idletasks()
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def refresh(self):
        self._title_lbl.config(text=i18n.t("history_title"))
        self._exp_btn.config(text=i18n.t("history_export"))
        self._clr_btn.config(text=i18n.t("history_clear_all"))
        self._render_entries()

    def refresh_lang(self):
        """Обновляем текст при смене языка — перерисовываем всю историю."""
        if self._search_ph_on:
            self._search_entry.delete(0, "end")
            self._search_entry.insert(0, i18n.t("history_search_ph"))
        self.refresh()


    def _row(self, entry, idx):
        if idx > 0:
            tk.Frame(self._inner, bg=C["border"], height=1).pack(fill="x")

        row = tk.Frame(self._inner, bg=C["bg2"])
        row.pack(fill="x", padx=0)

        # ── Left: text content ────────────────────────────────────────────────
        text_f = tk.Frame(row, bg=C["bg2"])
        text_f.pack(side="left", fill="x", expand=True, padx=(14, 6), pady=10)

        meta = tk.Frame(text_f, bg=C["bg2"])
        meta.pack(fill="x")
        tk.Label(meta, text=f"{entry.date}  {entry.time}",
                 font=(UI_FONT, 7), fg=C["text3"], bg=C["bg2"]).pack(side="left")
        tk.Label(meta, text=f"  ·  {entry.lang}",
                 font=(UI_FONT, 7), fg=C["accent"], bg=C["bg2"]
                 ).pack(side="left")

        preview = entry.text[:110] + ("…" if len(entry.text) > 110 else "")
        _ptxt = tk.Text(text_f,
                        font=(UI_FONT, 9), fg=C["text"], bg=C["bg2"],
                        relief="flat", bd=0, highlightthickness=0,
                        wrap="word", height=1, cursor="arrow",
                        state="disabled")
        _ptxt.config(width=1)  # растянется через pack
        _ptxt.pack(fill="x", pady=(3, 0))
        _ptxt.config(state="normal")
        _ptxt.insert("1.0", preview)
        # Подсветка совпадений
        _q = "" if self._search_ph_on else self._search_var.get().strip().lower()
        if _q:
            import re as _re2
            _ptxt.tag_config("hl", background=C["accent"], foreground="#ffffff")
            for _w in _q.split():
                for _m in _re2.finditer(_re2.escape(_w), preview.lower()):
                    _ptxt.tag_add("hl", f"1.{_m.start()}", f"1.{_m.end()}")
        # Авто-высота по содержимому
        _ptxt.update_idletasks()
        _lines = int(_ptxt.index("end-1c").split(".")[0])
        _ptxt.config(height=max(1, _lines), state="disabled")

        # ── Right: action buttons ─────────────────────────────────────────────
        btn_col = tk.Frame(row, bg=C["bg2"])
        btn_col.pack(side="right", padx=(6, 14), pady=10)

        def do_copy(t=entry.text, col=btn_col):
            pyperclip.copy(t)
            # flash the copy button green
            for w in col.winfo_children():
                if getattr(w, "_is_copy_btn", False):
                    w.flash_ok()

        copy_btn = PillBtn(
            btn_col, "⎘  " + i18n.t("history_copy"), do_copy,
            bg=C["bg3"], fg=C["text2"],
            hover_bg=C["accent"], hover_fg="#ffffff",
            font=(UI_FONT, 8), bw=104, bh=26,
            canvas_bg=C["bg2"]
        )
        copy_btn._is_copy_btn = True
        copy_btn.pack(pady=(0, 4))

        open_btn = PillBtn(
            btn_col, "↗  " + i18n.t("history_to_editor"), lambda t=entry.text: self._to_editor(t),
            bg=C["bg3"], fg=C["text2"],
            hover_bg=C["bg4"], hover_fg=C["text"],
            font=(UI_FONT, 8), bw=104, bh=26,
            canvas_bg=C["bg2"]
        )
        open_btn.pack()

    def _to_editor(self, text):
        h = self._app.pages["home"]
        h._ph_clear()
        h._txt.delete("1.0", "end")
        h._txt.insert("1.0", text)
        h._upd_stats()
        self._app.show_page("home")
        h.statusbar.set("ready", i18n.t("status_from_history"))

    def _export_all(self):
        if not len(self._app.history): return
        ts   = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        path = filedialog.asksaveasfilename(
            defaultextension=".txt", filetypes=[("Text", "*.txt"), ("All", "*.*")],
            initialfile=f"voice_history_{ts}.txt")
        if path: self._app.history.export_txt(path)

    def _clear_all(self):
        self._app.history.clear(); self.refresh()


# ══════════════════════════════════════════════════════════════════════════════
#  НАСТРОЙКИ
# ══════════════════════════════════════════════════════════════════════════════
class SettingsPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        self._app = app
        self._popup = None
        self._build()

    def _build(self):
        self._title_lbl = tk.Label(self, text=i18n.t("settings_title"),
                                    font=(UI_FONT, 10, "bold"),
                                    fg=C["text"], bg=C["bg2"],
                                    pady=10, padx=14, anchor="w")
        self._title_lbl.pack(fill="x")
        hsep(self)

        self._canvas, inner = make_scrollable(self, bg=C["bg2"])

        # ── Тема и цвета ──────────────────────────────────────────────────────
        self._theme_row(inner)
        hsep(inner)

        # ── Распознавание ─────────────────────────────────────────────────────
        self._tr = []
        self._tr.append(self._toggle_row(
            inner, "settings_recog", "settings_recog_d", "auto_capitalize"))
        hsep(inner)
        self._tr.append(self._toggle_row(
            inner, "settings_punct", "settings_punct_d", "punctuation_cmds",
            extra_cmd=lambda v: SETTINGS.update({"auto_question": v})))
        hsep(inner)
        self._tr.append(self._toggle_row(
            inner, "settings_smartpunct", "settings_smartpunct_d", "smart_punctuation"))
        hsep(inner)

        # STT backend selector
        self._stt_row = self._stt_backend_row(inner)
        hsep(inner)

        # ── Поведение ─────────────────────────────────────────────────────────
        self._tr.append(self._toggle_row(
            inner, "settings_autocopy", "settings_autocopy_d", "auto_copy"))
        hsep(inner)
        self._tr.append(self._toggle_row(
            inner, "settings_topmost", "settings_topmost_d", "always_on_top",
            extra_cmd=lambda v: self._app.root.attributes("-topmost", v)))
        hsep(inner)
        self._tr.append(self._toggle_row(
            inner, "settings_cont", "settings_cont_d", "continuous_mode"))
        hsep(inner)
        self._tr.append(self._toggle_row(
            inner, "settings_autopaste", "settings_autopaste_d", "auto_paste"))
        hsep(inner)
        self._tr.append(self._toggle_row(
            inner, "settings_sounds", "settings_sounds_d", "sound_effects"))
        hsep(inner)
        self._sound_vol_row(inner)
        hsep(inner)
        self._tr.append(self._toggle_row(
            inner, "settings_autostart", "settings_autostart_d", "autostart",
            extra_cmd=lambda v: set_autostart(v),
            init_val=autostart_enabled()))
        hsep(inner)

        # ── Экспорт ───────────────────────────────────────────────────────────
        self._tr.append(self._toggle_row(
            inner, "settings_metadata", "settings_metadata_d", "add_metadata"))
        hsep(inner)
        self._tr.append(self._toggle_row(
            inner, "settings_autotag", "settings_autotag_d", "auto_tag"))
        hsep(inner)

        # ── Hotkey ────────────────────────────────────────────────────────────
        hk_card = tk.Frame(inner, bg=C["bg2"])
        hk_card.pack(fill="x")
        left_hk = tk.Frame(hk_card, bg=C["bg2"])
        left_hk.pack(side="left", fill="x", expand=True, padx=14, pady=10)
        self._hk_lbl = tk.Label(left_hk, text=i18n.t("settings_hotkey"),
                                 font=(UI_FONT, 10), fg=C["text"], bg=C["bg2"])
        self._hk_lbl.pack(anchor="w")
        self._hk_desc = tk.Label(left_hk, text=i18n.t("settings_hotkey_d"),
                                  font=(UI_FONT, 8), fg=C["text2"], bg=C["bg2"])
        self._hk_desc.pack(anchor="w")
        right_hk = tk.Frame(hk_card, bg=C["bg2"])
        right_hk.pack(side="right", padx=14, pady=8)
        self._hk_btn_var = tk.StringVar(value=SETTINGS.get("hotkey","ctrl+shift+space"))
        self._hk_btn = tk.Button(right_hk, textvariable=self._hk_btn_var,
                                  font=(UI_FONT, 9), bg=C["bg3"], fg=C["text"],
                                  activebackground=C["accent"], activeforeground="#fff",
                                  relief="flat", bd=0, padx=10, pady=6,
                                  cursor="hand2", command=self._capture_hotkey)
        self._hk_btn.pack()
        hsep(inner)

        # ── Язык интерфейса ───────────────────────────────────────────────────
        lang_card = tk.Frame(inner, bg=C["bg2"])
        lang_card.pack(fill="x")
        left_l = tk.Frame(lang_card, bg=C["bg2"])
        left_l.pack(side="left", fill="x", expand=True, padx=14, pady=10)
        self._uilang_lbl = tk.Label(left_l, text=i18n.t("settings_uilang"),
                                     font=(UI_FONT, 10, "bold"),
                                     fg=C["text"], bg=C["bg2"])
        self._uilang_lbl.pack(anchor="w")
        self._uilang_desc = tk.Label(left_l, text=i18n.t("settings_uilang_d"),
                                      font=(UI_FONT, 9),
                                      fg=C["text2"], bg=C["bg2"])
        self._uilang_desc.pack(anchor="w")

        right_l = tk.Frame(lang_card, bg=C["bg2"])
        right_l.pack(side="right", padx=14, pady=8)

        self._ui_lang_var = tk.StringVar(value=SETTINGS.get("ui_language", "Русский"))
        self._ui_lang_var.trace_add("write", lambda *a: self._on_ui_lang_change(
            self._ui_lang_var.get()))
        SearchCombo(right_l, UI_LANGUAGES, self._ui_lang_var,
                    width=14, readonly=True).pack()
        hsep(inner)

        # ── Размер шрифта ─────────────────────────────────────────────────────
        font_card = tk.Frame(inner, bg=C["bg2"])
        font_card.pack(fill="x")
        left_f = tk.Frame(font_card, bg=C["bg2"])
        left_f.pack(side="left", fill="x", expand=True, padx=14, pady=10)
        self._font_lbl = tk.Label(left_f, text=i18n.t("settings_font"),
                                   font=(UI_FONT, 10, "bold"),
                                   fg=C["text"], bg=C["bg2"])
        self._font_lbl.pack(anchor="w")
        self._font_desc = tk.Label(left_f, text=i18n.t("settings_font_d"),
                                    font=(UI_FONT, 9), fg=C["text2"], bg=C["bg2"])
        self._font_desc.pack(anchor="w")

        right_f = tk.Frame(font_card, bg=C["bg2"])
        right_f.pack(side="right", padx=18, pady=10)

        # Подпись значения — accent цвет, как у громкости
        _fsize0 = SETTINGS["font_size"]
        self._font_val_lbl = tk.Label(right_f,
                                      text=f"{_fsize0} pt",
                                      font=(UI_FONT, 9, "bold"),
                                      fg=C["accent"], bg=C["bg2"], width=4)
        self._font_val_lbl.pack(side="right", padx=(8, 0))

        # Canvas slider — идентичен слайдеру громкости
        _W_SL, _H_SL = 160, 24
        _TRACK_H     = 4
        _THUMB_R     = 8

        _fcv = tk.Canvas(right_f, width=_W_SL, height=_H_SL, bg=C["bg2"],
                         highlightthickness=0, bd=0)
        _fcv.pack(side="right")
        self._font_cv = _fcv   # сохраняем для refresh_theme

        _fval = [_fsize0]      # mutable ref

        def _fx_for(v):
            return _THUMB_R + (_W_SL - 2*_THUMB_R) * (v - 8) / (20 - 8)

        _fthumb_cache = {}
        def _fmake_thumb(accent, bg, r, hover=False):
            key = (accent, bg, r, hover)
            if key not in _fthumb_cache:
                if _PIL:
                    SZ = r * 2; S = 4; SSZ = SZ * S
                    img = _PIL_Image.new("RGBA", (SSZ, SSZ), (0, 0, 0, 0))
                    drw = _PIL_Draw(img)
                    ri, gi, bi = _hex_to_rgb(accent)
                    drw.ellipse([S, S, SSZ-1-S, SSZ-1-S], fill=(0, 0, 0, 40))
                    pad2 = 3*S if not hover else 2*S
                    drw.ellipse([pad2, pad2, SSZ-1-pad2, SSZ-1-pad2], fill=(ri, gi, bi, 255))
                    small = img.resize((SZ, SZ), _PIL_LANCZOS)
                    bg_img = _PIL_Image.new("RGB", (SZ, SZ), _hex_to_rgb(bg))
                    bg_img.paste(small, mask=small.split()[3])
                    _fthumb_cache[key] = _PilTk.PhotoImage(bg_img)
                else:
                    _fthumb_cache[key] = None
            return _fthumb_cache[key]

        def _fdraw(v):
            _fcv.delete("all")
            cx = _fx_for(v); cy = _H_SL // 2
            _fcv.create_rectangle(_THUMB_R, cy - _TRACK_H//2,
                                  _W_SL - _THUMB_R, cy + _TRACK_H//2,
                                  fill=C["bg4"], outline="", tags="track")
            _fcv.create_rectangle(_THUMB_R, cy - _TRACK_H//2,
                                  cx, cy + _TRACK_H//2,
                                  fill=C["accent"], outline="", tags="fill")
            th = _fmake_thumb(C["accent"], C["bg2"], _THUMB_R)
            if th:
                _fcv._img = th
                _fcv.create_image(int(cx), cy, anchor="center", image=th, tags="thumb")
            else:
                _fcv.create_oval(cx - _THUMB_R, cy - _THUMB_R,
                                 cx + _THUMB_R, cy + _THUMB_R,
                                 fill=C["accent"], outline="", tags="thumb")

        def _fset(v):
            v = max(8, min(20, v))
            _fval[0] = v
            SETTINGS["font_size"] = v
            self._font_val_lbl.config(text=f"{v} pt")
            _fdraw(v)
            try:
                self._app.pages["home"]._txt.config(font=(UI_FONT, v))
            except Exception:
                pass

        def _fon_click(e):
            v = round(8 + (e.x - _THUMB_R) / (_W_SL - 2*_THUMB_R) * (20 - 8))
            _fset(v)

        def _fon_drag(e):
            v = round(8 + (e.x - _THUMB_R) / (_W_SL - 2*_THUMB_R) * (20 - 8))
            _fset(v)

        def _fon_enter(e):
            cx = _fx_for(_fval[0]); cy = _H_SL // 2
            _fcv.delete("thumb")
            th = _fmake_thumb(C["accent_h"], C["bg2"], _THUMB_R, hover=True)
            if th:
                _fcv._img = th
                _fcv.create_image(int(cx), cy, anchor="center", image=th, tags="thumb")
            else:
                _fcv.create_oval(cx - _THUMB_R, cy - _THUMB_R,
                                 cx + _THUMB_R, cy + _THUMB_R,
                                 fill=C["accent_h"], outline="", tags="thumb")

        def _fon_leave(e):
            _fdraw(_fval[0])

        _fcv.bind("<Button-1>",  _fon_click)
        _fcv.bind("<B1-Motion>", _fon_drag)
        _fcv.bind("<Enter>",     _fon_enter)
        _fcv.bind("<Leave>",     _fon_leave)
        _fdraw(_fval[0])
        self._fdraw_fn = _fdraw   # для refresh_theme

    def _upd_font(self, val=None):
        # Оставлен для совместимости (вызывался SliderBar)
        pass

    def _theme_row(self, parent):
        card = tk.Frame(parent, bg=C["bg2"])
        card.pack(fill="x")

        left = tk.Frame(card, bg=C["bg2"])
        left.pack(side="left", fill="x", expand=True, padx=14, pady=12)
        self._theme_lbl_title = tk.Label(left, text=i18n.t("settings_theme"),
                                          font=(UI_FONT, 10),
                                          fg=C["text"], bg=C["bg2"])
        self._theme_lbl_title.pack(anchor="w")
        from config import CURRENT_THEME, CURRENT_BG_THEME
        _at = _ACCENT_I18N.get(CURRENT_THEME, CURRENT_THEME)
        _bt = _BG_I18N.get(CURRENT_BG_THEME, CURRENT_BG_THEME)
        self._theme_cur_lbl = tk.Label(left,
                                        text=f"{i18n.t(_at)} / {i18n.t(_bt)}",
                                        font=(UI_FONT, 8),
                                        fg=C["accent"], bg=C["bg2"])
        self._theme_cur_lbl.pack(anchor="w")

        right = tk.Frame(card, bg=C["bg2"], highlightthickness=0)
        right.pack(side="right", padx=14)
        # Кастомная кнопка с PIL стрелкой (как SearchCombo)
        self._theme_btn_frame = tk.Frame(
            right, bg=C["bg3"],
            highlightthickness=0,
            cursor="hand2")
        self._theme_btn_frame.pack()
        self._theme_btn_lbl = tk.Label(
            self._theme_btn_frame, text=i18n.t("settings_change"),
            font=(UI_FONT, 9), fg=C["text"], bg=C["bg3"],
            padx=10, pady=5, cursor="hand2")
        self._theme_btn_lbl.pack(side="left")
        self._theme_arr_cv = tk.Canvas(
            self._theme_btn_frame, width=14, height=14,
            bg=C["bg3"], highlightthickness=0, cursor="hand2")
        self._theme_arr_cv.pack(side="right", padx=(0, 8), pady=5)
        self._theme_popup_open = False
        self._popup_closed_at = 0.0
        self._redraw_theme_arrow(False, size=14)
        def _tbtn_enter(e=None):
            self._theme_btn_frame.config(bg=C["bg4"])
            self._theme_btn_lbl.config(bg=C["bg4"])
            self._redraw_theme_arrow(self._theme_popup_open, bg=C["bg4"], size=14)
        def _tbtn_leave(e=None):
            self._theme_btn_frame.config(bg=C["bg3"])
            self._theme_btn_lbl.config(bg=C["bg3"])
            self._redraw_theme_arrow(self._theme_popup_open, bg=C["bg3"], size=14)
        for w in (self._theme_btn_frame, self._theme_btn_lbl, self._theme_arr_cv):
            w.bind("<Button-1>", lambda e: self._open_theme_popup())
            w.bind("<Enter>", _tbtn_enter)
            w.bind("<Leave>", _tbtn_leave)

    def _redraw_theme_arrow(self, open_: bool, bg: str = None, size: int = 14):
        """PIL стрелка для кнопки темы."""
        if not _PIL: return
        bg = bg or C["bg3"]
        half = size // 2
        self._theme_arr_cv.config(bg=bg)
        col = C["accent"] if open_ else C["text2"]
        img = _make_arrow_img(open_, col, bg, size=size)
        self._theme_arr_cv._img = img  # keep ref
        self._theme_arr_cv.delete("all")
        self._theme_arr_cv.create_image(half, half, anchor="center", image=img)

    def _open_theme_popup(self):
        import time as _time
        if self._popup and self._popup.winfo_exists():
            self._popup.destroy()
            self._popup = None
            self._theme_popup_open = False; self._redraw_theme_arrow(False, size=14)
            self._popup_closed_at = _time.monotonic()
            return
        # Если только что закрыли (FocusOut до click) — не переоткрываем
        import time as _time2
        if _time2.monotonic() - self._popup_closed_at < 0.25:
            return

        self._theme_popup_open = True; self._redraw_theme_arrow(True, size=14)

        btn = self._theme_btn_frame
        x = btn.winfo_rootx()
        y = btn.winfo_rooty() + btn.winfo_height() + 4

        popup = tk.Toplevel()
        popup.overrideredirect(True)
        popup.configure(bg=C["bg3"])
        popup.geometry(f"+{x}+{y}")
        popup.lift()
        self._popup = popup

        # ── Рамка с тенью ────────────────────────────────────────────────────
        outer = tk.Frame(popup, bg=C["border"], padx=1, pady=1)
        outer.pack()
        inner = tk.Frame(outer, bg=C["bg3"], padx=14, pady=12)
        inner.pack()

        # ── Акцентный цвет ────────────────────────────────────────────────────
        tk.Label(inner, text=i18n.t("settings_accent"),
                 font=(UI_FONT, 7, "bold"), fg=C["text2"], bg=C["bg3"]
                 ).grid(row=0, column=0, columnspan=6, sticky="w", pady=(0, 8))

        from config import CURRENT_THEME as _CT
        _accent_imgs = []  # keep refs
        for idx, (name, tdata) in enumerate(THEMES.items()):
            col = tdata["accent"]
            hov = tdata["accent_h"]
            SZ = 32
            is_cur = (name == _CT)
            ring = hov if is_cur else None
            img_n = _make_circle_img(col, SZ, C["bg3"], ring_hex=ring, ring_w=3) if _PIL else None
            img_h = _make_circle_img(col, SZ, C["bg3"], ring_hex=hov, ring_w=3) if _PIL else None
            _accent_imgs.extend([img_n, img_h])
            cv = tk.Canvas(inner, width=SZ, height=SZ,
                           highlightthickness=0, bg=C["bg3"], cursor="hand2")
            cv.grid(row=1, column=idx, padx=4, pady=(0, 2))
            if _PIL and img_n:
                cv.create_image(SZ//2, SZ//2, anchor="center", image=img_n)
            else:
                cv.create_oval(2, 2, SZ-2, SZ-2, fill=col, outline="")
            # Подпись под кружком
            i18n_key = _ACCENT_I18N.get(name, "")
            label_text = i18n.t(i18n_key) if i18n_key else name
            lbl_a = tk.Label(inner, text=label_text, font=(UI_FONT, 8),
                             fg=C["accent"] if is_cur else C["text2"], bg=C["bg3"],
                             cursor="hand2")
            lbl_a.grid(row=2, column=idx, pady=(0, 8))
            lbl_a.bind("<Button-1>", lambda e, n=name: self._pick_theme(n))
            def _on_enter_a(e, c=cv, im=img_h, sz=SZ, cl=hov):
                c.delete("all")
                if _PIL and im: c.create_image(sz//2, sz//2, anchor="center", image=im)
                else: c.create_oval(2,2,sz-2,sz-2, fill=cl, outline="")
            def _on_leave_a(e, c=cv, im=img_n, sz=SZ, cl=col):
                c.delete("all")
                if _PIL and im: c.create_image(sz//2, sz//2, anchor="center", image=im)
                else: c.create_oval(2,2,sz-2,sz-2, fill=cl, outline="")
            cv.bind("<Button-1>", lambda e, n=name: self._pick_theme(n))
            cv.bind("<Enter>", _on_enter_a)
            cv.bind("<Leave>", _on_leave_a)
        inner._accent_imgs = _accent_imgs  # keep refs on frame

        # ── Фоновая тема ──────────────────────────────────────────────────────
        tk.Label(inner, text=i18n.t("settings_bg"),
                 font=(UI_FONT, 7, "bold"), fg=C["text2"], bg=C["bg3"]
                 ).grid(row=3, column=0, columnspan=6, sticky="w", pady=(0, 8))

        bg_opts = [
            ("bg_black",  "#111111", "Чёрная"),
            ("bg_gray",   "#2c2c2e", "Серая"),
            ("bg_light",  "#f0f0f0", "Светлая"),
        ]
        from config import CURRENT_BG_THEME as _CBT
        _bg_imgs = []  # keep refs
        for idx, (key, col, ru_name) in enumerate(bg_opts):
            SZ = 32
            is_cur = (ru_name == _CBT)
            ring = C["accent"] if is_cur else C["border"]
            img_n = _make_circle_img(col, SZ, C["bg3"], ring_hex=ring, ring_w=3) if _PIL else None
            img_h = _make_circle_img(col, SZ, C["bg3"], ring_hex=C["accent"], ring_w=3) if _PIL else None
            _bg_imgs.extend([img_n, img_h])
            cv = tk.Canvas(inner, width=SZ, height=SZ,
                           highlightthickness=0, bg=C["bg3"], cursor="hand2")
            cv.grid(row=4, column=idx, padx=4, pady=(0, 4))
            if _PIL and img_n:
                cv.create_image(SZ//2, SZ//2, anchor="center", image=img_n)
            else:
                cv.create_oval(2, 2, SZ-2, SZ-2, fill=col, outline="")
            def _on_enter_b(e, c=cv, im=img_h, sz=SZ, cl=col):
                c.delete("all")
                if _PIL and im: c.create_image(sz//2, sz//2, anchor="center", image=im)
                else: c.create_oval(2,2,sz-2,sz-2, fill=cl, outline="")
            def _on_leave_b(e, c=cv, im=img_n, sz=SZ, cl=col):
                c.delete("all")
                if _PIL and im: c.create_image(sz//2, sz//2, anchor="center", image=im)
                else: c.create_oval(2,2,sz-2,sz-2, fill=cl, outline="")
            cv.bind("<Button-1>", lambda e, n=ru_name: self._pick_bg(n))
            cv.bind("<Enter>", _on_enter_b)
            cv.bind("<Leave>", _on_leave_b)
            lbl = tk.Label(inner, text=i18n.t(key), font=(UI_FONT, 7),
                           fg=C["accent"] if is_cur else C["text3"], bg=C["bg3"])
            lbl.grid(row=5, column=idx, pady=(0, 2))
            lbl.bind("<Button-1>", lambda e, n=ru_name: self._pick_bg(n))
        inner._bg_imgs = _bg_imgs  # keep refs

        popup.bind("<FocusOut>", lambda e: self._close_popup())
        popup.after(100, popup.focus_set)

    def _close_popup(self):
        import time as _time
        if self._popup:
            try: self._popup.destroy()
            except: pass
            self._popup = None
            self._popup_closed_at = _time.monotonic()
            try: self._theme_popup_open = False; self._redraw_theme_arrow(False, size=14)
            except: pass

    def _pick_theme(self, name):
        from config import CURRENT_BG_THEME
        apply_theme(name)
        SETTINGS["theme"] = name
        from config import CURRENT_BG_THEME as _cbg
        _at = _ACCENT_I18N.get(name, name)
        _bt = _BG_I18N.get(_cbg, _cbg)
        self._theme_cur_lbl.config(
            text=f"{i18n.t(_at)} / {i18n.t(_bt)}", fg=C["accent"])
        self._app.pages["home"].refresh_theme()
        # Обновить сегментные кнопки Google/Whisper
        if hasattr(self, "_seg_btns") and self._seg_btns:
            active = self._stt_var.get()
            for n, b in self._seg_btns.items():
                if n == active:
                    b.config(bg=C["accent"], fg="#ffffff")
                else:
                    b.config(bg=C["bg3"], fg=C["text2"])
        self._app._highlight_nav(self._app._current)
        redraw_all_toggles()
        self._close_popup()

    def _pick_bg(self, name):
        apply_bg_theme(name)
        SETTINGS["bg_theme"] = name
        self._close_popup()
        self._app.rebuild_pages()

    def _capture_hotkey(self):
        """Wait for a key combination and register it as the global hotkey."""
        import hotkey_mgr
        btn = self._hk_btn
        if getattr(self, "_capturing_hk", False):
            return
        self._capturing_hk = True

        orig_text = SETTINGS.get("hotkey", "ctrl+shift+space")
        btn.config(text=i18n.t("settings_hotkey_press"), fg=C["accent"],
                   bg=C["bg4"], relief="flat")

        # Track which modifier keys are physically held right now
        _held_mods = set()

        # keysym → modifier name mapping
        _MOD_KEYS = {
            "control_l": "ctrl",  "control_r": "ctrl",
            "shift_l":   "shift", "shift_r":   "shift",
            "alt_l":     "alt",   "alt_r":      "alt",
            "super_l":   "win",   "super_r":    "win",
            "meta_l":    "alt",   "meta_r":      "alt",
        }
        _IGNORE = set(_MOD_KEYS.keys()) | {
            "caps_lock", "num_lock", "scroll_lock", "pause", "menu",
        }

        # Pretty names for special keys
        _KEY_NAMES = {
            "prior":       "pageup",
            "next":        "pagedown",
            "return":      "enter",
            "escape":      "esc",
            "delete":      "delete",
            "insert":      "insert",
            "home":        "home",
            "end":         "end",
            "up":          "up",
            "down":        "down",
            "left":        "left",
            "right":       "right",
            "space":       "space",
            "tab":         "tab",
            "backspace":   "backspace",
            "print":       "printscreen",
        }

        def _finish(combo=None):
            self._capturing_hk = False
            btn.unbind("<KeyPress>")
            btn.unbind("<KeyRelease>")
            btn.unbind("<FocusOut>")
            if combo:
                SETTINGS["hotkey"] = combo
                self._hk_btn_var.set(combo)
                btn.config(fg=C["text"], bg=C["bg3"])
                hotkey_mgr.register(
                    combo,
                    lambda: self._app.root.after(0, self._app.toggle_recording)
                )
            else:
                self._hk_btn_var.set(orig_text)
                btn.config(fg=C["text"], bg=C["bg3"])

        def on_press(e):
            sym = e.keysym.lower()
            if sym in _MOD_KEYS:
                _held_mods.add(_MOD_KEYS[sym])
                return                      # wait for a main key

            if sym in _IGNORE:
                return

            # Build combo from actually-held mods + main key
            parts = []
            if "ctrl"  in _held_mods: parts.append("ctrl")
            if "shift" in _held_mods: parts.append("shift")
            if "alt"   in _held_mods: parts.append("alt")
            if "win"   in _held_mods: parts.append("win")

            # Normalise key name
            key = _KEY_NAMES.get(sym, sym)
            # F-keys: uppercase (F1, F2…)
            if sym.startswith("f") and sym[1:].isdigit():
                key = sym.upper()
            parts.append(key)

            _finish("+".join(parts))

        def on_release(e):
            sym = e.keysym.lower()
            mod = _MOD_KEYS.get(sym)
            if mod:
                _held_mods.discard(mod)

        def on_blur(e):
            _finish(None)

        btn.bind("<KeyPress>",   on_press)
        btn.bind("<KeyRelease>", on_release)
        btn.bind("<FocusOut>",   on_blur)
        btn.after(30, btn.focus_force)

    def _toggle_row(self, parent, label_key, desc_key, key, extra_cmd=None, init_val=None):
        card = tk.Frame(parent, bg=C["bg2"])
        card.pack(fill="x")

        left = tk.Frame(card, bg=C["bg2"])
        left.pack(side="left", fill="x", expand=True, padx=14, pady=10)
        lbl = tk.Label(left, text=i18n.t(label_key),
                       font=(UI_FONT, 10, "bold"), fg=C["text"], bg=C["bg2"],
                       anchor="w")
        lbl.pack(anchor="w", fill="x")
        desc = tk.Label(left, text=i18n.t(desc_key),
                        font=(UI_FONT, 9), fg=C["text2"], bg=C["bg2"],
                        wraplength=440, justify="left", anchor="w")
        desc.pack(anchor="w", fill="x")

        _init = init_val if init_val is not None else SETTINGS.get(key, False)
        var = tk.BooleanVar(value=_init)
        def _on(*a):
            SETTINGS[key] = var.get()
            if extra_cmd: extra_cmd(var.get())
        var.trace_add("write", _on)

        Toggle(card, variable=var, bg=C["bg2"]).pack(side="right", padx=18, pady=14)

        # Сохраняем для refresh_lang()
        if not hasattr(self, "_toggle_rows"):
            self._toggle_rows = []
        self._toggle_rows.append((label_key, desc_key, lbl, desc))

        return (lbl, desc)

    def _sound_vol_row(self, parent):
        """Slider row: sound volume 0–100% (custom Canvas slider)."""
        card = tk.Frame(parent, bg=C["bg2"])
        card.pack(fill="x")

        left = tk.Frame(card, bg=C["bg2"])
        left.pack(side="left", fill="x", expand=True, padx=14, pady=10)
        self._svol_lbl = tk.Label(left, text=i18n.t("settings_sound_vol"),
                 font=(UI_FONT, 10, "bold"), fg=C["text"], bg=C["bg2"], anchor="w")
        self._svol_lbl.pack(anchor="w", fill="x")
        self._svol_desc = tk.Label(left, text=i18n.t("settings_sound_vol_d"),
                 font=(UI_FONT, 9), fg=C["text2"], bg=C["bg2"],
                 wraplength=440, justify="left", anchor="w")
        self._svol_desc.pack(anchor="w", fill="x")

        right = tk.Frame(card, bg=C["bg2"])
        right.pack(side="right", padx=18, pady=10)

        val_lbl = tk.Label(right, text=f"{SETTINGS.get('sound_volume', 70)}%",
                           font=(UI_FONT, 9, "bold"), fg=C["accent"], bg=C["bg2"], width=4)
        val_lbl.pack(side="right", padx=(8, 0))

        # ── Canvas slider ─────────────────────────────────────────────────────
        W_SL, H_SL = 160, 24
        TRACK_H    = 4
        THUMB_R    = 8

        cv = tk.Canvas(right, width=W_SL, height=H_SL, bg=C["bg2"],
                       highlightthickness=0, bd=0)
        cv.pack(side="right")

        vol = [SETTINGS.get("sound_volume", 70)]   # mutable ref

        def _x_for(v):
            return THUMB_R + (W_SL - 2*THUMB_R) * v / 100

        # PIL thumb cache
        _thumb_cache = {}
        def _make_thumb(accent, bg, r, hover=False):
            key = (accent, bg, r, hover)
            if key not in _thumb_cache:
                if _PIL:
                    SZ = r * 2
                    S = 4; SSZ = SZ * S
                    img = _PIL_Image.new("RGBA", (SSZ, SSZ), (0, 0, 0, 0))
                    drw = _PIL_Draw(img)
                    ri, gi, bi = _hex_to_rgb(accent)
                    shadow_col = _hex_to_rgb(bg)
                    # shadow
                    drw.ellipse([S, S, SSZ-1-S, SSZ-1-S], fill=(0,0,0,40))
                    # circle fill
                    pad = 3*S if not hover else 2*S
                    drw.ellipse([pad, pad, SSZ-1-pad, SSZ-1-pad], fill=(ri,gi,bi,255))
                    small = img.resize((SZ, SZ), _PIL_LANCZOS)
                    bg_rgb = _hex_to_rgb(bg)
                    bg_img = _PIL_Image.new("RGB", (SZ, SZ), bg_rgb)
                    bg_img.paste(small, mask=small.split()[3])
                    _thumb_cache[key] = _PilTk.PhotoImage(bg_img)
                else:
                    _thumb_cache[key] = None
            return _thumb_cache[key]

        def _draw(v):
            cv.delete("all")
            cx = _x_for(v)
            cy = H_SL // 2
            # Track background
            cv.create_rectangle(THUMB_R, cy - TRACK_H//2,
                                W_SL - THUMB_R, cy + TRACK_H//2,
                                fill=C["bg4"], outline="", tags="track")
            # Track fill (accent)
            cv.create_rectangle(THUMB_R, cy - TRACK_H//2,
                                cx, cy + TRACK_H//2,
                                fill=C["accent"], outline="", tags="fill")
            # PIL thumb
            thumb_img = _make_thumb(C["accent"], C["bg2"], THUMB_R)
            if thumb_img:
                cv._thumb_img = thumb_img
                cv.create_image(int(cx), cy, anchor="center", image=thumb_img, tags="thumb")
            else:
                cv.create_oval(cx - THUMB_R, cy - THUMB_R,
                               cx + THUMB_R, cy + THUMB_R,
                               fill=C["accent"], outline=C["accent_h"],
                               width=2, tags="thumb")

        def _set(v):
            v = max(0, min(100, v))
            vol[0] = v
            SETTINGS["sound_volume"] = v
            val_lbl.config(text=f"{v}%")
            _draw(v)

        def _on_click(e):
            v = round((e.x - THUMB_R) / (W_SL - 2*THUMB_R) * 100)
            _set(v)

        def _on_drag(e):
            v = round((e.x - THUMB_R) / (W_SL - 2*THUMB_R) * 100)
            _set(v)

        def _on_enter(e):
            # Подсветка thumb при наведении
            cx = _x_for(vol[0]); cy = H_SL // 2
            cv.delete("thumb")
            hover_img = _make_thumb(C["accent_h"], C["bg2"], THUMB_R, hover=True)
            if hover_img:
                cv._thumb_img = hover_img
                cv.create_image(int(cx), cy, anchor="center", image=hover_img, tags="thumb")
            else:
                cv.create_oval(cx - THUMB_R, cy - THUMB_R,
                               cx + THUMB_R, cy + THUMB_R,
                               fill=C["accent_h"], outline=C["accent_h"],
                               width=2, tags="thumb")

        def _on_leave(e):
            _draw(vol[0])

        cv.bind("<Button-1>",  _on_click)
        cv.bind("<B1-Motion>", _on_drag)
        cv.bind("<Enter>",     _on_enter)
        cv.bind("<Leave>",     _on_leave)

        _draw(vol[0])

    def _on_ui_lang_change(self, lang):
        SETTINGS["ui_language"] = lang
        i18n.set_lang(lang)
        # Обновляем все страницы
        self._app.refresh_all_lang()

    def _stt_backend_row(self, parent) -> tk.Frame:
        """Selector row: STT backend (OpenAI / Google / Whisper) + extra options."""
        from stt_backends import whisper_available
        card = tk.Frame(parent, bg=C["bg2"])
        card.pack(fill="x")

        # ── Верхняя часть: заголовок слева, сегментный контрол справа ──────────
        top = tk.Frame(card, bg=C["bg2"])
        top.pack(fill="x", padx=14, pady=(10, 6))

        left = tk.Frame(top, bg=C["bg2"])
        left.pack(side="left", fill="x", expand=True)
        self._stt_lbl = tk.Label(left, text=i18n.t("settings_stt_backend"),
                                 font=(UI_FONT, 10, "bold"), fg=C["text"], bg=C["bg2"])
        self._stt_lbl.pack(anchor="w")
        self._stt_desc = tk.Label(left, text=i18n.t("settings_stt_backend_d"),
                                  font=(UI_FONT, 8), fg=C["text2"], bg=C["bg2"],
                                  wraplength=300, justify="left", anchor="w")
        self._stt_desc.pack(anchor="w", fill="x")

        # ── Сегментный контрол OpenAI / Google / Whisper ────────────────────────
        _be_map = {"openai": "OpenAI", "google": "Google", "whisper": "Whisper"}
        cur_be = _be_map.get(SETTINGS.get("stt_backend", "google"), "Google")
        self._stt_var = tk.StringVar(value=cur_be)

        seg_frame = tk.Frame(top, bg=C["bg3"], padx=3, pady=3)
        seg_frame.pack(side="right", anchor="center")

        self._seg_btns = {}
        seg_btns = self._seg_btns

        def _seg_draw(name):
            active = self._stt_var.get() == name
            btn = seg_btns[name]
            btn.config(bg=C["accent"] if active else C["bg3"],
                       fg="#ffffff" if active else C["text2"],
                       relief="flat", bd=0)

        def _seg_click(name, *_):
            self._stt_var.set(name)
            for n in seg_btns:
                _seg_draw(n)

        icons = {"Google": "🌐", "Whisper": "💻", "OpenAI": "⚡"}
        labels = {"Google": "🌐 Google ★", "Whisper": "💻 Whisper", "OpenAI": "⚡ OpenAI"}
        for b in ["Google", "Whisper", "OpenAI"]:
            active = cur_be == b
            btn = tk.Label(seg_frame,
                           text=f" {labels[b]} ",
                           font=(UI_FONT, 9, "bold"),
                           bg=C["accent"] if active else C["bg3"],
                           fg="#ffffff" if active else C["text2"],
                           padx=8, pady=4, cursor="hand2")
            btn.pack(side="left", padx=2)
            seg_btns[b] = btn
            btn.bind("<Button-1>", lambda e, n=b: _seg_click(n))
            btn.bind("<Enter>", lambda e, n=b: (
                seg_btns[n].config(fg="#ffffff") if self._stt_var.get() != n else None,
                seg_btns[n].config(bg=C["accent_h"] if self._stt_var.get() == n else C["bg4"])
            ))
            btn.bind("<Leave>", lambda e, n=b: _seg_draw(n))

        # ── Подсказка про Google (рекомендуется) ────────────────────────────────
        google_hint_frame = tk.Frame(card, bg=C["bg2"])
        self._google_hint_lbl = tk.Label(google_hint_frame,
                 text=i18n.t("google_hint"),
                 font=(UI_FONT, 8), fg=C["text3"], bg=C["bg2"],
                 wraplength=560, justify="left", anchor="w",
                 )
        self._google_hint_lbl.pack(padx=14, pady=(0, 8), anchor="w")

        # ── Блок OpenAI API Key (показывается только для OpenAI) ────────────────
        openai_frame = tk.Frame(card, bg=C["bg2"])

        oa_inner = tk.Frame(openai_frame, bg=C["bg3"])
        oa_inner.pack(fill="x", padx=14, pady=(0, 10))

        tk.Label(oa_inner, text="⚡", font=(UI_FONT, 9),
                 fg=C["accent"], bg=C["bg3"]).pack(side="left", padx=(10, 4), pady=8)
        self._oa_key_lbl = tk.Label(oa_inner, text=i18n.t("openai_hint"), font=(UI_FONT, 9),
                 fg=C["text2"], bg=C["bg3"])
        self._oa_key_lbl.pack(side="left", pady=8)

        self._oa_key_var = tk.StringVar(value=SETTINGS.get("openai_api_key", ""))
        oa_entry = tk.Entry(oa_inner, textvariable=self._oa_key_var,
                            font=(UI_FONT, 9), fg=C["text"], bg=C["bg4"],
                            insertbackground=C["text"], relief="flat", bd=0,
                            show="•", width=32)
        oa_entry.pack(side="left", padx=(6, 4), pady=6, ipady=4)

        # Кнопка показать/скрыть ключ
        _eye_visible = [False]
        def _toggle_eye(*_):
            _eye_visible[0] = not _eye_visible[0]
            oa_entry.config(show="" if _eye_visible[0] else "•")
        eye_btn = tk.Label(oa_inner, text="👁", font=(UI_FONT, 9),
                           fg=C["text3"], bg=C["bg3"], cursor="hand2")
        eye_btn.pack(side="left", padx=(0, 10), pady=8)
        eye_btn.bind("<Button-1>", _toggle_eye)

        def _save_key(*_):
            SETTINGS["openai_api_key"] = self._oa_key_var.get().strip()
        self._oa_key_var.trace_add("write", _save_key)

        self._oa_hint_lbl = tk.Label(openai_frame,
                           text=i18n.t("openai_api_hint"),
                           font=(UI_FONT, 8), fg=C["accent"], bg=C["bg2"],
                           wraplength=560, justify="left", anchor="w")
        self._oa_hint_lbl.pack(padx=14, pady=(0, 8), anchor="w")

        # ── Строка модели Whisper (скрыта если не Whisper) ──────────────────────
        wm_frame = tk.Frame(card, bg=C["bg2"])
        models = ["tiny", "base", "small", "medium", "large-v3"]
        self._whisper_var = tk.StringVar(value=SETTINGS.get("whisper_model", "small"))

        wm_inner = tk.Frame(wm_frame, bg=C["bg3"])
        wm_inner.pack(fill="x", padx=14, pady=(0, 10))

        tk.Label(wm_inner, text="💡", font=(UI_FONT, 9),
                 fg=C["accent"], bg=C["bg3"]).pack(side="left", padx=(10, 4), pady=8)
        self._wm_lbl = tk.Label(wm_inner, text=i18n.t("whisper_model_label"), font=(UI_FONT, 9),
                 fg=C["text2"], bg=C["bg3"])
        self._wm_lbl.pack(side="left", pady=8)

        wm_combo = SearchCombo(wm_inner, models, self._whisper_var,
                               width=10, readonly=True)
        wm_combo.pack(side="left", padx=(8, 10), pady=6)

        self._model_hints = {
            "tiny":     "~39 MB",
            "base":     "~74 MB",
            "small":    "~244 MB",
            "medium":   "~769 MB",
            "large-v3": "~1.5 GB",
        }
        self._wm_hint_lbl = tk.Label(wm_inner,
                                     text=self._model_hints.get(self._whisper_var.get(), ""),
                                     font=(UI_FONT, 8), fg=C["text3"], bg=C["bg3"])
        self._wm_hint_lbl.pack(side="left", padx=(4, 10), pady=8)

        def _update_hint(*_):
            self._wm_hint_lbl.config(text=self._model_hints.get(self._whisper_var.get(), ""))

        # ── Предупреждение про оффлайн-режим ────────────────────────────────────
        warn_frame = tk.Frame(card, bg=C["bg2"])
        warn_frame.pack(fill="x", padx=14, pady=(0, 10))
        self._warn_lbl = tk.Label(warn_frame, text=i18n.t("whisper_warn"),
                                  font=(UI_FONT, 8), fg="#e05555", bg=C["bg2"],
                                  wraplength=580, justify="left", anchor="w")

        def _show_warn(enabled: bool):
            if enabled: self._warn_lbl.pack(anchor="w")
            else:       self._warn_lbl.pack_forget()

        def _refresh_panels(*_):
            val_name = self._stt_var.get()   # "OpenAI" / "Google" / "Whisper"
            val_key  = {"OpenAI": "openai", "Google": "google", "Whisper": "whisper"}.get(val_name, "google")
            SETTINGS["stt_backend"] = val_key
            is_whisper = val_key == "whisper" and whisper_available()
            is_openai  = val_key == "openai"
            is_google  = val_key == "google"

            if is_google:
                google_hint_frame.pack(fill="x", after=top)
            else:
                google_hint_frame.pack_forget()

            if is_openai:
                openai_frame.pack(fill="x", after=top)
            else:
                openai_frame.pack_forget()

            if is_whisper:
                wm_frame.pack(fill="x", after=top)
            else:
                wm_frame.pack_forget()

            _show_warn(is_whisper)

        # Инициализация
        _refresh_panels()

        self._stt_var.trace_add("write", _refresh_panels)
        self._whisper_var.trace_add("write", lambda *_: (
            SETTINGS.__setitem__("whisper_model", self._whisper_var.get()),
            _update_hint()
        ))
        return card

    def refresh_lang(self):
        """Обновляет ВСЕ текстовые метки страницы настроек при смене языка интерфейса."""
        # Заголовок страницы
        self._title_lbl.config(text=i18n.t("settings_title"))

        # Тема и цвета
        if hasattr(self, "_theme_lbl_title"):
            self._theme_lbl_title.config(text=i18n.t("settings_theme"))
        if hasattr(self, "_theme_btn_lbl"):
            self._theme_btn_lbl.config(text=i18n.t("settings_change"))
        # Текущая тема (пересчитываем перевод названия)
        if hasattr(self, "_theme_cur_lbl"):
            from config import CURRENT_THEME, CURRENT_BG_THEME
            _at = _ACCENT_I18N.get(CURRENT_THEME, CURRENT_THEME)
            _bt = _BG_I18N.get(CURRENT_BG_THEME, CURRENT_BG_THEME)
            self._theme_cur_lbl.config(text=f"{i18n.t(_at)} / {i18n.t(_bt)}")

        # Язык интерфейса
        if hasattr(self, "_uilang_lbl"):
            self._uilang_lbl.config(text=i18n.t("settings_uilang"))
        if hasattr(self, "_uilang_desc"):
            self._uilang_desc.config(text=i18n.t("settings_uilang_d"))

        # Размер шрифта
        if hasattr(self, "_font_lbl"):
            self._font_lbl.config(text=i18n.t("settings_font"))
        if hasattr(self, "_font_desc"):
            self._font_desc.config(text=i18n.t("settings_font_d"))

        # Горячая клавиша
        if hasattr(self, "_hk_lbl"):
            self._hk_lbl.config(text=i18n.t("settings_hotkey"))
        if hasattr(self, "_hk_desc"):
            self._hk_desc.config(text=i18n.t("settings_hotkey_d"))

        # STT движок
        if hasattr(self, "_stt_lbl"):
            self._stt_lbl.config(text=i18n.t("settings_stt_backend"))
        if hasattr(self, "_stt_desc"):
            self._stt_desc.config(text=i18n.t("settings_stt_backend_d"))
        if hasattr(self, "_warn_lbl"):
            self._warn_lbl.config(text=i18n.t("whisper_warn"))

        # Громкость звуков
        if hasattr(self, "_svol_lbl"):
            self._svol_lbl.config(text=i18n.t("settings_sound_vol"))
        if hasattr(self, "_svol_desc"):
            self._svol_desc.config(text=i18n.t("settings_sound_vol_d"))

        # Все toggle-строки (авто-вставка, звуки, автозапуск, метаданные и т.д.)
        if hasattr(self, "_toggle_rows"):
            for label_key, desc_key, lbl, desc in self._toggle_rows:
                lbl.config(text=i18n.t(label_key))
                desc.config(text=i18n.t(desc_key))

        # STT backend panel labels
        if hasattr(self, "_google_hint_lbl"):
            self._google_hint_lbl.config(text=i18n.t("google_hint"))
        if hasattr(self, "_oa_key_lbl"):
            self._oa_key_lbl.config(text=i18n.t("openai_hint"))
        if hasattr(self, "_oa_hint_lbl"):
            self._oa_hint_lbl.config(text=i18n.t("openai_api_hint"))
        if hasattr(self, "_wm_lbl"):
            self._wm_lbl.config(text=i18n.t("whisper_model_label"))


# ══════════════════════════════════════════════════════════════════════════════
#  СПРАВКА / ABOUT
# ══════════════════════════════════════════════════════════════════════════════

class HelpPage(tk.Frame):
    """Страница справки и информации о приложении."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        self._app = app
        self._build()

    def _build(self):
        PAD = 20

        # Заголовок
        self._title_lbl = tk.Label(self, text=i18n.t("help_title"),
                                   font=(UI_FONT, 14, "bold"),
                                   fg=C["text"], bg=C["bg"], anchor="w")
        self._title_lbl.pack(fill="x", padx=PAD, pady=(PAD, 16))

        # Скроллируемая область
        canvas = tk.Canvas(self, bg=C["bg"], highlightthickness=0, bd=0)
        sb = tk.Scrollbar(self, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        inner = tk.Frame(canvas, bg=C["bg"])
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")

        def _resize(e):
            canvas.itemconfig(win_id, width=e.width)
        canvas.bind("<Configure>", _resize)
        inner.bind("<Configure>", lambda e: canvas.configure(
            scrollregion=canvas.bbox("all")))

        def _scroll(e):
            canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
        canvas.bind_all("<MouseWheel>", _scroll)

        self._sections = []
        self._build_content(inner, PAD)

    def _section(self, parent, title_key, pad):
        """Карточка-секция."""
        card = tk.Frame(parent, bg=C["bg2"], pady=0)
        card.pack(fill="x", padx=pad, pady=(0, 12))

        lbl = tk.Label(card, text=i18n.t(title_key),
                       font=(UI_FONT, 10, "bold"),
                       fg=C["accent"], bg=C["bg2"], anchor="w")
        lbl.pack(fill="x", padx=14, pady=(12, 4))

        sep = tk.Frame(card, bg=C["accent"], height=1)
        sep.pack(fill="x", padx=14, pady=(0, 8))

        self._sections.append((title_key, lbl))
        return card

    def _row(self, parent, text, bold=False, fg=None):
        lbl = tk.Label(parent, text=text,
                       font=(UI_FONT, 9, "bold" if bold else "normal"),
                       fg=fg or C["text2"], bg=parent["bg"],
                       wraplength=480, justify="left", anchor="w")
        lbl.pack(fill="x", padx=14, pady=(0, 6))
        return lbl

    def _build_content(self, parent, pad):
        # ── О приложении ──────────────────────────────────────────────────────
        card = self._section(parent, "help_about", pad)
        self._row(card, "SpeakIn", bold=True, fg=C["text"])
        self._about_ver = self._row(card, i18n.t("help_version"))
        self._about_desc = self._row(card, i18n.t("help_desc"))

        # ── Автор ─────────────────────────────────────────────────────────────
        card2 = self._section(parent, "help_author_title", pad)
        self._author_lbl = self._row(card2, i18n.t("help_author"), bold=True, fg=C["text"])
        self._copy_lbl = self._row(card2, "© 2026 Abramov Lev. All rights reserved.", fg=C["text3"])

        # ── Как использовать ──────────────────────────────────────────────────
        card3 = self._section(parent, "help_usage_title", pad)
        self._usage_rows = []
        for key in ["help_usage_1", "help_usage_2", "help_usage_3",
                    "help_usage_4", "help_usage_5"]:
            self._usage_rows.append(self._row(card3, i18n.t(key)))

        # ── Движки распознавания ──────────────────────────────────────────────
        card4 = self._section(parent, "help_engines_title", pad)
        self._engine_rows = []
        for key in ["help_engine_google", "help_engine_whisper", "help_engine_openai"]:
            self._engine_rows.append(self._row(card4, i18n.t(key)))

        # ── Горячие клавиши ───────────────────────────────────────────────────
        card5 = self._section(parent, "help_hotkeys_title", pad)
        self._hk_rows = []
        for key in ["help_hk_1", "help_hk_2", "help_hk_3"]:
            self._hk_rows.append(self._row(card5, i18n.t(key)))

    def refresh_lang(self):
        self._title_lbl.config(text=i18n.t("help_title"))
        for key, lbl in self._sections:
            lbl.config(text=i18n.t(key))
        self._about_ver.config(text=i18n.t("help_version"))
        self._about_desc.config(text=i18n.t("help_desc"))
        self._author_lbl.config(text=i18n.t("help_author"))
        for lbl, key in zip(self._usage_rows,
                            ["help_usage_1","help_usage_2","help_usage_3",
                             "help_usage_4","help_usage_5"]):
            lbl.config(text=i18n.t(key))
        for lbl, key in zip(self._engine_rows,
                            ["help_engine_google","help_engine_whisper","help_engine_openai"]):
            lbl.config(text=i18n.t(key))
        for lbl, key in zip(self._hk_rows,
                            ["help_hk_1","help_hk_2","help_hk_3"]):
            lbl.config(text=i18n.t(key))
