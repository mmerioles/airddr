"""Find the two feet in a camera frame with MediaPipe's pose landmarker."""

from pathlib import Path

import cv2
import mediapipe
import numpy
from mediapipe.tasks.python import BaseOptions, vision

from airddr.zones import Feet, Point

MINIMUM_VISIBILITY = 0.5
LEFT_HEEL, RIGHT_HEEL, LEFT_TOE, RIGHT_TOE = 29, 30, 31, 32


def open_landmarker(model_path: Path) -> vision.PoseLandmarker:
    return vision.PoseLandmarker.create_from_options(
        vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(model_path)),
            running_mode=vision.RunningMode.VIDEO,
        )
    )


def _foot(landmarks: list, heel: int, toe: int) -> Point | None:
    if min(landmarks[heel].visibility, landmarks[toe].visibility) < MINIMUM_VISIBILITY:
        return None
    return (
        (landmarks[heel].x + landmarks[toe].x) / 2,
        (landmarks[heel].y + landmarks[toe].y) / 2,
    )


def find_feet(
    landmarker: vision.PoseLandmarker, frame_bgr: numpy.ndarray, timestamp_ms: int
) -> Feet:
    """Each foot as the midpoint of its heel and toe, or None when it is not visible."""
    image = mediapipe.Image(
        image_format=mediapipe.ImageFormat.SRGB,
        data=cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB),
    )
    result = landmarker.detect_for_video(image, timestamp_ms)
    if not result.pose_landmarks:
        return (None, None)
    landmarks = result.pose_landmarks[0]
    return (_foot(landmarks, LEFT_HEEL, LEFT_TOE), _foot(landmarks, RIGHT_HEEL, RIGHT_TOE))
