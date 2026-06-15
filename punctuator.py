"""
Auto-punctuation pipeline for SpeakIn.

Two-layer design:
  1. DeepPunctuator  -- deepmultilingualpunctuation model (optional)
  2. RuleEngine      -- language-aware rule-based corrections on top
"""

import re
import threading
from typing import Optional


def _lang_family(bcp47: str) -> str:
    return bcp47.split("-")[0].lower() if bcp47 else "en"


class _DeepPunctuatorWrapper:
    def __init__(self):
        self._model  = None
        self._lock   = threading.Lock()
        self._ready  = False
        self._failed = False
        threading.Thread(target=self._bg_load, daemon=True).start()

    def _bg_load(self):
        if self._ready or self._failed:
            return
        with self._lock:
            if self._ready or self._failed:
                return
            try:
                from deepmultilingualpunctuation import PunctuationModel
                self._model = PunctuationModel()
                self._ready = True
            except Exception:
                self._failed = True

    def restore(self, text: str) -> Optional[str]:
        if not self._ready:
            return None
        try:
            with self._lock:
                return self._model.restore_punctuation(text)
        except Exception:
            return None


_deep = _DeepPunctuatorWrapper()


_INTRO = {
    "ru": [
        "само собой разумеется", "без всякого сомнения",
        "с одной стороны", "с другой стороны", "ко всему прочему",
        "по всей видимости", "по всей вероятности",
        "по крайней мере", "во всяком случае", "так или иначе",
        "честно говоря", "откровенно говоря", "проще говоря",
        "короче говоря", "вообще говоря", "собственно говоря",
        "иными словами", "другими словами",
        "в первую очередь", "в конце концов", "в самом деле",
        "прежде всего", "тем не менее", "между прочим",
        "к сожалению", "к счастью", "к тому же",
        "таким образом", "в частности", "в общем",
        "по существу", "по сути", "по-видимому",
        "конечно", "однако", "итак", "следовательно", "наконец",
        "кстати", "видимо", "вероятно", "очевидно", "безусловно",
        "несомненно", "действительно", "пожалуй", "впрочем",
        "разумеется", "естественно", "наверное", "пожалуйста",
        "значит", "словом", "допустим", "предположим", "положим",
        "правда", "признаться", "помнится", "верно", "точнее",
        "во-первых", "во-вторых", "в-третьих", "в-четвёртых",
        "во-пятых", "в-шестых", "например",
    ],
    "uk": [
        "власне кажучи", "іншими словами", "з одного боку",
        "з іншого боку", "таким чином", "між іншим",
        "на жаль", "на щастя", "до речі",
        "однак", "проте", "втім", "отже", "тобто",
        "наприклад", "зокрема", "нарешті", "зрештою",
        "безумовно", "звичайно", "мабуть", "очевидно",
        "насамперед", "по-перше", "по-друге", "по-третє",
    ],
    "be": [
        "аднак", "таму", "такім чынам", "між іншым",
        "на жаль", "на шчасце", "напрыклад", "нарэшце",
        "безумоўна", "відавочна", "па-першае", "па-другое",
    ],
    "kk": [
        "алайда", "сондықтан", "мысалы", "біріншіден", "екіншіден",
        "соңында", "сонымен", "демек",
    ],
    "en": [
        "as a matter of fact", "on the other hand", "on the contrary",
        "as a consequence", "as a result", "what is more",
        "by the way", "by contrast", "first of all", "above all",
        "after all", "at the same time", "at any rate", "at least",
        "of course", "in other words", "in addition", "in conclusion",
        "in fact", "in summary", "in short", "in brief", "in particular",
        "in general", "in turn", "for example", "for instance",
        "to sum up", "to be honest", "to be fair", "to be precise",
        "to begin with",
        "however", "therefore", "moreover", "furthermore",
        "consequently", "additionally", "nevertheless", "nonetheless",
        "otherwise", "meanwhile", "indeed", "certainly",
        "fortunately", "unfortunately", "obviously", "clearly",
        "frankly", "admittedly", "granted", "naturally",
        "understandably", "supposedly", "apparently", "arguably",
        "evidently", "importantly", "interestingly", "notably",
        "remarkably", "specifically", "ultimately", "similarly",
        "alternatively", "accordingly", "subsequently", "conversely",
        "incidentally",
        "first", "second", "third", "fourth", "fifth",
        "finally", "lastly",
    ],
    "de": [
        "mit anderen worten", "auf der anderen seite", "auf der einen seite",
        "im grossen und ganzen", "im allgemeinen", "kurz gesagt",
        "genauer gesagt", "ehrlich gesagt", "unter anderem",
        "zum beispiel", "das heisst", "vor allem", "in der tat",
        "im grunde", "im ubrigen", "zunachst einmal", "zu guter letzt",
        "jedoch", "allerdings", "dennoch", "trotzdem", "daher",
        "deshalb", "folglich", "ausserdem", "ubrigens", "naturlich",
        "selbstverstandlich", "offensichtlich", "schliesslich",
        "tatsachlich", "bekanntlich", "vermutlich", "anscheinend",
        "offenbar", "jedenfalls", "immerhin", "zumindest",
        "einerseits", "andererseits", "gleichwohl", "infolgedessen",
        "erstens", "zweitens", "drittens", "viertens", "funftens",
    ],
    "fr": [
        "quoi qu il en soit", "de toute evidence", "de toute facon",
        "d une part", "d autre part", "a vrai dire", "a mon avis",
        "par exemple", "par consequent", "par ailleurs",
        "en resume", "en conclusion", "en effet", "bien sur",
        "d ailleurs", "en fait", "en revanche", "en outre",
        "en general", "en tout cas", "en somme", "autrement dit",
        "c est-a-dire",
        "cependant", "pourtant", "neanmoins", "toutefois", "donc",
        "ainsi", "evidemment", "naturellement", "certes", "helas",
        "malheureusement", "heureusement", "visiblement",
        "apparemment", "franchement", "effectivement", "notamment",
        "premierement", "deuxiemement", "troisiemement", "enfin",
    ],
    "es": [
        "en primer lugar", "en segundo lugar", "en tercer lugar",
        "por otra parte", "por un lado", "por otro lado",
        "de todas formas", "de todas maneras", "en todo caso",
        "sin embargo", "por lo tanto", "por consiguiente",
        "no obstante", "de hecho", "por ejemplo", "es decir",
        "en resumen", "en conclusion", "por cierto", "en efecto",
        "a proposito", "en general", "en particular",
        "dicho esto", "en otras palabras",
        "ademas", "naturalmente", "evidentemente", "ciertamente",
        "finalmente", "afortunadamente", "desafortunadamente",
        "obviamente", "claramente", "francamente", "realmente",
        "aparentemente", "supuestamente", "lamentablemente",
        "primero", "segundo", "tercero", "cuarto", "quinto",
    ],
    "it": [
        "in primo luogo", "in secondo luogo", "in terzo luogo",
        "d altra parte", "in ogni caso", "in generale", "in particolare",
        "a dire il vero", "per cosi dire", "detto cio",
        "in altre parole", "per di piu", "per esempio",
        "in conclusione", "in effetti", "cioe",
        "tuttavia", "pero", "quindi", "pertanto", "inoltre",
        "comunque", "naturalmente", "ovviamente", "certamente",
        "purtroppo", "fortunatamente", "evidentemente",
        "apparentemente", "effettivamente", "sinceramente", "anzi",
        "innanzitutto", "anzitutto", "infine", "primo", "secondo", "terzo",
    ],
    "pt": [
        "em primeiro lugar", "em segundo lugar", "em terceiro lugar",
        "por outro lado", "de facto", "na verdade", "em geral",
        "em particular", "de qualquer forma", "de qualquer maneira",
        "em outras palavras", "sendo assim",
        "no entanto", "alem disso", "por exemplo", "ou seja",
        "em conclusao", "com efeito",
        "porem", "portanto", "contudo", "assim", "naturalmente",
        "evidentemente", "certamente", "infelizmente",
        "felizmente", "obviamente", "claramente", "francamente",
        "aparentemente", "finalmente",
        "primeiro", "segundo", "terceiro", "quarto",
    ],
    "pl": [
        "z jednej strony", "z drugiej strony", "innymi slowami",
        "co wiecej", "co gorsza", "co prawda", "tak czy inaczej",
        "przede wszystkim", "na przyklad", "to znaczy",
        "w koncu", "na koniec", "w ogole", "w szczegolnosci",
        "w rzeczy samej",
        "jednak", "natomiast", "ponadto", "dlatego", "wiec",
        "oczywiscie", "wreszcie", "niestety", "na szczescie",
        "widocznie", "najwyrazniej", "prawdopodobnie",
        "istotnie", "wlasnie", "zreszta", "poza tym",
        "po pierwsze", "po drugie", "po trzecie",
    ],
    "tr": [
        "bununla birlikte", "ote yandan", "bu nedenle", "bu yuzden",
        "sonuc olarak", "ozetle", "ornegin", "yani", "nitekim",
        "kisacasi", "ayrica", "dahas", "ustelik",
        "bunun yani sira", "her neyse", "her halukarda",
        "acikca", "donust olmak gerekirse",
        "birinci olarak", "ikinci olarak", "son olarak",
        "ancak", "fakat",
    ],
    "zh": [], "ja": [], "ko": [], "ar": [], "hi": [],
}

