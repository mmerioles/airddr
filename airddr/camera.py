"""A camera that always hands out the newest frame, so tracking never lags behind."""

import threading
import time

import cv2
import numpy

SECONDS_BEFORE_GIVING_UP = 5.0


class Camera:
    def __init__(self, index: int) -> None:
        self._capture = cv2.VideoCapture(index)
        if not self._capture.isOpened():
            raise RuntimeError(
                f"Could not open camera {index}. Give your terminal Camera permission in "
                "System Settings > Privacy & Security > Camera, then run again."
            )
        self._capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self._capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self._capture.set(cv2.CAP_PROP_FPS, 60)
        # A one-frame buffer keeps the driver from queueing stale frames.
        self._capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self._new_frame = threading.Condition()
        self._frame: numpy.ndarray | None = None
        self._captured_at = 0.0
        self._running = True
        self._thread = threading.Thread(target=self._read_forever, daemon=True)
        self._thread.start()

    def describe(self) -> str:
        width = int(self._capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(self._capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        return f"{width}x{height} at {self._capture.get(cv2.CAP_PROP_FPS):.0f} fps"

    def _read_forever(self) -> None:
        while self._running:
            ok, frame = self._capture.read()
            if not ok:
                continue
            with self._new_frame:
                self._frame, self._captured_at = frame, time.monotonic()
                self._new_frame.notify()

    def next_frame(self) -> tuple[numpy.ndarray, float]:
        """Block until a frame newer than the last one handed out arrives."""
        with self._new_frame:
            if not self._new_frame.wait_for(
                lambda: self._frame is not None, timeout=SECONDS_BEFORE_GIVING_UP
            ):
                raise RuntimeError("The camera opened but sent no frames.")
            frame, self._frame = self._frame, None
            return frame, self._captured_at

    def close(self) -> None:
        self._running = False
        self._thread.join()
        self._capture.release()
