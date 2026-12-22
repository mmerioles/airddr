import tempfile
import unittest
from pathlib import Path

from airddr.zones import (
    Calibration,
    arrows_down,
    load_calibration,
    pad_corners,
    save_calibration,
)

# A camera facing the dancer: forward ("up") is lower in the image, and depth is squashed.
PAD = Calibration(
    rest=((0.46, 0.8), (0.54, 0.8)),
    arrows={"left": (-0.2, 0.0), "right": (0.2, 0.0), "up": (0.0, 0.1), "down": (0.0, -0.03)},
)
NOTHING = frozenset()


def down(feet, held=NOTHING):
    return arrows_down(PAD, feet, held, enter=0.6, leave=0.45)


class ArrowsDownTest(unittest.TestCase):
    def test_feet_at_rest_press_nothing(self):
        self.assertEqual(down(((0.46, 0.8), (0.54, 0.8))), NOTHING)

    def test_foot_on_an_arrow_presses_it(self):
        self.assertEqual(down(((0.26, 0.8), (0.54, 0.8))), {"left"})

    def test_either_foot_can_press_any_arrow(self):
        self.assertEqual(down(((0.46, 0.8), (0.3, 0.8))), {"left"})

    def test_two_feet_press_two_arrows(self):
        self.assertEqual(down(((0.26, 0.8), (0.74, 0.8))), {"left", "right"})

    def test_either_foot_stepping_straight_back_presses_down(self):
        self.assertEqual(down(((0.46, 0.77), (0.54, 0.8))), {"down"})
        self.assertEqual(down(((0.46, 0.8), (0.54, 0.77))), {"down"})

    def test_overstepping_still_presses(self):
        self.assertEqual(down(((0.16, 0.8), None)), {"left"})

    def test_hidden_feet_press_nothing(self):
        self.assertEqual(down((None, None), held=frozenset({"left"})), NOTHING)

    def test_held_arrow_stays_down_between_leave_and_enter(self):
        halfway = ((0.36, 0.8), None)  # progress 0.5
        self.assertEqual(down(halfway), NOTHING)
        self.assertEqual(down(halfway, held=frozenset({"left"})), {"left"})

    def test_held_arrow_releases_below_leave(self):
        self.assertEqual(down(((0.4, 0.8), None), held=frozenset({"left"})), NOTHING)


class PadCornersTest(unittest.TestCase):
    SQUARE = Calibration(
        rest=((0.46, 0.5), (0.54, 0.5)),
        arrows={"left": (-0.2, 0.0), "right": (0.2, 0.0), "up": (0.0, 0.2), "down": (0.0, -0.2)},
    )

    def assert_box(self, name, left, top, right, bottom):
        corners = pad_corners(self.SQUARE, name)
        self.assertAlmostEqual(min(c[0] for c in corners), left)
        self.assertAlmostEqual(min(c[1] for c in corners), top)
        self.assertAlmostEqual(max(c[0] for c in corners), right)
        self.assertAlmostEqual(max(c[1] for c in corners), bottom)

    def test_centre_panel_sits_between_the_resting_feet(self):
        self.assert_box(None, 0.4, 0.4, 0.6, 0.6)

    def test_arrow_panels_touch_the_centre_panel(self):
        self.assert_box("left", 0.2, 0.4, 0.4, 0.6)
        self.assert_box("up", 0.4, 0.6, 0.6, 0.8)


class CalibrationFileTest(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "calibration.json"
            save_calibration(PAD, path)
            self.assertEqual(load_calibration(path), PAD)
