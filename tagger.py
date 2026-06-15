"""Теги и метаданные для SpeakIn."""

import re
from datetime import datetime
from typing import List, Tuple

# ── Голосовые теги ────────────────────────────────────────────────────────────
# Паттерн: «тег <название>» или «tag <name>» в начале, конце или середине фразы
_TAG_PATTERN = re.compile(
    r'\b(?:тег|tag)\s+(\S+)',
    re.IGNORECASE | re.UNICODE,
)


def extract_voice_tags(text: str) -> Tuple[str, List[str]]:
    """
    Вырезает голосовые теги из текста.
    Возвращает (очищенный_текст, [теги]).
    """
    tags = []
    for m in _TAG_PATTERN.finditer(text):
        tag = m.group(1).strip(".,!?;:").lower()
        tags.append(tag)
    cleaned = _TAG_PATTERN.sub("", text).strip()
    # Убрать двойные пробелы
    cleaned = re.sub(r'  +', ' ', cleaned)
    cleaned = re.sub(r' ([.,!?])', r'\1', cleaned)
    return cleaned, tags


# ── Автотегирование ────────────────────────────────────────────────────────────
_AUTO_RULES = [
    ("покупки",  re.compile(r'\b(купить|куплю|купи|цена|магазин|магазине|доставка|доставку|заказать|заказ)\b',  re.I)),
    ("дела",     re.compile(r'\b(завтра|план|планирую|сделать|сделай|вечером|утром|нужно|надо|не забыть)\b',   re.I)),
    ("встреча",  re.compile(r'\b(встретиться|встреча|встречу|встречи|перезвони|позвони|перезвонить|созвон)\b', re.I)),
    ("срочно",   re.compile(r'\b(срочно|срочный|срочная|немедленно|сейчас же|asap)\b',                        re.I)),
    ("идея",     re.compile(r'\b(идея|идеи|придумал|придумала|что если|а вдруг|предлагаю)\b',                  re.I)),
    ("проект",   re.compile(r'\b(проект|проекта|проекте|разработка|релиз|дедлайн|задача|задачу)\b',            re.I)),
    ("работа",   re.compile(r'\b(работа|работе|офис|офисе|коллега|начальник|совещание|отчёт|отчет)\b',        re.I)),
    ("личное",   re.compile(r'\b(семья|семье|дома|домой|ребёнок|ребенок|мама|папа|друг|подруга)\b',           re.I)),
]


def auto_tags(text: str) -> List[str]:
    """Возвращает список автоматически определённых тегов."""
    found = []
    for tag, pattern in _AUTO_RULES:
        if pattern.search(text):
            found.append(tag)
    return found


# ── Форматирование метаданных ─────────────────────────────────────────────────
def format_metadata(
    *,
    recorded_at: datetime,
    duration_sec: float | None,
    voice_tags: List[str],
    auto_tags_list: List[str],
    lang: str,
) -> str:
    """Возвращает блок метаданных для вставки в файл."""
    lines = [
        "─" * 40,
        "Метаданные SpeakIn",
        f"Дата и время:  {recorded_at.strftime('%d.%m.%Y %H:%M:%S')}",
        f"Язык записи:   {lang}",
    ]
    if duration_sec is not None:
        m, s = divmod(int(duration_sec), 60)
        lines.append(f"Длительность:  {m}:{s:02d}")
    all_tags = list(dict.fromkeys(voice_tags + auto_tags_list))  # unique, order preserved
    if all_tags:
        lines.append(f"Теги:          {', '.join(all_tags)}")
    lines.append("─" * 40)
    return "\n".join(lines)
