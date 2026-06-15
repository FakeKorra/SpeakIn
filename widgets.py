"""Widgets — Pillow supersampled buttons and toggles."""
from config import C, UI_FONT
import tkinter as tk
from tkinter import ttk

try:
    from PIL import Image, ImageDraw, ImageTk
    _PIL = True
except ImportError:
    _PIL = False


# ── Utilities ─────────────────────────────────────────────────────────────────

def hsep(parent, padx=0, color=None):
    f = tk.Frame(parent, bg=color or C["border"], height=1)
    f.pack(fill="x", padx=padx)
    return f


def _hex_to_rgb(h: str) -> tuple:
    h = h.lstrip("#")
    if len(h) == 3:
        h = h[0]*2 + h[1]*2 + h[2]*2
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def _hex_blend(c1: str, c2: str, t: float) -> str:
    a = _hex_to_rgb(c1); b = _hex_to_rgb(c2)
    return "#{:02x}{:02x}{:02x}".format(
        int(a[0]+(b[0]-a[0])*t),
        int(a[1]+(b[1]-a[1])*t),
        int(a[2]+(b[2]-a[2])*t))


def _get_parent_bg(parent) -> str:
    """Auto-detect parent background color — avoids corner mismatch."""
    try:
        return parent.cget("bg")
    except Exception:
        return C["bg"]


def _btn_image(w: int, h: int, fill: str, corner: str,
               radius: int, scale: int = 6):
    """Supersampled rounded-rect; corners filled with parent bg so edges blend."""
    if not _PIL:
        return None
    W, H = w * scale, h * scale
    img = Image.new("RGB", (W, H), _hex_to_rgb(corner))
    ImageDraw.Draw(img).rounded_rectangle(
        [0, 0, W-1, H-1], radius=radius*scale, fill=_hex_to_rgb(fill))
    return ImageTk.PhotoImage(img.resize((w, h), Image.LANCZOS))


