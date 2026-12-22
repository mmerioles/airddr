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


def pad_corners(calibration: Calibration, name: str | None) -> list[Point]:
    """The four image corners of one panel of the pad; None is the centre panel.

    The pad is a 3x3 grid seen in perspective: the arrows sit one panel away from the
    midpoint between the resting feet, so a panel is half a step wide each way.
    """
    middle = (
        (calibration.rest[0][0] + calibration.rest[1][0]) / 2,
        (calibration.rest[0][1] + calibration.rest[1][1]) / 2,
    )
    arrows = calibration.arrows
    across = (
        (arrows["right"][0] - arrows["left"][0]) / 4,
        (arrows["right"][1] - arrows["left"][1]) / 4,
    )
    along = ((arrows["up"][0] - arrows["down"][0]) / 4, (arrows["up"][1] - arrows["down"][1]) / 4)
    step = (0.0, 0.0) if name is None else arrows[name]
    return [
        (
            middle[0] + step[0] + sign_across * across[0] + sign_along * along[0],
            middle[1] + step[1] + sign_across * across[1] + sign_along * along[1],
        )
        for sign_across, sign_along in ((-1, -1), (1, -1), (1, 1), (-1, 1))
    ]


def save_calibration(calibration: Calibration, path: Path) -> None:
    path.write_text(json.dumps({"rest": calibration.rest, "arrows": calibration.arrows}))


def load_calibration(path: Path) -> Calibration:
    data = json.loads(path.read_text())
    return Calibration(
        rest=(tuple(data["rest"][0]), tuple(data["rest"][1])),
        arrows={name: tuple(data["arrows"][name]) for name in ARROWS},
    )
