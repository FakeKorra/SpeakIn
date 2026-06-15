<div align="center">

<img src="icon_preview_new.png" width="80" height="80" alt="SpeakIn Logo"/>

# SpeakIn — Voice to Text

**Говори. Получай текст. Мгновенно.**

[![Windows](https://img.shields.io/badge/Windows-10%2F11-0078D6?style=for-the-badge&logo=windows)](https://github.com/FakeKorra/SpeakIn/releases)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)](LICENSE)
[![Release](https://img.shields.io/badge/Release-v1.0-ff69b4?style=for-the-badge)](https://github.com/FakeKorra/SpeakIn/releases/latest)

</div>

---

## 🎙️ О приложении

**SpeakIn** — это приложение для распознавания речи на Windows. Просто говори — текст появляется автоматически. Поддерживает 10 языков, три движка распознавания и работает в системном трее.

<div align="center">

| 🌍 10 языков | ⚡ Быстро | 🔒 Бесплатно | 🖥️ Windows |
|:---:|:---:|:---:|:---:|
| RU, EN, DE, FR, ES, IT, PT, PL, TR, UK | < 2 сек | Google STT бесплатно | 10 / 11 |

</div>

---

## ✨ Возможности

- 🎙️ **Запись голоса** — одна кнопка или горячая клавиша (`Ctrl+Shift+Space`)
- 📝 **Редактор текста** — с историей записей и экспортом в файл
- 🌐 **10 языков интерфейса** — русский, английский и ещё 8 языков
- 🔊 **Три движка STT:**
  - **Google** — бесплатно, онлайн
  - **Whisper** (локальный) — бесплатно, без интернета
  - **OpenAI Whisper API** — максимальная точность
- 🎨 **6 цветовых тем** — синяя, фиолетовая, розовая, красная, жёлтая, бирюзовая
- 🌗 **3 фоновые темы** — чёрная, серая, светлая
- 🔁 **Автовставка** — текст вставляется в активное окно
- 📋 **Автокопирование** — в буфер обмена после записи
- 💬 **Перевод текста** — встроенный переводчик на 14 языков
- 🔔 **Системный трей** — сворачивается, не мешает
- ⌨️ **Голосовые команды пунктуации** — скажи «запятая», «точка», «новый абзац»

---

## 📥 Установка

### Способ 1 — Готовый EXE (рекомендуется)

1. Скачай последний релиз: **[SpeakIn.exe](https://github.com/FakeKorra/SpeakIn/releases/latest)**
2. Распакуй архив
3. Запусти `SpeakIn.exe`

> ⚠️ Windows может показать предупреждение SmartScreen — нажми «Подробнее» → «Выполнить». Это нормально для неподписанных приложений.

### Способ 2 — Из исходников

```bash
git clone https://github.com/FakeKorra/SpeakIn.git
cd SpeakIn
pip install -r requirements.txt
python main.py
```

**Требования:** Python 3.10+, Windows 10/11, микрофон

---

## 🚀 Быстрый старт

1. Запусти приложение
2. Выбери язык записи
3. Нажми **«Начать запись»** или `Ctrl+Shift+Space`
4. Говори
5. Нажми **«Остановить»** — текст появится в редакторе

---

## 🎛️ Движки распознавания

| Движок | Интернет | Цена | Скорость | Точность |
|--------|----------|------|----------|----------|
| Google STT | ✅ Нужен | 🆓 Бесплатно | ⚡ Быстро | ⭐⭐⭐ |
| Whisper (локальный) | ❌ Не нужен | 🆓 Бесплатно | 🐢 Медленнее | ⭐⭐⭐⭐ |
| OpenAI Whisper API | ✅ Нужен | 💳 ~$0.006/мин | ⚡ Очень быстро | ⭐⭐⭐⭐⭐ |

---

## ⌨️ Горячие клавиши

| Клавиша | Действие |
|---------|----------|
| `Ctrl+Shift+Space` | Начать / остановить запись |
| Настраиваемая | Изменить в настройках |

---

## 📸 Скриншоты

> _Скриншоты будут добавлены в ближайшее время_

---

## 🛠️ Технологии

- **Python 3.12** + **Tkinter** — интерфейс
- **PyAudio** — захват микрофона
- **SpeechRecognition** — Google STT
- **faster-whisper** — локальное распознавание
- **Pillow** — графика
- **pystray** — системный трей
- **PyInstaller** — сборка EXE

---

## 👤 Автор

**Абрамов Лев** (Abramov Lev)

- GitHub: [@FakeKorra](https://github.com/FakeKorra)

---

## 📄 Лицензия

MIT License — используй свободно, упоминай автора.

---

<div align="center">

Сделано с ❤️ by **Abramov Lev** · 2026

⭐ Если понравилось — поставь звезду!

</div>