_SUBORD = {
    "ru": [
        "несмотря на то что", "для того чтобы", "ввиду того что",
        "в связи с тем что", "с учётом того что",
        "в то время как", "между тем как",
        "после того как", "прежде чем", "с тех пор как",
        "до того как", "по мере того как",
        "потому что", "оттого что", "благодаря тому что",
        "так как", "как только", "как будто бы", "как будто",
        "тогда как",
        "который", "которая", "которое", "которые",
        "которых", "которому", "которым", "которой",
        "которого", "которую", "которыми",
        "чтобы", "хотя", "поскольку", "пока", "пусть",
        "если", "когда", "где", "куда", "откуда", "что",
    ],
    "uk": [
        "незважаючи на те що", "для того щоб", "після того як",
        "тому що", "так як",
        "хоча", "поки", "якщо", "коли", "де", "куди", "щоб",
        "який", "яка", "яке", "які", "якого", "якій", "яким",
    ],
    "be": [
        "таму што", "хоць", "пакуль", "калі", "дзе", "каб",
        "які", "якая", "якое", "якія",
    ],
    "en": [
        "even though", "even if", "in order that", "provided that",
        "on condition that", "in the event that",
        "as long as", "as soon as", "as far as", "as if", "so that",
        "now that", "given that",
        "which", "who", "whom", "whose",
        "although", "though", "because", "since", "unless",
        "until", "whenever", "wherever", "whether", "while",
        "whereas", "if", "when", "where", "after", "before",
    ],
    "de": [
        "anstatt dass", "ohne dass", "je nachdem ob",
        "so dass", "sodass",
        "sobald", "nachdem", "solange", "bevor", "damit",
        "falls", "sofern", "seitdem", "wahrend", "wohingegen",
        "obwohl", "obgleich",
        "welcher", "welche", "welches", "welchen", "welchem",
        "weil", "wenn", "als", "ob", "da", "bis", "seit", "dass",
    ],
    "fr": [
        "parce que", "bien que", "quoique", "avant que", "apres que",
        "pour que", "afin que", "pendant que", "alors que",
        "depuis que", "des que", "a condition que", "a moins que",
        "pourvu que", "de sorte que", "de facon que",
        "a mesure que", "jusqu a ce que",
        "dont", "qui", "lequel", "laquelle", "lesquels", "lesquelles",
        "quand", "lorsque", "si", "comme", "tandis que",
    ],
    "es": [
        "antes de que", "despues de que", "para que",
        "con tal de que", "a menos que", "a no ser que",
        "siempre que", "a medida que", "dado que", "ya que",
        "puesto que", "a pesar de que",
        "aunque",
        "quien", "quienes", "cuyo", "cuya", "cuyos", "cuyas",
        "donde", "adonde",
        "porque", "cuando", "si", "mientras", "como",
        "hasta que", "desde que",
    ],
    "it": [
        "prima che", "dopo che", "affinche", "a meno che",
        "a condizione che", "purche", "nel caso che",
        "dal momento che", "visto che",
        "sebbene", "benche", "nonostante che", "appena", "finche",
        "chi", "cui", "il quale", "la quale", "i quali", "le quali",
        "dove", "perche", "quando", "se", "mentre", "come",
    ],
    "pt": [
        "para que", "antes que", "depois que", "a menos que",
        "desde que", "a fim de que", "logo que", "assim que",
        "a medida que", "dado que", "visto que", "posto que",
        "quem", "cujo", "cuja", "cujos", "cujas", "onde",
        "embora", "porque", "quando", "se", "enquanto",
        "como", "conforme", "ate que",
    ],
    "pl": [
        "dlatego ze", "mimo ze", "mimo iz", "po to zeby",
        "w miare jak", "odakd", "skoro", "zanim",
        "chyba ze", "pod warunkiem ze", "o ile",
        "ktory", "ktora", "ktore", "ktorych", "ktoremu", "ktora", "ktorym",
        "gdzie", "dokad", "zeby", "chociaz", "poniewaz",
        "gdy", "kiedy", "jesli", "jezeli", "dopoki", "choc", "ze",
    ],
    "tr": [
        "cunku", "eger", "ki", "diye", "oysa", "oysaki",
    ],
}

