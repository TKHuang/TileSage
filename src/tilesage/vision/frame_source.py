from __future__ import annotations

import time
from pathlib import Path
from typing import Protocol

import cv2
import numpy as np


class FrameSource(Protocol):
    def capture(self) -> np.ndarray:
        pass


class ImageFileSource:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def capture(self) -> np.ndarray:
        frame = cv2.imread(str(self.path), cv2.IMREAD_COLOR)
        if frame is None:
            raise FileNotFoundError(self.path)
        return frame


class OkTaskFrameSource:
    def __init__(self, task: object) -> None:
        self.task = task

    def capture(self) -> np.ndarray:
        if hasattr(self.task, "next_frame"):
            self.task.next_frame()
        frame = getattr(self.task, "frame", None)
        if frame is None:
            raise RuntimeError("ok-script task has no frame yet")
        return frame


def wait_for_stable_frame(
    source: FrameSource,
    *,
    stable_frames: int = 3,
    diff_threshold: float = 2.0,
    poll_interval: float = 0.05,
    timeout_seconds: float = 3.0,
) -> np.ndarray:
    """Return a frame after consecutive captures stop changing much.

    This is the shared path for static screenshots and animated puzzle UIs.
    """

    deadline = time.perf_counter() + timeout_seconds
    previous_gray: np.ndarray | None = None
    last_frame: np.ndarray | None = None
    stable_count = 0

    while time.perf_counter() < deadline:
        frame = source.capture()
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if previous_gray is not None:
            score = float(cv2.absdiff(previous_gray, gray).mean())
            if score <= diff_threshold:
                stable_count += 1
            else:
                stable_count = 0
        previous_gray = gray
        last_frame = frame
        if stable_count >= stable_frames:
            return frame
        time.sleep(poll_interval)

    if last_frame is None:
        raise RuntimeError("frame source did not produce any frames")
    return last_frame
