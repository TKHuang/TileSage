from __future__ import annotations

import logging


class OkWindowAccessDeniedFilter(logging.Filter):
    """Suppress expected psutil AccessDenied noise while enumerating windows."""

    _MARKER = "_tilesage_ok_window_access_denied_filter"
    _WINDOW_ERROR_MARKERS = (
        "capture:get_exe_by_hwnd process.name() error",
        "capture:get_exe_by_hwnd process.exe() error",
        "capture:get_exe_by_hwnd process.cmdline() error",
    )
    _ACCESS_DENIED_MARKERS = (
        "psutil.AccessDenied",
        "AccessDenied",
        "WinError 5",
        "PermissionError",
        "存取被拒",
    )

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        if not any(marker in message for marker in self._WINDOW_ERROR_MARKERS):
            return True
        return not any(marker in message for marker in self._ACCESS_DENIED_MARKERS)


def install_ok_window_access_denied_filter() -> None:
    logger = logging.getLogger("ok")
    if any(getattr(item, OkWindowAccessDeniedFilter._MARKER, False) for item in logger.filters):
        return

    log_filter = OkWindowAccessDeniedFilter()
    setattr(log_filter, OkWindowAccessDeniedFilter._MARKER, True)
    logger.addFilter(log_filter)
