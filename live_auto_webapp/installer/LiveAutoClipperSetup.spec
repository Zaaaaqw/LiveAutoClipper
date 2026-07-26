# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['setup_launcher.py'],
    pathex=[],
    binaries=[],
    datas=[('assets/LiveAutoClipper_2.2.2.zip', 'assets')],
    hiddenimports=['tkinter', 'tkinter.ttk', 'tkinter.filedialog', 'tkinter.messagebox'],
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
    a.zipfiles,
    a.datas,
    [],
    name='LiveAutoClipper_Setup_2.2.2',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
)
