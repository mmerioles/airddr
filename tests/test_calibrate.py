import unittest

from airddr import calibrate
from airddr.zones import ARROWS

REST = ((0.46, 0.8), (0.54, 0.8))
STEP = {
    "left": ((0.26, 0.8), (0.54, 0.8)),
    "down": ((0.46, 0.8), (0.54, 0.74)),
    "up": ((0.46, 0.9), (0.54, 0.8)),
    "right": ((0.46, 0.8), (0.74, 0.8)),
}
EXPECTED_STEP = {"left": (-0.2, 0.0), "down": (0.0, -0.06), "up": (0.0, 0.1), "right": (0.2, 0.0)}


def run_step(session, feet, start):
    """Feed frames at 30 fps until the step ends; returns (message, time)."""
    now = start
    while True:
        message = calibrate.advance(session, now, feet)
        if message:
            return message, now
        now += 1 / 30


class CalibrateTest(unittest.TestCase):
    def test_full_run_records_centre_and_stepping_feet(self):
        session = calibrate.Session(step_started=0.0)
        _, now = run_step(session, REST, 0.0)
        for arrow in ARROWS:
            _, now = run_step(session, STEP[arrow], now)
        self.assertTrue(calibrate.finished(session))
        pad = calibrate.result(session)
        self.assertEqual(pad.rest, REST)
        for arrow, expected in EXPECTED_STEP.items():
            self.assertAlmostEqual(pad.arrows[arrow][0], expected[0])
            self.assertAlmostEqual(pad.arrows[arrow][1], expected[1])

    def test_nothing_is_recorded_during_the_countdown(self):
        session = calibrate.Session(step_started=0.0)
        calibrate.advance(session, 1.0, REST)
        self.assertEqual(session.samples, [])

    def test_hidden_feet_repeat_the_step(self):
        session = calibrate.Session(step_started=0.0)
        message, _ = run_step(session, (None, REST[1]), 0.0)
        self.assertIn("can't see", message)
        self.assertEqual(calibrate.step_name(session), "center")

    def test_standing_still_repeats_the_step(self):
        session = calibrate.Session(step_started=0.0)
        _, now = run_step(session, REST, 0.0)
        message, _ = run_step(session, REST, now)
        self.assertIn("Step further", message)
        self.assertEqual(calibrate.step_name(session), "left")
