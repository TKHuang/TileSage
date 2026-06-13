from __future__ import annotations

import time

import numpy as np
from ok import BaseTask
from qfluentwidgets import FluentIcon

from tilesage.automation.controller import OkTaskController
from tilesage.ok.layout_selector import request_layout_selection
from tilesage.ok.solve_arranger import request_arrange_solution
from tilesage.vision.frame_source import OkTaskFrameSource, wait_for_stable_frame
from tilesage.vision.grid import GridSpec

CONF_STABLE_TIMEOUT = "Stable Timeout Seconds"


class SlidingPuzzleTask(BaseTask):
    """Interactive sliding-puzzle solver: frame the board, arrange tiles, auto-click."""

    CONF_MAX_EXPANSIONS = "Max Expansions"
    CONF_TIMEOUT_SECONDS = "Timeout Seconds"
    CONF_HEURISTIC_WEIGHT = "Heuristic Weight"
    CONF_CLICK_DELAY = "Click Delay"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "Solve Sliding Puzzle"
        self.description = "Frame the board, arrange tiles to the solved layout, then auto-click."
        self.icon = FluentIcon.GAME
        self.default_config.update(
            {
                self.CONF_MAX_EXPANSIONS: 200000,
                self.CONF_TIMEOUT_SECONDS: 10.0,
                self.CONF_HEURISTIC_WEIGHT: 1.0,
                self.CONF_CLICK_DELAY: 0.4,
                CONF_STABLE_TIMEOUT: 3.0,
            }
        )
        self.config_description.update(
            {
                self.CONF_MAX_EXPANSIONS: (
                    "Solver search cap (states expanded). Raise for bigger/harder boards "
                    "if solving reports it hit the limit."
                ),
                self.CONF_TIMEOUT_SECONDS: (
                    "Solver time budget in seconds. Raise for bigger/harder boards."
                ),
                self.CONF_HEURISTIC_WEIGHT: (
                    "1.0 is optimal A*. Higher is faster but may be non-optimal."
                ),
                self.CONF_CLICK_DELAY: (
                    "Seconds to wait after each click. Increase if the game can't keep up "
                    "and tiles are still sliding when the next click fires (try 0.4-0.8)."
                ),
                CONF_STABLE_TIMEOUT: (
                    "Seconds to wait for the screen to stop changing before capturing."
                ),
            }
        )

    def run(self):
        frame = _capture_stable_frame(self)
        grid = request_layout_selection(frame)
        if grid is None:
            self.log_info("solve cancelled (no box drawn)")
            return

        box = grid.box
        self.log_info(
            f"layout {grid.rows}x{grid.cols} "
            f"box=({box.left:.3f},{box.top:.3f},{box.right:.3f},{box.bottom:.3f})"
        )
        plan = request_arrange_solution(
            frame,
            grid,
            max_expansions=int(self.config.get(self.CONF_MAX_EXPANSIONS, 200000)),
            timeout_seconds=float(self.config.get(self.CONF_TIMEOUT_SECONDS, 10.0)),
            heuristic_weight=float(self.config.get(self.CONF_HEURISTIC_WEIGHT, 1.0)),
        )
        if plan is None:
            self.log_info("solve cancelled (no arrangement run)")
            return

        self.log_info(f"arranged solve: {plan.move_count} moves, grid={grid.rows}x{grid.cols}")
        self._execute(grid, plan.clicks)

    def _focus_game(self) -> None:
        """Bring the game to the foreground and wait until it really is.

        ``bring_to_front`` only requests focus (SetForegroundWindow) and returns
        immediately, so clicking right away makes the first click land as a
        window-activation click instead of on the puzzle. We wait for the window
        to actually report foreground, then settle briefly, before clicking.
        """

        try:
            self.ensure_in_front()
        except Exception as exc:  # noqa: BLE001 - keep going even if focusing fails
            self.log_info(f"ensure_in_front failed: {exc}")
            return

        hwnd = getattr(self, "hwnd", None)
        if hwnd is not None:
            deadline = time.perf_counter() + 2.0
            focused = False
            while time.perf_counter() < deadline:
                try:
                    if hwnd.is_foreground():
                        focused = True
                        break
                except Exception:  # noqa: BLE001 - treat probe errors as "unknown"
                    break
                self.sleep(0.05)
            if not focused:
                self.log_info("game window not confirmed foreground; clicking anyway")

        # Settle so window activation fully completes before the first click.
        self.sleep(0.3)

    def _execute(self, grid: GridSpec, clicks) -> None:
        if not clicks:
            self.log_info("no clicks to perform (already solved)")
            return

        self._focus_game()

        width = int(getattr(self, "width", 0) or 0)
        height = int(getattr(self, "height", 0) or 0)
        box = grid.box
        self.log_info(
            f"executing {len(clicks)} clicks "
            f"(window={width}x{height}, "
            f"box=({box.left:.3f},{box.top:.3f},{box.right:.3f},{box.bottom:.3f}))"
        )
        controller = OkTaskController(
            self,
            grid,
            after_click_sleep=float(self.config.get(self.CONF_CLICK_DELAY, 0.4)),
        )
        for index, click in enumerate(clicks, start=1):
            x, y = grid.cell_center(click.row, click.col)
            self.log_info(
                f"click {index}/{len(clicks)} cell=({click.row},{click.col}) "
                f"norm=({x:.3f},{y:.3f}) px=({int(width * x)},{int(height * y)})"
            )
            controller.click_cell(click.row, click.col)
        self.log_info("clicks done")


def _capture_stable_frame(task: BaseTask) -> np.ndarray:
    source = OkTaskFrameSource(task)
    return wait_for_stable_frame(
        source,
        timeout_seconds=float(task.config.get(CONF_STABLE_TIMEOUT, 3.0)),
    )
