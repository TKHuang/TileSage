"""Interactive arrange-and-solve dialog.

The user drags the captured tiles into the solved layout. Tiles are labelled by
their current board position, so the current state is the identity permutation
and the user's arrangement is the goal. The dialog solves on the GUI thread and
previews the move count; the caller (worker thread) blocks until the user runs
or cancels, then performs the clicks.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass

import cv2
import numpy as np
from PySide6.QtCore import QObject, QPoint, Qt, QThread, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from tilesage.automation.arrange import boards_from_arrangement
from tilesage.automation.plan import CellClick, moves_to_cell_clicks
from tilesage.solvers.sliding_astar import (
    SearchLimitExceeded,
    UnsolvablePuzzle,
    solve_sliding_puzzle,
)
from tilesage.vision.grid import GridSpec
from tilesage.vision.tiles import detect_blank_index, split_cells

MAX_BOARD_SIDE = 720
TILE_COLOR = QColor(70, 200, 90)
BLANK_COLOR = QColor(255, 90, 90)


@dataclass(frozen=True, slots=True)
class ArrangeSolveResult:
    clicks: tuple[CellClick, ...]
    move_count: int


@dataclass(frozen=True, slots=True)
class _SolveParams:
    max_expansions: int
    timeout_seconds: float
    heuristic_weight: float


class _ArrangeCanvas(QWidget):
    """Grid of tile images; drag to swap, double-click to mark the blank."""

    arrangement_changed = Signal()

    def __init__(self, cells: list[np.ndarray], rows: int, cols: int, blank_cell: int) -> None:
        super().__init__()
        self._rows = rows
        self._cols = cols
        self.placement = list(range(rows * cols))
        self.blank_cell = blank_cell

        reference = next((cell for cell in cells if cell.size), None)
        if reference is None:
            raise ValueError("no tiles to display")
        tile_h, tile_w = reference.shape[:2]
        scale = min(1.0, MAX_BOARD_SIDE / max(tile_w * cols, tile_h * rows))
        self._cell_w = max(1, round(tile_w * scale))
        self._cell_h = max(1, round(tile_h * scale))
        self._tiles = [self._tile_pixmap(cell) for cell in cells]

        self.setFixedSize(self._cell_w * cols, self._cell_h * rows)
        self._drag_src: int | None = None
        self._drag_pos: QPoint | None = None

    def _tile_pixmap(self, cell: np.ndarray) -> QPixmap:
        resized = cv2.resize(cell, (self._cell_w, self._cell_h), interpolation=cv2.INTER_AREA)
        rgb = np.ascontiguousarray(cv2.cvtColor(resized, cv2.COLOR_BGR2RGB))
        image = QImage(rgb.data, self._cell_w, self._cell_h, 3 * self._cell_w, QImage.Format_RGB888)
        return QPixmap.fromImage(image.copy())

    def _position_at(self, point: QPoint) -> int | None:
        col = point.x() // self._cell_w
        row = point.y() // self._cell_h
        if 0 <= row < self._rows and 0 <= col < self._cols:
            return row * self._cols + col
        return None

    def mousePressEvent(self, event) -> None:
        self._drag_src = self._position_at(event.position().toPoint())
        self._drag_pos = event.position().toPoint()
        self.update()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_src is not None:
            self._drag_pos = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        if self._drag_src is None:
            return
        destination = self._position_at(event.position().toPoint())
        if destination is not None:
            if destination == self._drag_src:
                # A click (no drag) marks the tile under the cursor as the blank.
                self.blank_cell = self.placement[destination]
                self.arrangement_changed.emit()
            else:
                # A drag swaps the two tiles.
                self.placement[self._drag_src], self.placement[destination] = (
                    self.placement[destination],
                    self.placement[self._drag_src],
                )
                self.arrangement_changed.emit()
        self._drag_src = None
        self._drag_pos = None
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        for position in range(self._rows * self._cols):
            row, col = divmod(position, self._cols)
            x = col * self._cell_w
            y = row * self._cell_h
            original = self.placement[position]
            painter.setOpacity(0.25 if position == self._drag_src else 1.0)
            painter.drawPixmap(x, y, self._tiles[original])
            painter.setOpacity(1.0)

            is_blank = original == self.blank_cell
            if is_blank:
                painter.fillRect(x, y, self._cell_w, self._cell_h, QColor(255, 90, 90, 110))
                painter.setPen(QPen(BLANK_COLOR, 4))
                painter.drawRect(x + 2, y + 2, self._cell_w - 4, self._cell_h - 4)
                painter.fillRect(x + 2, y + 2, 64, 20, BLANK_COLOR)
                painter.setPen(QColor(255, 255, 255))
                painter.drawText(x + 7, y + 17, "BLANK")
            else:
                painter.setPen(QPen(TILE_COLOR, 1))
                painter.drawRect(x, y, self._cell_w - 1, self._cell_h - 1)

        if self._drag_src is not None and self._drag_pos is not None:
            painter.setOpacity(0.7)
            painter.drawPixmap(
                self._drag_pos.x() - self._cell_w // 2,
                self._drag_pos.y() - self._cell_h // 2,
                self._tiles[self.placement[self._drag_src]],
            )
            painter.setOpacity(1.0)
        painter.end()


class _ArrangeDialog(QDialog):
    def __init__(self, frame: np.ndarray, grid: GridSpec, params: _SolveParams) -> None:
        super().__init__()
        self.setWindowTitle("Arrange & Solve")
        self._grid = grid
        self._params = params
        self._result: ArrangeSolveResult | None = None

        cells = split_cells(frame, grid)
        blank = detect_blank_index(cells)

        layout = QVBoxLayout(self)
        self._info = QLabel(
            "1) Click the empty slot to mark the blank (shown red) — it must sit on the "
            "real empty tile or the solution will be wrong.\n"
            "2) Drag tiles into the solved layout.\n"
            "3) Press Solve, then Run."
        )
        self._info.setWordWrap(True)
        layout.addWidget(self._info)

        self._canvas = _ArrangeCanvas(cells, grid.rows, grid.cols, blank)
        self._canvas.arrangement_changed.connect(self._on_changed)
        holder = QHBoxLayout()
        holder.addStretch(1)
        holder.addWidget(self._canvas)
        holder.addStretch(1)
        layout.addLayout(holder, stretch=1)

        self._status = QLabel("")
        self._status.setWordWrap(True)
        layout.addWidget(self._status)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel_button = QPushButton("Cancel")
        cancel_button.clicked.connect(self.reject)
        buttons.addWidget(cancel_button)
        self._solve_button = QPushButton("Solve")
        self._solve_button.clicked.connect(self._on_solve)
        buttons.addWidget(self._solve_button)
        self._run_button = QPushButton("Run")
        self._run_button.setEnabled(False)
        self._run_button.setDefault(True)
        self._run_button.clicked.connect(self.accept)
        buttons.addWidget(self._run_button)
        layout.addLayout(buttons)

    def _on_changed(self) -> None:
        self._result = None
        self._run_button.setEnabled(False)
        self._status.setText("")

    def _on_solve(self) -> None:
        try:
            start, goal = boards_from_arrangement(
                self._grid.rows,
                self._grid.cols,
                self._canvas.blank_cell,
                self._canvas.placement,
            )
            solution = solve_sliding_puzzle(
                start,
                goal,
                max_expansions=self._params.max_expansions,
                timeout_seconds=self._params.timeout_seconds,
                heuristic_weight=self._params.heuristic_weight,
            )
        except UnsolvablePuzzle:
            self._status.setText(
                "This arrangement can't be reached by sliding (parity). "
                "Re-arrange, or double-click the correct blank tile."
            )
            return
        except SearchLimitExceeded as exc:
            self._status.setText(f"No solution within limits: {exc}")
            return
        except ValueError as exc:
            self._status.setText(f"Invalid arrangement: {exc}")
            return

        clicks = moves_to_cell_clicks(start, solution.moves)
        self._result = ArrangeSolveResult(clicks=clicks, move_count=len(clicks))
        if not clicks:
            self._status.setText("Already solved — nothing to click.")
        else:
            self._status.setText(
                f"Solved in {len(clicks)} moves. Press Run to perform {len(clicks)} clicks."
            )
        self._run_button.setEnabled(True)

    def result_value(self) -> ArrangeSolveResult | None:
        return self._result


def _exec_dialog(
    frame: np.ndarray, grid: GridSpec, params: _SolveParams
) -> ArrangeSolveResult | None:
    dialog = _ArrangeDialog(frame, grid, params)
    if dialog.exec() == QDialog.Accepted:
        return dialog.result_value()
    return None


class _ArrangeBridge(QObject):
    """Runs the modal arrange/solve dialog on the GUI thread for a worker thread."""

    _open = Signal(object, object, object, object)

    def __init__(self) -> None:
        super().__init__()
        self._open.connect(self._on_open, Qt.QueuedConnection)

    def run(
        self, frame: np.ndarray, grid: GridSpec, params: _SolveParams
    ) -> ArrangeSolveResult | None:
        holder: dict = {"event": threading.Event(), "result": None}
        self._open.emit(frame, grid, params, holder)
        holder["event"].wait()
        return holder["result"]

    def _on_open(
        self, frame: np.ndarray, grid: GridSpec, params: _SolveParams, holder: dict
    ) -> None:
        try:
            holder["result"] = _exec_dialog(frame, grid, params)
        finally:
            holder["event"].set()


_bridge: _ArrangeBridge | None = None


def request_arrange_solution(
    frame: np.ndarray,
    grid: GridSpec,
    *,
    max_expansions: int = 200_000,
    timeout_seconds: float = 10.0,
    heuristic_weight: float = 1.0,
) -> ArrangeSolveResult | None:
    """Show the arrange/solve dialog and return the confirmed click plan.

    Returns ``None`` when the user cancels or there is no running Qt application
    (headless run / unit test).
    """

    app = QApplication.instance()
    if app is None:
        return None

    params = _SolveParams(int(max_expansions), float(timeout_seconds), float(heuristic_weight))
    if QThread.currentThread() is app.thread():
        return _exec_dialog(frame, grid, params)

    global _bridge
    if _bridge is None:
        bridge = _ArrangeBridge()
        bridge.moveToThread(app.thread())
        _bridge = bridge
    return _bridge.run(frame, grid, params)
