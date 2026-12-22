"""Run the air dance pad: camera in, arrow keys out."""

import argparse
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy
from ApplicationServices import AXIsProcessTrusted
from pynput.keyboard import Controller

from airddr import calibrate
from airddr.camera import Camera
from airddr.keys import send_changes
from airddr.pose import BONES, Skeleton, feet_of, find_skeleton, foot_visibility, open_landmarker
from airddr.zones import (
    ARROWS,
    PAD_EDGE,
    PAD_POSITION,
    Feet,
    arrows_down,
    image_from_pad,
    load_calibration,
    panel_corners,
    project,
    save_calibration,
)

MODEL_PATH = Path("models/pose_landmarker_full.task")
CALIBRATION_PATH = Path("calibration.json")
WINDOW = "airddr"
FONT = cv2.FONT_HERSHEY_SIMPLEX
ACCESSIBILITY_WARNING = (
    "WARNING: this terminal has no Accessibility permission, so macOS drops the arrow keys. "
    "Allow it in System Settings > Privacy & Security > Accessibility, then run again."
)

# How far from the centre a foot must be to press an arrow (1.0 = the middle of its panel).
DEFAULT_ENTER = 0.6
HYSTERESIS = 0.15
# With no skeleton for this long the keys let go; shorter gaps keep the last known feet.
DROPOUT_SECONDS = 0.2
SEEN_CLEARLY = 0.5

GREEN, WHITE, GREY, RED, YELLOW, ORANGE = (
    (80, 220, 80),
    (255, 255, 255),
    (90, 90, 90),
    (60, 60, 255),
    (0, 220, 255),
    (0, 140, 255),
)
ARROW_DIRECTION = {"left": (-1, 0), "down": (0, 1), "up": (0, -1), "right": (1, 0)}


def say(text: str) -> None:
    subprocess.Popen(["say", text])


def to_pixels(point: tuple[float, float], image: numpy.ndarray) -> tuple[int, int]:
    """Image coordinates to pixels on the mirrored preview."""
    height, width = image.shape[:2]
    return (int((1 - point[0]) * width), int(point[1] * height))


def draw_floor(
    image: numpy.ndarray, pad_to_image: numpy.ndarray, held: frozenset[str], enter: float
) -> None:
    """Draw the pad lying on the floor; a panel's inner edge is where its arrow triggers."""
    overlay = image.copy()
    for name in PAD_POSITION:
        corners = numpy.array(
            [
                to_pixels(project(pad_to_image, corner), image)
                for corner in panel_corners(name, enter)
            ],
            numpy.int32,
        )
        if name in held:
            cv2.fillPoly(overlay, [corners], GREEN)
        cv2.polylines(image, [corners], True, GREY if name == "center" else WHITE, 2)
    cv2.addWeighted(overlay, 0.4, image, 0.6, 0, image)
    outline = numpy.array(
        [
            to_pixels(project(pad_to_image, (across * PAD_EDGE, along * PAD_EDGE)), image)
            for across, along in ((-1, -1), (1, -1), (1, 1), (-1, 1))
        ],
        numpy.int32,
    )
    cv2.polylines(image, [outline], True, GREY, 1)


def draw_skeleton(image: numpy.ndarray, skeleton: Skeleton | None, feet: Feet) -> None:
    """Show what the body model sees; a foot it is guessing at is drawn orange."""
    if skeleton is None:
        cv2.putText(image, "NO BODY IN VIEW", (20, 80), FONT, 1.0, RED, 3)
        return
    for start, end in BONES:
        cv2.line(
            image,
            to_pixels((skeleton[start].x, skeleton[start].y), image),
            to_pixels((skeleton[end].x, skeleton[end].y), image),
            GREY,
            2,
        )
    for foot, visibility in zip(feet, foot_visibility(skeleton)):
        colour = YELLOW if visibility >= SEEN_CLEARLY else ORANGE
        cv2.circle(image, to_pixels(foot, image), 9, colour, -1)


def draw_pad(image: numpy.ndarray, held: frozenset[str]) -> None:
    """Four boxes in the top right that light up like the arrows in the game."""
    size, top = 44, 40
    for column, name in enumerate(ARROWS):
        left = image.shape[1] - (4 - column) * (size + 8)
        colour = GREEN if name in held else GREY
        cv2.rectangle(
            image, (left, top), (left + size, top + size), colour, -1 if name in held else 2
        )
        middle = (left + size // 2, top + size // 2)
        direction = ARROW_DIRECTION[name]
        tail = (middle[0] - direction[0] * 12, middle[1] - direction[1] * 12)
        head = (middle[0] + direction[0] * 12, middle[1] + direction[1] * 12)
        cv2.arrowedLine(image, tail, head, WHITE, 3, tipLength=0.5)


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
    keys_allowed = AXIsProcessTrusted()
    if not keys_allowed:
        print(ACCESSIBILITY_WARNING, flush=True)

    pad_to_image = None
    if CALIBRATION_PATH.exists() and not arguments.calibrate:
        pad_to_image = image_from_pad(load_calibration(CALIBRATION_PATH))
    session = None
    if pad_to_image is None:
        session = calibrate.Session(step_started=time.monotonic(), aspect=camera.aspect())
        say(calibrate.PROMPTS["center"])

    held: frozenset[str] = frozenset()
    feet: Feet = (None, None)
    feet_seen_at = 0.0
    paused = False
    enter = DEFAULT_ENTER
    frames_per_second = 0.0
    last_frame_at = time.monotonic()
    try:
        while True:
            frame, captured_at = camera.next_frame()
            skeleton = find_skeleton(landmarker, frame, int(captured_at * 1000))
            now = time.monotonic()
            if skeleton is not None:
                feet, feet_seen_at = feet_of(skeleton), now
            elif now - feet_seen_at > DROPOUT_SECONDS:
                feet = (None, None)

            wanted: frozenset[str] = frozenset()
            if session is not None:
                message = calibrate.advance(session, now, feet)
                if message:
                    say(message)
                if calibrate.finished(session):
                    calibration = calibrate.result(session)
                    save_calibration(calibration, CALIBRATION_PATH)
                    pad_to_image = image_from_pad(calibration)
                    session = None
            elif not paused:
                wanted = arrows_down(
                    numpy.linalg.inv(pad_to_image), feet, held, enter, enter - HYSTERESIS
                )
            send_changes(keyboard, held, wanted)
            held = wanted
            delay_ms = (time.monotonic() - captured_at) * 1000

            frames_per_second = 0.9 * frames_per_second + 0.1 / max(now - last_frame_at, 1e-6)
            last_frame_at = now

            image = cv2.flip(frame, 1)
            if pad_to_image is not None and session is None:
                draw_floor(image, pad_to_image, held, enter)
            draw_skeleton(image, skeleton, feet)
            draw_pad(image, held)
            if session is not None:
                draw_calibration(image, session, now)
            if not keys_allowed:
                cv2.putText(
                    image,
                    "NO ACCESSIBILITY PERMISSION: KEYS NOT SENT",
                    (20, 115),
                    FONT,
                    0.6,
                    RED,
                    2,
                )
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
                session = calibrate.Session(step_started=now, aspect=camera.aspect())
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
