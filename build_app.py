"""Build the native app on its target OS using the locked dependency group."""

import argparse
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import urllib.request

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtCore import QRect, Qt
from glide.art import brand

SPARKLE_VERSION = "2.11.0"
SPARKLE_SHA256 = "34940e60a4f8a0b1c3bcbb8a6ecc15a0708b55d0b667e9a3bfc732df354bb89e"


def embed_updater():
    """Preserve Sparkle's nested helper bundles by copying after PyInstaller collects."""
    archive = Path(f"build/Sparkle-{SPARKLE_VERSION}.tar.xz")
    if not archive.exists():
        url = f"https://github.com/sparkle-project/Sparkle/releases/download/{SPARKLE_VERSION}/{archive.name}"
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != SPARKLE_SHA256:
            raise RuntimeError("Sparkle download failed verification")
        archive.write_bytes(data)
    bundle = Path("dist/Glide.app")
    frameworks = bundle / "Contents/Frameworks"
    driver = frameworks / "GlideUpdates.dylib"
    framework = frameworks / "Sparkle.framework"
    with TemporaryDirectory() as temp:
        with archive.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != SPARKLE_SHA256:
                raise RuntimeError(f"Invalid Sparkle archive. Remove {archive} and rebuild.")
        subprocess.run(
            ["tar", "-xf", archive, "-C", temp, "./Sparkle.framework", "./LICENSE"], check=True
        )
        shutil.copytree(Path(temp) / "Sparkle.framework", framework, symlinks=True)
        shutil.copyfile(Path(temp) / "LICENSE", bundle / "Contents/Resources/Sparkle-LICENSE.txt")
    subprocess.run(
        [
            "xcrun",
            "clang",
            "-dynamiclib",
            "-fobjc-arc",
            "-mmacosx-version-min=14.0",
            "-F",
            frameworks,
            "-framework",
            "Sparkle",
            "-framework",
            "Cocoa",
            "-Wl,-rpath,@loader_path",
            "-install_name",
            "@rpath/GlideUpdates.dylib",
            "native/Updates.m",
            "-o",
            driver,
        ],
        check=True,
    )
    identity = os.environ.get("GLIDE_SIGNING_IDENTITY")
    sign = ["codesign", "--force", "--sign", identity or "-"]
    if identity:
        sign.extend(["--options", "runtime"])
        # Hardened runtime requires the embedded code to share our Team ID.
        for component in (
            "Autoupdate",
            "Updater.app",
            "XPCServices/Installer.xpc",
            "XPCServices/Downloader.xpc",
        ):
            subprocess.run([*sign, framework / "Versions/B" / component], check=True)
        subprocess.run([*sign, framework], check=True)
    subprocess.run([*sign, driver], check=True)
    if identity:
        sign.extend(["--entitlements", "native/Glide.entitlements"])
    subprocess.run([*sign, bundle], check=True)
    subprocess.run(["codesign", "--verify", "--deep", "--strict", bundle], check=True)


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
    if sys.platform == "darwin":
        embed_updater()


DMG_SIZE = (600, 340)
ICON_Y = 158


def installer_background(path, scale):
    """Paint in Finder points so the arrow stays between the two draggable icons."""
    width, height = DMG_SIZE
    canvas = QPixmap(width * scale, height * scale)
    canvas.setDevicePixelRatio(scale)
    p = QPainter(canvas)
    p.setRenderHint(QPainter.Antialiasing)
    sky = QLinearGradient(0, height, width, 0)
    sky.setColorAt(0, "#ffdfcb")
    sky.setColorAt(0.5, "#fff8f3")
    sky.setColorAt(1, "#e7e0ff")
    p.fillRect(0, 0, width, height, sky)

    font = QFont()
    font.setPixelSize(26)
    font.setWeight(QFont.DemiBold)
    p.setFont(font)
    p.setPen(QColor("#30283f"))
    p.drawText(QRect(0, 30, width, 42), Qt.AlignCenter, "Drag Glide to Applications")
    font.setPixelSize(15)
    font.setWeight(QFont.Normal)
    p.setFont(font)
    p.setPen(QColor("#564a62"))
    # Finder includes the title bar in the window height, cropping the bottom.
    p.drawText(
        QRect(0, 252, width, 32),
        Qt.AlignCenter,
        "Then eject the disk image and open Glide from Applications.",
    )

    # A short flight path from the app to the Applications shortcut.
    p.setPen(QPen(QColor("#73519b"), 5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.translate(width // 2, ICON_Y)
    arrow = QPainterPath()
    arrow.moveTo(-64, 6)
    arrow.quadTo(0, -24, 64, 6)
    arrow.moveTo(51, -16)
    arrow.lineTo(64, 6)
    arrow.lineTo(40, 12)
    p.drawPath(arrow)
    p.end()
    if not canvas.save(str(path)):
        raise RuntimeError("Unable to write the disk image background")


def package_dmg():
    """Write Finder's icon layout and background into the compressed disk image."""
    from dmgbuild import build_dmg

    bundle = Path("dist/Glide.app")

    def verify_copy(mount_point, settings):
        # dmgbuild does not check ditto's exit status. Verify the actual staged app.
        copy = Path(mount_point) / bundle.name
        subprocess.run(["codesign", "--verify", "--deep", "--strict", copy], check=True)

    output = bundle.with_name(f"Glide-macOS-{platform.machine()}.dmg")
    with TemporaryDirectory(dir=output.parent) as temp:
        image = Path(temp) / output.name
        background = Path(temp) / "install.png"
        installer_background(background, 1)
        installer_background(background.with_name("install@2x.png"), 2)
        build_dmg(
            str(image),
            "Glide",
            settings={
                "format": "UDZO",
                "filesystem": "APFS",
                "files": [str(bundle.resolve())],
                "create_hook": verify_copy,
                "symlinks": {"Applications": "/Applications"},
                "background": str(background),
                "window_rect": ((180, 160), DMG_SIZE),
                "icon_size": 104,
                "text_size": 14,
                "icon_locations": {bundle.name: (144, ICON_Y), "Applications": (456, ICON_Y)},
            },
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
