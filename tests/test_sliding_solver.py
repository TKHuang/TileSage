import unittest

from tilesage.automation.plan import moves_to_cell_clicks
from tilesage.core.sliding_board import Move, SlidingBoard
from tilesage.solvers.sliding_astar import UnsolvablePuzzle, solve_sliding_puzzle


class SlidingSolverTest(unittest.TestCase):
    def test_solves_simple_3x3(self):
        board = SlidingBoard.from_iterable([1, 2, 3, 4, 5, 6, 0, 7, 8], rows=3, cols=3)

        solution = solve_sliding_puzzle(board)

        self.assertEqual(solution.moves, (Move.RIGHT, Move.RIGHT))
        self.assertEqual(solution.cost, 2)

    def test_rejects_unsolvable_board(self):
        board = SlidingBoard.from_iterable([1, 2, 3, 4, 5, 6, 8, 7, 0], rows=3, cols=3)

        with self.assertRaises(UnsolvablePuzzle):
            solve_sliding_puzzle(board)

    def test_converts_moves_to_clicks(self):
        board = SlidingBoard.from_iterable([1, 2, 3, 4, 5, 6, 0, 7, 8], rows=3, cols=3)

        clicks = moves_to_cell_clicks(board, [Move.RIGHT, Move.RIGHT])

        actual = [(click.row, click.col, click.tile) for click in clicks]
        self.assertEqual(actual, [(2, 1, 7), (2, 2, 8)])

    def test_4x4_parity(self):
        solved = SlidingBoard.goal(rows=4, cols=4)
        swapped = SlidingBoard.from_iterable(
            [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 14, 0],
            rows=4,
            cols=4,
        )

        self.assertTrue(solved.is_solvable())
        self.assertFalse(swapped.is_solvable())


if __name__ == "__main__":
    unittest.main()
