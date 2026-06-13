from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class NormalizedBox:
    left: float
    top: float
    right: float
    bottom: float

    def __post_init__(self) -> None:
        values = (self.left, self.top, self.right, self.bottom)
        if any(value < 0 or value > 1 for value in values):
            raise ValueError("normalized box values must be within [0, 1]")
        if self.left >= self.right or self.top >= self.bottom:
            raise ValueError("box right/bottom must be greater than left/top")

    def to_pixels(self, width: int, height: int) -> tuple[int, int, int, int]:
        return (
            round(self.left * width),
            round(self.top * height),
            round(self.right * width),
            round(self.bottom * height),
        )


@dataclass(frozen=True, slots=True)
class GridSpec:
    rows: int
    cols: int
    box: NormalizedBox

    def __post_init__(self) -> None:
        if self.rows <= 1 or self.cols <= 1:
            raise ValueError("rows and cols must be greater than 1")

    def cell_box(self, row: int, col: int) -> NormalizedBox:
        if not (0 <= row < self.rows and 0 <= col < self.cols):
            raise ValueError(f"cell ({row}, {col}) is outside grid")

        cell_width = (self.box.right - self.box.left) / self.cols
        cell_height = (self.box.bottom - self.box.top) / self.rows
        left = self.box.left + col * cell_width
        top = self.box.top + row * cell_height
        return NormalizedBox(left, top, left + cell_width, top + cell_height)

    def cell_center(self, row: int, col: int) -> tuple[float, float]:
        box = self.cell_box(row, col)
        return ((box.left + box.right) / 2, (box.top + box.bottom) / 2)
