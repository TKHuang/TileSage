import sys
from pathlib import Path


def _resource(relative: str) -> str:
    """Resolve a bundled read-only resource (works in source and PyInstaller builds)."""
    if getattr(sys, "frozen", False):
        return str(Path(sys._MEIPASS) / relative)  # type: ignore[attr-defined]
    return relative


WINDOW_TITLE = ""
WINDOW_EXE = ""
WINDOW_CLASS = ""
WINDOW_TOP_CLASS = ""

windows_config = {
    "capture_method": ["WGC", "BitBlt_RenderFull", "BitBlt", "DXGI"],
    # "PostMessage" only posts mouse messages and never moves the real cursor, so
    # many games (Unreal/DirectInput) ignore the clicks. "Genshin" moves the real
    # cursor to the spot and posts the click, which the puzzle games respond to.
    # Pynput/PyDirect are real foreground-only input fallbacks selectable in the GUI.
    "interaction": ["Genshin", "Pynput", "PyDirect"],
    "require_bg": False,
    "start_exe": False,
}

if WINDOW_TITLE:
    windows_config["title"] = WINDOW_TITLE
if WINDOW_EXE:
    windows_config["exe"] = WINDOW_EXE
if WINDOW_CLASS:
    windows_config["hwnd_class"] = WINDOW_CLASS
if WINDOW_TOP_CLASS:
    windows_config["top_hwnd_class"] = WINDOW_TOP_CLASS

config = {
    "debug": False,
    "use_gui": True,
    "config_folder": "configs",
    "gui_icon": _resource("icons/icon.svg"),
    "gui_title": "TileSage",
    "screenshots_folder": "screenshots",
    "windows": windows_config,
    "supported_resolution": {
        "ratio": "16:9",
        "min_size": (1280, 720),
    },
    "onetime_tasks": [
        ["tilesage.ok.tasks.sliding_puzzle_task", "SlidingPuzzleTask"],
    ],
}
