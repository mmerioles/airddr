"""The pad on the floor: where it sits in the camera image and which arrows are down."""

import json
import math
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy

Point = tuple[float, float]
Feet = tuple[Point | None, Point | None]

ARROWS = ("left", "down", "up", "right")

# Pad coordinates: the centre is the origin and each arrow panel's centre is one unit away.
PAD_POSITION = {
    "center": (0.0, 0.0),
    "left": (-1.0, 0.0),
    "down": (0.0, -1.0),
    "up": (0.0, 1.0),
    "right": (1.0, 0.0),
}
PAD_EDGE = 1.6


@dataclass(frozen=True)
class Calibration:
    """Where the centre of each panel appears in the camera image (0..1 coordinates)."""

    image_points: dict[str, Point]


def image_from_pad(calibration: Calibration) -> numpy.ndarray:
    """The perspective map from pad coordinates to the image, fitted to the calibration."""
    names = list(PAD_POSITION)
    matrix, _ = cv2.findHomography(
        numpy.array([PAD_POSITION[name] for name in names]),
        numpy.array([calibration.image_points[name] for name in names]),
    )
    return matrix


def project(matrix: numpy.ndarray, point: Point) -> Point:
    x, y, scale = matrix @ (point[0], point[1], 1.0)
    return (float(x / scale), float(y / scale))


def fit_error(calibration: Calibration) -> float:
    """How far the centre is from where left-right crosses front-back, as a share of the width.

    Straight lines stay straight in a camera image, so on a real pad the two cross at the centre.
    """
    points = {name: numpy.array([*point, 1.0]) for name, point in calibration.image_points.items()}
    crossing = numpy.cross(
        numpy.cross(points["left"], points["right"]), numpy.cross(points["up"], points["down"])
    )
    if crossing[2] == 0:
        return math.inf
    width = math.dist(calibration.image_points["left"], calibration.image_points["right"])
    return math.dist(crossing[:2] / crossing[2], calibration.image_points["center"]) / width


def arrow_under(position: Point, held: frozenset[str], enter: float, leave: float) -> str | None:
    """The arrow a foot at this pad position presses, if any.

    An arrow that is already held reaches closer to the centre than one that is not,
    so a foot resting on the edge of a panel does not flicker.
    """
    across, along = position
    if abs(across) >= abs(along):
        name, distance = ("right" if across > 0 else "left"), abs(across)
    else:
        name, distance = ("up" if along > 0 else "down"), abs(along)
    return name if distance > (leave if name in held else enter) else None


def arrows_down(
    pad_from_image: numpy.ndarray,
    feet: Feet,
    held: frozenset[str],
    enter: float,
    leave: float,
) -> frozenset[str]:
    """Every arrow that has a visible foot on it."""
    arrows = (
        arrow_under(project(pad_from_image, foot), held, enter, leave)
        for foot in feet
        if foot is not None
    )
    return frozenset(arrow for arrow in arrows if arrow is not None)


def panel_corners(name: str, enter: float) -> list[Point]:
    """One panel's corners in pad coordinates; its inner edge is where the arrow triggers."""
    if name == "center":
        return [(-enter, -enter), (enter, -enter), (enter, enter), (-enter, enter)]
    across, along = PAD_POSITION[name]
    # The panel runs from the trigger edge out to the pad's edge, `enter` wide each side.
    return [
        (
            across * reach + along * side,
            along * reach + across * side,
        )
        for reach, side in ((enter, -enter), (PAD_EDGE, -enter), (PAD_EDGE, enter), (enter, enter))
    ]


def save_calibration(calibration: Calibration, path: Path) -> None:
    path.write_text(json.dumps(calibration.image_points))


def load_calibration(path: Path) -> Calibration:
    data = json.loads(path.read_text())
    return Calibration(image_points={name: tuple(data[name]) for name in PAD_POSITION})
