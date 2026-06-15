"""
Sound effects for SpeakIn.
Plays pre-generated WAV files (sound_start.wav / sound_stop.wav) from the
app folder.  Falls back to synthesised tones if files are missing.
"""

import io
import math
import os
import struct
import threading
import wave

from config import SETTINGS

# Folder where this module lives (works both in source and PyInstaller EXE)
import sys as _sys
if getattr(_sys, 'frozen', False):
    # PyInstaller 6+: данные лежат в _internal/ (_MEIPASS), не рядом с exe
    _HERE = getattr(_sys, '_MEIPASS', os.path.dirname(_sys.executable))
else:
    _HERE = os.path.dirname(os.path.abspath(__file__))


# ── WAV loader / fallback generator ──────────────────────────────────────────

def _load_wav(filename: str) -> bytes | None:
    """Read a WAV file from the app folder.  Returns None if missing."""
    path = os.path.join(_HERE, filename)
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def _make_wav(
    notes: list[tuple[float, float]],
    sample_rate: int = 44100,
    volume: float = 0.35,
) -> bytes:
    """Fallback: render a sequence of tones into PCM WAV bytes."""
    all_frames: list[bytes] = []
    for freq, dur in notes:
        n       = int(sample_rate * dur)
        attack  = int(sample_rate * 0.008)
        release = int(sample_rate * 0.060)
        for i in range(n):
            if i < attack:
                env = i / attack
            elif i > n - release:
                env = (n - i) / release
            else:
                env = 1.0
            s = (math.sin(2 * math.pi * freq * i / sample_rate)
                 + 0.15 * math.sin(4 * math.pi * freq * i / sample_rate))
            sample = max(-32768, min(32767, int(volume * env * 32767 * s / 1.15)))
            all_frames.append(struct.pack('<h', sample))
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b''.join(all_frames))
    return buf.getvalue()


def _apply_volume(wav_bytes: bytes, volume_pct: int) -> bytes:
    """Scale PCM samples by volume_pct (0–100). Returns modified WAV bytes."""
    if volume_pct == 100:
        return wav_bytes
    scale = max(0.0, min(1.0, volume_pct / 100.0))
    try:
        import struct as _s, io as _io
        buf = _io.BytesIO(wav_bytes)
        with wave.open(buf) as w:
            ch    = w.getnchannels()
            sw    = w.getsampwidth()
            rate  = w.getframerate()
            data  = w.readframes(w.getnframes())
        if sw != 2:
            return wav_bytes  # только 16-bit PCM
        samples = _s.unpack(f"<{len(data)//2}h", data)
        scaled  = _s.pack(f"<{len(samples)}h",
                          *[max(-32768, min(32767, int(s * scale))) for s in samples])
        out = _io.BytesIO()
        with wave.open(out, 'wb') as w:
            w.setnchannels(ch)
            w.setsampwidth(sw)
            w.setframerate(rate)
            w.writeframes(scaled)
        return out.getvalue()
    except Exception:
        return wav_bytes


def _play(wav_bytes: bytes) -> None:
    """Apply volume, write to temp file and play via winsound."""
    import tempfile
    vol = SETTINGS.get("sound_volume", 70)
    wav_bytes = _apply_volume(wav_bytes, vol)
    tmp_path = None
    try:
        import winsound
        fd, tmp_path = tempfile.mkstemp(suffix=".wav")
        os.write(fd, wav_bytes)
        os.close(fd)
        winsound.PlaySound(tmp_path, winsound.SND_FILENAME | winsound.SND_NODEFAULT)
    except Exception:
        pass
    finally:
        if tmp_path:
            try: os.unlink(tmp_path)
            except: pass


def _play_async(wav_bytes: bytes) -> None:
    threading.Thread(target=_play, args=(wav_bytes,), daemon=True).start()


# ── Pre-load sounds at import time (zero latency on first use) ────────────────

# Start: two ascending tones (Discord-style join chime)
_WAV_START = (_load_wav("sound_start2.wav")
              or _load_wav("sound_start.wav")
              or _make_wav([(880, 0.18), (1109, 0.22)], volume=0.55))

# Stop: two descending tones (reversed / lower)
_WAV_STOP  = (_load_wav("sound_stop.wav")
              or _make_wav([(1109, 0.18), (880, 0.22)], volume=0.50))

# Cancel: same as stop sound
_WAV_CANCEL = _WAV_STOP


# ── Public API ────────────────────────────────────────────────────────────────

def play_start() -> None:
    """Play recording-start chime."""
    if SETTINGS.get("sound_effects", False):
        _play_async(_WAV_START)


def play_done() -> None:
    """Play recording-stop / done chime."""
    if SETTINGS.get("sound_effects", False):
        _play_async(_WAV_STOP)


def play_cancel() -> None:
    """Play cancel tone."""
    if SETTINGS.get("sound_effects", False):
        _play_async(_WAV_CANCEL)
