"""SpeakIn configuration."""

# Best font for Windows — no Tk() needed at import time.
# Segoe UI Variable is the Windows 11 optical-size font (sharpest).
# We just hardcode the priority list; Tk will fall back gracefully if absent.
UI_FONT = "Segoe UI Variable Display"


def finalize_font(root):
    """Call ONCE after the real Tk root is created to pick the best available font."""
    global UI_FONT
    try:
        import tkinter.font as tkfont
        available = set(tkfont.families())
        for name in ("Segoe UI Variable Display", "Segoe UI Variable",
                     "Segoe UI", "Calibri", "Arial"):
            if name in available:
                UI_FONT = name
                return
    except Exception:
        pass
    UI_FONT = "Segoe UI"

AUDIO_RATE     = 16000
AUDIO_CHUNK    = 1024
AUDIO_CHANNELS = 1
DEFAULT_LANGUAGE = "ru-RU"

ACCENT_THEMES = {
    "Синяя":      {"accent": "#4f6ef7", "accent_h": "#6b85ff", "accent_d": "#3352d4"},
    "Фиолетовая": {"accent": "#7c3aed", "accent_h": "#8b5cf6", "accent_d": "#6d28d9"},
    "Розовая":    {"accent": "#db2777", "accent_h": "#ec4899", "accent_d": "#be185d"},
    "Красная":    {"accent": "#dc2626", "accent_h": "#ef4444", "accent_d": "#b91c1c"},
    "Жёлтая":     {"accent": "#d97706", "accent_h": "#f59e0b", "accent_d": "#b45309"},
    "Бирюзовая":  {"accent": "#0891b2", "accent_h": "#06b6d4", "accent_d": "#0e7490"},
}

BG_THEMES = {
    "Чёрная": {
        "bg": "#080808", "bg2": "#111111", "bg3": "#1a1a1a",
        "bg4": "#222222", "bg5": "#2a2a2a", "border": "#2a2a2a",
        "text": "#f0f0f0", "text2": "#888888", "text3": "#555555",
        "ph": "#333333", "side": "#050505", "side_item": "#111111",
        "side_act": "#14142a", "side_icon": "#444444", "scroll": "#222222",
    },
    "Серая": {
        "bg": "#1c1c1e", "bg2": "#2c2c2e", "bg3": "#3a3a3c",
        "bg4": "#48484a", "bg5": "#636366", "border": "#3a3a3c",
        "text": "#f2f2f7", "text2": "#aeaeb2", "text3": "#636366",
        "ph": "#48484a", "side": "#161618", "side_item": "#2c2c2e",
        "side_act": "#1c1c2e", "side_icon": "#636366", "scroll": "#3a3a3c",
    },
    "Светлая": {
        "bg": "#f5f5f5", "bg2": "#ffffff", "bg3": "#e8e8e8",
        "bg4": "#d4d4d4", "bg5": "#c0c0c0", "border": "#d0d0d0",
        "text": "#1a1a1a", "text2": "#555555", "text3": "#999999",
        "ph": "#aaaaaa", "side": "#e0e0e0", "side_item": "#ececec",
        "side_act": "#dde4ff", "side_icon": "#999999", "scroll": "#c0c0c0",
    },
}

THEMES = ACCENT_THEMES
CURRENT_THEME    = "Синяя"
CURRENT_BG_THEME = "Чёрная"

C = {
    "bg": "#080808",
    "bg2": "#111111",
    "bg3": "#1a1a1a",
    "bg4": "#222222",
    "bg5": "#2a2a2a",
    "border": "#2a2a2a",
    "accent": "#4f6ef7",
    "accent_h": "#6b85ff",
    "accent_d": "#3352d4",
    "rec": "#e53e3e",
    "rec_h": "#fc5c5c",
    "ok": "#38a169",
    "ok_h": "#48bb78",
    "warn": "#d69e2e",
    "text": "#f0f0f0",
    "text2": "#888888",
    "text3": "#555555",
    "ph": "#333333",
    "link": "#7c9dff",
    "sel": "#2d3f9e",
    "side": "#050505",
    "side_item": "#111111",
    "side_act": "#14142a",
    "side_icon": "#444444",
    "side_iact": "#7c9dff",
    "scroll": "#222222",
    "tog_off": "#2a2a2a",
    "tog_on": "#4f6ef7",
}


def apply_theme(name):
    global CURRENT_THEME
    CURRENT_THEME = name
    t = ACCENT_THEMES[name]
    C["accent"]    = t["accent"]
    C["accent_h"]  = t["accent_h"]
    C["accent_d"]  = t["accent_d"]
    C["tog_on"]    = t["accent"]
    C["side_iact"] = t["accent_h"]
    C["link"]      = t["accent_h"]
    C["sel"]       = t["accent_d"]


def apply_bg_theme(name):
    global CURRENT_BG_THEME
    CURRENT_BG_THEME = name
    for k, v in BG_THEMES[name].items():
        C[k] = v


