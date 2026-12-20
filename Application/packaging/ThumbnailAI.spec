# -*- mode: python ; coding: utf-8 -*-
# PyInstaller (onedir): dois executáveis na mesma pasta, ThumbnailAI.exe (Gerador) e ThumbnailAI-Studio.exe.
# Rode pelo build.ps1. A IA não entra no pacote: o app chama o venv de C:\Users\YOUR_USER\ThumbAI\venv.
from pathlib import Path

APP = Path(SPECPATH).parent
ICON = str(APP / "packaging" / "icon.ico")
datas = [(str(APP / "ui"), "ui")]
hidden = [
    "webview.platforms.edgechromium", "webview.platforms.winforms", "clr",
    "thumbapp.mock_brain", "thumbapp.mock_engine", "thumbapp.mock_train", "thumbapp.mockart",
]
excludes = ["tkinter", "numpy", "torch"]

a1 = Analysis([str(APP / "app.py")], pathex=[str(APP)], datas=datas, hiddenimports=hidden, excludes=excludes)
a2 = Analysis([str(APP / "studio.py")], pathex=[str(APP)], datas=datas, hiddenimports=hidden, excludes=excludes)
pyz1 = PYZ(a1.pure)
pyz2 = PYZ(a2.pure)
exe1 = EXE(pyz1, a1.scripts, [], exclude_binaries=True, name="ThumbnailAI", console=False, icon=ICON)
exe2 = EXE(pyz2, a2.scripts, [], exclude_binaries=True, name="ThumbnailAI-Studio", console=False, icon=ICON)
coll = COLLECT(exe1, a1.binaries, a1.datas, exe2, a2.binaries, a2.datas, name="ThumbnailAI")
