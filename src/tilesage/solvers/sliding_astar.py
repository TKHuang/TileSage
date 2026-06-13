from __future__ import annotations

import heapq
import time
from dataclasses import dataclass

from tilesage.core.sliding_board import Move, SlidingBoard


class UnsolvablePuzzle(ValueError):
    pass


class SearchLimitExceeded(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class SlidingSolution:
    moves: tuple[Move, ...]
    expanded: int
    generated: int
    elapsed_seconds: float

    @property
    def cost(self) -> int:
        return len(self.moves)


def solve_sliding_puzzle(
    start: SlidingBoard,
    goal: SlidingBoard | None = None,
    *,
    max_expansions: int = 200_000,
    timeout_seconds: float | None = 10.0,
    heuristic_weight: float = 1.0,
) -> SlidingSolution:
    """Solve an N-puzzle with A*.

    `heuristic_weight=1.0` is optimal A*. Higher values are faster but may
    return a non-optimal route.
    """

    if heuristic_weight <= 0:
        raise ValueError("heuristic_weight must be positive")

    goal = goal or SlidingBoard.goal(start.rows, start.cols, start.blank_value)
    if not start.is_solvable(goal):
        raise UnsolvablePuzzle("board parity does not match the goal")

    started = time.perf_counter()
    if start.is_goal(goal):
        return SlidingSolution((), expanded=0, generated=0, elapsed_seconds=0.0)

    open_heap: list[tuple[float, int, int, tuple[int, ...], Move | None]] = []
    counter = 0
    start_h = start.manhattan_distance(goal)
    heapq.heappush(open_heap, (start_h * heuristic_weight, 0, counter, start.tiles, None))

    boards: dict[tuple[int, ...], SlidingBoard] = {start.tiles: start}
    g_score: dict[tuple[int, ...], int] = {start.tiles: 0}
    came_from: dict[tuple[int, ...], tuple[tuple[int, ...], Move]] = {}
    closed: set[tuple[int, ...]] = set()
    expanded = 0
    generated = 1

    while open_heap:
        if timeout_seconds is not None and time.perf_counter() - started > timeout_seconds:
            raise SearchLimitExceeded(f"search timed out after {timeout_seconds:.2f}s")
        if expanded >= max_expansions:
            raise SearchLimitExceeded(f"expanded more than {max_expansions} states")

        _, current_g, _, current_key, previous_move = heapq.heappop(open_heap)
        if current_key in closed:
            continue
        current = boards[current_key]

        if current.is_goal(goal):
            return SlidingSolution(
                moves=_reconstruct_moves(came_from, current_key),
                expanded=expanded,
                generated=generated,
                elapsed_seconds=time.perf_counter() - started,
            )

        closed.add(current_key)
        expanded += 1

        for move, neighbor in current.neighbors(previous_move):
            neighbor_key = neighbor.tiles
            if neighbor_key in closed:
                continue

            tentative_g = current_g + 1
            if tentative_g >= g_score.get(neighbor_key, 1 << 60):
                continue

            boards[neighbor_key] = neighbor
            g_score[neighbor_key] = tentative_g
            came_from[neighbor_key] = (current_key, move)
            counter += 1
            generated += 1
            f_score = tentative_g + heuristic_weight * neighbor.manhattan_distance(goal)
            heapq.heappush(open_heap, (f_score, tentative_g, counter, neighbor_key, move))

    raise SearchLimitExceeded("search exhausted without reaching the goal")


def _reconstruct_moves(
    came_from: dict[tuple[int, ...], tuple[tuple[int, ...], Move]],
    current_key: tuple[int, ...],
) -> tuple[Move, ...]:
    moves: list[Move] = []
    while current_key in came_from:
        current_key, move = came_from[current_key]
        moves.append(move)
    moves.reverse()
    return tuple(moves)
