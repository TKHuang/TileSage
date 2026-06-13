from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from tilesage.vision.grid import GridSpec, NormalizedBox


@dataclass(frozen=True, slots=True)
class LayoutDetectionCandidate:
    grid: GridSpec
    score: float
    line_score: float
    continuity_score: float
    cell_score: float
    border_score: float
    aspect_score: float
    texture_score: float
    box_px: tuple[int, int, int, int]


@dataclass(frozen=True, slots=True)
class LayoutDetectionResult:
    best: LayoutDetectionCandidate
    candidates: tuple[LayoutDetectionCandidate, ...]


def detect_grid_in_box(
    frame: np.ndarray,
    box: tuple[int, int, int, int],
    *,
    min_rows: int = 2,
    max_rows: int = 5,
    min_cols: int = 2,
    max_cols: int = 5,
    preferred_rows: int | None = None,
    preferred_cols: int | None = None,
    preferred_bonus: float = 0.085,
) -> LayoutDetectionResult:
    """Detect the row/column count inside a caller-supplied board box.

    The board rectangle is already known (for example, drawn by the user), so
    this only scores each row/column layout against that fixed region instead of
    searching for the board. ``box`` is ``(x0, y0, x1, y1)`` in ``frame`` pixel
    coordinates.
    """

    if frame is None or frame.size == 0:
        raise ValueError("frame is empty")
    if min_rows < 2 or min_cols < 2:
        raise ValueError("minimum rows/columns must be at least 2")
    if min_rows > max_rows or min_cols > max_cols:
        raise ValueError("minimum rows/columns cannot exceed maximum values")

    height, width = frame.shape[:2]
    clipped = _clip_box(box, width, height)

    scored: list[LayoutDetectionCandidate] = []
    for rows in range(min_rows, max_rows + 1):
        for cols in range(min_cols, max_cols + 1):
            candidate = _score_candidate(frame, clipped, rows, cols)
            if candidate is not None:
                scored.append(candidate)

    if not scored:
        raise RuntimeError("selected region is too small to contain a grid")

    scored.sort(
        key=lambda item: _preferred_score(
            item,
            preferred_rows=preferred_rows,
            preferred_cols=preferred_cols,
            preferred_bonus=preferred_bonus,
        ),
        reverse=True,
    )
    best = scored[0]
    return LayoutDetectionResult(best=best, candidates=(best,))


def _preferred_score(
    candidate: LayoutDetectionCandidate,
    *,
    preferred_rows: int | None,
    preferred_cols: int | None,
    preferred_bonus: float,
) -> float:
    if preferred_rows is None or preferred_cols is None:
        return candidate.score
    if candidate.grid.rows == preferred_rows and candidate.grid.cols == preferred_cols:
        return candidate.score + preferred_bonus
    return candidate.score


def _score_candidate(
    frame: np.ndarray,
    box: tuple[int, int, int, int],
    rows: int,
    cols: int,
) -> LayoutDetectionCandidate | None:
    height, width = frame.shape[:2]
    x0, y0, x1, y1 = _clip_box(box, width, height)
    box_width = x1 - x0
    box_height = y1 - y0
    if box_width < cols * 28 or box_height < rows * 28:
        return None

    crop = frame[y0:y1, x0:x1]
    vertical_profile, horizontal_profile, texture_score = _grid_profiles(crop)
    vertical_line_score = _internal_line_score(vertical_profile, cols)
    horizontal_line_score = _internal_line_score(horizontal_profile, rows)
    line_score = (vertical_line_score + horizontal_line_score) / 2
    continuity_score = _grid_line_continuity_score(crop, rows, cols)
    cell_score = _cell_texture_consistency_score(crop, rows, cols)
    border_score = (
        _edge_line_score(vertical_profile)
        + _edge_line_score(horizontal_profile)
        + _edge_line_score(vertical_profile[::-1])
        + _edge_line_score(horizontal_profile[::-1])
    ) / 4
    aspect_score = _aspect_score(box_width / box_height, cols / rows)
    area_score = _area_score((box_width * box_height) / (width * height))

    score = (
        line_score * 0.48
        + continuity_score * 0.20
        + cell_score * 0.20
        + border_score * 0.05
        + texture_score * 0.03
        + area_score * 0.04
    )

    grid = GridSpec(
        rows=rows,
        cols=cols,
        box=NormalizedBox(x0 / width, y0 / height, x1 / width, y1 / height),
    )
    return LayoutDetectionCandidate(
        grid=grid,
        score=float(score),
        line_score=float(line_score),
        continuity_score=float(continuity_score),
        cell_score=float(cell_score),
        border_score=float(border_score),
        aspect_score=float(aspect_score),
        texture_score=float(texture_score),
        box_px=(x0, y0, x1, y1),
    )


def _grid_profiles(crop: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)
    blur = cv2.GaussianBlur(gray, (3, 3), 0)
    sobel_x = np.abs(cv2.Sobel(blur, cv2.CV_32F, 1, 0, ksize=3))
    sobel_y = np.abs(cv2.Sobel(blur, cv2.CV_32F, 0, 1, ksize=3))
    vertical = _normalize_profile(sobel_x.mean(axis=0))
    horizontal = _normalize_profile(sobel_y.mean(axis=1))

    texture = float(np.mean(_normalize_profile((sobel_x + sobel_y).reshape(-1))))
    texture = min(1.0, texture * 1.8)
    return vertical, horizontal, texture


