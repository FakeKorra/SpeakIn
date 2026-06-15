"""
STT backend wrappers for SpeakIn.

Three backends:
  • OpenAIBackend  — cloud, OpenAI Whisper API (fastest, best quality, requires API key)
  • GoogleBackend  — online, via speech_recognition (free, no key needed)
  • WhisperBackend — offline, via faster-whisper (no internet required)

Usage:
    backend = get_backend()           # returns active backend based on SETTINGS
    text = backend.transcribe(audio_data, language_code)
"""

import io
import os
import tempfile
import threading
from typing import Optional

import speech_recognition as sr
from config import SETTINGS


# ══════════════════════════════════════════════════════════════════════════════
#  OPENAI WHISPER API  (fastest — same as SayToType)
# ══════════════════════════════════════════════════════════════════════════════

class OpenAIBackend:
    """
    Cloud STT via OpenAI Whisper API.
    - Speed: ~1-2 seconds for any length recording
    - Quality: best punctuation in all 47 languages
    - Cost: ~$0.006/minute (user provides their own API key)
    - Requires: pip install openai  +  API key in Settings
    """

    MODEL = "whisper-1"

    def transcribe(self, audio: sr.AudioData, language: str) -> str:
        # ── 1. Проверяем API ключ ──────────────────────────────────────────────
        api_key = SETTINGS.get("openai_api_key", "").strip()
        if not api_key:
            raise RuntimeError(
                "OpenAI API key не указан.\n"
                "Зайди в Настройки → Движок распознавания → введи свой OpenAI API Key.\n"
                "Получить ключ: platform.openai.com/api-keys"
            )
        if not api_key.startswith("sk-"):
            raise RuntimeError(
                "OpenAI API Key выглядит неправильно (должен начинаться с 'sk-').\n"
                "Проверь ключ в Настройках."
            )

        # ── 2. Проверяем пакет openai ──────────────────────────────────────────
        try:
            import openai as _openai_lib  # type: ignore
        except ImportError:
            raise RuntimeError(
                "Пакет openai не установлен.\n"
                "Выполни в командной строке: pip install openai"
            )

        # ── 3. Готовим аудио ───────────────────────────────────────────────────
        wav_bytes = audio.get_wav_data()
        audio_file = io.BytesIO(wav_bytes)
        audio_file.name = "audio.wav"

        lang_code = language.split("-")[0].lower() if language else None

        # ── 4. Отправляем запрос с понятными ошибками ─────────────────────────
        try:
            client = _openai_lib.OpenAI(api_key=api_key, timeout=30.0)
            transcript = client.audio.transcriptions.create(
                model=self.MODEL,
                file=audio_file,
                language=lang_code,
                response_format="text",
            )
            text = transcript if isinstance(transcript, str) else str(transcript)
            return text.strip()

        except _openai_lib.AuthenticationError:
            raise RuntimeError(
                "Неверный OpenAI API Key.\n"
                "Проверь ключ на platform.openai.com/api-keys"
            )
        except _openai_lib.RateLimitError:
            raise RuntimeError(
                "Превышен лимит запросов OpenAI или закончился баланс.\n"
                "Проверь баланс на platform.openai.com/usage"
            )
        except _openai_lib.APIConnectionError:
            raise RuntimeError(
                "Нет подключения к OpenAI. Проверь интернет-соединение."
            )
        except _openai_lib.APITimeoutError:
            raise RuntimeError(
                "OpenAI не ответил вовремя (таймаут 30 сек). Попробуй снова."
            )
        except Exception as e:
            raise RuntimeError(f"Ошибка OpenAI Whisper API: {e}") from e

    @property
    def name(self) -> str:
        return "openai"


# ══════════════════════════════════════════════════════════════════════════════
#  GOOGLE (online)
# ══════════════════════════════════════════════════════════════════════════════