def _pill_image(w: int, h: int, track: str, knob_x: float,
                parent_bg: str, scale: int = 6):
    W, H = w * scale, h * scale
    img = Image.new("RGB", (W, H), _hex_to_rgb(parent_bg))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([0, 0, W-1, H-1], radius=H//2, fill=_hex_to_rgb(track))
    m = int(3 * scale); kd = H - 2*m
    kx = int(m + knob_x * (W - H))
    draw.ellipse([kx, m, kx+kd, m+kd], fill=(255, 255, 255))
    return ImageTk.PhotoImage(img.resize((w, h), Image.LANCZOS))


def _canvas_rrect(cv, w, h, r, fill):
    r = min(r, h//2, w//2); d = 2*r
    cv.create_arc(0,   0,   d,   d,   start=90,  extent=90, fill=fill, outline=fill, style="pieslice")
    cv.create_arc(w-d, 0,   w,   d,   start=0,   extent=90, fill=fill, outline=fill, style="pieslice")
    cv.create_arc(0,   h-d, d,   h,   start=180, extent=90, fill=fill, outline=fill, style="pieslice")
    cv.create_arc(w-d, h-d, w,   h,   start=270, extent=90, fill=fill, outline=fill, style="pieslice")
    cv.create_rectangle(r, 0, w-r, h, fill=fill, outline=fill)
    cv.create_rectangle(0, r, w, h-r, fill=fill, outline=fill)


# ══════════════════════════════════════════════════════════════════════════════
#  RoundedBtn
# ══════════════════════════════════════════════════════════════════════════════

class RoundedBtn(tk.Canvas):
    def __init__(self, parent, text, cmd,
                 bg=None, fg="#ffffff", hover_bg=None,
                 radius=12, font=None, bw=200, bh=38, **kw):
        self._cbg   = bg       or C["accent"]
        self._chbg  = hover_bg or C["accent_h"]
        self._cpbg  = _hex_blend(self._cbg, "#000000", 0.18)
        self._cfg   = fg
        self._cfont = font or (UI_FONT, 10, "bold")
        self._cbw, self._cbh = bw, bh
        self._radius = radius
        self._cmd   = cmd
        self._hover = False
        self._active = True
        self._ctext = text
        # Auto-detect parent bg; caller can still override with canvas_bg=
        self._pbg   = kw.pop("canvas_bg", _get_parent_bg(parent))
        self._cache: dict = {}

        super().__init__(parent, width=bw, height=bh,
                         bg=self._pbg, highlightthickness=0, bd=0,
                         relief="flat", cursor="hand2", **kw)
        self._draw(self._cbg)

        self.bind("<Enter>",           lambda e: self._on_enter())
        self.bind("<Leave>",           lambda e: self._on_leave())
        self.bind("<Button-1>",        lambda e: self._on_press())
        self.bind("<ButtonRelease-1>", lambda e: self._on_release())

    def _img(self, color):
        if color not in self._cache:
            self._cache[color] = _btn_image(
                self._cbw, self._cbh, color, self._pbg, self._radius)
        return self._cache[color]

    def _draw(self, color):
        self.delete("all")
        img = self._img(color)
        if img:
            self.create_image(self._cbw//2, self._cbh//2, anchor="center", image=img)
        else:
            _canvas_rrect(self, self._cbw, self._cbh, self._radius, color)
        self.create_text(self._cbw//2, self._cbh//2,
                         text=self._ctext, fill=self._cfg,
                         font=self._cfont, anchor="center")

    def _on_enter(self):
        self._hover = True
        if self._active: self._draw(self._chbg)
    def _on_leave(self):
        self._hover = False
        if self._active: self._draw(self._cbg)
    def _on_press(self):
        if self._active: self._draw(self._cpbg)
    def _on_release(self):
        if not self._active: return
        self._draw(self._chbg if self._hover else self._cbg)
        if self._cmd: self._cmd()

    def set_text(self, t):
        self._ctext = t
        self._draw(self._chbg if self._hover else self._cbg)

    def set_colors(self, bg, hover_bg):
        self._cbg  = bg; self._chbg = hover_bg
        self._cpbg = _hex_blend(bg, "#000000", 0.18)
        self._cache.clear()
        self._draw(self._cbg)

    def set_command(self, cmd):
        self._cmd = cmd

    def disable(self):
        self._active = False; self.config(cursor="")
        self._draw(C["bg4"])
    def enable(self):
        self._active = True; self.config(cursor="hand2")
        self._draw(self._cbg)


# ══════════════════════════════════════════════════════════════════════════════
#  PillBtn
# ══════════════════════════════════════════════════════════════════════════════

class PillBtn(tk.Canvas):
    def __init__(self, parent, text, cmd,
                 bg=None, fg=None, hover_bg=None, hover_fg=None,
                 font=None, bw=104, bh=26, **kw):
        self._cbg   = bg       or C["bg3"]
        self._cfg   = fg       or C["text2"]
        self._chbg  = hover_bg or C["bg4"]
        self._chfg  = hover_fg or C["text"]
        self._cfont = font     or (UI_FONT, 8)
        self._cbw, self._cbh = bw, bh
        self._cmd   = cmd
        self._hover = False
        self._ctext = text
        self._pbg   = kw.pop("canvas_bg", _get_parent_bg(parent))
        self._cache: dict = {}

        super().__init__(parent, width=bw, height=bh,
                         bg=self._pbg, highlightthickness=0, bd=0,
                         relief="flat", cursor="hand2", **kw)
        self._draw(self._cbg, self._cfg)

        self.bind("<Enter>",           lambda e: self._on_enter())
        self.bind("<Leave>",           lambda e: self._on_leave())
        self.bind("<Button-1>",        lambda e: self._on_press())
        self.bind("<ButtonRelease-1>", lambda e: self._on_release())

    def _img(self, color):
        if color not in self._cache:
            self._cache[color] = _btn_image(
                self._cbw, self._cbh, color, self._pbg,
                radius=self._cbh // 2)
        return self._cache[color]

    def _draw(self, bg, fg):
        self.delete("all")
        img = self._img(bg)
        if img:
            self.create_image(self._cbw//2, self._cbh//2, anchor="center", image=img)
        else:
            r = self._cbh//2; d = self._cbh; w = self._cbw
            self.create_arc(0, 0, d, d, start=90, extent=180,
                            fill=bg, outline=bg, style="pieslice")
            self.create_arc(w-d, 0, w, d, start=270, extent=180,
                            fill=bg, outline=bg, style="pieslice")
            self.create_rectangle(r, 0, w-r, self._cbh, fill=bg, outline=bg)
        self.create_text(self._cbw//2, self._cbh//2,
                         text=self._ctext, fill=fg,
                         font=self._cfont, anchor="center")

    def _on_enter(self):
        self._hover = True; self._draw(self._chbg, self._chfg)
    def _on_leave(self):
        self._hover = False; self._draw(self._cbg, self._cfg)
    def _on_press(self):
        self._draw(_hex_blend(self._chbg, "#000000", 0.15), self._chfg)
    def _on_release(self):
        self._draw(self._chbg if self._hover else self._cbg,
                   self._chfg if self._hover else self._cfg)
        if self._cmd: self._cmd()

    def flash_ok(self):
        ok = C.get("ok", "#38a169")
        self._cache.pop(ok, None)
        self._draw(ok, "#ffffff")
        self.after(900, lambda: self._draw(
            self._chbg if self._hover else self._cbg,
            self._chfg if self._hover else self._cfg))

    def set_text(self, t):
        self._ctext = t
        self._draw(self._chbg if self._hover else self._cbg,
                   self._chfg if self._hover else self._cfg)


# ══════════════════════════════════════════════════════════════════════════════
#  Toggle — Pillow-rendered, fully anti-aliased
# ══════════════════════════════════════════════════════════════════════════════

_ALL_TOGGLES: list = []


def redraw_all_toggles():
    for t in _ALL_TOGGLES:
        try: t._refresh()
        except Exception: pass


class Toggle(tk.Canvas):
    TW, TH = 46, 26

    def __init__(self, parent, variable, command=None, **kw):
        self._pbg = kw.pop("bg", _get_parent_bg(parent))
        super().__init__(parent, width=self.TW, height=self.TH,
                         bg=self._pbg, highlightthickness=0, bd=0, relief="flat")
        self._var  = variable
        self._cmd  = command
        self._pos  = 1.0 if variable.get() else 0.0
        self._anim = None
        self._cache: dict = {}
        self.bind("<Button-1>", self._click)
        self._refresh()
        variable.trace_add("write", lambda *a: self._animate())
        _ALL_TOGGLES.append(self)

    def _track_color(self, p: float) -> str:
        off = _hex_to_rgb(C.get("bg4", "#2d2d32"))
        on  = _hex_to_rgb(C["accent"])
        rgb = tuple(int(off[i] + (on[i]-off[i])*p) for i in range(3))
        return "#{:02x}{:02x}{:02x}".format(*rgb)

    def _img_key(self, pos, track):
        return (round(pos, 2), track, self._pbg)

    def _refresh(self):
        self.delete("all")
        track = self._track_color(self._pos)
        key = self._img_key(self._pos, track)
        if key not in self._cache:
            if _PIL:
                self._cache[key] = _pill_image(
                    self.TW, self.TH, track, self._pos, self._pbg)
            else:
                self._cache[key] = None
        img = self._cache[key]
        if img:
            self.create_image(self.TW//2, self.TH//2, anchor="center", image=img)
        else:
            w, h = self.TW, self.TH; r = h//2; d = h; p = self._pos
            self.create_arc(0,   0, d, d, start=90,  extent=180,
                            fill=track, outline=track, style="pieslice")
            self.create_arc(w-d, 0, w, d, start=270, extent=180,
                            fill=track, outline=track, style="pieslice")
            self.create_rectangle(r, 0, w-r, h, fill=track, outline=track)
            m = 3; kd = h-2*m; kx = m + p*(w-h)
            self.create_oval(kx, m, kx+kd, m+kd, fill="#ffffff", outline="")

    def _click(self, _=None):
        self._var.set(not self._var.get())
        if self._cmd: self._cmd()

    def _animate(self):
        if self._anim: self.after_cancel(self._anim)
        self._step(1.0 if self._var.get() else 0.0)

    def _step(self, target):
        d = target - self._pos
        if abs(d) < 0.04:
            self._pos = target; self._refresh(); return
        self._pos += d * 0.3; self._refresh()
        self._anim = self.after(14, lambda: self._step(target))




# ══════════════════════════════════════════════════════════════════════════════
#  SliderBar  — modern custom horizontal slider
# ══════════════════════════════════════════════════════════════════════════════

class SliderBar(tk.Canvas):
    """
    Thin modern slider: filled track + rounded knob, all Pillow-rendered.
    Args: variable (tk.IntVar or tk.DoubleVar), from_, to, width, command.
    """
    SW = 140   # default slider width
    SH = 28    # canvas height

    def __init__(self, parent, variable, from_=0, to=100,
                 width=None, command=None, **kw):
        self._var    = variable
        self._from   = from_
        self._to     = to
        self._cmd    = command
        self._sw     = width or self.SW
        self._drag   = False
        self._pbg    = kw.pop("canvas_bg", _get_parent_bg(parent))

        super().__init__(parent, width=self._sw, height=self.SH,
                         bg=self._pbg, highlightthickness=0, bd=0, relief="flat",
                         cursor="hand2", **kw)
        self._cache: dict = {}
        self._draw()

        self.bind("<Button-1>",        self._on_click)
        self.bind("<B1-Motion>",       self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)

    def _frac(self) -> float:
        v = self._var.get()
        return max(0.0, min(1.0, (v - self._from) / (self._to - self._from)))

    def _frac_from_x(self, x) -> float:
        pad = self.SH // 2
        return max(0.0, min(1.0, (x - pad) / (self._sw - 2*pad)))

    def _set_frac(self, f):
        v = round(self._from + f * (self._to - self._from))
        if v != self._var.get():
            self._var.set(v)
            if self._cmd:
                self._cmd(v)

    def _render(self, frac):
        key = (round(frac, 3), self._pbg)
        if key in self._cache:
            return self._cache[key]
        if not _PIL:
            self._cache[key] = None
            return None
        from config import C
        accent = C.get("accent", "#4f6ef7")
        track_off = C.get("bg4", "#2d2d32")

        scale = 6
        W2, H2 = self._sw * scale, self.SH * scale
        img = Image.new("RGB", (W2, H2), _hex_to_rgb(self._pbg))
        draw = ImageDraw.Draw(img)

        # Track geometry
        pad  = (self.SH // 2) * scale
        ty   = H2 // 2
        th   = max(4, 5 * scale // 4)   # track thickness
        tx0, tx1 = pad, W2 - pad
        knob_cx = int(tx0 + frac * (tx1 - tx0))

        # Track background (off)
        draw.rounded_rectangle([tx0, ty - th, tx1, ty + th],
                               radius=th, fill=_hex_to_rgb(track_off))
        # Track fill (on)
        if knob_cx > tx0:
            draw.rounded_rectangle([tx0, ty - th, knob_cx, ty + th],
                                   radius=th, fill=_hex_to_rgb(accent))
        # Knob
        kr = int(8 * scale)
        draw.ellipse([knob_cx - kr, ty - kr, knob_cx + kr, ty + kr],
                     fill=_hex_to_rgb(accent))
        # Knob inner white dot
        ir = int(3 * scale)
        draw.ellipse([knob_cx - ir, ty - ir, knob_cx + ir, ty + ir],
                     fill=(255, 255, 255))

        ph = ImageTk.PhotoImage(img.resize((self._sw, self.SH), Image.LANCZOS))
        self._cache[key] = ph
        return ph

    def _draw(self):
        self.delete("all")
        f = self._frac()
        img = self._render(f)
        if img:
            self.create_image(self._sw//2, self.SH//2, anchor="center", image=img)
        else:
            # Minimal fallback
            from config import C
            pad = self.SH // 2
            ty  = self.SH // 2
            kx  = int(pad + f * (self._sw - 2*pad))
            self.create_rectangle(pad, ty-3, self._sw-pad, ty+3,
                                  fill=C["bg4"], outline="")
            self.create_rectangle(pad, ty-3, kx, ty+3,
                                  fill=C["accent"], outline="")
            self.create_oval(kx-8, ty-8, kx+8, ty+8, fill=C["accent"], outline="")

    def _on_click(self, e):
        self._drag = True
        self._set_frac(self._frac_from_x(e.x))
        self._draw()

    def _on_drag(self, e):
        if self._drag:
            self._set_frac(self._frac_from_x(e.x))
            self._draw()

    def _on_release(self, e):
        self._drag = False
        self._draw()

    def invalidate(self):
        """Call when accent color changes to re-render."""
        self._cache.clear()
        self._draw()
# ══════════════════════════════════════════════════════════════════════════════
#  Other widgets
# ══════════════════════════════════════════════════════════════════════════════

class FlatBtn(tk.Button):
    def __init__(self, parent, text, cmd,
                 bg=None, fg=None, hover_bg=None, font=None, **kw):
        bg       = bg       or C["bg3"]
        fg       = fg       or C["text2"]
        hover_bg = hover_bg or C["bg4"]
        font     = font     or (UI_FONT, 9)
        super().__init__(parent, text=text, command=cmd,
                         bg=bg, fg=fg, activebackground=hover_bg,
                         activeforeground=C["text"], font=font,
                         relief="flat", bd=0, cursor="hand2", **kw)
        self.bind("<Enter>", lambda e: self.config(bg=hover_bg))
        self.bind("<Leave>", lambda e: self.config(bg=bg))


class SearchCombo(tk.Frame):
    def __init__(self, parent, values, var, width=22, readonly=False, **kw):
        super().__init__(parent, bg=C["bg3"],
                         highlightbackground=C["border"], highlightthickness=1, **kw)
        self._all = values; self._var = var
        self._popup = self._lb = None
        self._outside_id = None
        self._open = False          # track open/closed state for arrow
        ro_bg = C["bg3"]
        self._entry = tk.Entry(
            self, textvariable=var, bg=ro_bg, fg=C["text"],
            insertbackground=ro_bg if readonly else C["text"],
            readonlybackground=ro_bg,
            disabledbackground=ro_bg, disabledforeground=C["text3"],
            relief="flat", bd=0,
            state="readonly" if readonly else "normal",
            font=(UI_FONT, 10), width=width)
        self._entry.pack(side="left", fill="x", expand=True, padx=(10,2), pady=6)

        # Arrow canvas — stores tag so we can redraw it
        self._arr = tk.Canvas(self, width=18, height=18, bg=ro_bg,
                              highlightthickness=0, cursor="hand2")
        self._arr.pack(side="right", padx=(0,6))
        self._draw_arrow(open_=False)

        if readonly:
            self._entry.bind("<Button-1>", lambda e: self._toggle())
        else:
            self._entry.bind("<KeyRelease>", self._on_key)
            self._entry.bind("<FocusIn>",    self._show)
            self._entry.bind("<FocusOut>",   lambda e: self.after(180, self._hide))
        self._arr.bind("<Button-1>", lambda e: self._toggle())

    def _draw_arrow(self, open_: bool):
        """Pillow-rendered arrow: 4x supersampled triangle, smooth edges."""
        self._arr.delete("all")
        color = C["accent"] if open_ else C["text2"]
        bg    = C["bg3"]
        if _PIL:
            S = 6           # supersampling factor
            W, H = 18*S, 18*S
            img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            pad = 4*S
            if open_:
                pts = [pad, H-pad, W-pad, H-pad, W//2, pad]
            else:
                pts = [pad, pad, W-pad, pad, W//2, H-pad]
            r, g, b = _hex_to_rgb(color)
            draw.polygon(pts, fill=(r, g, b, 255))
            small = img.resize((18, 18), Image.LANCZOS)
            # Composite onto bg colour
            bg_rgb = _hex_to_rgb(bg)
            bg_img = Image.new("RGB", (18, 18), bg_rgb)
            bg_img.paste(small, mask=small.split()[3])
            tk_img = ImageTk.PhotoImage(bg_img)
            self._arr._arrow_img = tk_img   # keep reference
            self._arr.create_image(9, 9, anchor="center", image=tk_img)
        else:
            if open_:
                self._arr.create_polygon(4, 13, 14, 13, 9, 6, fill=color, outline="")
            else:
                self._arr.create_polygon(4, 6, 14, 6, 9, 13, fill=color, outline="")

    def _show(self, _=None, values=None):
        if self._popup: self._hide()
        values = values or self._all
        self._open = True
        self._draw_arrow(open_=True)

        top = tk.Toplevel(self)
        top.overrideredirect(True); top.configure(bg=C["border"]); top.lift()
        x = self.winfo_rootx(); y = self.winfo_rooty()+self.winfo_height()+1
        top.geometry(f"{self.winfo_width()}x190+{x}+{y}")
        lb = tk.Listbox(top, bg=C["bg3"], fg=C["text"],
                        selectbackground=C["sel"], selectforeground=C["text"],
                        font=(UI_FONT,10), relief="flat", bd=0,
                        activestyle="none", highlightthickness=0)
        sb = tk.Scrollbar(top, command=lb.yview, bg=C["bg4"])
        lb.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); lb.pack(fill="both", expand=True, padx=1, pady=1)
        for v in values: lb.insert("end", v)
        lb.bind("<<ListboxSelect>>", lambda e: self._pick(lb))
        self._popup = top; self._lb = lb

        def _on_outside_click(e):
            try:
                wx, wy = top.winfo_rootx(), top.winfo_rooty()
                ww, wh = top.winfo_width(), top.winfo_height()
                if not (wx <= e.x_root <= wx + ww and wy <= e.y_root <= wy + wh):
                    self.after(10, self._hide)
            except Exception:
                self.after(10, self._hide)

        try:
            root = self.winfo_toplevel()
            self._outside_id = root.bind("<Button-1>", _on_outside_click, add="+")
        except Exception:
            pass

    def _hide(self):
        self._open = False
        self._draw_arrow(open_=False)
        if self._outside_id is not None:
            try:
                self.winfo_toplevel().unbind("<Button-1>", self._outside_id)
            except Exception:
                pass
            self._outside_id = None
        if self._popup:
            try: self._popup.destroy()
            except: pass
            self._popup = self._lb = None

    def _toggle(self):
        if self._popup: self._hide()
        else: self._show()

    def _on_key(self, _=None):
        q = self._var.get().lower()
        filt = [v for v in self._all if q in v.lower()] if q else self._all
        if self._popup:
            self._lb.delete(0, "end")
            for v in filt: self._lb.insert("end", v)
        else:
            self._show(values=filt)

    def _pick(self, lb):
        sel = lb.curselection()
        if sel: self._var.set(lb.get(sel[0]))
        self._hide()




def make_scrollable(parent, bg=None):
    bg = bg or C["bg"]
    canvas = tk.Canvas(parent, bg=bg, highlightthickness=0, bd=0)
    sb = tk.Scrollbar(parent, orient="vertical", command=canvas.yview,
                      bg=C["scroll"], troughcolor=C["bg2"])
    inner = tk.Frame(canvas, bg=bg)
    win_id = canvas.create_window((0,0), window=inner, anchor="nw")
    inner.bind("<Configure>",
               lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.bind("<Configure>",
                lambda e: canvas.itemconfig(win_id, width=e.width))
    canvas.configure(yscrollcommand=sb.set)

    def _on_mousewheel(e):
        canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")

    def _bind_scroll(e):
        canvas.bind_all("<MouseWheel>", _on_mousewheel)

    def _unbind_scroll(e):
        canvas.unbind_all("<MouseWheel>")

    canvas.bind("<Enter>", _bind_scroll)
    canvas.bind("<Leave>", _unbind_scroll)
    inner.bind("<Enter>", _bind_scroll)
    inner.bind("<Leave>", _unbind_scroll)

    sb.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)
    return canvas, inner


def apply_ttk_style():
    ttk.Style().theme_use("clam")
