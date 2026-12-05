# PyInstaller configuration; build this on each target operating system.
from PyInstaller.utils.hooks import collect_data_files

a = Analysis(
    ["Password_generator.py"],
    pathex=[SPECPATH],
    binaries=[],
    datas=collect_data_files("pykeepass"),
    hiddenimports=["_cffi_backend", "_argon2_cffi_bindings"],
    hookspath=[],
    runtime_hooks=[],
    excludes=["PySide6.QtNetwork", "PySide6.QtWebEngineCore", "tkinter", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name="PasswordVault", debug=False,
    bootloader_ignore_signals=False, strip=False, upx=False, console=False,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="PasswordVault")
