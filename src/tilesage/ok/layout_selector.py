"""Interactive puzzle-area selector.

The user drags a box around the board. The grid (rows x columns) is detected
automatically inside that box as a best guess, but the count is ambiguous on
many boards, so the user can correct Rows/Columns right here before accepting.
Runs as a modal dialog on the Qt GUI thread while the calling ok-script worker
thread blocks for the result.
"""

from __future__ import annotations

import threading

import cv2
import numpy as np
from PySide6.QtCore import QObject, QPoint, QRect, Qt, QThread, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from tilesage.vision.grid import GridSpec, NormalizedBox
from tilesage.vision.layout_detector import detect_grid_in_box

MAX_CANVAS_SIDE = 1100
GRID_COLOR = QColor(50, 255, 70)
# Range used for the automatic best guess; the steppers allow wider manual values.
GUESS_MIN, GUESS_MAX = 2, 6
GRID_MIN, GRID_MAX = 2, 12


class _ImageCanvas(QWidget):
    """Shows the frame and lets the user drag a selection rectangle."""

    selection_finished = Signal()

    def __init__(self, frame: np.ndarray) -> None:
        super().__init__()
        height, width = frame.shape[:2]
        self._scale = min(1.0, MAX_CANVAS_SIDE / max(width, height))
        display_width = max(1, round(width * self._scale))
        display_height = max(1, round(height * self._scale))

        rgb = np.ascontiguousarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        image = QImage(rgb.data, width, height, 3 * width, QImage.Format_RGB888).copy()
        self._base = QPixmap.fromImage(image).scaled(
            display_width,
            display_height,
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        )
        self.setFixedSize(self._base.size())
        self.setCursor(Qt.CrossCursor)

        self._origin: QPoint | None = None
        self._rect = QRect()
        self._grid: tuple[int, int] | None = None

    def _image_rect(self) -> QRect:
        # The drawable image area (the widget is fixed to the image's size).
        return QRect(0, 0, self._base.width() - 1, self._base.height() - 1)

    def mousePressEvent(self, event) -> None:
        self._origin = event.position().toPoint()
        self._rect = QRect(self._origin, self._origin).intersected(self._image_rect())
        self._grid = None
        self.update()

    def mouseMoveEvent(self, event) -> None:
        if self._origin is not None:
            self._rect = (
                QRect(self._origin, event.position().toPoint())
                .normalized()
                .intersected(self._image_rect())
            )
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        if self._origin is None:
            return
        self._rect = (
            QRect(self._origin, event.position().toPoint())
            .normalized()
            .intersected(self._image_rect())
        )
        self._origin = None
        self.update()
        if self._rect.width() > 8 and self._rect.height() > 8:
            self.selection_finished.emit()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._base)
        # Hard guarantee: never paint the selection outside the image, no matter
        # how far the mouse is dragged beyond the window.
        painter.setClipRect(self._image_rect())
        if not self._rect.isNull():
            painter.setPen(QPen(GRID_COLOR, 2))
            painter.drawRect(self._rect)
            if self._grid is not None:
                self._paint_grid(painter)
        painter.end()

    def _paint_grid(self, painter: QPainter) -> None:
        rows, cols = self._grid
        painter.setPen(QPen(GRID_COLOR, 1))
        for index in range(1, cols):
            x = round(self._rect.left() + self._rect.width() * index / cols)
            painter.drawLine(x, self._rect.top(), x, self._rect.bottom())
        for index in range(1, rows):
            y = round(self._rect.top() + self._rect.height() * index / rows)
            painter.drawLine(self._rect.left(), y, self._rect.right(), y)

    def selection_box_px(self) -> tuple[int, int, int, int] | None:
        if self._rect.isNull() or self._rect.width() < 2 or self._rect.height() < 2:
            return None
        inverse = 1.0 / self._scale
        return (
            round(self._rect.left() * inverse),
            round(self._rect.top() * inverse),
            round(self._rect.right() * inverse),
            round(self._rect.bottom() * inverse),
        )

    def set_grid(self, rows: int, cols: int) -> None:
        self._grid = (rows, cols)
        self.update()


