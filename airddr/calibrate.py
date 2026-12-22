"""Hands-free calibration: stand in the centre, then step on each arrow and hold."""

import math
from dataclasses import dataclass, field
from statistics import median

from airddr.zones import ARROWS, Calibration, Feet, Point

STEPS = ("center", *ARROWS)
FIRST_READY_SECONDS = 8.0  # time to walk from the keyboard to the floor
READY_SECONDS = 3.0
HOLD_SECONDS = 1.0
MINIMUM_SAMPLES = 5
MINIMUM_STEP_DISTANCE = 0.03  # of the image; closer than this is not a step

PROMPTS = {
    "center": "Stand in the centre with your feet a little apart",
    "left": "Step left and hold",
    "down": "Step back and hold",
    "up": "Step forward and hold",
    "right": "Step right and hold",
}


@dataclass
class Session:
    step_started: float
    step_index: int = 0
    samples: list[tuple[Point, Point]] = field(default_factory=list)
    rest: tuple[Point, Point] | None = None
    arrows: dict[str, Point] = field(default_factory=dict)


def step_name(session: Session) -> str:
    return STEPS[session.step_index]


def ready_seconds(session: Session) -> float:
    return FIRST_READY_SECONDS if session.step_index == 0 else READY_SECONDS


def seconds_until_hold(session: Session, now: float) -> float:
    """Positive while counting down, zero or negative once the hold is being recorded."""
    return session.step_started + ready_seconds(session) - now


def median_point(points: list[Point]) -> Point:
    return (median(p[0] for p in points), median(p[1] for p in points))


def largest_step(rest: tuple[Point, Point], samples: list[tuple[Point, Point]]) -> Point:
    """How far the foot that moved most went from its own resting place."""
    steps = [
        (foot[0] - at_rest[0], foot[1] - at_rest[1])
        for foot, at_rest in zip(feet_medians(samples), rest)
    ]
    return max(steps, key=lambda step: math.hypot(*step))


def feet_medians(samples: list[tuple[Point, Point]]) -> tuple[Point, Point]:
    return (median_point([s[0] for s in samples]), median_point([s[1] for s in samples]))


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
    if len(samples) < MINIMUM_SAMPLES:
        return "I can't see both feet. " + PROMPTS[step_name(session)]
    if step_name(session) == "center":
        session.rest = feet_medians(samples)
    else:
        step = largest_step(session.rest, samples)
        if math.hypot(*step) < MINIMUM_STEP_DISTANCE:
            return "Step further. " + PROMPTS[step_name(session)]
        session.arrows[step_name(session)] = step
    session.step_index += 1
    if finished(session):
        return "Calibrated. Arrow keys are live."
    return PROMPTS[step_name(session)]


def finished(session: Session) -> bool:
    return session.step_index == len(STEPS)


def result(session: Session) -> Calibration:
    return Calibration(rest=session.rest, arrows=dict(session.arrows))
