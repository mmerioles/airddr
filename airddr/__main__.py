"""Run the air dance pad: camera in, arrow keys out."""

import argparse
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy
from pynput.keyboard import Controller

from airddr import calibrate
from airddr.camera import Camera
from airddr.keys import send_changes
from airddr.pose import find_feet, open_landmarker
from airddr.zones import (
    ARROWS,
    Calibration,
    Feet,
    arrows_down,
    load_calibration,
    save_calibration,
)

MODEL_PATH = Path("models/pose_landmarker_lite.task")
CALIBRATION_PATH = Path("calibration.json")
WINDOW = "airddr"

# How far from the centre toward an arrow a foot must be to press it (1.0 = the calibrated spot).
DEFAULT_ENTER = 0.6
HYSTERESIS = 0.15

GREEN, WHITE, GREY, RED, YELLOW = (
    (80, 220, 80),
    (255, 255, 255),
    (90, 90, 90),
    (60, 60, 255),
    (0, 220, 255),
)
ARROW_DIRECTION = {"left": (-1, 0), "down": (0, 1), "up": (0, -1), "right": (1, 0)}


def say(text: str) -> None:
    subprocess.Popen(["say", text])


def to_pixels(point: tuple[float, float], image: numpy.ndarray) -> tuple[int, int]:
    """Image coordinates to pixels on the mirrored preview."""
    height, width = image.shape[:2]
    return (int((1 - point[0]) * width), int(point[1] * height))


def draw_zones(image: numpy.ndarray, calibration: Calibration, held: frozenset[str]) -> None:
    center = to_pixels(calibration.center, image)
    cv2.drawMarker(image, center, WHITE, cv2.MARKER_CROSS, 20, 2)
    for name, point in calibration.arrows.items():
        colour = GREEN if name in held else WHITE
        cv2.line(image, center, to_pixels(point, image), GREY, 1)
        cv2.circle(image, to_pixels(point, image), 14, colour, -1 if name in held else 2)
        cv2.putText(image, name, to_pixels(point, image), cv2.FONT_HERSHEY_SIMPLEX, 0.6, colour, 2)


def draw_feet(image: numpy.ndarray, feet: Feet) -> None:
    for foot in feet:
        if foot is not None:
            cv2.circle(image, to_pixels(foot, image), 8, YELLOW, -1)
    if None in feet:
        cv2.putText(image, "FEET NOT VISIBLE", (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 1.0, RED, 3)


def draw_pad(image: numpy.ndarray, held: frozenset[str]) -> None:
    """Four boxes along the bottom that light up like the arrows in the game."""
    size, top = 70, image.shape[0] - 90
    for column, name in enumerate(ARROWS):
        left = 20 + column * (size + 10)
        colour = GREEN if name in held else GREY
        cv2.rectangle(
            image, (left, top), (left + size, top + size), colour, -1 if name in held else 2
        )
        middle = (left + size // 2, top + size // 2)
        direction = ARROW_DIRECTION[name]
        tail = (middle[0] - direction[0] * 20, middle[1] - direction[1] * 20)
        head = (middle[0] + direction[0] * 20, middle[1] + direction[1] * 20)
        cv2.arrowedLine(image, tail, head, WHITE, 4, tipLength=0.5)


def draw_calibration(image: numpy.ndarray, session: calibrate.Session, now: float) -> None:
    remaining = calibrate.seconds_until_hold(session, now)
    prompt = calibrate.PROMPTS[calibrate.step_name(session)]
    count = "HOLD" if remaining <= 0 else str(int(remaining) + 1)
    cv2.putText(image, prompt, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.9, YELLOW, 2)
    cv2.putText(
        image,
        count,
        (image.shape[1] // 2 - 80, image.shape[0] // 2),
        cv2.FONT_HERSHEY_SIMPLEX,
        4.0,
        YELLOW,
        8,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", type=int, default=0, help="camera index")
    parser.add_argument("--calibrate", action="store_true", help="ignore the saved calibration")
    arguments = parser.parse_args()

    if not MODEL_PATH.exists():
        sys.exit(f"{MODEL_PATH} is missing. Run `make setup`.")
    camera = Camera(arguments.camera)
    print(f"camera {arguments.camera}: {camera.describe()}", flush=True)
    landmarker = open_landmarker(MODEL_PATH)
    keyboard = Controller()

    calibration = None
    if CALIBRATION_PATH.exists() and not arguments.calibrate:
        calibration = load_calibration(CALIBRATION_PATH)
    session = None
    if calibration is None:
        session = calibrate.Session(step_started=time.monotonic())
        say(calibrate.PROMPTS["center"])

    held: frozenset[str] = frozenset()
    paused = False
    enter = DEFAULT_ENTER
    frames_per_second = 0.0
    last_frame_at = time.monotonic()
    try:
        while True:
            frame, captured_at = camera.next_frame()
            feet = find_feet(landmarker, frame, int(captured_at * 1000))
            now = time.monotonic()

            wanted: frozenset[str] = frozenset()
            if session is not None:
                message = calibrate.advance(session, now, feet)
                if message:
                    say(message)
                if calibrate.finished(session):
                    calibration = calibrate.result(session)
                    save_calibration(calibration, CALIBRATION_PATH)
                    session = None
            elif not paused:
                wanted = arrows_down(calibration, feet, held, enter, enter - HYSTERESIS)
            send_changes(keyboard, held, wanted)
            held = wanted
            delay_ms = (time.monotonic() - captured_at) * 1000

            frames_per_second = 0.9 * frames_per_second + 0.1 / max(now - last_frame_at, 1e-6)
            last_frame_at = now

            image = cv2.flip(frame, 1)
            if calibration is not None and session is None:
                draw_zones(image, calibration, held)
            draw_feet(image, feet)
            draw_pad(image, held)
            if session is not None:
                draw_calibration(image, session, now)
            status = f"{frames_per_second:.0f} fps  {delay_ms:.0f} ms  reach {enter:.2f}"
            if paused:
                status += "  PAUSED"
            cv2.putText(image, status, (20, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, WHITE, 2)
            cv2.imshow(WINDOW, image)

            pressed = cv2.waitKey(1) & 0xFF
            if pressed == ord("q"):
                break
            if pressed == ord("p"):
                paused = not paused
            if pressed == ord("c"):
                session = calibrate.Session(step_started=now)
                say(calibrate.PROMPTS["center"])
            if pressed == ord("["):
                enter = max(0.3, enter - 0.05)
            if pressed == ord("]"):
                enter = min(0.95, enter + 0.05)
    finally:
        send_changes(keyboard, held, frozenset())
        camera.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
