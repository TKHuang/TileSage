import sys
from pathlib import Path

# Dev entry point (ok-script debug UI). Make the src/ layout importable without
# an editable install. (Release packaging bundles main.py, not this file.)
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
            'uv run python .\\main_debug.py'
        ) from exc

    debug_config = dict(config)
    debug_config["debug"] = True
    ok_app = ok.OK(debug_config)
    ok_app.start()
