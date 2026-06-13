import unittest

import numpy as np

from tilesage.automation.arrange import boards_from_arrangement
from tilesage.automation.plan import moves_to_cell_clicks
from tilesage.core.sliding_board import Move
from tilesage.solvers.sliding_astar import solve_sliding_puzzle
from tilesage.vision.grid import GridSpec, NormalizedBox
from tilesage.vision.tiles import detect_blank_index, split_cells


class BoardsFromArrangementTest(unittest.TestCase):
    def test_identity_arrangement_produces_equal_start_and_goal(self):
        start, goal = boards_from_arrangement(2, 3, blank_cell=5, placement=list(range(6)))

        self.assertEqual(start.tiles, (0, 1, 2, 3, 4, 5))
        self.assertEqual(goal.tiles, (0, 1, 2, 3, 4, 5))
        self.assertEqual(start.blank_value, 5)
        self.assertEqual(goal.blank_value, 5)

    def test_goal_reflects_placement(self):
        start, goal = boards_from_arrangement(2, 3, blank_cell=5, placement=[0, 5, 1, 3, 4, 2])

        self.assertEqual(start.tiles, (0, 1, 2, 3, 4, 5))
        self.assertEqual(goal.tiles, (0, 5, 1, 3, 4, 2))

    def test_rejects_non_permutation(self):
        with self.assertRaises(ValueError):
            boards_from_arrangement(2, 3, blank_cell=0, placement=[0, 0, 1, 2, 3, 4])

    def test_rejects_wrong_length(self):
        with self.assertRaises(ValueError):
            boards_from_arrangement(2, 3, blank_cell=0, placement=[0, 1, 2])

    def test_rejects_blank_out_of_range(self):
        with self.assertRaises(ValueError):
            boards_from_arrangement(2, 3, blank_cell=6, placement=list(range(6)))


class ArrangeSolveRoundTripTest(unittest.TestCase):
    def test_solution_transforms_start_into_user_goal(self):
        # Build a reachable goal by applying legal moves to the identity start.
        identity, _ = boards_from_arrangement(2, 3, blank_cell=5, placement=list(range(6)))
        scrambled = identity
        for move in (Move.UP, Move.LEFT):
            nxt = scrambled.move(move)
            assert nxt is not None
            scrambled = nxt
        placement = list(scrambled.tiles)

        start, goal = boards_from_arrangement(2, 3, blank_cell=5, placement=placement)
        solution = solve_sliding_puzzle(start, goal, timeout_seconds=5.0)

        board = start
        for move in solution.moves:
            nxt = board.move(move)
            assert nxt is not None
            board = nxt
        self.assertEqual(board.tiles, goal.tiles)
        self.assertLessEqual(solution.cost, 2)

        clicks = moves_to_cell_clicks(start, solution.moves)
        self.assertEqual(len(clicks), solution.cost)


class TilesTest(unittest.TestCase):
    def test_split_cells_returns_row_major_cells(self):
        frame = _board_frame(rows=2, cols=3, blank_index=4)
        grid = GridSpec(rows=2, cols=3, box=NormalizedBox(0.0, 0.0, 1.0, 1.0))

        cells = split_cells(frame, grid)

        self.assertEqual(len(cells), 6)

    def test_detects_uniform_cell_as_blank(self):
        frame = _board_frame(rows=2, cols=3, blank_index=4)
        grid = GridSpec(rows=2, cols=3, box=NormalizedBox(0.0, 0.0, 1.0, 1.0))

        cells = split_cells(frame, grid)

        self.assertEqual(detect_blank_index(cells), 4)


def _board_frame(*, rows: int, cols: int, blank_index: int) -> np.ndarray:
    cell = 80
    frame = np.zeros((rows * cell, cols * cell, 3), dtype=np.uint8)
    for index in range(rows * cols):
        row, col = divmod(index, cols)
        y0, x0 = row * cell, col * cell
        region = frame[y0 : y0 + cell, x0 : x0 + cell]
        if index == blank_index:
            region[:] = (128, 128, 128)
        else:
            region[::4, :] = (240, 30, 30)
            region[:, ::4] = (30, 240, 30)
    return frame


if __name__ == "__main__":
    unittest.main()
