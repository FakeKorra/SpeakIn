"""История записей с экспортом."""

import datetime, os, threading
from dataclasses import dataclass, field
from typing import List


@dataclass
class Entry:
    text: str
    lang: str
    time: str = field(default_factory=lambda: datetime.datetime.now().strftime("%H:%M"))
    date: str = field(default_factory=lambda: datetime.datetime.now().strftime("%d.%m.%Y"))

    @property
    def words(self) -> int:
        return len(self.text.split())

    @property
    def chars(self) -> int:
        return len(self.text)


class History:
    def __init__(self):
        self._items: List[Entry] = []
        self._lock = threading.Lock()

    def add(self, text: str, lang: str) -> Entry:
        e = Entry(text=text, lang=lang)
        with self._lock:
            self._items.insert(0, e)
        return e

    def clear(self):
        with self._lock:
            self._items.clear()

    def all(self) -> List[Entry]:
        with self._lock:
            return list(self._items)

    def export_txt(self, path: str):
        with self._lock:
            items = list(self._items)
        with open(path, "w", encoding="utf-8") as f:
            f.write("SpeakIn — экспорт истории\n")
            f.write(f"Дата экспорта: {datetime.datetime.now().strftime('%d.%m.%Y %H:%M')}\n")
            f.write("=" * 60 + "\n\n")
            for e in items:
                f.write(f"[{e.date} {e.time}]  {e.lang}\n")
                f.write(e.text + "\n\n")

    def __len__(self):
        with self._lock:
            return len(self._items)
