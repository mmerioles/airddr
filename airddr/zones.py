"""The pad on the floor: where it sits in the camera image and which arrows are down."""

import json
import math
from dataclasses import dataclass
from pathlib import Path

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


# The lens is not measured: this is a typical laptop webcam, top to bottom.
VERTICAL_FIELD_OF_VIEW_DEGREES = 45.0


@dataclass(frozen=True)
class Calibration:
    """Where the centre of each panel appears in the camera image (0..1 coordinates)."""

    image_points: dict[str, Point]
    aspect: float  # image width over height


def lens(aspect: float) -> numpy.ndarray:
    """Pinhole camera matrix that lands on 0..1 image coordinates."""
    focal = 0.5 / math.tan(math.radians(VERTICAL_FIELD_OF_VIEW_DEGREES) / 2)
    return numpy.array([[focal / aspect, 0.0, 0.5], [0.0, focal, 0.5], [0.0, 0.0, 1.0]])


def floor_view(
    tilt: float, turn: float, across: float, height: float, ahead: float, aspect: float
) -> numpy.ndarray:
    """The map from pad coordinates to the image for a level camera looking down at a floor.

    tilt: how far the camera looks down. turn: how the pad is turned on the floor.
    across, height, ahead: where the pad's centre is from the camera, in panel spacings.
    The camera is never rolled, so the pad always lies flat on a level floor.
    """
    # Camera axes are x right, y down, z forward; a dancer facing the camera has their
    # right at -x and their front at -z.
    pad_right = (-math.cos(turn), 0.0, math.sin(turn))
    pad_front = (-math.sin(turn), 0.0, -math.cos(turn))
    level = numpy.column_stack((pad_right, pad_front, (across, height, ahead)))
    look_down = numpy.array(
        [
            [1.0, 0.0, 0.0],
            [0.0, math.cos(tilt), -math.sin(tilt)],
            [0.0, math.sin(tilt), math.cos(tilt)],
        ]
    )
    return lens(aspect) @ look_down @ level


def _misses(view: tuple, calibration: Calibration) -> numpy.ndarray:
    """How far each calibrated spot is from where this view puts it, in image heights."""
    matrix = floor_view(*view, calibration.aspect)
    misses = []
    for name, (x, y) in calibration.image_points.items():
        fitted = project(matrix, PAD_POSITION[name])
        misses += [(fitted[0] - x) * calibration.aspect, fitted[1] - y]
    return numpy.array(misses)


def _refine(view: numpy.ndarray, calibration: Calibration) -> numpy.ndarray:
    """Levenberg-Marquardt: nudge the view until the spots stop getting closer."""
    damping = 1e-3
    misses = _misses(tuple(view), calibration)
    for _ in range(100):
        slopes = numpy.column_stack(
            [
                (_misses(tuple(view + nudge), calibration) - misses) / 1e-6
                for nudge in numpy.eye(len(view)) * 1e-6
            ]
        )
        normal = slopes.T @ slopes
        step = numpy.linalg.solve(
            normal + damping * numpy.diag(numpy.diag(normal)), -slopes.T @ misses
        )
        closer = _misses(tuple(view + step), calibration)
        if closer @ closer < misses @ misses:
            view, misses, damping = view + step, closer, damping / 3
        else:
            damping *= 3
    return view


def fit_view(calibration: Calibration) -> tuple[float, float, float, float, float]:
    """The camera tilt and pad placement that best explain the calibrated spots."""
    points = calibration.image_points
    focal = lens(calibration.aspect)[1, 1]
    sideways = (
        (points["right"][0] - points["left"][0]) * calibration.aspect,
        points["right"][1] - points["left"][1],
    )
    distance = 2 * focal / math.hypot(*sideways)
    turn = math.atan2(-sideways[1], -sideways[0])
    offset = (points["center"][0] - 0.5) * calibration.aspect * distance / focal
    starts = [
        numpy.array([tilt, turn, offset, distance * math.sin(tilt), distance * math.cos(tilt)])
        for tilt in (0.2, 0.6, 1.0)
    ]
    fits = [_refine(start, calibration) for start in starts]
    # Only a camera above the floor, looking down at it, is a real answer.
    real = [fit for fit in fits if 0 < fit[0] < math.pi / 2 and fit[3] > 0 and fit[4] > 0]
    if not real:
        raise ValueError("The calibrated spots do not look like a pad on a floor.")
    best = min(real, key=lambda fit: float(numpy.sum(_misses(tuple(fit), calibration) ** 2)))
    return tuple(float(value) for value in best)


def image_from_pad(calibration: Calibration) -> numpy.ndarray:
    return floor_view(*fit_view(calibration), calibration.aspect)


def project(matrix: numpy.ndarray, point: Point) -> Point:
    x, y, scale = matrix @ (point[0], point[1], 1.0)
    return (float(x / scale), float(y / scale))


def fit_error(calibration: Calibration) -> float:
    """How far the calibrated spots are from a flat square pad, as a share of its width."""
    try:
        matrix = image_from_pad(calibration)
    except ValueError:
        return math.inf
    width = math.dist(calibration.image_points["left"], calibration.image_points["right"])
    return max(
        math.dist(project(matrix, PAD_POSITION[name]), point) / width
        for name, point in calibration.image_points.items()
    )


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
    path.write_text(json.dumps({"aspect": calibration.aspect, "points": calibration.image_points}))


def load_calibration(path: Path) -> Calibration:
    data = json.loads(path.read_text())
    return Calibration(
        image_points={name: tuple(data["points"][name]) for name in PAD_POSITION},
        aspect=data["aspect"],
    )
