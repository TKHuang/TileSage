import logging
import unittest

from tilesage.ok.logging_filters import (
    OkWindowAccessDeniedFilter,
    install_ok_window_access_denied_filter,
)


class OkWindowAccessDeniedFilterTest(unittest.TestCase):
    def test_suppresses_window_cmdline_access_denied(self):
        record = logging.LogRecord(
            name="ok",
            level=logging.ERROR,
            pathname=__file__,
            lineno=1,
            msg=(
                "capture:get_exe_by_hwnd process.cmdline() error "
                "psutil.AccessDenied: (pid=13180, name='VirtualDesktop.Streamer.exe')"
            ),
            args=(),
            exc_info=None,
        )

        self.assertFalse(OkWindowAccessDeniedFilter().filter(record))

    def test_keeps_other_capture_errors(self):
        record = logging.LogRecord(
            name="ok",
            level=logging.ERROR,
            pathname=__file__,
            lineno=1,
            msg="capture:do_update_window_size exception RuntimeError: bad capture state",
            args=(),
            exc_info=None,
        )

        self.assertTrue(OkWindowAccessDeniedFilter().filter(record))

    def test_install_is_idempotent(self):
        logger = logging.getLogger("ok")
        before = len(logger.filters)

        install_ok_window_access_denied_filter()
        install_ok_window_access_denied_filter()

        added = len(logger.filters) - before
        self.assertLessEqual(added, 1)


if __name__ == "__main__":
    unittest.main()
