import unittest

import cv2
import numpy as np

from tilesage.vision.layout_detector import detect_grid_in_box


class DetectGridInBoxTest(unittest.TestCase):
    def test_counts_2x3_grid_in_exact_box(self):
        frame, box = _synthetic_screen(
            rows=2, cols=3, origin=(420, 6), cell_size=(250, 320), gap=8
        )

        result = detect_grid_in_box(
            frame, box, min_rows=2, max_rows=5, min_cols=2, max_cols=5
        )

        self.assertEqual((result.best.grid.rows, result.best.grid.cols), (2, 3))
        # The returned box is exactly the supplied region (no box search).
        _assert_box_close(self, result.best.box_px, box, tolerance=1)

    def test_counts_3x3_grid_in_loose_box(self):
        frame, box = _synthetic_screen(
            rows=3, cols=3, origin=(700, 150), cell_size=104, gap=7
        )
        # Mimic an imprecise hand-drawn box around the board.
        loose = (box[0] - 18, box[1] - 16, box[2] + 20, box[3] + 14)

        result = detect_grid_in_box(
            frame, loose, min_rows=2, max_rows=5, min_cols=2, max_cols=5
        )

        self.assertEqual((result.best.grid.rows, result.best.grid.cols), (3, 3))

    def test_preferred_layout_breaks_ties_inside_box(self):
        frame, box = _synthetic_screen(
            rows=2, cols=3, origin=(420, 6), cell_size=(250, 320), gap=8
        )

        result = detect_grid_in_box(
            frame,
            box,
            min_rows=2,
            max_rows=5,
            min_cols=2,
            max_cols=5,
            preferred_rows=2,
            preferred_cols=3,
        )

        self.assertEqual((result.best.grid.rows, result.best.grid.cols), (2, 3))


def _synthetic_screen(
    *,
    rows: int,
    cols: int,
    origin: tuple[int, int],
    cell_size: int | tuple[int, int],
    gap: int,
    strong_left_ui: bool = False,
) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    frame = np.full((720, 1280, 3), (36, 38, 42), dtype=np.uint8)
    cv2.rectangle(frame, (28, 44), (320, 680), (55, 59, 66), -1)
    cv2.rectangle(frame, (350, 52), (710, 112), (76, 82, 92), -1)
    cv2.rectangle(frame, (390, 610), (1160, 672), (48, 53, 60), -1)
    if strong_left_ui:
        cv2.rectangle(frame, (46, 0), (86, 719), (220, 48, 220), -1)
        for cy in (80, 205, 330, 620):
            cv2.circle(frame, (90, cy), 54, (245, 245, 248), -1)
            cv2.circle(frame, (90, cy), 45, (235, 64, 145), -1)

    x0, y0 = origin
    if isinstance(cell_size, tuple):
        cell_width, cell_height = cell_size
    else:
        cell_width = cell_size
        cell_height = cell_size
    board_width = cols * cell_width + (cols + 1) * gap
    board_height = rows * cell_height + (rows + 1) * gap
    x1 = x0 + board_width
    y1 = y0 + board_height
    cv2.rectangle(frame, (x0, y0), (x1, y1), (18, 18, 20), -1)

    for row in range(rows):
        for col in range(cols):
            left = x0 + gap + col * (cell_width + gap)
            top = y0 + gap + row * (cell_height + gap)
            right = left + cell_width
            bottom = top + cell_height
            if row == rows - 1 and col == cols - 1:
                color = (22, 24, 28)
            else:
                color = (
                    58 + row * 26,
                    95 + col * 24,
                    148 + (row + col) * 11,
                )
            cv2.rectangle(frame, (left, top), (right, bottom), color, -1)
            cv2.line(frame, (left + 9, top + 12), (right - 9, bottom - 13), (230, 235, 242), 2)
            cv2.circle(
                frame,
                ((left + right) // 2, (top + bottom) // 2),
                min(cell_width, cell_height) // 5,
                (35, 42, 52),
                2,
            )

    return frame, (x0, y0, x1, y1)


def _assert_box_close(
    test_case: unittest.TestCase,
    actual: tuple[int, int, int, int],
    expected: tuple[int, int, int, int],
    *,
    tolerance: int,
) -> None:
    for actual_value, expected_value in zip(actual, expected, strict=True):
        test_case.assertLessEqual(abs(actual_value - expected_value), tolerance)


if __name__ == "__main__":
    unittest.main()
