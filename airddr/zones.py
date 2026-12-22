"""Floor zones: which arrows are down for a given pair of foot positions."""

import json
from dataclasses import dataclass
from pathlib import Path

Point = tuple[float, float]
Feet = tuple[Point | None, Point | None]

ARROWS = ("left", "down", "up", "right")


@dataclass(frozen=True)
class Calibration:
    """Where each foot rests, and how far a foot moves from rest to reach each arrow.

    Everything is in camera image coordinates (0..1). Arrows are displacements, not
    places, so either foot can press any arrow by making the same move from its own rest.
    """

    rest: tuple[Point, Point]
    arrows: dict[str, Point]


def progress_toward(offset: Point, step: Point) -> float:
    """How much of the calibrated step this offset from rest covers: 0.0 none, 1.0 all."""
    return (offset[0] * step[0] + offset[1] * step[1]) / (step[0] ** 2 + step[1] ** 2)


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
    for foot, rest in zip(feet, calibration.rest):
        if foot is None:
            continue
        offset = (foot[0] - rest[0], foot[1] - rest[1])
        progress = {
            name: progress_toward(offset, step) for name, step in calibration.arrows.items()
        }
        nearest = max(progress, key=progress.__getitem__)
        if progress[nearest] > (leave if nearest in held else enter):
            down.add(nearest)
    return frozenset(down)


def save_calibration(calibration: Calibration, path: Path) -> None:
    path.write_text(json.dumps({"rest": calibration.rest, "arrows": calibration.arrows}))


def load_calibration(path: Path) -> Calibration:
    data = json.loads(path.read_text())
    return Calibration(
        rest=(tuple(data["rest"][0]), tuple(data["rest"][1])),
        arrows={name: tuple(data["arrows"][name]) for name in ARROWS},
    )
