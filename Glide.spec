# -*- mode: python ; coding: utf-8 -*-
import os
import sys
import tomllib
from PyInstaller.utils.hooks import collect_dynamic_libs, collect_submodules

mac = sys.platform == "darwin"
identity = os.environ.get("GLIDE_SIGNING_IDENTITY") if mac else None
if identity:
    # PyInstaller normally treats a failed outer bundle signature as a warning.
    os.environ["PYINSTALLER_STRICT_BUNDLE_CODESIGN_ERROR"] = "1"
backend = {"darwin": "darwin", "win32": "win32"}.get(sys.platform, "xorg")
imports = [f"pynput.{device}._{backend}" for device in ("mouse", "keyboard")]
imports += collect_submodules("keyring.backends")
binaries = collect_dynamic_libs("sherpa_onnx")
if mac:
    imports.extend(["AppKit", "Quartz", "ApplicationServices", "Vision", "Foundation"])
    binaries.append(("build/GlideHome.dylib", "glide"))
    binaries.append(("build/GlideSpeech", "glide"))

a = Analysis(
    ["launch.py"],
    datas=[("glide/call.html", "glide"), ("LICENSE", ".")],
    binaries=binaries,
    hiddenimports=imports,
    excludes=["pytest", "tkinter"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name="Glide", console=False,
    upx=False, icon="build/Glide.ico" if sys.platform == "win32" else None,
    codesign_identity=identity or None,
    entitlements_file="native/Glide.entitlements" if identity else None,
)
dist = COLLECT(exe, a.binaries, a.datas, name="Glide", upx=False)
if mac:
    with open("pyproject.toml", "rb") as source:
        project = tomllib.load(source)
    release = project["tool"]["glide"]["mac"]
    app = BUNDLE(
        dist, name="Glide.app", bundle_identifier=release["bundle-id"],
        icon="build/Glide.icns",
        info_plist={
            "LSMinimumSystemVersion": release["minimum-system"],
            "NSMicrophoneUsageDescription": "Glide listens for voice requests on this Mac. Gemini Live sends audio to Google when enabled and in use.",
            "NSHighResolutionCapable": True,
            "CFBundleShortVersionString": project["project"]["version"],
            "CFBundleVersion": str(release["build"]),
            "SUFeedURL": release["releases"] + "/latest/download/appcast.xml",
            "SUPublicEDKey": release["update-public-key"],
            "SUEnableAutomaticChecks": True,
            "SUAllowsAutomaticUpdates": False,
            "SUEnableSystemProfiling": False,
            "SURequireSignedFeed": True,
            "SURequireFeedBundleIdentifier": True,
            "SUVerifyUpdateBeforeExtraction": True,
            "SUAllowsKeyRotationBeforeExtraction": False,
            "SUAllowsPackageUpdates": False,
        },
    )
