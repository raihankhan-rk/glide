"""Compare one local utterance without routing it to the assistant."""

from pathlib import Path
import platform
import sys

import numpy as np
from PySide6.QtCore import QLocale, QProcess, QTimer
from PySide6.QtWidgets import QApplication, QDialog

from .art import Waveform
from .widgets import ModelPicker, button, group, label, row, stack


def apple_helper():
    if sys.platform != "darwin" or int(platform.mac_ver()[0].split(".")[0] or 0) < 26:
        return None
    path = Path(__file__).resolve()
    folder = path.parent if getattr(sys, "frozen", False) else path.parents[1] / "build"
    return folder / "GlideSpeech"


class MicTest(QDialog):
    def __init__(self, parent, model, orb):
        super().__init__(parent)
        self.setWindowTitle("Test microphone")
        self.setObjectName("window")
        self.setFixedWidth(466)
        layout = stack(self, 22, 20, 14)
        self.status = label("Starting…", "caption")
        layout.addLayout(
            row(
                label("Test microphone", "title"),
                None,
                Waveform(orb, dark=True),
                self.status,
                spacing=10,
            )
        )
        layout.addWidget(
            label("Speak a phrase. Commands are disabled during this test.", "hint", True)
        )
        self.words = label("Waiting for speech…", "bubble", True)
        layout.addWidget(group(label(model, "heading"), self.words))

        self.helper = apple_helper()
        self.process = None
        self.pcm = None
        if self.helper:
            self.language = ModelPicker()
            self.language.setAccessibleName("Apple Speech language")
            self.apple = label("Waiting for speech…", "bubble", True)
            self.language.addItem("Off", "")
            for region in ("IN", "US", "GB", "AU", "CA", "IE", "NZ", "SG", "ZA"):
                locale = "en_" + region
                self.language.addItem(f"English ({QLocale(locale).nativeTerritoryName()})", locale)
            preferred = self.language.findData(QLocale.system().name())
            self.language.setCurrentIndex(
                preferred if preferred > 0 else self.language.findData("en_US")
            )
            self.language.currentIndexChanged.connect(self.compare)
            layout.addWidget(
                group(row(label("Apple Speech", "heading"), None, self.language), self.apple)
            )
            if model == "Zipformer":
                self.language.setEnabled(False)
                self.apple.setText("Upgrade the English voice pack to compare the same phrase.")
            elif not self.helper.is_file():
                self.language.setEnabled(False)
                self.apple.setText("Rebuild Glide’s native components to enable Apple Speech.")
        layout.addLayout(
            row(
                label("On-device only", "hint"),
                None,
                button("Done", self.accept, role="primary", width=0, height=32),
            )
        )
        self.finished.connect(self.discard)

    def result_for_clip(self, words, clip):
        self.words.setText(words or "No words detected.")
        if self.helper and self.language.isEnabled() and clip is not None:
            self.pcm = np.clip(clip * 32768, -32768, 32767).astype("<i2").tobytes()
            self.compare()
        self.adjustSize()

    def cancel_comparison(self):
        process, self.process = self.process, None
        if process and process.state() != QProcess.NotRunning:
            process.kill()

    def discard(self):
        self.cancel_comparison()
        self.pcm = None

    def compare(self):
        self.cancel_comparison()
        locale = self.language.currentData()
        if not locale or not self.pcm:
            self.apple.setText("Waiting for speech…" if locale else "Choose a language to compare.")
            return
        self.apple.setText("Transcribing…")
        # A cancelled helper may finish after the dialog closes.
        process = self.process = QProcess(QApplication.instance())
        timer = QTimer(process, singleShot=True, interval=10000)
        timer.timeout.connect(lambda: self.complete(process, 1))

        def failed(error):
            if error == QProcess.FailedToStart:
                process.deleteLater()
            self.complete(process, 1)

        process.errorOccurred.connect(failed)
        process.finished.connect(lambda code, status: self.complete(process, code))
        process.finished.connect(process.deleteLater)
        process.start(str(self.helper), [locale])
        process.write(self.pcm)
        process.closeWriteChannel()
        timer.start()

    def complete(self, process, code):
        if process is not self.process:
            return
        if code == 0:
            text = bytes(process.readAllStandardOutput()).decode("utf8", "replace").strip()
            self.apple.setText(text or "No words detected.")
        elif code == 2:
            self.apple.setText("Apple Speech is unavailable on this Mac.")
        elif code == 3:
            self.apple.setText("This language isn’t installed on your Mac. Try another variant.")
        else:
            self.apple.setText("Apple Speech couldn’t transcribe this phrase. Try again.")
        self.cancel_comparison()
        self.adjustSize()
