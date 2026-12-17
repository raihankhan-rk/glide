"""Build the native app on its target OS using the locked dependency group."""

from pathlib import Path
import subprocess
import sys

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPainter, QColor, QPixmap
from PySide6.QtCore import Qt
from glide.art import brand


def app_icon(size):
    icon = QPixmap(size, size)
    icon.fill(Qt.transparent)
    p = QPainter(icon)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#ffffff"))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(0, 0, size, size, size * 0.23, size * 0.23)
    padding = size // 10
    p.drawPixmap(padding, padding, brand(size - 2 * padding))
    p.end()
    return icon


def build():
    Path("build").mkdir(exist_ok=True)
    if sys.platform == "darwin":
        target = Path("build/Glide.iconset")
        target.mkdir(exist_ok=True)
        for size in (16, 32, 128, 256, 512):
            for scale, suffix in ((1, ""), (2, "@2x")):
                name = f"icon_{size}x{size}{suffix}.png"
                if not app_icon(size * scale).save(str(target / name)):
                    raise RuntimeError("Unable to write app icon")
        subprocess.run(["iconutil", "-c", "icns", str(target)], check=True)
    if sys.platform == "win32":
        if not app_icon(256).save("build/Glide.ico"):
            raise RuntimeError("Unable to write app icon")
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "Glide.spec"], check=True)


if __name__ == "__main__":
    app = QApplication([])
    build()
