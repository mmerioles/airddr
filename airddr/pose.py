"""Fit MediaPipe's body skeleton to a camera frame and read the feet off it."""

from pathlib import Path

import cv2
import mediapipe
import numpy
from mediapipe.tasks.python import BaseOptions, vision

from airddr.zones import Feet, Point

LEFT_FOOT = (27, 29, 31)  # ankle, heel, toe
RIGHT_FOOT = (28, 30, 32)
BONES = [(bone.start, bone.end) for bone in vision.PoseLandmarksConnections.POSE_LANDMARKS]

# The model's default of 0.5 drops the whole body when the legs get hard to see.
MINIMUM_CONFIDENCE = 0.3

Skeleton = list  # 33 landmarks, each with x, y (0..1 of the image) and visibility


def open_landmarker(model_path: Path) -> vision.PoseLandmarker:
    return vision.PoseLandmarker.create_from_options(
        vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(model_path)),
            running_mode=vision.RunningMode.VIDEO,
            min_pose_detection_confidence=MINIMUM_CONFIDENCE,
            min_pose_presence_confidence=MINIMUM_CONFIDENCE,
            min_tracking_confidence=MINIMUM_CONFIDENCE,
        )
    )


def find_skeleton(
    landmarker: vision.PoseLandmarker, frame_bgr: numpy.ndarray, timestamp_ms: int
) -> Skeleton | None:
    image = mediapipe.Image(
        image_format=mediapipe.ImageFormat.SRGB,
        data=cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB),
    )
    result = landmarker.detect_for_video(image, timestamp_ms)
    return result.pose_landmarks[0] if result.pose_landmarks else None


def _foot(skeleton: Skeleton, joints: tuple[int, int, int]) -> Point:
    return (
        sum(skeleton[joint].x for joint in joints) / len(joints),
        sum(skeleton[joint].y for joint in joints) / len(joints),
    )


def feet_of(skeleton: Skeleton | None) -> Feet:
    """Both feet, wherever the skeleton puts them.

    A hidden foot is still placed by the rest of the body, so it is used rather than
    dropped: dropping it would let go of its key in the middle of a hold.
    """
    if skeleton is None:
        return (None, None)
    return (_foot(skeleton, LEFT_FOOT), _foot(skeleton, RIGHT_FOOT))


def foot_visibility(skeleton: Skeleton) -> tuple[float, float]:
    """How sure the model is that it can actually see each foot, 0..1."""
    return (
        min(skeleton[joint].visibility for joint in LEFT_FOOT),
        min(skeleton[joint].visibility for joint in RIGHT_FOOT),
    )
