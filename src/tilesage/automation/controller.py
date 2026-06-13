from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from tilesage.automation.plan import CellClick
from tilesage.vision.grid import GridSpec


class PuzzleController(Protocol):
    def click_cell(self, row: int, col: int) -> None:
        pass


@dataclass(slots=True)
class OkTaskController:
    """Controller adapter for ok-script task instances."""

    task: object
    grid: GridSpec
    restore_cursor: bool = True
    after_click_sleep: float = 0.15

    def click_cell(self, row: int, col: int) -> None:
        # cell_center is normalized (0..1); ok-script's click() proxies that to
        # click_relative, converting to window pixels.
        x, y = self.grid.cell_center(row, col)
        self.task.click(
            x,
            y,
            move=True,
            move_back=self.restore_cursor,
            after_sleep=self.after_click_sleep,
        )


def execute_clicks(controller: PuzzleController, clicks: tuple[CellClick, ...]) -> None:
    for click in clicks:
        controller.click_cell(click.row, click.col)
