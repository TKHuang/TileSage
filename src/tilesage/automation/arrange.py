"""Turn an interactive tile arrangement into solver start/goal boards.

The user arranges the captured tiles into the solved layout. We label each tile
by its *current* board position (0..N-1, row-major), so the current state is the
identity permutation and the user's arrangement is the goal permutation. No tile
recognition is needed: positions carry the identity.
"""

from __future__ import annotations

from collections.abc import Sequence

from tilesage.core.sliding_board import SlidingBoard


def boards_from_arrangement(
    rows: int,
    cols: int,
    blank_cell: int,
    placement: Sequence[int],
) -> tuple[SlidingBoard, SlidingBoard]:
    """Build ``(start, goal)`` boards from a user arrangement.

    ``placement[p]`` is the original cell index of the tile the user placed at
    board position ``p`` in the solved layout. ``blank_cell`` is the original
    cell index of the blank tile. Tiles are labelled by their original position,
    so ``start`` is the identity permutation with the blank at ``blank_cell``.
    """

    size = rows * cols
    if not (0 <= blank_cell < size):
        raise ValueError(f"blank_cell {blank_cell} out of range for {rows}x{cols}")
    if len(placement) != size:
        raise ValueError(f"placement has {len(placement)} entries, expected {size}")
    if sorted(placement) != list(range(size)):
        raise ValueError("placement must be a permutation of 0..N-1")

    start = SlidingBoard.from_iterable(range(size), rows=rows, cols=cols, blank_value=blank_cell)
    goal = SlidingBoard.from_iterable(placement, rows=rows, cols=cols, blank_value=blank_cell)
    return start, goal