class _LayoutSelectDialog(QDialog):
    def __init__(self, frame: np.ndarray) -> None:
        super().__init__()
        self.setWindowTitle("Select Puzzle Area")
        self._frame = frame
        self._box: tuple[int, int, int, int] | None = None

        layout = QVBoxLayout(self)
        self._info = QLabel(
            "Drag a box around the puzzle board. The grid is detected automatically — "
            "if the green grid lines are wrong, fix Rows/Columns below, then Accept."
        )
        self._info.setWordWrap(True)
        layout.addWidget(self._info)

        self._canvas = _ImageCanvas(frame)
        self._canvas.selection_finished.connect(self._on_selection)
        scroll = QScrollArea()
        scroll.setWidget(self._canvas)
        scroll.setAlignment(Qt.AlignCenter)
        layout.addWidget(scroll, stretch=1)

        grid_row = QHBoxLayout()
        grid_row.addWidget(QLabel("Rows:"))
        self._rows_spin = self._make_spin()
        grid_row.addWidget(self._rows_spin)
        grid_row.addSpacing(20)
        grid_row.addWidget(QLabel("Columns:"))
        self._cols_spin = self._make_spin()
        grid_row.addWidget(self._cols_spin)
        grid_row.addStretch(1)
        layout.addLayout(grid_row)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel_button = QPushButton("Cancel")
        cancel_button.clicked.connect(self.reject)
        buttons.addWidget(cancel_button)
        self._accept_button = QPushButton("Accept")
        self._accept_button.setEnabled(False)
        self._accept_button.setDefault(True)
        self._accept_button.clicked.connect(self.accept)
        buttons.addWidget(self._accept_button)
        layout.addLayout(buttons)

        canvas_size = self._canvas.size()
        self.resize(min(canvas_size.width() + 60, 1280), min(canvas_size.height() + 180, 900))

    def _make_spin(self) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(GRID_MIN, GRID_MAX)
        spin.setEnabled(False)
        spin.valueChanged.connect(self._on_grid_changed)
        return spin

    def _on_selection(self) -> None:
        box = self._canvas.selection_box_px()
        if box is None:
            return
        self._box = box
        rows, cols = self._guess_grid(box)
        for spin, value in ((self._rows_spin, rows), (self._cols_spin, cols)):
            spin.blockSignals(True)
            spin.setValue(value)
            spin.setEnabled(True)
            spin.blockSignals(False)
        self._canvas.set_grid(rows, cols)
        self._info.setText(
            f"Detected {rows} x {cols}. If the green grid lines don't match the real "
            "tiles, fix Rows/Columns, then Accept."
        )
        self._accept_button.setEnabled(True)

    def _guess_grid(self, box: tuple[int, int, int, int]) -> tuple[int, int]:
        try:
            result = detect_grid_in_box(
                self._frame,
                box,
                min_rows=GUESS_MIN,
                max_rows=GUESS_MAX,
                min_cols=GUESS_MIN,
                max_cols=GUESS_MAX,
            )
        except Exception:  # noqa: BLE001 - guess only; fall back to the smallest grid
            return GUESS_MIN, GUESS_MIN
        return result.best.grid.rows, result.best.grid.cols

    def _on_grid_changed(self) -> None:
        if self._box is not None:
            self._canvas.set_grid(self._rows_spin.value(), self._cols_spin.value())

    def selection_grid(self) -> GridSpec | None:
        if self._box is None:
            return None
        height, width = self._frame.shape[:2]
        x0, y0, x1, y1 = self._box
        # Clamp to the frame so rounding can never push NormalizedBox out of [0, 1].
        x0 = max(0, min(x0, width - 1))
        y0 = max(0, min(y0, height - 1))
        x1 = max(x0 + 1, min(x1, width))
        y1 = max(y0 + 1, min(y1, height))
        return GridSpec(
            rows=self._rows_spin.value(),
            cols=self._cols_spin.value(),
            box=NormalizedBox(x0 / width, y0 / height, x1 / width, y1 / height),
        )


def _exec_dialog(frame: np.ndarray) -> GridSpec | None:
    dialog = _LayoutSelectDialog(frame)
    if dialog.exec() == QDialog.Accepted:
        return dialog.selection_grid()
    return None


class _SelectorBridge(QObject):
    """Runs the modal selector on the GUI thread for a blocked worker thread."""

    _open = Signal(object, object)

    def __init__(self) -> None:
        super().__init__()
        self._open.connect(self._on_open, Qt.QueuedConnection)

    def run(self, frame: np.ndarray) -> GridSpec | None:
        holder: dict = {"event": threading.Event(), "result": None}
        self._open.emit(frame, holder)
        holder["event"].wait()
        return holder["result"]

    def _on_open(self, frame: np.ndarray, holder: dict) -> None:
        try:
            holder["result"] = _exec_dialog(frame)
        finally:
            holder["event"].set()


_bridge: _SelectorBridge | None = None


def request_layout_selection(frame: np.ndarray) -> GridSpec | None:
    """Ask the user to frame the puzzle and confirm the grid.

    Returns the confirmed ``GridSpec``, or ``None`` when the user cancels or
    there is no running Qt application (headless run / unit test).
    """

    app = QApplication.instance()
    if app is None:
        return None

    if QThread.currentThread() is app.thread():
        return _exec_dialog(frame)

    global _bridge
    if _bridge is None:
        bridge = _SelectorBridge()
        bridge.moveToThread(app.thread())
        _bridge = bridge
    return _bridge.run(frame)
