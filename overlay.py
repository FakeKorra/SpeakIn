"""Mini floating overlay — compact, clean, no artifacts."""
import tkinter as tk
import math, random, time, threading, ctypes

try:
    from PIL import Image, ImageDraw, ImageTk
    _PIL = True
except ImportError:
    _PIL = False

try:
    import keyboard as _kb
    _KB = True
except ImportError:
    _KB = False

try:
    import pyautogui as _pag
    _PAG = True
except ImportError:
    _PAG = False

# ── Layout constants ──────────────────────────────────────────────────────────
W        = 270     # overlay width
H        = 60      # overlay height
RADIUS   = 18      # corner radius
ICON_X   = 22      # mic circle center x
MIC_D    = 22      # mic circle diameter (уменьшено на 2 шага)
WAVE_X   = 48      # waveform area starts here
WAVE_PAD = 6       # right padding for waveform
BAR_W    = 4
BAR_GAP  = 3
BAR_STEP = BAR_W + BAR_GAP   # 7px per bar
BAR_MAX  = 22
BAR_MIN  = 3
# Fill available width: (W - WAVE_X - WAVE_PAD) / BAR_STEP
BARS     = (W - WAVE_X - WAVE_PAD) // BAR_STEP   # = (270-52-6)//7 = 30

BG_COL   = "#13131a"
BG_RGB   = (19, 19, 26)
DIV_COL  = "#252530"


def _hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


# ── Windows helpers ───────────────────────────────────────────────────────────
def _rounded_region(hwnd, w, h, r):
    try:
        rgn = ctypes.windll.gdi32.CreateRoundRectRgn(0, 0, w+1, h+1, r*2, r*2)
        ctypes.windll.user32.SetWindowRgn(hwnd, rgn, True)
    except Exception:
        pass


def _no_activate(hwnd):
    try:
        style = ctypes.windll.user32.GetWindowLongW(hwnd, -20)
        ctypes.windll.user32.SetWindowLongW(hwnd, -20,
            style | 0x08000000 | 0x00000080)
    except Exception:
        pass


def _get_foreground():
    try:
        return ctypes.windll.user32.GetForegroundWindow()
    except Exception:
        return None


