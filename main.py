import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    # Bundled by PyInstaller: run from the exe's folder so configs/ and
    # screenshots/ are created next to it; tilesage ships inside the bundle.
    os.chdir(Path(sys.executable).resolve().parent)
else:
    # Source checkout: make the src/ layout importable without an install.
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from tilesage.ok.config import config  # noqa: E402
from tilesage.ok.logging_filters import install_ok_window_access_denied_filter  # noqa: E402

if __name__ == "__main__":
    install_ok_window_access_denied_filter()

    try:
        import ok
    except ModuleNotFoundError as exc:
        if exc.name != "ok":
            raise
        raise SystemExit(
            "Missing ok-script dependency. Start with: "
            'uv run python .\\main.py'
        ) from exc

    ok_app = ok.OK(config)
    ok_app.start()
