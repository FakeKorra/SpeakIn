"""Audio recording and transcription — supports Google (online) and Whisper (offline)."""

import io, wave, threading, re
import pyaudio
import speech_recognition as sr
from config import AUDIO_RATE, AUDIO_CHUNK, AUDIO_CHANNELS, SETTINGS
from stt_backends import get_backend

# Import punctuator — model loads lazily on first transcription, not at startup
try:
    from punctuator import auto_punctuate as _auto_punctuate
    _PUNCT_AVAILABLE = True
except Exception as _e:
    _PUNCT_AVAILABLE = False
    print(f"[recorder] punctuator unavailable: {_e}")
    def _auto_punctuate(text, lang="en-US"):  # type: ignore
        return text

# Voice punctuation commands — all supported languages
# Russian word forms: nominative + accusative + other inflections all mapped
PUNCT_MAP: dict[str, str] = {
    # ── Russian (all inflections Google might return) ─────────────────────────
    "точка":                    ".",
    "точку":                    ".",
    "запятая":                  ",",
    "запятую":                  ",",
    "вопрос":                   "?",
    "вопросительный знак":      "?",
    "вопросительного знака":    "?",
    "восклицательный знак":     "!",
    "восклицательного знака":   "!",
    "восклицательный":          "!",
    "восклицание":              "!",
    "двоеточие":                ":",
    "двоеточия":                ":",
    "точка с запятой":          ";",
    "точку с запятой":          ";",
    "многоточие":               "...",
    "многоточия":               "...",
    "тире":                     " — ",
    "длинное тире":             " — ",
    "дефис":                    "-",
    "дефиса":                   "-",
    "скобка открыть":           "(",
    "открыть скобку":           "(",
    "открываю скобку":          "(",
    "открой скобку":            "(",
    "скобка закрыть":           ")",
    "закрыть скобку":           ")",
    "закрываю скобку":          ")",
    "закрой скобку":            ")",
    "открытая скобка":          "(",
    "закрытая скобка":          ")",
    "кавычки открыть":          '"',
    "открыть кавычки":          '"',
    "кавычки закрыть":          '"',
    "закрыть кавычки":          '"',
    "кавычка":                  '"',
    "новая строка":             "\n",
    "новую строку":             "\n",
    "новый абзац":              "\n\n",
    "новый параграф":           "\n\n",
    "абзац":                    "\n\n",
    # ── English ───────────────────────────────────────────────────────────────
    "period":                   ".",
    "full stop":                ".",
    "comma":                    ",",
    "question mark":            "?",
    "exclamation mark":         "!",
    "exclamation point":        "!",
    "colon":                    ":",
    "semicolon":                ";",
    "ellipsis":                 "...",
    "dash":                     " — ",
    "em dash":                  " — ",
    "hyphen":                   "-",
    "open bracket":             "(",
    "close bracket":            ")",
    "open parenthesis":         "(",
    "close parenthesis":        ")",
    "quote":                    '"',
    "open quote":               '"',
    "close quote":              '"',
    "new line":                 "\n",
    "new paragraph":            "\n\n",
    # ── German ────────────────────────────────────────────────────────────────
    "punkt":                    ".",
    "komma":                    ",",
    "fragezeichen":             "?",
    "ausrufezeichen":           "!",
    "doppelpunkt":              ":",
    "strichpunkt":              ";",
    "semikolon":                ";",
    "auslassungszeichen":       "...",
    "gedankenstrich":           " — ",
    "bindestrich":              "-",
    "klammer auf":              "(",
    "klammer zu":               ")",
    "neue zeile":               "\n",
    "neuer absatz":             "\n\n",
    # ── French ────────────────────────────────────────────────────────────────
    "point":                    ".",
    "virgule":                  ",",
    "point d'interrogation":    "?",
    "point d exclamation":      "!",
    "deux points":              ":",
    "point virgule":            ";",
    "points de suspension":     "...",
    "tiret":                    " — ",
    "trait d union":            "-",
    "parenthese ouvrante":      "(",
    "parenthese fermante":      ")",
    "nouvelle ligne":           "\n",
    "nouveau paragraphe":       "\n\n",
    # ── Spanish ───────────────────────────────────────────────────────────────
    "punto":                    ".",
    "coma":                     ",",
    "signo de interrogacion":   "?",
    "signo de exclamacion":     "!",
    "dos puntos":               ":",
    "punto y coma":             ";",
    "puntos suspensivos":       "...",
    "guion":                    "-",
    "guion largo":              " — ",
    "parentesis abrir":         "(",
    "parentesis cerrar":        ")",
    "nueva linea":              "\n",
    "nuevo parrafo":            "\n\n",
    # ── Italian ───────────────────────────────────────────────────────────────
    "punto fermo":              ".",
    "virgola":                  ",",
    "punto interrogativo":      "?",
    "punto esclamativo":        "!",
    "due punti":                ":",
    "punto e virgola":          ";",
    "puntini di sospensione":   "...",
    "trattino":                 "-",
    "trattino lungo":           " — ",
    "parentesi aperta":         "(",
    "parentesi chiusa":         ")",
    "nuova riga":               "\n",
    "nuovo paragrafo":          "\n\n",
    # ── Portuguese ────────────────────────────────────────────────────────────
    "ponto final":              ".",
    "ponto":                    ".",
    "vírgula":                  ",",
    "ponto de interrogacao":    "?",
    "ponto de exclamacao":      "!",
    "ponto e virgula":          ";",
    "reticencias":              "...",
    "travessao":                " — ",
    "hifen":                    "-",
    "parentese abrindo":        "(",
    "parentese fechando":       ")",
    "nova linha":               "\n",
    "novo paragrafo":           "\n\n",
    # ── Polish ────────────────────────────────────────────────────────────────
    "kropka":                   ".",
    "przecinek":                ",",
    "znak zapytania":           "?",
    "wykrzyknik":               "!",
    "dwukropek":                ":",
    "srednik":                  ";",
    "wielokropek":              "...",
    "myslnik":                  " — ",
    "dywiz":                    "-",
    "nawias otworz":            "(",
    "nawias zamknij":           ")",
    "nowa linia":               "\n",
    "nowy akapit":              "\n\n",
    # ── Turkish ───────────────────────────────────────────────────────────────
    "nokta":                    ".",
    "virgul":                   ",",
    "soru isareti":             "?",
    "uyarim isareti":           "!",
    "iki nokta":                ":",
    "noktalı virgul":           ";",
    "uzun cizgi":               " — ",
    "tire":                     "-",
    "parantez ac":              "(",
    "parantez kapat":           ")",
    "yeni satir":               "\n",
    "yeni paragraf":            "\n\n",
    # ── Ukrainian ─────────────────────────────────────────────────────────────
    "крапка":                   ".",
    "крапку":                   ".",
    "кома":                     ",",
    "кому":                     ",",
    "знак питання":             "?",
    "знак оклику":              "!",
    "двокрапка":                ":",
    "крапка з комою":           ";",
    "три крапки":               "...",
    "тире":                     " — ",
    "дефіс":                    "-",
    "дужка відкрити":           "(",
    "дужка закрити":            ")",
    "новий рядок":              "\n",
    "новий абзац":              "\n\n",
}


