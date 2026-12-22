#!/usr/bin/env python3
"""Вікно налаштувань: клавіші, модель диктування, мікрофон, Claude Code.

settings.py          — відкрити вікно
settings.py --tray   — сидіти значком у треї
"""
import json
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from PyQt6.QtCore import QProcess, Qt, QTimer
from PyQt6.QtGui import QIcon, QKeySequence
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QDialog, QGridLayout, QGroupBox,
                             QHBoxLayout, QKeySequenceEdit, QLabel, QMenu, QProgressBar, QPushButton,
                             QRadioButton, QStyle, QSystemTrayIcon, QVBoxLayout)

import config
import models
import system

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
            return f"«{name}»: потрібна одна комбінація з Ctrl, Alt або Win."
        if list(hotkeys.values()).count(shortcut) > 1:
            return f"{shortcut} вибрано двічі."
        owner = system.hotkey_owner(shortcut)
        if owner:
            return f"{shortcut} уже зайнята ({owner}). Виберіть іншу."
    return ""


def app_icon():
    fallback = QApplication.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogContentsView)
    return QIcon.fromTheme("accessories-dictionary", fallback)


class Settings(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("VibeChatting — налаштування")
        self.setWindowIcon(app_icon())
        self.setMinimumWidth(520)
        self.settings = config.load()
        self.installer = self.recorder = self.recognizer = None
        layout = QVBoxLayout(self)

        box, grid = QGroupBox("Гарячі клавіші"), QGridLayout()
        box.setLayout(grid)
        self.edits = {}
        for row, (mode, name) in enumerate(config.HOTKEY_NAMES.items()):
            edit = QKeySequenceEdit(QKeySequence(self.settings["hotkeys"][mode],
                                                 QKeySequence.SequenceFormat.PortableText))
            edit.setMaximumSequenceLength(1)
            edit.keySequenceChanged.connect(self.check_hotkeys)
            self.edits[mode] = edit
            grid.addWidget(QLabel(name), row, 0)
            grid.addWidget(edit, row, 1)
        self.hotkey_status = label()
        grid.addWidget(self.hotkey_status, len(self.edits), 0, 1, 2)
        layout.addWidget(box)

        box = QGroupBox("Модель диктування")
        column = QVBoxLayout(box)
        self.group, self.radios = QButtonGroup(self), {}
        for model, info in [*models.MODELS.items(), ("", None)]:
            radio = QRadioButton()
            radio.setChecked(self.settings["model"] == model)
            self.group.addButton(radio)
            self.radios[model] = radio
            column.addWidget(radio)
            if info:
                column.addWidget(label(info["about"], dim=True))
        row = QHBoxLayout()
        self.download = QPushButton("Завантажити вибрану")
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
        layout.addWidget(box)

        box = QGroupBox("Мікрофон")
        column = QVBoxLayout(box)
        self.microphone = QComboBox()
        self.microphone.addItem("Системний за замовчуванням", "")
        for source, name in system.microphones():
            self.microphone.addItem(name, source)
        self.microphone.setCurrentIndex(max(0, self.microphone.findData(self.settings["microphone"])))
        column.addWidget(self.microphone)
        row = QHBoxLayout()
        self.test = QPushButton(f"Перевірити ({TEST_SECONDS} с)")
        self.test.clicked.connect(self.start_test)
        row.addWidget(self.test)
        row.addStretch()
        column.addLayout(row)
        self.test_status = label("Перевірка записує звук і показує розпізнаний текст. Спершу збережіть модель.")
        column.addWidget(self.test_status)
        layout.addWidget(box)

        box = QGroupBox("Claude Code (переклад)")
        row = QHBoxLayout(box)
        self.claude_status = label("Перевіряю…")
        row.addWidget(self.claude_status, 1)
        layout.addWidget(box)

        row = QHBoxLayout()
        self.save_status = label()
        row.addWidget(self.save_status, 1)
        self.save_button = QPushButton("Зберегти")
        self.save_button.clicked.connect(self.save)
        row.addWidget(self.save_button)
        close = QPushButton("Закрити")
        close.clicked.connect(self.close)
        row.addWidget(close)
        layout.addLayout(row)

        self.refresh_models()
        self.check_hotkeys()
        self.check_claude()

    def hotkeys(self):
        return {mode: edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText)
                for mode, edit in self.edits.items()}

    def check_hotkeys(self):
        try:
            problem = hotkey_problem(self.hotkeys())
        except Exception as e:
            problem = f"Не вдалося перевірити клавіші: {e}"
        self.hotkey_status.setText(problem or "✓ Усі клавіші вільні.")
        return not problem

    def selected_model(self):
        return next(model for model, radio in self.radios.items() if radio.isChecked()) \
            if self.group.checkedButton() else ""

    def refresh_models(self):
        for model, radio in self.radios.items():
            info = models.MODELS.get(model)
            state = "встановлена" if info and models.installed(model) else info and info["size"]
            radio.setText(f"{info['name']} — {state}" if info else "Без диктування")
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
        done = f" Завантажено {size / 1e9:.2f} ГБ." if size else ""
        self.model_status.setText((stages[-1] if stages else "Готуюсь…") + done)

    def install_finished(self, code):
        self.ticker.stop()
        self.progress.hide()
        self.installer = None
        self.model_status.setText("✓ Готово. Натисніть «Зберегти»." if code == 0 and models.installed(self.model)
                                  else "Не вдалося встановити: " + self.log[-500:])
        self.refresh_models()

    def start_test(self):
        model = config.load()["model"]
        if not models.installed(model):
            self.test_status.setText("Спочатку завантажте модель і натисніть «Зберегти».")
            return
        self.audio_dir = tempfile.TemporaryDirectory()
        self.audio = str(Path(self.audio_dir.name) / "test.wav")
        self.recorder = QProcess(self)
        self.recorder.start(*system.record_command(self.audio, self.microphone.currentData()))
        if not self.recorder.waitForStarted(3000):
            self.test_status.setText("Не вдалося увімкнути мікрофон.")
            return
        self.test.setEnabled(False)
        self.test_status.setText("🎙 Говоріть…")
        QTimer.singleShot(TEST_SECONDS * 1000, self.recognize)

    def recognize(self):
        system.stop_recording(self.recorder)
        self.recorder.waitForFinished(3000)
        self.test_status.setText("Розпізнаю…")
        self.recognizer = QProcess(self)
        self.recognizer.finished.connect(self.recognized)
        self.recognizer.start(str(config.VENV_PYTHON), [str(HERE / "dictate.py")])
        self.recognizer.write((self.audio + "\n").encode())
        self.recognizer.closeWriteChannel()

    def recognized(self):
        out = bytes(self.recognizer.readAllStandardOutput()).decode(errors="replace").strip()
        err = bytes(self.recognizer.readAllStandardError()).decode(errors="replace").strip()
        try:
            text = json.loads(out.splitlines()[-1])["text"] or "Нічого не почув: перевірте мікрофон."
        except (ValueError, IndexError, KeyError):
            text = "Помилка розпізнавання: " + err[-400:]
        self.test_status.setText(text)
        self.test.setEnabled(True)
        self.audio_dir.cleanup()

    def check_claude(self):
        claude = config.claude()
        if not claude:
            self.claude_status.setText("Не встановлений. Встановіть Claude Code і запустіть «claude», щоб увійти.")
            return
        self.claude = QProcess(self)
        self.claude.finished.connect(lambda code: self.claude_status.setText(
            "✓ Встановлений, вхід виконано." if code == 0
            else "Встановлений, але вхід не виконано: запустіть «claude» у терміналі."))
        self.claude.start(claude, ["auth", "status"])

    def save(self):
        if not self.check_hotkeys():
            self.save_status.setText("Не збережено: виправте клавіші.")
            return
        self.settings = {**config.load(), "hotkeys": self.hotkeys(), "model": self.selected_model(),
                         "microphone": self.microphone.currentData()}
        config.save(self.settings)
        try:
            system.apply_hotkeys(self.settings["hotkeys"])
        except (OSError, subprocess.CalledProcessError) as e:
            self.save_status.setText(f"Збережено, але клавіші не призначені: {e}")
            return
        model = self.settings["model"]
        missing = model and not models.installed(model)
        self.save_status.setText("Збережено. Модель ще треба завантажити." if missing else "✓ Збережено.")

    def done(self, result):
        # Закриття й Esc: не лишаємо фонових процесів.
        if self.installer:
            self.save_status.setText("Триває завантаження: дочекайтесь, вікно можна згорнути.")
            return
        for process in (self.recorder, self.recognizer):
            if process and process.state() != QProcess.ProcessState.NotRunning:
                process.kill()
                process.waitForFinished(2000)
        super().done(result)