_COORD = {
    "ru": ["но", "а", "зато"],
    "uk": ["але", "проте", "зате", "однак"],
    "be": ["але", "аднак", "затое"],
    "en": ["but", "yet", "nor"],
    "de": ["aber", "sondern", "doch", "jedoch"],
    "fr": ["mais", "or"],
    "es": ["pero", "sino"],
    "it": ["ma", "eppure"],
    "pt": ["mas"],
    "pl": ["ale", "lecz"],
    "tr": ["ama", "fakat", "lakin"],
    "kk": ["бірақ", "алайда"],
}

_CONTRACTIONS_EN = {
    r"\barent\b":    "aren't",
    r"\bcant\b":     "can't",
    r"\bcouldnt\b":  "couldn't",
    r"\bdidnt\b":    "didn't",
    r"\bdoesnt\b":   "doesn't",
    r"\bdont\b":     "don't",
    r"\bhadnt\b":    "hadn't",
    r"\bhasnt\b":    "hasn't",
    r"\bhavent\b":   "haven't",
    r"\bhes\b":      "he's",
    r"\bim\b":       "I'm",
    r"\bisnt\b":     "isn't",
    r"\bive\b":      "I've",
    r"\bmightnt\b":  "mightn't",
    r"\bmustnt\b":   "mustn't",
    r"\bshes\b":     "she's",
    r"\bshouldnt\b": "shouldn't",
    r"\bthats\b":    "that's",
    r"\btheres\b":   "there's",
    r"\btheyd\b":    "they'd",
    r"\btheyll\b":   "they'll",
    r"\btheyre\b":   "they're",
    r"\btheyve\b":   "they've",
    r"\bwasnt\b":    "wasn't",
    r"\bwerent\b":   "weren't",
    r"\bweve\b":     "we've",
    r"\bwhats\b":    "what's",
    r"\bwhos\b":     "who's",
    r"\bwont\b":     "won't",
    r"\bwouldnt\b":  "wouldn't",
    r"\byoud\b":     "you'd",
    r"\byoull\b":    "you'll",
    r"\byouve\b":    "you've",
}

