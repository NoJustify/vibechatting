#!/usr/bin/env python3
"""Вікно налаштувань: клавіші, модель диктування, мікрофон, Claude Code.

settings.py          — відкрити вікно
settings.py --tray   — сидіти значком у треї
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PyQt6.QtCore import QProcess, Qt, QTimer
from PyQt6.QtGui import QIcon, QKeySequence
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QGridLayout, QGroupBox,
                             QHBoxLayout, QKeySequenceEdit, QLabel, QMenu, QProgressBar, QPushButton,
                             QRadioButton, QStyle, QSystemTrayIcon, QVBoxLayout)

import config
import i18n
import models
import system
from i18n import tr

HERE = Path(__file__).parent
TEST_SECONDS = 5


def label(text="", dim=False):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    widget.setEnabled(not dim)
    return widget


def hotkey_problem(hotkeys):
    """Чому ці клавіші не можна зберегти, або порожньо."""
    for mode, name in config.HOTKEY_NAMES.items():
        shortcut = hotkeys[mode]
        if not system.key_code(shortcut) or not any(m in shortcut for m in ("Ctrl+", "Alt+", "Meta+")):
            return tr("«{}»: потрібна одна комбінація з Ctrl, Alt або Win.").format(tr(name))
        if list(hotkeys.values()).count(shortcut) > 1:
            return tr("{} вибрано двічі.").format(shortcut)
        owner = system.hotkey_owner(shortcut)
        if owner:
            return tr("{} уже зайнята ({}). Виберіть іншу.").format(shortcut, owner)
    return ""


def app_icon():
    fallback = QApplication.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogContentsView)
    return QIcon.fromTheme("accessories-dictionary", fallback)


class Settings(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("VibeChatting — налаштування"))
        self.setWindowIcon(app_icon())
        self.setMinimumWidth(520)
        self.settings = config.load()
        self.installer = self.recorder = self.recognizer = self.claude = self.bench = None
        layout = QVBoxLayout(self)

        box = QGroupBox(tr("Моя мова (переклади та інтерфейс)"))
        row = QHBoxLayout(box)
        self.language = QComboBox()
        for code, (name, _) in i18n.LANGUAGES.items():
            self.language.addItem(name, code)
        self.language.setCurrentIndex(self.language.findData(i18n.resolve(self.settings["ui_language"])))
        self.system_language = QCheckBox(tr("Використовувати мову системи"))
        self.system_language.toggled.connect(self.follow_system)
        self.system_language.setChecked(self.settings["ui_language"] not in i18n.LANGUAGES)
        row.addWidget(self.language, 1)
        row.addWidget(self.system_language)
        layout.addWidget(box)

        box, grid = QGroupBox(tr("Гарячі клавіші")), QGridLayout()
        box.setLayout(grid)
        self.edits = {}
        for row, (mode, name) in enumerate(config.HOTKEY_NAMES.items()):
            edit = QKeySequenceEdit(QKeySequence(self.settings["hotkeys"][mode],
                                                 QKeySequence.SequenceFormat.PortableText))
            edit.setMaximumSequenceLength(1)
            edit.keySequenceChanged.connect(self.check_hotkeys)
            self.edits[mode] = edit
            grid.addWidget(QLabel(tr(name)), row, 0)
            grid.addWidget(edit, row, 1)
        self.hotkey_status = label()
        grid.addWidget(self.hotkey_status, len(self.edits), 0, 1, 2)
        layout.addWidget(box)

        box = QGroupBox(tr("Модель диктування"))
        column = QVBoxLayout(box)
        self.group, self.radios = QButtonGroup(self), {}
        for model, info in [*models.MODELS.items(), ("", None)]:
            radio = QRadioButton()
            radio.setChecked(self.settings["model"] == model)
            self.group.addButton(radio)
            self.radios[model] = radio
            column.addWidget(radio)
            if info:
                column.addWidget(label(tr(info["about"]), dim=True))
        row = QHBoxLayout()
        self.download = QPushButton(tr("Завантажити вибрану"))
        self.download.clicked.connect(self.install_model)
        row.addWidget(self.download)
        row.addStretch()
        column.addLayout(row)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.hide()
        column.addWidget(self.progress)
        self.model_status = label()
        column.addWidget(self.model_status)
        self.group.buttonClicked.connect(self.refresh_models)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("Запускати на:")))
        self.device = QComboBox()
        self.device.addItem(tr("Процесорі"), "cpu")
        self.device.addItem(tr("Відеокарті"), "gpu")
        self.device.setCurrentIndex(max(0, self.device.findData(self.settings["device"])))
        row.addWidget(self.device, 1)
        self.speed = QPushButton(tr("Протестувати, що швидше"))
        self.speed.clicked.connect(self.start_speed_test)
        row.addWidget(self.speed)
        if sys.platform == "darwin":  # збірку для відеокарти Mac ще не перевірено
            self.device.setEnabled(False)
            self.speed.setEnabled(False)
        column.addLayout(row)
        self.speed_status = label()
        column.addWidget(self.speed_status)
        layout.addWidget(box)

        box = QGroupBox(tr("Мікрофон"))
        column = QVBoxLayout(box)
        self.microphone = QComboBox()
        self.microphone.addItem(tr("Системний за замовчуванням"), "")
        for source, name in system.microphones():
            self.microphone.addItem(name, source)
        self.microphone.setCurrentIndex(max(0, self.microphone.findData(self.settings["microphone"])))
        column.addWidget(self.microphone)
        row = QHBoxLayout()
        self.test = QPushButton(tr("Перевірити ({} с)").format(TEST_SECONDS))
        self.test.clicked.connect(self.start_test)
        row.addWidget(self.test)
        row.addStretch()
        column.addLayout(row)
        self.test_status = label(tr("Перевірка записує звук і показує розпізнаний текст. Спершу збережіть модель."))
        column.addWidget(self.test_status)
        layout.addWidget(box)

        box = QGroupBox(tr("Claude Code (переклад)"))
        row = QHBoxLayout(box)
        self.claude_status = label(tr("Перевіряю…"))
        row.addWidget(self.claude_status, 1)
        layout.addWidget(box)

        row = QHBoxLayout()
        self.save_status = label()
        row.addWidget(self.save_status, 1)
        self.save_button = QPushButton(tr("Зберегти"))
        self.save_button.clicked.connect(self.save)
        row.addWidget(self.save_button)
        close = QPushButton(tr("Закрити"))
        close.clicked.connect(self.close)
        row.addWidget(close)
        layout.addLayout(row)

        self.refresh_models()
        self.check_hotkeys()
        self.check_claude()

    def follow_system(self, on):
        self.language.setEnabled(not on)
        if on:
            self.language.setCurrentIndex(self.language.findData(i18n.system_language()))

    def hotkeys(self):
        return {mode: edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText)
                for mode, edit in self.edits.items()}

    def check_hotkeys(self):
        try:
            problem = hotkey_problem(self.hotkeys())
        except Exception as e:
            problem = tr("Не вдалося перевірити клавіші: {}").format(e)
        self.hotkey_status.setText(problem or tr("✓ Усі клавіші вільні."))
        return not problem

    def selected_model(self):
        return next(model for model, radio in self.radios.items() if radio.isChecked()) \
            if self.group.checkedButton() else ""

    def refresh_models(self):
        for model, radio in self.radios.items():
            info = models.MODELS.get(model)
            state = tr("встановлена") if info and models.installed(model) else info and tr(info["size"])
            radio.setText(f"{info['name']} — {state}" if info else tr("Без диктування"))
            radio.setEnabled(not self.installer)
        model = self.selected_model()
        self.download.setEnabled(bool(model) and not self.installer and not models.installed(model))

    def install_model(self):
        self.installer = QProcess(self)
        self.installer.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.installer.readyReadStandardOutput.connect(self.install_output)
        self.installer.finished.connect(self.install_finished)
        self.model = self.selected_model()
        self.log = ""
        self.progress.show()
        self.refresh_models()
        self.installer.start(sys.executable, ["-u", str(HERE / "models.py"), self.model])
        self.ticker = QTimer(self, interval=1000)
        self.ticker.timeout.connect(self.install_size)
        self.ticker.start()

    def install_output(self):
        self.log = (self.log + bytes(self.installer.readAllStandardOutput()).decode(errors="replace"))[-2000:]
        self.install_size()

    def install_size(self):
        stages = [line for line in self.log.splitlines() if line.endswith("…")]
        size = sum(f.stat().st_size for f in models.folder(self.model).rglob("*") if f.is_file())
        done = tr(" Завантажено {} ГБ.").format(f"{size / 1e9:.2f}") if size else ""
        self.model_status.setText((stages[-1] if stages else tr("Готуюсь…")) + done)

    def install_finished(self, code):
        self.ticker.stop()
        self.progress.hide()
        self.installer = None
        self.model_status.setText(tr("✓ Готово. Натисніть «Зберегти».") if code == 0 and models.installed(self.model)
                                  else tr("Не вдалося встановити: ") + self.log[-500:])
        self.refresh_models()

    def start_speed_test(self):
        if not models.installed("parakeet-uk"):
            self.speed_status.setText(tr("Спочатку завантажте Parakeet UK: тест працює на цій моделі."))
            return
        self.speed.setEnabled(False)
        self.results = {}
        if models.gpu_ready():
            self.measure("cpu")
        else:
            self.speed_status.setText(tr("Встановлюю підтримку відеокарти…"))
            self.run_bench(sys.executable, [str(HERE / "models.py"), "gpu"], lambda code: self.measure("cpu"))

    def run_bench(self, program, arguments, then):
        self.bench = QProcess(self)
        self.bench.finished.connect(then)
        self.bench.start(program, arguments)

    def measure(self, device):
        self.speed_status.setText(tr("Тестую відеокарту…") if device == "gpu" else tr("Тестую процесор…"))
        self.run_bench(str(config.VENV_PYTHON), [str(HERE / "speedtest.py"), device],
                       lambda code: self.measured(device, code))

    def measured(self, device, code):
        try:
            self.results[device] = json.loads(bytes(self.bench.readAllStandardOutput()).decode().splitlines()[-1])
        except (ValueError, IndexError):
            self.results[device] = None
        if device == "cpu":
            self.measure("gpu")
            return
        self.speed.setEnabled(True)
        lines, total = [], {}
        for name, label_text in (("cpu", tr("Процесор")), ("gpu", tr("Відеокарта"))):
            r = self.results[name]
            if not r:
                lines.append(tr("{}: не вдалося запустити.").format(label_text))
                continue
            lines.append(tr("{}: запуск {} с; 10 с запису — {} с, 30 с — {} с.").format(
                label_text, *(f"{r[key]:.2f}" for key in ("load", "10", "30"))))
            total[name] = r["10"] + r["30"]
        if total:
            best = min(total, key=total.get)
            self.device.setCurrentIndex(self.device.findData(best))
            lines.append(tr("Вибрано швидший варіант. Натисніть «Зберегти»."))
        self.speed_status.setText("\n".join(lines))
        self.adjustSize()

    def start_test(self):
        model = config.load()["model"]
        if not models.installed(model):
            self.test_status.setText(tr("Спочатку завантажте модель і натисніть «Зберегти»."))
            return
        self.audio_dir = tempfile.TemporaryDirectory()
        self.audio = str(Path(self.audio_dir.name) / "test.wav")
        self.recorder = QProcess(self)
        self.recorder.start(*system.record_command(self.audio, self.microphone.currentData()))
        if not self.recorder.waitForStarted(3000):
            self.test_status.setText(tr("Не вдалося увімкнути мікрофон."))
            return
        self.test.setEnabled(False)
        self.test_status.setText(tr("🎙 Говоріть…"))
        QTimer.singleShot(TEST_SECONDS * 1000, self.recognize)

    def recognize(self):
        if self.recorder.state() == QProcess.ProcessState.NotRunning:  # запис обірвався сам
            self.test_status.setText(tr("Не вдалося увімкнути мікрофон."))
            self.test.setEnabled(True)
            self.audio_dir.cleanup()
            return
        system.stop_recording(self.recorder)
        self.recorder.waitForFinished(3000)
        self.test_status.setText(tr("Розпізнаю…"))
        self.recognizer = QProcess(self)
        self.recognizer.finished.connect(self.recognized)
        self.recognizer.start(str(config.VENV_PYTHON), [str(HERE / "dictate.py")])
        self.recognizer.write((self.audio + "\n").encode())
        self.recognizer.closeWriteChannel()

    def recognized(self):
        out = bytes(self.recognizer.readAllStandardOutput()).decode(errors="replace").strip()
        err = bytes(self.recognizer.readAllStandardError()).decode(errors="replace").strip()
        try:
            text = json.loads(out.splitlines()[-1])["text"] or tr("Нічого не почув: перевірте мікрофон.")
        except (ValueError, IndexError, KeyError):
            text = tr("Помилка розпізнавання: ") + err[-400:]
        self.test_status.setText(text)
        self.test.setEnabled(True)
        self.audio_dir.cleanup()

    def check_claude(self):
        claude = config.claude()
        if not claude:
            self.claude_status.setText(tr("Не встановлений. Встановіть Claude Code і запустіть «claude», щоб увійти."))
            return
        self.claude = QProcess(self)
        self.claude.finished.connect(lambda code: self.claude_status.setText(
            tr("✓ Встановлений, вхід виконано.") if code == 0
            else tr("Встановлений, але вхід не виконано: запустіть «claude» у терміналі.")))
        self.claude.start(claude, ["auth", "status"])

    def save(self):
        if not self.check_hotkeys():
            self.save_status.setText(tr("Не збережено: виправте клавіші."))
            return
        self.settings = {**config.load(), "hotkeys": self.hotkeys(), "model": self.selected_model(),
                         "device": self.device.currentData(),
                         "microphone": self.microphone.currentData(),
                         "ui_language": "system" if self.system_language.isChecked() else self.language.currentData()}
        config.save(self.settings)
        shown = i18n.language
        i18n.reload()
        try:
            system.apply_hotkeys(self.settings["hotkeys"])
        except (OSError, subprocess.CalledProcessError) as e:
            self.save_status.setText(tr("Збережено, але клавіші не призначені: {}").format(e))
            return
        model = self.settings["model"]
        if self.settings["device"] == "gpu" and models.installed("parakeet-uk") and not models.gpu_ready():
            message = tr("Збережено. Щоб працювала відеокарта, натисніть «Протестувати».")
        elif model and not models.installed(model):
            message = tr("Збережено. Модель ще треба завантажити.")
        else:
            message = tr("✓ Збережено.")
        self.save_status.setText(message)
        if i18n.language != shown:
            self.reopen(message)

    def reopen(self, message):
        """Та сама розмова новою мовою: простіше збудувати вікно заново."""
        fresh = Settings()
        fresh.move(self.pos())
        fresh.save_status.setText(message)
        QApplication.instance().settings_window = fresh  # інакше його прибере збирач сміття
        fresh.show()
        self.stop_processes()
        super().done(0)

    def done(self, result):
        # Закриття й Esc: не лишаємо фонових процесів.
        if self.installer:
            self.save_status.setText(tr("Триває завантаження: дочекайтесь, вікно можна згорнути."))
            return
        self.stop_processes()
        super().done(result)

    def stop_processes(self):
        # Qt аварійно завершується, якщо знищити вікно з ще запущеним процесом.
        for process in (self.recorder, self.recognizer, self.claude, self.bench):
            if process and process.state() != QProcess.ProcessState.NotRunning:
                process.blockSignals(True)
                process.kill()
                process.waitForFinished(2000)


def tray(app):
    app.setQuitOnLastWindowClosed(False)
    icon = QSystemTrayIcon(app_icon(), app)
    icon.setToolTip("VibeChatting")

    def open_settings():
        # Окремим процесом: вікно завжди читає свіжий стан, а збій не прибирає значок.
        subprocess.Popen([sys.executable, str(HERE / "settings.py")])

    menu = QMenu()

    def translate():
        i18n.reload()
        first.setText(tr("Налаштування"))
        second.setText(tr("Вийти") if sys.platform in ("win32", "darwin") else tr("Прибрати значок"))

    menu.aboutToShow.connect(translate)
    first = menu.addAction(tr("Налаштування"), open_settings)
    second = menu.addAction(tr("Вийти") if sys.platform in ("win32", "darwin") else tr("Прибрати значок"), app.quit)
    icon.setContextMenu(menu)
    icon.activated.connect(lambda reason: reason == QSystemTrayIcon.ActivationReason.Trigger and open_settings())
    icon.show()
    if sys.platform in ("win32", "darwin"):  # у Linux клавіші тримають KDE чи портал та hotkey.py
        system.start_hotkeys(app, lambda message: icon.showMessage("VibeChatting", message))
    return app.exec()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("VibeChatting")
    app.setDesktopFileName("vibechatting")
    system.setup()
    if "--tray" in sys.argv:
        sys.exit(tray(app))
    app.settings_window = Settings()
    app.settings_window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
