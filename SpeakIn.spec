# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

# Собираем data-файлы из пакетов
datas = []
datas += collect_data_files('speech_recognition')
datas += collect_data_files('pystray')

# Иконка и другие ресурсы проекта
datas += [
    ('icon_new.ico', '.'),
]

# Звуковые файлы из корня проекта
for _wav in ('sound_start.wav', 'sound_start2.wav', 'sound_stop.wav'):
    if os.path.isfile(_wav):
        datas += [(_wav, '.')]

hiddenimports = [
    'speech_recognition',
    'pystray',
    'pystray._win32',
    'PIL',
    'PIL.Image',
    'PIL.ImageDraw',
    'PIL.ImageFont',
    'PIL.ImageTk',
    'pyperclip',
    'pyaudio',
    'keyboard',
    'tkinter',
    'tkinter.messagebox',
    'tkinter.filedialog',
    'tkinter.font',
    'concurrent.futures',
    'threading',
    'json',
    'wave',
    'struct',
]

a = Analysis(
    ['main.py'],
    pathex=['.'],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'matplotlib', 'numpy', 'pandas', 'scipy',
        'IPython', 'jupyter', 'notebook',
        'test', 'tests', 'unittest',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='SpeakIn',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,          # без чёрного окна консоли
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='icon_new.ico',
    version_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='SpeakIn',
)
