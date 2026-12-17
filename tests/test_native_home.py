from pathlib import Path
import platform
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtWidgets import QApplication, QScrollArea

from glide import native_home


def test_replaced_home_ignores_queued_actions():
    app = QApplication.instance() or QApplication([])
    area = QScrollArea()
    window = SimpleNamespace(tabs=SimpleNamespace(currentWidget=lambda: area), names=["model"])
    controller = Mock(window=window)
    page = native_home.HomePage(controller)
    area.setWidget(page)
    page.requested.emit("model")
    controller.open_page.assert_not_called()
    app.processEvents()
    controller.open_page.assert_called_once_with("model")
    page.requested.emit("talk")
    page.requested.emit("type")
    app.processEvents()
    controller.home_talk.assert_called_once_with()
    controller.home_type.assert_called_once_with()
    page.requested.emit("pause")
    area.takeWidget()
    app.processEvents()
    controller.pause.assert_not_called()


@pytest.mark.skipif(sys.platform != "darwin", reason="Mac bundle")
def test_bundled_home_loads_without_source_library():
    frameworks = Path("dist/Glide.app/Contents/Frameworks")
    if not frameworks.exists():
        pytest.skip("Run build_app.py to test the packaged Home")
    assert (frameworks / "glide/GlideHome.dylib").is_file()
    if int(platform.mac_ver()[0].split(".")[0]) < 13:
        pytest.skip("SwiftUI Home requires macOS 13")
    # Load only the bundled class in a clean Objective-C runtime, using PyInstaller's layout.
    smoke = """
import sys
from glide import native_home
sys.frozen = True
native_home.__file__ = sys.argv[1]
assert native_home._bridge() is not None
"""
    subprocess.run([sys.executable, "-c", smoke, frameworks / "glide/native_home.py"], check=True)