def _send_ctrl_v():
    """Send Ctrl+V via SendInput — reliable on all Windows versions."""
    import ctypes
    INPUT_KEYBOARD   = 1
    KEYEVENTF_KEYUP  = 0x0002
    VK_CONTROL       = 0x11
    VK_V             = 0x56

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", ctypes.c_ushort), ("wScan", ctypes.c_ushort),
                    ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong),
                    ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]

    class INPUT_UNION(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("_pad", ctypes.c_byte * 28)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", ctypes.c_ulong), ("_u", INPUT_UNION)]

    def make_key(vk, flags=0):
        inp = INPUT()
        inp.type = INPUT_KEYBOARD
        inp._u.ki.wVk = vk
        inp._u.ki.dwFlags = flags
        return inp

    inputs = (INPUT * 4)(
        make_key(VK_CONTROL),
        make_key(VK_V),
        make_key(VK_V,       KEYEVENTF_KEYUP),
        make_key(VK_CONTROL, KEYEVENTF_KEYUP),
    )
    ctypes.windll.user32.SendInput(4, inputs, ctypes.sizeof(INPUT))


def _paste_to(hwnd):
    time.sleep(0.20)
    try:
        if hwnd:
            ctypes.windll.user32.SetForegroundWindow(hwnd)
            time.sleep(0.15)
    except Exception:
        pass
    try:
        _send_ctrl_v()
        return
    except Exception:
        pass
    # Fallbacks
    if _KB:
        try: _kb.send("ctrl+v"); return
        except: pass
    if _PAG:
        try: _pag.hotkey("ctrl", "v")
        except: pass


# ── Pillow renderers ──────────────────────────────────────────────────────────
def _make_mic(accent: str):
    """32×32 mic icon: solid accent circle + white mic shape."""
    if not _PIL:
        return None
    sc = 4; S = MIC_D * sc
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d   = ImageDraw.Draw(img)
    ar, ag, ab = _hex_to_rgb(accent)
    # Circle
    d.ellipse([0, 0, S-1, S-1], fill=(ar, ag, ab, 255))
    # Mic capsule (rounded rect)
    pw = int(S*.30); ph = int(S*.44)
    px = (S - pw)//2; py = int(S*.15)
    d.rounded_rectangle([px, py, px+pw, py+ph], radius=pw//2,
                         fill=(255, 255, 255, 255))
    # Stand arc
    sw = max(2, S//18)
    d.arc([int(S*.20), int(S*.42), int(S*.80), int(S*.72)],
          start=0, end=180, fill=(255,255,255,220), width=sw)
    # Stem
    cx = S//2
    d.rectangle([cx-sw//2, int(S*.71), cx+sw//2, int(S*.80)],
                fill=(255,255,255,220))
    # Base
    d.rectangle([int(S*.32), int(S*.79), int(S*.68), int(S*.79)+sw],
                fill=(255,255,255,220))
    return ImageTk.PhotoImage(img.resize((MIC_D, MIC_D), Image.LANCZOS))


def _make_waveform(bars, accent: str):
    """Render all bars into one image sized to fill the waveform area exactly."""
    if not _PIL:
        return None
    ww  = W - WAVE_X          # full waveform area width
    sc  = 3
    W2  = ww * sc
    H2  = H  * sc
    img = Image.new("RGB", (W2, H2), BG_RGB)
    d   = ImageDraw.Draw(img)
    ar, ag, ab = _hex_to_rgb(accent)

    for i, bh in enumerate(bars):
        t  = bh / BAR_MAX
        cr = min(255, int(ar*(0.25 + 0.75*t)))
        cg = min(255, int(ag*(0.25 + 0.75*t)))
        cb = min(255, int(ab*(0.25 + 0.75*t)))
        x0 = i * BAR_STEP * sc + sc           # small left padding
        x1 = x0 + BAR_W * sc - 1
        bh_s = max(int(BAR_MIN*sc), int(bh*sc))
        cy = H2 // 2
        r  = (BAR_W * sc) // 2
        d.rounded_rectangle([x0, cy-bh_s//2, x1, cy+bh_s//2],
                             radius=r, fill=(cr, cg, cb))
    return ImageTk.PhotoImage(img.resize((ww, H), Image.LANCZOS))


# ══════════════════════════════════════════════════════════════════════════════
class MiniOverlay:
    def __init__(self, root: tk.Tk):
        self._root        = root
        self._win         = None
        self._canvas      = None
        self._after       = None
        self._pending     = []   # list of after-ids to cancel on close
        self._phase       = 0.0
        self._state       = "idle"
        self._bars        = [float(BAR_MIN)] * BARS
        self._audio_src   = None
        self._mic_img     = None
        self._wave_img    = None
        self._accent      = "#4f6ef7"
        self._target_hwnd = None
        self._drag_ox     = 0
        self._drag_oy     = 0
        self._wx          = 0
        self._wy          = 0

    def set_audio_source(self, fn):
        self._audio_src = fn

    def capture_target(self):
        hwnd = _get_foreground()
        # Не вставлять в само приложение SpeakIn
        try:
            root_hwnd = ctypes.windll.user32.GetAncestor(
                self._root.winfo_id(), 2)  # GA_ROOT = 2
        except Exception:
            root_hwnd = None
        self._target_hwnd = hwnd if hwnd != root_hwnd else None

    def show_recording(self):
        self._state = "recording"
        self._open()
        self._tick()

    def show_recognizing(self):
        self._state = "recognizing"
        if self._canvas:
            aid = self._root.after(0, self._redraw_status)
            self._pending.append(aid)

    def show_done(self, text: str, auto_paste: bool):
        self._state = "done"
        if self._canvas:
            aid = self._root.after(0, self._redraw_status)
            self._pending.append(aid)
        if auto_paste:
            hwnd = self._target_hwnd
            threading.Thread(target=lambda: _paste_to(hwnd), daemon=True).start()
        aid = self._root.after(2200, self.close)
        self._pending.append(aid)

    def show_error(self, msg: str):
        self._state = "error"
        if self._canvas:
            aid0 = self._root.after(0, lambda: self._redraw_status(msg))
            self._pending.append(aid0)
        aid = self._root.after(2000, self.close)
        self._pending.append(aid)

    def close(self):
        # Cancel the animation tick
        if self._after:
            try: self._root.after_cancel(self._after)
            except: pass
            self._after = None
        # Cancel any pending auto-close callbacks
        for aid in self._pending:
            try: self._root.after_cancel(aid)
            except: pass
        self._pending.clear()
        # Destroy window
        if self._win:
            try: self._win.destroy()
            except: pass
            self._win = None
        self._canvas   = None   # ← always clear canvas ref
        self._state    = "idle"
        self._mic_img  = None
        self._wave_img = None

    # ── build ─────────────────────────────────────────────────────────────────
    def _open(self):
        if self._win:
            self.close()

        from config import C, SETTINGS
        import i18n as _i18n
        self._accent = C.get("accent", "#4f6ef7")
        self._i18n   = _i18n

        win = tk.Toplevel(self._root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=BG_COL)

        sw, sh   = win.winfo_screenwidth(), win.winfo_screenheight()
        _ox = SETTINGS.get("overlay_x")
        _oy = SETTINGS.get("overlay_y")
        self._wx = _ox if _ox is not None else (sw - W) // 2
        self._wy = _oy if _oy is not None else sh - H - 60
        self._wx = max(0, min(self._wx, sw - W))
        self._wy = max(0, min(self._wy, sh - H))
        win.geometry(f"{W}x{H}+{self._wx}+{self._wy}")
        win.update_idletasks()

        try:
            hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
            _rounded_region(hwnd, W, H, RADIUS)
            _no_activate(hwnd)
        except Exception:
            pass

        cv = tk.Canvas(win, width=W, height=H, bg=BG_COL,
                       highlightthickness=0, bd=0)
        cv.pack()
        self._win    = win
        self._canvas = cv

        cv.bind("<Button-1>",  self._drag_start)
        cv.bind("<B1-Motion>", self._drag_move)

        # Pre-render mic icon
        self._mic_img = _make_mic(self._accent)
        self._draw_base()

    def _draw_base(self):
        cv = self._canvas
        cv.delete("all")

        # Mic icon centered in left zone
        if self._mic_img:
            mx = ICON_X - MIC_D//2
            my = H//2   - MIC_D//2
            cv.create_image(mx, my, anchor="nw", image=self._mic_img)
        else:
            cv.create_oval(ICON_X-MIC_D//2, H//2-MIC_D//2,
                           ICON_X+MIC_D//2, H//2+MIC_D//2,
                           fill=self._accent, outline="")

        # Thin divider line
        cv.create_line(WAVE_X-4, 10, WAVE_X-4, H-10,
                       fill=DIV_COL, width=1)

        self._redraw_status()

    def _redraw_status(self, extra=""):
        cv = self._canvas
        if cv is None:
            return
        try:
            cv.winfo_exists()   # raises TclError if widget destroyed
        except Exception:
            self._canvas = None
            return
        cv.delete("status")

        def _t(key, fb):
            try: return self._i18n.t(key)
            except: return fb

        if self._state == "recording":
            col = "#ff5252"
            txt = _t("overlay_recording",   "Recording...")
        elif self._state == "recognizing":
            col = "#ffc107"
            txt = _t("overlay_recognizing", "Recognizing...")
        elif self._state == "done":
            col = "#4caf50"
            txt = extra or _t("overlay_done", "Done")
        else:
            col = "#ff5252"
            txt = extra or _t("overlay_error", "Error")

        # Small dot + text at bottom
        dot_y = H - 11
        cv.create_oval(WAVE_X+1, dot_y-4, WAVE_X+9, dot_y+4,
                       fill=col, outline="", tags="status")
        cv.create_text(WAVE_X+14, dot_y, text=txt, fill=col,
                       font=("Segoe UI", 7), anchor="w",
                       width=W-WAVE_X-18, tags="status")

    def _drag_start(self, e):
        self._drag_ox = e.x_root - self._wx
        self._drag_oy = e.y_root - self._wy

    def _drag_move(self, e):
        self._wx = e.x_root - self._drag_ox
        self._wy = e.y_root - self._drag_oy
        if self._win:
            self._win.geometry(f"+{self._wx}+{self._wy}")
            from config import SETTINGS as _S
            _S["overlay_x"] = self._wx
            _S["overlay_y"] = self._wy

    def _tick(self):
        if not self._win or self._state != "recording" or self._canvas is None:
            return
        try:
            self._canvas.winfo_exists()
        except Exception:
            self._canvas = None
            return
        self._phase += 0.20

        level = 0.0
        if self._audio_src:
            try: level = float(self._audio_src())
            except: pass
        else:
            level = 0.4 + 0.3 * math.sin(self._phase * 0.5)

        for i in range(BARS):
            amp    = level * max(0.0, 0.5 + 0.5*math.sin(self._phase + i*0.44))
            noise  = 0.06 * (random.random() - 0.5)
            target = BAR_MIN + (BAR_MAX-BAR_MIN)*max(0.0, min(1.0, amp+noise))
            if target > self._bars[i]:
                self._bars[i] = self._bars[i]*0.4 + target*0.6
            else:
                self._bars[i] = self._bars[i]*0.7 + target*0.3

        if _PIL:
            self._wave_img = _make_waveform(self._bars, self._accent)
            self._canvas.delete("bars")
            if self._wave_img:
                self._canvas.create_image(WAVE_X, 0, anchor="nw",
                                          image=self._wave_img, tags="bars")
        else:
            self._canvas.delete("bars")
            ar, ag, ab = _hex_to_rgb(self._accent)
            for i, bh in enumerate(self._bars):
                t  = bh/BAR_MAX
                cr = min(255, int(ar*(0.35+0.65*t)))
                cg = min(255, int(ag*(0.35+0.65*t)))
                cb = min(255, int(ab*(0.35+0.65*t)))
                x0 = WAVE_X + i*BAR_STEP
                cy = H//2; bhi = max(BAR_MIN, int(bh))
                self._canvas.create_rectangle(
                    x0, cy-bhi//2, x0+BAR_W, cy+bhi//2,
                    fill=f"#{cr:02x}{cg:02x}{cb:02x}",
                    outline="", tags="bars")

        self._after = self._win.after(30, self._tick)