def _strip_google_punct(text: str) -> str:
    """Strip only trailing punctuation (used when smart_punctuation is OFF)."""
    return re.sub(r'[\s]*[.!?]+\s*$', '', text.strip())


def _clean_google_output(text: str) -> str:
    """
    Сохраняем пунктуацию Google — нейросетевая, хорошо работает для RU/EN/DE/FR/ES.
    Наш движок запускается поверх как дополнение (вводные слова, вопросы).
    Только убираем двойные терминаторы и лишние пробелы.
    """
    text = re.sub(r'  +', ' ', text).strip()
    # убрать двойной терминатор в конце (напр. ".. " или "?!")
    text = re.sub(r'([.!?])\s*[.!?]+\s*$', r'\1', text)
    return text


def apply_punct_commands(text: str) -> str:
    """Replace spoken punctuation commands with actual punctuation marks."""
    if not SETTINGS.get("punctuation_cmds", True):
        return text

    # Openers that can appear at position 0 (attach to NEXT word)
    _OPENERS = {"(", '"', "«", "„"}

    words = text.split()
    result: list[str] = []
    pending_opener: str = ""   # opener waiting to prepend to next word
    i = 0
    while i < len(words):
        matched = False
        # Try longest match first (4 → 3 → 2 → 1 words)
        for span in (4, 3, 2, 1):
            if i + span > len(words):
                continue
            phrase = " ".join(words[i:i + span]).lower().strip(".,!?;:")
            if phrase in PUNCT_MAP:
                punct = PUNCT_MAP[phrase]
                if punct in ("\n", "\n\n"):
                    result.append(punct)
                elif punct in _OPENERS:
                    pending_opener += punct
                elif result:
                    last = result[-1].rstrip()
                    clean_punct = punct.rstrip()
                    if not last.rstrip(".!?,;:—").endswith(clean_punct.strip()):
                        result[-1] = last + clean_punct
                    else:
                        result[-1] = last
                i += span
                matched = True
                break
        if not matched:
            word = words[i]
            if pending_opener:
                word = pending_opener + word
                pending_opener = ""
            result.append(word)
            i += 1

    # Re-join; collapse spaces around newlines; fix double spaces from em-dash
    joined = " ".join(result)
    joined = re.sub(r' *\n *', '\n', joined)
    joined = re.sub(r'  +', ' ', joined)
    return joined


