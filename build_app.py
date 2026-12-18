"""Build the native app on its target OS using the locked dependency group."""

import argparse
import hashlib
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory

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


def build_home():
    if sys.platform != "darwin":
        raise SystemExit("SwiftUI Home requires macOS and the Xcode Command Line Tools.")
    output = Path("build/GlideHome.dylib")
    output.parent.mkdir(exist_ok=True)
    target = f"{platform.machine()}-apple-macosx13.0"
    subprocess.run(
        [
            "xcrun",
            "swiftc",
            "-O",
            "-parse-as-library",
            "-target",
            target,
            "-o",
            "build/GlideSpeech",
            "native/GlideSpeech.swift",
        ],
        check=True,
    )
    subprocess.run(
        [
            "xcrun",
            "swiftc",
            "-O",
            "-emit-library",
            "-target",
            target,
            "-module-name",
            "GlideHome",
            "-Xlinker",
            "-install_name",
            "-Xlinker",
            f"@rpath/{output.name}",
            "-o",
            str(output),
            "native/Home.swift",
        ],
        check=True,
    )


def build():
    Path("build").mkdir(exist_ok=True)
    if sys.platform == "darwin":
        build_home()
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


def package_dmg():
    """Stage just the signed app and an Applications shortcut for Finder."""
    bundle = Path("dist/Glide.app")
    subprocess.run(["codesign", "--verify", "--deep", "--strict", bundle], check=True)
    output = bundle.with_name(f"Glide-macOS-{platform.machine()}.dmg")
    with TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / "Glide"
        image = Path(temp) / output.name
        stage.mkdir()
        subprocess.run(["ditto", bundle, stage / bundle.name], check=True)
        (stage / "Applications").symlink_to("/Applications")
        subprocess.run(
            [
                "hdiutil",
                "create",
                "-volname",
                "Glide",
                "-srcfolder",
                stage,
                "-fs",
                "APFS",
                "-format",
                "UDZO",
                image,
            ],
            check=True,
        )
        subprocess.run(["hdiutil", "verify", image], check=True)
        with image.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        checksum = image.with_suffix(".dmg.sha256")
        checksum.write_text(f"{digest}  {image.name}\n", encoding="ascii")
        image.replace(output)
        checksum.replace(output.parent / checksum.name)
    print(f"Created {output} and its SHA-256 checksum.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument(
        "--home-only", action="store_true", help="Build SwiftUI Home for source runs"
    )
    options.add_argument("--dmg", action="store_true", help="Build the macOS app and disk image")
    args = parser.parse_args()
    if args.dmg and sys.platform != "darwin":
        parser.error("--dmg requires macOS")
    if args.home_only:
        build_home()
    else:
        app = QApplication([])
        build()
        if args.dmg:
            package_dmg()
