# PyInstaller spec for TileSage (onedir, self-contained).
# Build: pyinstaller TileSage.spec   (or .\build.ps1)
from PyInstaller.utils.hooks import collect_all, collect_submodules

# tilesage tasks/interactions are imported dynamically by name (ok-script
# onetime_tasks), so collect every submodule explicitly.
hiddenimports = collect_submodules("tilesage")
datas = [("icons", "icons")]
binaries = []

# ok-script, qfluentwidgets and PySide6 carry data files, Qt plugins and
# dynamically-loaded submodules that PyInstaller can't infer on its own.
for pkg in ("ok", "qfluentwidgets", "PySide6"):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

a = Analysis(
    ["main.py"],
    pathex=["src"],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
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
    name="TileSage",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    # Keep a console window: it shows the solve/click logs and surfaces errors.
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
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
    upx_exclude=[],
    name="TileSage",
)
