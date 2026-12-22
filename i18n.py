"""Мова користувача: нею показуються переклади та інтерфейс.

Інтерфейс перекладено українською (рядки в коді) та англійською; для інших мов він англійський.
Тексти запитів до Claude не перекладаються.
"""
import locale
import os

import config

# код: (назва для списку, назва для запиту до Claude)
LANGUAGES = {
    "uk": ("Українська", "українська"), "en": ("English", "англійська"), "he": ("עברית", "іврит"),
    "de": ("Deutsch", "німецька"), "pl": ("Polski", "польська"), "es": ("Español", "іспанська"),
    "fr": ("Français", "французька"), "it": ("Italiano", "італійська"), "pt": ("Português", "португальська"),
    "nl": ("Nederlands", "нідерландська"), "cs": ("Čeština", "чеська"), "sk": ("Slovenčina", "словацька"),
    "ro": ("Română", "румунська"), "lt": ("Lietuvių", "литовська"), "tr": ("Türkçe", "турецька"),
    "ar": ("العربية", "арабська"), "hi": ("हिन्दी", "гінді"), "zh": ("中文", "китайська (спрощена)"),
    "ja": ("日本語", "японська"), "ko": ("한국어", "корейська"), "ru": ("Русский", "російська"),
}

EN = {
    "Встановлюю підтримку відеокарти…": "Installing GPU support…",
    "Запускати на:": "Run on:",
    "Процесорі": "CPU",
    "Відеокарті": "GPU",
    "Протестувати, що швидше": "Test which is faster",
    "Спочатку завантажте Parakeet UK: тест працює на цій моделі.": "Download Parakeet UK first: the test uses that model.",
    "Тестую відеокарту…": "Testing the GPU…",
    "Тестую процесор…": "Testing the CPU…",
    "Процесор": "CPU",
    "Відеокарта": "GPU",
    "{}: не вдалося запустити.": "{}: couldn't run.",
    "{}: запуск {} с; 10 с запису — {} с, 30 с — {} с.": "{}: start {} s; 10 s of audio — {} s, 30 s — {} s.",
    "Вибрано швидший варіант. Натисніть «Зберегти».": "The faster option is selected. Press “Save”.",
    "Збережено. Щоб працювала відеокарта, натисніть «Протестувати».":
        "Saved. Press “Test” to set up the graphics card.",
    "Ctrl+Enter — {}, Esc — закрити": "Ctrl+Enter to {}, Esc to close",
    "Не вдалося розібрати відповідь: {}": "Couldn't parse the answer: {}",
    "«{}»: потрібна одна комбінація з Ctrl, Alt або Win.": "“{}”: needs a single combination with Ctrl, Alt or Win.",
    "{} вибрано двічі.": "{} is chosen twice.",
    "{} уже зайнята ({}). Виберіть іншу.": "{} is already taken ({}). Pick another one.",
    "Перевірити ({} с)": "Test ({} s)",
    " Завантажено {} ГБ.": " Downloaded {} GB.",
    "Не вдалося перевірити клавіші: {}": "Couldn't check the hotkeys: {}",
    "Збережено, але клавіші не призначені: {}": "Saved, but the hotkeys weren't assigned: {}",
    "Завантажую {} ({})…": "Downloading {} ({})…",
    "Клавіша {} зайнята. Виберіть іншу в налаштуваннях.": "Hotkey {} is taken. Pick another one in settings.",
    "Перекласти моє повідомлення": "Translate my message",
    "Перекласти чуже і відповісти": "Translate theirs and reply",
    "Диктування (тримати)": "Dictation (hold)",
    "≈2,5 ГБ": "≈2.5 GB",
    "≈1,6 ГБ": "≈1.6 GB",
    "Українська з англійськими словами. Швидка на процесорі.": "Ukrainian with English words. Fast on a CPU.",
    "Англійські слова часто пише кирилицею. Повільніша.": "Often writes English words in Cyrillic. Slower.",
    "Моя мова (переклади та інтерфейс)": "My language (translations and interface)",
    "Використовувати мову системи": "Use the system language",
    "Завершити диктування (Enter)": "Stop dictation (Enter)",
    "Виправити: що змінити в перекладі": "Fix: what to change in the translation",
    "Зберегти заготовку": "Save preset",
    "Запитати: питання про переклад": "Ask: a question about the translation",
    "вставити в поле": "paste into the field",
    "копіювати й закрити": "copy and close",
    "Нічого не виділено: відповідаю за знімком вікна.": "Nothing selected: replying from a screenshot of the window.",
    "🎙 Говоріть… Enter — завершити, Esc — скасувати": "🎙 Speak… Enter to finish, Esc to cancel",
    "Розпізнаю…": "Recognizing…",
    "Нова заготовка": "New preset",
    "Назва кнопки:": "Button name:",
    "Claude не відповів за 90 секунд.": "Claude didn't answer within 90 seconds.",
    "Диктування": "Dictation",
    "🎙 Говоріть… відпустіть клавіші — вставиться, Esc — скасувати": "🎙 Speak… release the keys to paste, Esc to cancel",
    "Модель не встановлена: виберіть її в налаштуваннях VibeChatting.": "No model installed: pick one in VibeChatting settings.",
    "Використання: vibechatting.py mine|theirs|dictate": "Usage: vibechatting.py mine|theirs|dictate",
    "Забагато тексту: курсор точно в полі вводу?": "Too much text: is the cursor really in an input field?",
    "Не вдалося зняти вікно. Виділіть текст.": "Couldn't capture the window. Select some text.",
    "Мої повідомлення на:": "My messages in:",
    "Переклад": "Translation",
    "Копіювати відповідь": "Copy reply",
    "Не вдалося увімкнути мікрофон.": "Couldn't turn on the microphone.",
    "Нічого не почув. Закрийте вікно й спробуйте ще раз.": "Heard nothing. Close the window and try again.",
    "Спочатку напишіть у полі «Виправити» те, що треба зберегти.": "First type what to save into the “Fix” field.",
    "Думаю…": "Thinking…",
    "Не вдалося запустити claude. Перевірте, чи встановлений Claude Code.": "Couldn't start claude. Check that Claude Code is installed.",
    "claude завершився без відповіді": "claude exited without an answer",
    "Поставте курсор у поле з текстом.": "Put the cursor in a field with text.",
    "Спочатку виділіть текст.": "Select some text first.",
    "Пропозиція відповіді (можна редагувати)": "Suggested reply (editable)",
    "Вставити": "Paste",
    "Копіювати": "Copy",
    " (без знімка чату)": " (without a screenshot)",
    "Помилка: ": "Error: ",
    "Текст у буфері: вставте Ctrl+V.": "The text is on the clipboard: paste with Ctrl+V.",
    "Помилка розпізнавання: ": "Recognition error: ",
    "Налаштування": "Settings",
    "VibeChatting — налаштування": "VibeChatting — settings",
    "Модель диктування": "Dictation model",
    "Завантажити вибрану": "Download selected",
    "Мікрофон": "Microphone",
    "Системний за замовчуванням": "System default",
    "Перевірка записує звук і показує розпізнаний текст. Спершу збережіть модель.": "The test records audio and shows the recognized text. Save the model first.",
    "Claude Code (переклад)": "Claude Code (translation)",
    "Перевіряю…": "Checking…",
    "Зберегти": "Save",
    "Закрити": "Close",
    "🎙 Говоріть…": "🎙 Speak…",
    "Вийти": "Quit",
    "Прибрати значок": "Remove icon",
    "Гарячі клавіші": "Hotkeys",
    "✓ Усі клавіші вільні.": "✓ All hotkeys are free.",
    "встановлена": "installed",
    "✓ Готово. Натисніть «Зберегти».": "✓ Done. Press “Save”.",
    "Спочатку завантажте модель і натисніть «Зберегти».": "Download a model and press “Save” first.",
    "Нічого не почув: перевірте мікрофон.": "Heard nothing: check the microphone.",
    "Не встановлений. Встановіть Claude Code і запустіть «claude», щоб увійти.": "Not installed. Install Claude Code and run “claude” to sign in.",
    "Не збережено: виправте клавіші.": "Not saved: fix the hotkeys.",
    "Збережено. Модель ще треба завантажити.": "Saved. The model still needs downloading.",
    "✓ Збережено.": "✓ Saved.",
    "Триває завантаження: дочекайтесь, вікно можна згорнути.": "Download in progress: please wait, you can minimize the window.",
    "Без диктування": "No dictation",
    "Готуюсь…": "Preparing…",
    "Не вдалося встановити: ": "Installation failed: ",
    "✓ Встановлений, вхід виконано.": "✓ Installed and signed in.",
    "Встановлений, але вхід не виконано: запустіть «claude» у терміналі.": "Installed but not signed in: run “claude” in a terminal.",
    "Встановлюю бібліотеки…": "Installing libraries…",
    "Готую перетворення моделі (тимчасово ≈2 ГБ бібліотек)…": "Preparing model conversion (≈2 GB of temporary libraries)…",
    "Перетворюю модель (кілька хвилин)…": "Converting the model (a few minutes)…",
    "іншою програмою або Windows": "another program or Windows",
}


def system_language():
    name = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG")
    if not name:  # у Windows цих змінних немає, а назва мови там англійська: Ukrainian_Ukraine
        name = locale.getlocale()[0] or ""
    if name.startswith("Ukrainian"):
        return "uk"
    code = name[:2].lower()
    return code if code in LANGUAGES else "en"


def resolve(choice):
    return choice if choice in LANGUAGES else system_language()


def reload():
    global language
    language = resolve(config.load()["ui_language"])


def prompt_name():
    """Як назвати мову користувача в запиті до Claude."""
    return LANGUAGES[language][1]


def tr(text):
    return text if language == "uk" else EN.get(text, text)


reload()
