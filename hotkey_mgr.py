"""Global hotkey management (keyboard library with graceful fallback)."""
try:
    import keyboard as _kb
    _AVAILABLE = True
except ImportError:
    _AVAILABLE = False

_handle   = None
_combo    = None

def available() -> bool:
    return _AVAILABLE

def register(combo: str, cb) -> bool:
    global _handle, _combo
    if not _AVAILABLE:
        return False
    unregister()
    try:
        _handle = _kb.add_hotkey(combo, cb, suppress=False)
        _combo  = combo
        return True
    except Exception:
        return False

def unregister():
    global _handle, _combo
    if not _AVAILABLE or _handle is None:
        return
    try:
        _kb.remove_hotkey(_handle)
    except Exception:
        pass
    _handle = None
    _combo  = None
