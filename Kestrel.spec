# -*- mode: python ; coding: utf-8 -*-
import sys
from PyInstaller.utils.hooks import collect_dynamic_libs

mac = sys.platform == "darwin"
backend = {"darwin": "darwin", "win32": "win32"}.get(sys.platform, "xorg")
imports = [f"pynput.{device}._{backend}" for device in ("mouse", "keyboard")]
if mac:
    imports.extend(["AppKit", "Quartz", "ApplicationServices", "Vision", "Foundation"])

a = Analysis(
    ["launch.py"],
    binaries=collect_dynamic_libs("sherpa_onnx"),
    hiddenimports=imports,
    excludes=["pytest", "tkinter"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name="Kestrel", console=False,
    upx=False, icon="build/Kestrel.ico" if sys.platform == "win32" else None,
)
dist = COLLECT(exe, a.binaries, a.datas, name="Kestrel", upx=False)
if mac:
    app = BUNDLE(
        dist, name="Kestrel.app", bundle_identifier="dev.kestrel.desktop",
        icon="build/Kestrel.icns",
        info_plist={
            "NSMicrophoneUsageDescription": "Transcribe spoken requests on this Mac while listening.",
            "NSHighResolutionCapable": True,
            "CFBundleShortVersionString": "0.1.0",
            "CFBundleVersion": "1",
        },
    )
