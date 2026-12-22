"""Hands-free calibration: stand with both feet on the centre, then on each arrow."""

import math
from dataclasses import dataclass, field
from statistics import median

from airddr.zones import ARROWS, Calibration, Feet, Point, fit_error

STEPS = ("center", *ARROWS)
FIRST_READY_SECONDS = 8.0  # time to walk from the keyboard to the floor
READY_SECONDS = 4.0
HOLD_SECONDS = 1.0
MINIMUM_SAMPLES = 5
MINIMUM_STEP_DISTANCE = 0.03  # of the image; closer than this is still the centre
MAXIMUM_FIT_ERROR = 0.35  # of the pad's width; more means the spots are not a cross on a floor

PROMPTS = {
    "center": "Stand on the centre",
    "left": "Now both feet on the left arrow",
    "down": "Now both feet on the back arrow",
    "up": "Now both feet on the front arrow",
    "right": "Now both feet on the right arrow",
}


@dataclass
class Session:
    step_started: float
    aspect: float  # image width over height
    step_index: int = 0
    samples: list[tuple[Point, Point]] = field(default_factory=list)
    image_points: dict[str, Point] = field(default_factory=dict)


def step_name(session: Session) -> str:
    return STEPS[session.step_index]


def ready_seconds(session: Session) -> float:
    return FIRST_READY_SECONDS if session.step_index == 0 else READY_SECONDS


def seconds_until_hold(session: Session, now: float) -> float:
    """Positive while counting down, zero or negative once the hold is being recorded."""
    return session.step_started + ready_seconds(session) - now


def standing_point(samples: list[tuple[Point, Point]]) -> Point:
    """The spot midway between the two feet, steadied over the hold."""
    return (
        median((left[0] + right[0]) / 2 for left, right in samples),
        median((left[1] + right[1]) / 2 for left, right in samples),
    )


def advance(session: Session, now: float, feet: Feet) -> str | None:
    """Feed one frame in. Returns what to say when something happens, otherwise None.

    The session is finished once `finished(session)` is true.
    """
    if seconds_until_hold(session, now) > 0:
        return None
    if feet[0] is not None and feet[1] is not None:
        session.samples.append((feet[0], feet[1]))
    if now < session.step_started + ready_seconds(session) + HOLD_SECONDS:
        return None

    samples, session.samples = session.samples, []
    session.step_started = now
    name = step_name(session)
    if len(samples) < MINIMUM_SAMPLES:
        return "I can't see you. " + PROMPTS[name]
    point = standing_point(samples)
    if name != "center" and (
        math.dist(point, session.image_points["center"]) < MINIMUM_STEP_DISTANCE
    ):
        return "That is still the centre. " + PROMPTS[name]
    session.image_points[name] = point
    session.step_index += 1
    if not finished(session):
        return PROMPTS[step_name(session)]
    if fit_error(result(session)) > MAXIMUM_FIT_ERROR:
        session.step_index = 0
        session.image_points = {}
        return "Those spots did not line up. Let's start again. " + PROMPTS["center"]
    return "Calibrated. Arrow keys are live."


def finished(session: Session) -> bool:
    return session.step_index == len(STEPS)


def result(session: Session) -> Calibration:
    return Calibration(image_points=dict(session.image_points), aspect=session.aspect)
