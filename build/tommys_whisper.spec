# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Tommy's Whisper (Windows, one-folder build).

Collects the awkward native dependencies (CTranslate2, ONNX Runtime, PyAV,
WebView2 via pywebview/pythonnet, and the NVIDIA CUDA runtime wheels) plus the
web UI assets, then bundles a windowed exe with no console.
"""

import os
from PyInstaller.utils.hooks import collect_all

datas = []
binaries = []
hiddenimports = [
    "pynput.keyboard._win32",
    "pynput.mouse._win32",
    "keyring.backends.Windows",
    "win32timezone",
    "clr_loader",
]

# Packages whose data/binaries/submodules must be collected wholesale.
for pkg in (
    "faster_whisper",
    "ctranslate2",
    "onnxruntime",
    "av",
    "tokenizers",
    "webview",
    "nvidia",
):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception as exc:  # pragma: no cover
        print(f"[spec] skipped collect_all({pkg}): {exc}")

# The web UI (HTML/CSS/JS) — keep the package-relative path.
datas += [("../tommys_whisper/webui", "tommys_whisper/webui")]

ICON = os.path.join("..", "assets", "icon.ico")
icon = ICON if os.path.exists(ICON) else None

a = Analysis(
    ["../run.py"],
    pathex=[".."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "PyQt5", "PySide6"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="TommysWhisper",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=icon,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="TommysWhisper",
)
