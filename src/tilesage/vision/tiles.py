"""Slice a detected board into tile images and guess the blank cell."""

from __future__ import annotations

import cv2
import numpy as np

from tilesage.vision.grid import GridSpec


def split_cells(frame: np.ndarray, grid: GridSpec) -> list[np.ndarray]:
    """Slice the board region of ``frame`` into row-major cell images."""

    height, width = frame.shape[:2]
    left, top, right, bottom = grid.box.to_pixels(width, height)
    board = frame[top:bottom, left:right]
    if board.size == 0:
        raise ValueError("grid box produced an empty crop")

    cells: list[np.ndarray] = []
    for row in range(grid.rows):
        y0 = round(row * board.shape[0] / grid.rows)
        y1 = round((row + 1) * board.shape[0] / grid.rows)
        for col in range(grid.cols):
            x0 = round(col * board.shape[1] / grid.cols)
            x1 = round((col + 1) * board.shape[1] / grid.cols)
            cells.append(board[y0:y1, x0:x1])
    return cells


def detect_blank_index(cells: list[np.ndarray]) -> int:
    """Guess the blank cell as the most uniform one (lowest edge energy)."""

    best_index = 0
    best_energy: float | None = None
    for index, cell in enumerate(cells):
        if cell.size == 0:
            continue
        gray = cv2.cvtColor(
            cv2.resize(cell, (64, 64), interpolation=cv2.INTER_AREA),
            cv2.COLOR_BGR2GRAY,
        )
        energy = float(
            np.mean(np.abs(cv2.Sobel(gray, cv2.CV_32F, 1, 0)))
            + np.mean(np.abs(cv2.Sobel(gray, cv2.CV_32F, 0, 1)))
        )
        if best_energy is None or energy < best_energy:
            best_energy = energy
            best_index = index
    return best_index
