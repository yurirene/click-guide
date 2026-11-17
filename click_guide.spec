# -*- mode: python ; coding: utf-8 -*-
"""Empacotamento multiplataforma com PyInstaller.

Gera dist/ClickGuide/ (pasta). Áudios, músicas e configurações ficam ao
lado do executável — use scripts/build.sh ou scripts/build.bat para
copiá-los depois da coleta.
"""

import sys

from PyInstaller.utils.hooks import collect_all

hidden = [
    "mido",
    "mido.backends.rtmidi",
    "sounddevice",
    "soundfile",
    "numpy",
    "customtkinter",
    "rtmidi",
]

datas = []
binaries = []
tmp_ret = collect_all("customtkinter")
datas += tmp_ret[0]
binaries += tmp_ret[1]
hidden += tmp_ret[2]

a = Analysis(
    ["app.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ClickGuide",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=sys.platform == "darwin",
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="ClickGuide",
)