UI_LANGUAGES = [
    "Русский", "English", "Deutsch", "Français", "Español",
    "Italiano", "Português", "Polski", "Türkçe", "Українська",
    "Беларуская", "Қазақша", "日本語", "한국어", "中文",
    "العربية", "हिन्दी", "Nederlands", "Svenska", "Norsk",
]

# ── Сохранение / загрузка настроек (объявляем ДО SETTINGS) ──────────────────
import json as _json, os as _os, sys as _sys, threading as _threading

_CONFIG_DIR  = _os.path.join(_os.environ.get("APPDATA", _os.path.expanduser("~")), "SpeakIn")
_CONFIG_FILE = _os.path.join(_CONFIG_DIR, "settings.json")
_save_timer: "_threading.Timer | None" = None


def save_settings() -> None:
    """Сохранить SETTINGS в %APPDATA%/SpeakIn/settings.json."""
    try:
        _os.makedirs(_CONFIG_DIR, exist_ok=True)
        with open(_CONFIG_FILE, "w", encoding="utf-8") as f:
            _json.dump(dict(SETTINGS), f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[config] save_settings error: {e}")


def load_settings() -> None:
    """Загрузить настройки с диска; неизвестные ключи игнорируются."""
    _AutoSaveDict._saving = True
    try:
        if not _os.path.exists(_CONFIG_FILE):
            return
        with open(_CONFIG_FILE, "r", encoding="utf-8") as f:
            data = _json.load(f)
        for k, v in data.items():
            if k in SETTINGS:
                SETTINGS[k] = v
    except Exception as e:
        print(f"[config] load_settings error: {e}")
    finally:
        _AutoSaveDict._saving = False


def _deferred_save():
    """Debounced save — commits to disk 1 s after the last change."""
    global _save_timer
    if _save_timer is not None:
        _save_timer.cancel()
    _save_timer = _threading.Timer(1.0, save_settings)
    _save_timer.daemon = True
    _save_timer.start()


class _AutoSaveDict(dict):
    """Dict that auto-saves to disk on every __setitem__."""
    _saving = False  # guard against recursion during load_settings

    def __setitem__(self, key, value):
        super().__setitem__(key, value)
        if not _AutoSaveDict._saving:
            _deferred_save()

SETTINGS = _AutoSaveDict({
    "font_size": 11,
    "auto_copy": True,
    "auto_capitalize": True,
    "auto_question": True,
    "continuous_mode": False,
    "always_on_top": False,
    "punctuation_cmds": True,
    "theme": "Синяя",
    "bg_theme": "Чёрная",
    "ui_language": "Русский",
    "hotkey": "ctrl+shift+space",
    "auto_paste": True,
    "add_metadata": False,
    "auto_tag": True,
    "smart_punctuation": True,
    "stt_backend": "google",      # "google" (рекомендуется) | "whisper" | "openai"
    "openai_api_key": "",         # OpenAI API key (optional, for OpenAI backend)
    "whisper_model": "base",      # tiny | base | small | medium | large-v3
    "sound_effects": False,       # play beep sounds on record start/stop
    "sound_volume": 70,           # 0-100 percent
    "overlay_x": None,            # позиция оверлея (None = по умолчанию снизу по центру)
    "overlay_y": None,
})

WIN_W = 720
WIN_H = 640


# -- Avtozapusk Windows -----------------------------------------------------------
import winreg as _winreg

_APP_NAME    = _os.path.basename(_os.path.dirname(_os.path.abspath(__file__)))
_APP_NAME    = "SpeakIn"
_SCRIPT_PATH = _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "main.py"))
_RUN_KEY     = r"Software\Microsoft\Windows\CurrentVersion\Run"


def autostart_enabled() -> bool:
    try:
        k = _winreg.OpenKey(_winreg.HKEY_CURRENT_USER, _RUN_KEY)
        _winreg.QueryValueEx(k, _APP_NAME)
        _winreg.CloseKey(k)
        return True
    except Exception:
        return False


def set_autostart(enable: bool) -> None:
    try:
        k = _winreg.OpenKey(_winreg.HKEY_CURRENT_USER, _RUN_KEY,
                            0, _winreg.KEY_SET_VALUE)
        if enable:
            pythonw = _sys.executable.replace("python.exe", "pythonw.exe")
            if not _os.path.exists(pythonw):
                pythonw = _sys.executable
            _winreg.SetValueEx(k, _APP_NAME, 0, _winreg.REG_SZ,
                               f'"{pythonw}" "{_SCRIPT_PATH}"')
        else:
            try:
                _winreg.DeleteValue(k, _APP_NAME)
            except FileNotFoundError:
                pass
        _winreg.CloseKey(k)
    except Exception as e:
        print(f"[autostart] {e}")


# -- Session recording counter (resets to 0 on every app launch) ------------------
_session_count = 0

def get_today_count() -> int:
    return _session_count

def increment_today_count() -> int:
    global _session_count
    _session_count += 1
    return _session_count