def auto_capitalize(text: str) -> str:
    if not text:
        return text
    return text[0].upper() + text[1:]


QUESTION_WORDS_RU   = {"кто","что","где","когда","зачем","почему","как","какой","какая","какое","какие","сколько","чей","чья","чьё","чьи","куда","откуда","который","которая"}
QUESTION_WORDS_EN   = {"who","what","where","when","why","how","which","whose","whom"}
QUESTION_WORDS_OTHER= {"wo","wer","wie","warum","welche","quand","qui","pourquoi","comment","donde","cuando","quien","porque","dove","quando","chi","perché","como","quem","porque"}
QUESTION_PARTICLE_RU= {"ли","разве","неужели"}


def _is_question(text: str) -> bool:
    if text.endswith("?"):
        return False   # already has one
    words = [w.strip(".,!?;:").lower() for w in text.split()]
    if not words:
        return False
    first = words[0]
    if (first in QUESTION_WORDS_RU or first in QUESTION_WORDS_EN
            or first in QUESTION_WORDS_OTHER):
        return True
    for w in words:
        if w in QUESTION_PARTICLE_RU:
            return True
    return False


def postprocess(text: str, lang_code: str = "en-US") -> str:
    """Full post-processing of recognized text."""
    # Voice commands always run first (replaces spoken "запятая" → ",")
    text = apply_punct_commands(text)

    smart = SETTINGS.get("smart_punctuation", True) and _PUNCT_AVAILABLE
    if smart:
        # Deep model + rules handle capitalization, punctuation, question marks
        text = _auto_punctuate(text, lang_code)
    else:
        # Legacy minimal pipeline
        if SETTINGS.get("auto_capitalize", True):
            text = auto_capitalize(text)
        if SETTINGS.get("auto_question", True) and _is_question(text):
            text = text.rstrip(". ") + "?"

    return text.strip()


class Recorder:
    FORMAT = pyaudio.paInt16

    def __init__(self):
        self._pa = pyaudio.PyAudio()
        self._recording = False
        self._frames: list[bytes] = []
        self._level = 0.0

    def start(self):
        self._recording = True
        self._frames    = []
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        try:
            stream = self._pa.open(
                format=self.FORMAT, channels=AUDIO_CHANNELS,
                rate=AUDIO_RATE, input=True,
                frames_per_buffer=AUDIO_CHUNK,
            )
            while self._recording:
                self._frames.append(
                    stream.read(AUDIO_CHUNK, exception_on_overflow=False))
            stream.stop_stream()
            stream.close()
        except Exception as e:
            self._recording = False
            raise RuntimeError(f"Microphone error: {e}") from e

    def cancel(self):
        """Stop recording and discard all frames — no transcription."""
        self._recording = False
        self._frames = []
        self._level  = 0.0   # сбрасываем уровень чтобы overlay не мигал

    def stop(self) -> "sr.AudioData | None":
        self._recording = False
        if not self._frames:
            return None
        buf = io.BytesIO()
        wf  = wave.open(buf, "wb")
        wf.setnchannels(AUDIO_CHANNELS)
        wf.setsampwidth(self._pa.get_sample_size(self.FORMAT))
        wf.setframerate(AUDIO_RATE)
        wf.writeframes(b"".join(self._frames))
        wf.close()
        buf.seek(0)
        return sr.AudioData(buf.read(), AUDIO_RATE, 2)

    def transcribe(self, audio: "sr.AudioData", language: str) -> str:
        backend = get_backend()
        raw = backend.transcribe(audio, language)

        smart = SETTINGS.get("smart_punctuation", True)
        if backend.name == "google":
            if smart:
                # Strip Google's auto-punctuation entirely so our rule engine
                # can re-punctuate cleanly without conflicts or double-commas.
                raw = _clean_google_output(raw)
            else:
                raw = _strip_google_punct(raw)

        result = postprocess(raw, lang_code=language)
        return result

    @property
    def audio_level(self) -> float:
        """Return 0.0-1.0 RMS level from the latest audio frame."""
        if not self._frames:
            return 0.0
        import struct, math as _m
        data = self._frames[-1]
        n = len(data) // 2
        if n == 0:
            return 0.0
        samples = struct.unpack(f'{n}h', data[:n*2])
        rms = _m.sqrt(sum(s*s for s in samples) / n)
        return min(1.0, rms / 4000)

    @property
    def is_recording(self) -> bool:
        return self._recording

    def close(self):
        self._recording = False
        try: self._pa.terminate()
        except Exception: pass