_MULTI_WORD_FIX = [
    "потому что", "так как", "как только", "как будто бы", "как будто",
    "для того чтобы", "несмотря на то что", "ввиду того что",
    "в связи с тем что", "с учётом того что", "в то время как",
    "после того как", "прежде чем", "с тех пор как", "до того как",
    "по мере того как", "оттого что", "благодаря тому что", "тогда как",
    "незважаючи на те що", "після того як",
    "even though", "even if", "in order that", "provided that",
    "as long as", "as soon as", "as far as", "so that",
    "so dass", "je nachdem ob", "anstatt dass", "ohne dass",
    "parce que", "bien que", "avant que", "apres que", "pour que",
    "afin que", "pendant que", "a condition que", "a moins que",
    "de sorte que", "a mesure que",
    "antes de que", "despues de que", "para que", "a menos que",
    "con tal de que", "siempre que", "a medida que",
    "prima che", "dopo che", "a meno che", "a condizione che",
    "dal momento che",
    "antes que", "depois que", "a fim de que", "logo que", "assim que",
    "dlatego ze", "mimo ze", "po to zeby", "w miare jak",
    "chyba ze", "pod warunkiem ze",
]


class RuleEngine:

    def process(self, text, lang="en"):
        lang = _lang_family(lang)
        if not text or not text.strip():
            return text
        text = text.strip()
        text = self._fix_contractions(text, lang)
        text = self._add_intro_commas(text, lang)
        text = self._add_subord_commas(text, lang)
        text = self._add_coord_commas(text, lang)
        text = self._capitalize_sentences(text, lang)
        text = self._ensure_terminal(text, lang)
        text = re.sub(r" {2,}", " ", text)
        text = re.sub(r",{2,}", ",", text)
        return text.strip()

    def _add_intro_commas(self, text, lang):
        phrases = _INTRO.get(lang, _INTRO.get("en", []))
        for phrase in sorted(phrases, key=len, reverse=True):
            esc = re.escape(phrase)
            pat_mid = re.compile(
                r'(?<=\w)(\s+)(' + esc + r')(?!\s*[,;:!?.])(\s+\w)',
                re.IGNORECASE | re.UNICODE,
            )
            text = pat_mid.sub(r', \2,\3', text)
            pat_start = re.compile(
                r'(?<![,\w])\b(' + esc + r')(?!\s*[,;:!?.])(\s+\w)',
                re.IGNORECASE | re.UNICODE,
            )
            text = pat_start.sub(r'\1,\2', text)
            pat_end = re.compile(
                r'(?<=\w)(\s+)(' + esc + r')(?!\s*[,;:!?.])\s*$',
                re.IGNORECASE | re.UNICODE,
            )
            text = pat_end.sub(r', \2', text)
        for phrase in sorted(phrases, key=len, reverse=True):
            if ' ' not in phrase:
                continue
            broken = r',?\s+'.join(re.escape(w) for w in phrase.split())
            text = re.sub(r'\b' + broken + r'\b', phrase, text,
                          flags=re.IGNORECASE | re.UNICODE)
        return text

    def _add_coord_commas(self, text, lang):
        conjs = _COORD.get(lang, [])
        for conj in conjs:
            pat = re.compile(
                r'(?<=\w)(\s+)(' + re.escape(conj) + r')(\s+)',
                re.IGNORECASE | re.UNICODE,
            )
            text = pat.sub(r', \2\3', text)
        return text

    def _add_subord_commas(self, text, lang):
        conjs = _SUBORD.get(lang, [])
        for conj in sorted(conjs, key=len, reverse=True):
            pat = re.compile(
                r'(?<=\w)(\s+)(' + re.escape(conj) + r')(\s+)',
                re.IGNORECASE | re.UNICODE,
            )
            text = pat.sub(r', \2\3', text)
        for phrase in sorted(_MULTI_WORD_FIX, key=len, reverse=True):
            broken = r',?\s+'.join(re.escape(w) for w in phrase.split())
            text = re.sub(r'\b' + broken + r'\b', phrase, text,
                          flags=re.IGNORECASE | re.UNICODE)
        return text

    def _fix_contractions(self, text, lang):
        if lang != "en":
            return text
        for pat, repl in _CONTRACTIONS_EN.items():
            text = re.sub(pat, repl, text, flags=re.IGNORECASE)
        return text

    def _capitalize_sentences(self, text, lang):
        def _cap(m):
            return m.group(1) + m.group(2).upper()
        text = re.sub(r'([.!?]\s+)(\w)', _cap, text)
        if text:
            text = text[0].upper() + text[1:]
        text = re.sub(r'(?<!\w)i(?!\w)', 'I', text)
        return text

    _Q_FIRST_RU = frozenset(["кто", "что", "где", "когда", "зачем", "почему",
                              "как", "какой", "какая", "какое", "какие",
                              "сколько", "чей", "чья", "чьё", "чьи",
                              "куда", "откуда", "который", "которая",
                              "разве", "неужели"])
    _Q_FIRST_EN = frozenset(["who", "what", "where", "when", "why", "how",
                              "which", "whose", "whom"])
    _Q_FIRST_DE = frozenset(["wann", "was", "wo", "wer", "wie", "warum",
                              "welche", "welcher", "welches", "welchem",
                              "welchen", "wohin", "woher", "wen", "wem", "wessen"])
    _Q_FIRST_FR = frozenset(["quand", "que", "ou", "qui", "comment", "pourquoi",
                              "quel", "quelle", "quels", "quelles", "combien"])
    _Q_FIRST_ES = frozenset(["cuando", "cuanto", "que", "donde", "quien",
                              "como", "cual", "cuales", "cuanta", "cuantos", "cuantas"])
    _Q_PART_RU  = frozenset(["ли", "разве", "неужели"])

    def _ensure_terminal(self, text, lang):
        if not text:
            return text
        if text[-1] not in ".!?…":
            words = [w.strip(".,!?;:—").lower() for w in text.split()]
            first = words[0] if words else ""
            is_q = (
                (lang == "ru" and (first in self._Q_FIRST_RU or
                                   any(w in self._Q_PART_RU for w in words)))
                or (lang == "en" and first in self._Q_FIRST_EN)
                or (lang == "de" and first in self._Q_FIRST_DE)
                or (lang == "fr" and first in self._Q_FIRST_FR)
                or (lang == "es" and first in self._Q_FIRST_ES)
            )
            text += "?" if is_q else "."
        return text


_rule_engine = RuleEngine()


def postprocess(text, lang_code="ru-RU"):
    return _rule_engine.process(text, _lang_family(lang_code))


def auto_punctuate(text, lang_code="ru-RU"):
    return postprocess(text, lang_code)