class GoogleBackend:
    """
    Google Speech-to-Text via speech_recognition.
    - 100% free, no API key required
    - Requires internet connection
    - Punctuation added by our neural rule engine (deepmultilingualpunctuation)
    - Speed: ~0.5-2 sec per chunk (depends on internet, faster without VPN)
    """

    # 8 сек чанки: меньше запросов, меньше шанс обрезания
    CHUNK_SEC     = 8
    CHUNK_TIMEOUT = 20  # ждём до 20 сек на чанк (EXE медленнее стартует)
    API_TIMEOUT   = 15  # HTTP-таймаут одного запроса к Google

    def _make_rec(self) -> sr.Recognizer:
        """Create a fresh Recognizer for each chunk — thread-safe."""
        rec = sr.Recognizer()
        rec.energy_threshold         = 300
        rec.dynamic_energy_threshold = False
        rec.non_speaking_duration    = 0.3
        rec.pause_threshold          = 0.5
        rec.operation_timeout        = self.API_TIMEOUT
        return rec

    def _transcribe_chunk(self, audio: sr.AudioData, language: str) -> str:
        for attempt in range(2):
            try:
                rec = self._make_rec()
                return rec.recognize_google(audio, language=language, show_all=False)
            except sr.UnknownValueError:
                return ""   # Genuinely no speech — don't retry
            except Exception:
                if attempt == 0:
                    import time as _t; _t.sleep(0.3)
        return ""

    def transcribe(self, audio: sr.AudioData, language: str) -> str:
        """Split audio into parallel chunks for fast transcription of long audio."""
        import concurrent.futures

        rate  = audio.sample_rate
        width = audio.sample_width
        raw   = audio.frame_data

        align       = rate * width
        chunk_bytes = ((int(self.CHUNK_SEC * rate * width)) // align) * align

        # Все запросы идут через ThreadPoolExecutor с таймаутом — включая короткие
        chunks = []
        pos = 0
        while pos < len(raw):
            end = min(pos + chunk_bytes, len(raw))
            chunks.append(sr.AudioData(raw[pos:end], rate, width))
            pos = end

        # Один чанк — без overhead от executor, напрямую
        if len(chunks) == 1:
            return self._transcribe_chunk(chunks[0], language)

        n = min(len(chunks), 8)
        with concurrent.futures.ThreadPoolExecutor(max_workers=n) as ex:
            futures = [ex.submit(self._transcribe_chunk, c, language) for c in chunks]
            results = []
            for f in futures:
                try:
                    results.append(f.result(timeout=self.CHUNK_TIMEOUT))
                except concurrent.futures.TimeoutError:
                    results.append("")

        return " ".join(r.strip() for r in results if r.strip())

    @property
    def name(self) -> str:
        return "google"


# ══════════════════════════════════════════════════════════════════════════════
#  WHISPER (offline)
# ══════════════════════════════════════════════════════════════════════════════

# BCP-47 prefix → Whisper language code
_BCP47_TO_WHISPER: dict[str, str] = {
    "ru": "ru", "en": "en", "de": "de", "fr": "fr", "es": "es",
    "it": "it", "pt": "pt", "pl": "pl", "tr": "tr", "uk": "uk",
    "zh": "zh", "ja": "ja", "ko": "ko", "ar": "ar",
}


class WhisperBackend:
    """
    Offline STT via faster-whisper.
    - 100% free, no API key, no internet required
    - Model pre-loaded at startup for instant first recognition
    - Default: 'base' model — good quality, ~1-3 sec on modern CPU
    Install:  pip install faster-whisper
    """

    # Количество потоков CPU — используем максимум доступных (но не более 8)
    _CPU_THREADS = min(8, (os.cpu_count() or 4))

    def __init__(self):
        self._model       = None
        self._lock        = threading.Lock()
        self._ready       = False
        self._failed      = False
        self._loaded_size: Optional[str] = None

    def _ensure_loaded(self, silent: bool = False):
        size = SETTINGS.get("whisper_model", "base")
        if self._ready and self._loaded_size == size:
            return
        if self._failed and self._loaded_size == size:
            if not silent:
                raise RuntimeError(
                    f"Whisper model '{size}' failed to load.\n"
                    "Run:  pip install faster-whisper"
                )
            return
        with self._lock:
            if self._ready and self._loaded_size == size:
                return
            try:
                from faster_whisper import WhisperModel  # type: ignore
                self._model = WhisperModel(
                    size,
                    device="cpu",
                    compute_type="int8",
                    cpu_threads=self._CPU_THREADS,
                    num_workers=1,
                )
                self._ready = True
                self._failed = False
                self._loaded_size = size
            except Exception as e:
                self._failed = True
                self._ready  = False
                if not silent:
                    raise RuntimeError(
                        f"Whisper model '{size}' could not be loaded: {e}\n"
                        "Run:  pip install faster-whisper"
                    ) from e

    def transcribe(self, audio: sr.AudioData, language: str) -> str:
        """language: BCP-47 e.g. 'ru-RU'. Returns transcribed text with punctuation."""
        self._ensure_loaded()

        wav_bytes = audio.get_wav_data()
        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        try:
            tmp.write(wav_bytes)
            tmp.close()

            lang_key     = language.split("-")[0].lower()
            whisper_lang = _BCP47_TO_WHISPER.get(lang_key, lang_key)

            with self._lock:
                segments, _info = self._model.transcribe(
                    tmp.name,
                    language=whisper_lang,
                    beam_size=1,          # greedy — самый быстрый на CPU
                    best_of=1,
                    temperature=0.0,      # deterministic — без случайности
                    vad_filter=True,      # VAD срезает тишину → быстрее
                    vad_parameters=dict(
                        min_silence_duration_ms=200,   # быстрее реагирует
                        speech_pad_ms=100,
                    ),
                    condition_on_previous_text=False,
                    word_timestamps=False,
                    without_timestamps=True,           # быстрее без таймстампов
                )
                text = " ".join(seg.text.strip() for seg in segments)
            return text.strip()
        finally:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass

    @property
    def name(self) -> str:
        return "whisper"

    @property
    def is_ready(self) -> bool:
         return self._ready

    @property
    def is_failed(self) -> bool:
        return self._failed

    @property
    def is_loading(self) -> bool:
        """True while the model is being loaded in background (not yet ready)."""
        return not self._ready and not self._failed


# ══════════════════════════════════════════════════════════════════════════════
#  FACTORY
# ══════════════════════════════════════════════════════════════════════════════

_openai  = OpenAIBackend()
_google  = GoogleBackend()
_whisper = WhisperBackend()


def get_backend() -> "OpenAIBackend | GoogleBackend | WhisperBackend":
    """Return the active backend based on SETTINGS['stt_backend']."""
    be = SETTINGS.get("stt_backend", "google")
    if be == "openai":
        return _openai
    if be == "whisper":
        return _whisper
    return _google


def openai_available() -> bool:
    """True if openai package is installed."""
    try:
        import openai  # type: ignore  # noqa: F401
        return True
    except ImportError:
        return False


def whisper_available() -> bool:
    """True if faster-whisper package is installed."""
    try:
        import faster_whisper  # type: ignore  # noqa: F401
        return True
    except ImportError:
        return False


def warm_up_whisper():
    """Pre-load Whisper model in background at startup — so first recognition is instant."""
    if SETTINGS.get("stt_backend", "google") == "whisper" and whisper_available():
        threading.Thread(
            target=lambda: _whisper._ensure_loaded(silent=True),
            name="whisper-warmup",
            daemon=True,
        ).start()


def warm_up_punctuator():
    """
    Pre-load the deepmultilingualpunctuation neural model in background.
    Without this, the FIRST recognition has an extra ~3-8 sec delay while
    the model loads. After warmup it runs in ~100ms.
    """
    def _load():
        try:
            from punctuator import auto_punctuate  # type: ignore
            # Run a dummy call to force model load into memory
            auto_punctuate("тест", "ru-RU")
        except Exception:
            pass  # If unavailable, just skip — app still works without it

    threading.Thread(target=_load, name="punctuator-warmup", daemon=True).start()
