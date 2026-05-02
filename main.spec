# -*- mode: python ; coding: utf-8 -*-

import os
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = []
datas.append(("assets/*", "assets"))
datas += collect_data_files("gradio_client")
datas += collect_data_files("gradio")
datas += collect_data_files("gradio_calendar")
datas += collect_data_files("gradio_log")

project_root = os.path.abspath(".")
hiddenimports = []
hiddenimports += collect_submodules("app_cmd")
hiddenimports += collect_submodules("task")
hiddenimports += collect_submodules("tab")
hiddenimports += collect_submodules("util")
hiddenimports += collect_submodules("interface")

# 自动选择图标
if sys.platform == "darwin":
    icon_file = os.path.abspath("assets/icon.icns")
    is_windowed = True
    is_console = False
elif sys.platform == "win32":
    icon_file = os.path.abspath("assets/icon.ico")
    is_windowed = False
    is_console = True
else:
    icon_file = None
    is_windowed = False
    is_console = True

a = Analysis(
    ["main.py"],
    pathex=[project_root],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    module_collection_mode={
        "gradio": "py",
        "gradio_calendar": "py",
        "gradio_log": "py",
    },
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
    a.binaries,
    a.datas,
    [],
    name="all_in_bili_ticket",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon_file if icon_file else None,
)