def tray(app):
    app.setQuitOnLastWindowClosed(False)
    icon = QSystemTrayIcon(app_icon(), app)
    icon.setToolTip("VibeChatting")

    def open_settings():
        # Окремим процесом: вікно завжди читає свіжий стан, а збій не прибирає значок.
        subprocess.Popen([sys.executable, str(HERE / "settings.py")])

    menu = QMenu()
    menu.addAction("Налаштування", open_settings)
    menu.addAction("Вийти" if sys.platform == "win32" else "Прибрати значок", app.quit)
    icon.setContextMenu(menu)
    icon.activated.connect(lambda reason: reason == QSystemTrayIcon.ActivationReason.Trigger and open_settings())
    icon.show()
    if sys.platform == "win32":  # у Linux клавіші тримають KDE та hotkey.py
        errors = []
        threading.Thread(target=system.listen_hotkeys, args=(errors.append,), daemon=True).start()
        # Сповіщення показує головний потік: значком з іншого потоку користуватися не можна.
        show = QTimer(app, interval=500)
        show.timeout.connect(lambda: errors and icon.showMessage("VibeChatting", errors.pop(0)))
        show.start()
    return app.exec()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("VibeChatting")
    app.setDesktopFileName("vibechatting")
    if "--tray" in sys.argv:
        sys.exit(tray(app))
    Settings().exec()


if __name__ == "__main__":
    main()
