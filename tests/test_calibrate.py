import math
import unittest

from airddr import calibrate
from airddr.zones import PAD_POSITION, floor_view, project

VIEW = (math.radians(30), 0.15, 0.5, 4.0, 7.0)
ASPECT = 4 / 3
CAMERA = floor_view(*VIEW, ASPECT)


def standing_on(name, spread=0.3):
    """Both feet as the camera sees them, either side of a panel's centre."""
    across, along = PAD_POSITION[name]
    return (project(CAMERA, (across - spread, along)), project(CAMERA, (across + spread, along)))


def run_step(session, feet, start):
    """Feed frames at 30 fps until the step ends; returns (message, time)."""
    now = start
    while True:
        message = calibrate.advance(session, now, feet)
        if message:
            return message, now
        now += 1 / 30


class CalibrateTest(unittest.TestCase):
    def test_full_run_records_where_each_panel_is(self):
        session = calibrate.Session(step_started=0.0, aspect=ASPECT)
        now = 0.0
        for name in calibrate.STEPS:
            message, now = run_step(session, standing_on(name), now)
        self.assertIn("Calibrated", message)
        self.assertTrue(calibrate.finished(session))
        for name, point in calibrate.result(session).image_points.items():
            expected = project(CAMERA, PAD_POSITION[name])
            self.assertAlmostEqual(point[0], expected[0], places=2)
            self.assertAlmostEqual(point[1], expected[1], places=2)

    def test_nothing_is_recorded_during_the_countdown(self):
        session = calibrate.Session(step_started=0.0, aspect=ASPECT)
        calibrate.advance(session, 1.0, standing_on("center"))
        self.assertEqual(session.samples, [])

    def test_no_body_repeats_the_step(self):
        session = calibrate.Session(step_started=0.0, aspect=ASPECT)
        message, _ = run_step(session, (None, None), 0.0)
        self.assertIn("can't see", message)
        self.assertEqual(calibrate.step_name(session), "center")

    def test_staying_on_the_centre_repeats_the_step(self):
        session = calibrate.Session(step_started=0.0, aspect=ASPECT)
        _, now = run_step(session, standing_on("center"), 0.0)
        message, _ = run_step(session, standing_on("center"), now)
        self.assertIn("still the centre", message)
        self.assertEqual(calibrate.step_name(session), "left")

    def test_spots_that_are_not_a_flat_cross_start_again(self):
        session = calibrate.Session(step_started=0.0, aspect=ASPECT)
        now = 0.0
        for name in ("center", "left", "up", "down", "right"):  # front and back swapped
            message, now = run_step(session, standing_on(name), now)
        self.assertIn("start again", message)
        self.assertEqual(calibrate.step_name(session), "center")