def _grid_line_continuity_score(crop: np.ndarray, rows: int, cols: int) -> float:
    if crop.size == 0:
        return 0.0

    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (3, 3), 0)
    sobel_x = np.abs(cv2.Sobel(blur, cv2.CV_32F, 1, 0, ksize=3))
    sobel_y = np.abs(cv2.Sobel(blur, cv2.CV_32F, 0, 1, ksize=3))
    threshold_x = float(np.percentile(sobel_x, 85))
    threshold_y = float(np.percentile(sobel_y, 85))
    if threshold_x <= 1e-6 or threshold_y <= 1e-6:
        return 0.0

    height, width = crop.shape[:2]
    radius = max(2, round(min(width, height) / 260))
    scores: list[float] = []

    for index in range(cols + 1):
        x = round((width - 1) * index / cols)
        band = sobel_x[:, max(0, x - radius) : min(width, x + radius + 1)]
        profile = band.mean(axis=1)
        scores.append(float((profile > threshold_x).mean()))

    for index in range(rows + 1):
        y = round((height - 1) * index / rows)
        band = sobel_y[max(0, y - radius) : min(height, y + radius + 1), :]
        profile = band.mean(axis=0)
        scores.append(float((profile > threshold_y).mean()))

    return float(np.mean(scores)) if scores else 0.0


def _cell_texture_consistency_score(crop: np.ndarray, rows: int, cols: int) -> float:
    if crop.size == 0:
        return 0.0

    energies: list[float] = []
    residuals: list[float] = []
    for row in range(rows):
        y0 = round(crop.shape[0] * row / rows)
        y1 = round(crop.shape[0] * (row + 1) / rows)
        for col in range(cols):
            x0 = round(crop.shape[1] * col / cols)
            x1 = round(crop.shape[1] * (col + 1) / cols)
            cell = crop[y0:y1, x0:x1]
            if cell.size == 0:
                continue

            gray = cv2.cvtColor(cell, cv2.COLOR_BGR2GRAY)
            sobel_x = np.abs(cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3))
            sobel_y = np.abs(cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3))
            energies.append(float((sobel_x + sobel_y).mean()))

            small_size = (
                max(1, cell.shape[1] // 24),
                max(1, cell.shape[0] // 24),
            )
            small = cv2.resize(cell, small_size, interpolation=cv2.INTER_AREA)
            blocky = cv2.resize(
                small,
                (cell.shape[1], cell.shape[0]),
                interpolation=cv2.INTER_NEAREST,
            )
            residuals.append(float(cv2.absdiff(cell, blocky).mean()))

    edge_score = _consistency_score(energies)
    residual_score = _consistency_score(residuals)
    return edge_score * 0.72 + residual_score * 0.28


def _consistency_score(values: list[float]) -> float:
    if len(values) < 2:
        return 0.5
    array = np.asarray(values, dtype=np.float32)
    mean = float(array.mean())
    if mean <= 1e-6:
        return 0.0
    coefficient = float(array.std() / mean)
    return max(0.0, 1.0 - coefficient / 0.85)


def _normalize_profile(profile: np.ndarray) -> np.ndarray:
    profile = np.asarray(profile, dtype=np.float32)
    if profile.size == 0:
        return profile
    low = float(np.percentile(profile, 10))
    high = float(np.percentile(profile, 96))
    if high <= low + 1e-6:
        return np.zeros_like(profile, dtype=np.float32)
    normalized = (profile - low) / (high - low)
    return np.clip(normalized, 0.0, 1.0)


def _internal_line_score(profile: np.ndarray, parts: int) -> float:
    if parts <= 1 or profile.size < parts * 8:
        return 0.0
    scores = [
        _local_peak_score(profile, round(profile.size * index / parts), profile.size / parts)
        for index in range(1, parts)
    ]
    return float(np.mean(scores)) if scores else 0.0


def _edge_line_score(profile: np.ndarray) -> float:
    if profile.size == 0:
        return 0.0
    width = max(2, round(profile.size * 0.025))
    return float(np.max(profile[:width]))


def _local_peak_score(profile: np.ndarray, center: int, spacing: float) -> float:
    radius = max(2, round(spacing * 0.09))
    left = max(0, center - radius)
    right = min(profile.size, center + radius + 1)
    if left >= right:
        return 0.0
    peak = float(np.max(profile[left:right]))
    wide_radius = max(radius + 1, round(spacing * 0.28))
    wide_left = max(0, center - wide_radius)
    wide_right = min(profile.size, center + wide_radius + 1)
    local = profile[wide_left:wide_right]
    if local.size == 0:
        return peak
    background = float(np.percentile(local, 35))
    contrast = max(0.0, peak - background)
    return min(1.0, peak * 0.65 + contrast * 0.55)


def _aspect_score(actual: float, expected: float) -> float:
    if actual <= 0 or expected <= 0:
        return 0.0
    error = abs(actual - expected) / expected
    return max(0.0, 1.0 - error / 0.35)


def _area_score(area_ratio: float) -> float:
    if area_ratio <= 0:
        return 0.0
    if 0.04 <= area_ratio <= 0.66:
        return 1.0
    if area_ratio < 0.04:
        return max(0.0, area_ratio / 0.04)
    return max(0.0, 1.0 - (area_ratio - 0.66) / 0.24)


def _clip_box(
    box: tuple[int, int, int, int],
    frame_width: int,
    frame_height: int,
) -> tuple[int, int, int, int]:
    x0, y0, x1, y1 = box
    x0 = min(max(0, x0), frame_width - 1)
    y0 = min(max(0, y0), frame_height - 1)
    x1 = min(max(x0 + 1, x1), frame_width)
    y1 = min(max(y0 + 1, y1), frame_height)
    return x0, y0, x1, y1
