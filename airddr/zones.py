"""Floor zones: which arrows are down for a given pair of foot positions."""

import json
from dataclasses import dataclass
from pathlib import Path

Point = tuple[float, float]
Feet = tuple[Point | None, Point | None]

ARROWS = ("left", "down", "up", "right")


@dataclass(frozen=True)
class Calibration:
    """Where the centre and each arrow sit in the camera image (0..1 coordinates)."""

    center: Point
    arrows: dict[str, Point]


def progress_toward(foot: Point, center: Point, arrow: Point) -> float:
    """How far the foot is from the centre (0.0) to the arrow (1.0), along that line."""
    axis = (arrow[0] - center[0], arrow[1] - center[1])
    offset = (foot[0] - center[0], foot[1] - center[1])
    return (offset[0] * axis[0] + offset[1] * axis[1]) / (axis[0] ** 2 + axis[1] ** 2)


def arrows_down(
    calibration: Calibration,
    feet: Feet,
    held: frozenset[str],
    enter: float,
    leave: float,
) -> frozenset[str]:
    """Each visible foot presses the arrow it has moved furthest toward.

    An arrow that is already held needs less progress to stay down than a new one
    needs to go down, so a foot resting on the edge of a zone does not flicker.
    """
    down = set()
    for foot in feet:
        if foot is None:
            continue
        progress = {
            name: progress_toward(foot, calibration.center, point)
            for name, point in calibration.arrows.items()
        }
        nearest = max(progress, key=progress.__getitem__)
        if progress[nearest] > (leave if nearest in held else enter):
            down.add(nearest)
    return frozenset(down)


def save_calibration(calibration: Calibration, path: Path) -> None:
    path.write_text(json.dumps({"center": calibration.center, "arrows": calibration.arrows}))


def load_calibration(path: Path) -> Calibration:
    data = json.loads(path.read_text())
    return Calibration(
        center=tuple(data["center"]),
        arrows={name: tuple(data["arrows"][name]) for name in ARROWS},
    )
