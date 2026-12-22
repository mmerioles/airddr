import unittest

from airddr import calibrate
from airddr.zones import ARROWS

REST = ((0.46, 0.8), (0.54, 0.8))
STEP = {
    "left": ((0.3, 0.8), (0.54, 0.8)),
    "down": ((0.46, 0.8), (0.5, 0.74)),
    "up": ((0.5, 0.9), (0.54, 0.8)),
    "right": ((0.46, 0.8), (0.7, 0.8)),
}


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
        self.assertAlmostEqual(pad.center[0], 0.5)
        self.assertEqual(pad.arrows["left"], (0.3, 0.8))
        self.assertEqual(pad.arrows["down"], (0.5, 0.74))
        self.assertEqual(pad.arrows["up"], (0.5, 0.9))
        self.assertEqual(pad.arrows["right"], (0.7, 0.8))

    def test_nothing_is_recorded_during_the_countdown(self):
        session = calibrate.Session(step_started=0.0)
        calibrate.advance(session, 1.0, REST)
        self.assertEqual(session.samples, [])

    def test_hidden_feet_repeat_the_step(self):
        session = calibrate.Session(step_started=0.0)
        message, _ = run_step(session, (None, REST[1]), 0.0)
        self.assertIn("can't see", message)
        self.assertEqual(calibrate.step_name(session), "center")

    def test_not_stepping_repeats_the_step(self):
        session = calibrate.Session(step_started=0.0)
        _, now = run_step(session, REST, 0.0)
        message, _ = run_step(session, ((0.49, 0.8), (0.51, 0.8)), now)
        self.assertIn("Step further", message)
        self.assertEqual(calibrate.step_name(session), "left")
