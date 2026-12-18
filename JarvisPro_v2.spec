# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_dynamic_libs

binaries = [('D:/Repositorios/proyecto-ia/.venv/Lib/site-packages/winpty/winpty-agent.exe', 'winpty'), ('D:/Repositorios/proyecto-ia/.venv/Lib/site-packages/winpty/OpenConsole.exe', 'winpty')]
binaries += collect_dynamic_libs('winpty')


a = Analysis(
    ['src/jarvis_pro/main.py'],
    pathex=[],
    binaries=binaries,
    datas=[('src/jarvis_pro/ai_console/web', 'jarvis_pro/ai_console/web')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='JarvisPro_v2',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
