from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from enum import StrEnum


class Move(StrEnum):
    """Direction the blank cell moves."""

    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"

    @property
    def delta(self) -> tuple[int, int]:
        return {
            Move.UP: (-1, 0),
            Move.DOWN: (1, 0),
            Move.LEFT: (0, -1),
            Move.RIGHT: (0, 1),
        }[self]

    @property
    def opposite(self) -> Move:
        return {
            Move.UP: Move.DOWN,
            Move.DOWN: Move.UP,
            Move.LEFT: Move.RIGHT,
            Move.RIGHT: Move.LEFT,
        }[self]


@dataclass(frozen=True, slots=True)
class SlidingBoard:
    """Immutable board state for an N-puzzle.

    Tile value 0 is the blank cell. Moves describe where the blank moves.
    """

    tiles: tuple[int, ...]
    rows: int
    cols: int
    blank_value: int = 0

    def __post_init__(self) -> None:
        if self.rows <= 1 or self.cols <= 1:
            raise ValueError("rows and cols must be greater than 1")
        expected_len = self.rows * self.cols
        if len(self.tiles) != expected_len:
            raise ValueError(f"expected {expected_len} tiles, got {len(self.tiles)}")
        if len(set(self.tiles)) != expected_len:
            raise ValueError("tiles must be unique")
        if self.blank_value not in self.tiles:
            raise ValueError("blank tile is missing")

    @classmethod
    def from_iterable(
        cls,
        values: Iterable[int],
        rows: int,
        cols: int,
        blank_value: int = 0,
    ) -> SlidingBoard:
        return cls(tuple(values), rows=rows, cols=cols, blank_value=blank_value)

    @classmethod
    def goal(cls, rows: int, cols: int, blank_value: int = 0) -> SlidingBoard:
        values = tuple(range(1, rows * cols)) + (blank_value,)
        return cls(values, rows=rows, cols=cols, blank_value=blank_value)

    @property
    def size(self) -> int:
        return self.rows * self.cols

    @property
    def blank_index(self) -> int:
        return self.tiles.index(self.blank_value)

    def index_to_cell(self, index: int) -> tuple[int, int]:
        return divmod(index, self.cols)

    def cell_to_index(self, row: int, col: int) -> int:
        return row * self.cols + col

    def is_goal(self, goal: SlidingBoard | None = None) -> bool:
        goal = goal or SlidingBoard.goal(self.rows, self.cols, self.blank_value)
        return self.tiles == goal.tiles

    def move(self, move: Move) -> SlidingBoard | None:
        blank_row, blank_col = self.index_to_cell(self.blank_index)
        row_delta, col_delta = move.delta
        target_row = blank_row + row_delta
        target_col = blank_col + col_delta
        if not (0 <= target_row < self.rows and 0 <= target_col < self.cols):
            return None

        target_index = self.cell_to_index(target_row, target_col)
        next_tiles = list(self.tiles)
        next_tiles[self.blank_index], next_tiles[target_index] = (
            next_tiles[target_index],
            next_tiles[self.blank_index],
        )
        return SlidingBoard(tuple(next_tiles), self.rows, self.cols, self.blank_value)

    def neighbors(self, previous_move: Move | None = None) -> Iterator[tuple[Move, SlidingBoard]]:
        for move in (Move.UP, Move.DOWN, Move.LEFT, Move.RIGHT):
            if previous_move is not None and move == previous_move.opposite:
                continue
            next_board = self.move(move)
            if next_board is not None:
                yield move, next_board

    def manhattan_distance(self, goal: SlidingBoard | None = None) -> int:
        goal = goal or SlidingBoard.goal(self.rows, self.cols, self.blank_value)
        goal_positions = {tile: goal.index_to_cell(index) for index, tile in enumerate(goal.tiles)}
        distance = 0
        for index, tile in enumerate(self.tiles):
            if tile == self.blank_value:
                continue
            row, col = self.index_to_cell(index)
            goal_row, goal_col = goal_positions[tile]
            distance += abs(row - goal_row) + abs(col - goal_col)
        return distance

    def is_solvable(self, goal: SlidingBoard | None = None) -> bool:
        goal = goal or SlidingBoard.goal(self.rows, self.cols, self.blank_value)
        self._ensure_compatible_goal(goal)
        return self._parity() == goal._parity()

    def _ensure_compatible_goal(self, goal: SlidingBoard) -> None:
        if self.rows != goal.rows or self.cols != goal.cols:
            raise ValueError("goal board dimensions do not match")
        if set(self.tiles) != set(goal.tiles):
            raise ValueError("goal board tiles do not match")

    def _parity(self) -> int:
        ranks = [tile for tile in self.tiles if tile != self.blank_value]
        inversions = 0
        for i, left in enumerate(ranks):
            for right in ranks[i + 1 :]:
                if left > right:
                    inversions += 1

        if self.cols % 2 == 1:
            return inversions % 2

        blank_row, _ = self.index_to_cell(self.blank_index)
        blank_row_from_bottom = self.rows - blank_row
        return (inversions + blank_row_from_bottom) % 2
