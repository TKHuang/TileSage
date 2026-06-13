from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from tilesage.core.sliding_board import Move, SlidingBoard


@dataclass(frozen=True, slots=True)
class CellClick:
    row: int
    col: int
    move: Move
    tile: int


def moves_to_cell_clicks(start: SlidingBoard, moves: Iterable[Move]) -> tuple[CellClick, ...]:
    """Convert blank moves into the adjacent tile cells that must be clicked."""

    board = start
    clicks: list[CellClick] = []
    for move in moves:
        blank_row, blank_col = board.index_to_cell(board.blank_index)
        row_delta, col_delta = move.delta
        target_row = blank_row + row_delta
        target_col = blank_col + col_delta
        target_index = board.cell_to_index(target_row, target_col)
        clicks.append(
            CellClick(
                row=target_row,
                col=target_col,
                move=move,
                tile=board.tiles[target_index],
            )
        )
        next_board = board.move(move)
        if next_board is None:
            raise ValueError(f"illegal move in solution: {move}")
        board = next_board
    return tuple(clicks)
