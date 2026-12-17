# -*- mode: python ; coding: utf-8 -*-
import sys
from PyInstaller.utils.hooks import collect_dynamic_libs, collect_submodules

mac = sys.platform == "darwin"
backend = {"darwin": "darwin", "win32": "win32"}.get(sys.platform, "xorg")
imports = [f"pynput.{device}._{backend}" for device in ("mouse", "keyboard")]
imports += collect_submodules("keyring.backends")
binaries = collect_dynamic_libs("sherpa_onnx")
if mac:
    imports.extend(["AppKit", "Quartz", "ApplicationServices", "Vision", "Foundation"])
    binaries.append(("build/GlideHome.dylib", "glide"))

a = Analysis(
    ["launch.py"],
    datas=[("glide/call.html", "glide")],
    binaries=binaries,
    hiddenimports=imports,
    excludes=["pytest", "tkinter"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name="Glide", console=False,
    upx=False, icon="build/Glide.ico" if sys.platform == "win32" else None,
)
dist = COLLECT(exe, a.binaries, a.datas, name="Glide", upx=False)
if mac:
    app = BUNDLE(
        dist, name="Glide.app", bundle_identifier="app.glide.desktop",
        icon="build/Glide.icns",
        info_plist={
            "NSMicrophoneUsageDescription": "Glide listens for voice requests on this Mac. Gemini Live sends audio to Google when enabled and in use.",
            "NSHighResolutionCapable": True,
            "CFBundleShortVersionString": "0.5.0",
            "CFBundleVersion": "1",
        },
    )
