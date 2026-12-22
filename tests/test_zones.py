import tempfile
import unittest
from pathlib import Path

from airddr.zones import Calibration, arrows_down, load_calibration, save_calibration

# A camera facing the dancer: forward ("up") is lower in the image, and depth is squashed.
PAD = Calibration(
    center=(0.5, 0.8),
    arrows={"left": (0.3, 0.8), "right": (0.7, 0.8), "up": (0.5, 0.9), "down": (0.5, 0.74)},
)
NOTHING = frozenset()


def down(feet, held=NOTHING):
    return arrows_down(PAD, feet, held, enter=0.6, leave=0.45)


class ArrowsDownTest(unittest.TestCase):
    def test_feet_at_rest_press_nothing(self):
        self.assertEqual(down(((0.46, 0.8), (0.54, 0.8))), NOTHING)

    def test_foot_on_an_arrow_presses_it(self):
        self.assertEqual(down(((0.3, 0.8), (0.54, 0.8))), {"left"})

    def test_either_foot_can_press_any_arrow(self):
        self.assertEqual(down(((0.46, 0.8), (0.3, 0.8))), {"left"})

    def test_two_feet_press_two_arrows(self):
        self.assertEqual(down(((0.3, 0.8), (0.7, 0.8))), {"left", "right"})

    def test_squashed_depth_axis_still_triggers(self):
        self.assertEqual(down(((0.5, 0.745), (0.5, 0.8))), {"down"})

    def test_overstepping_still_presses(self):
        self.assertEqual(down(((0.2, 0.8), None)), {"left"})

    def test_hidden_feet_press_nothing(self):
        self.assertEqual(down((None, None), held=frozenset({"left"})), NOTHING)

    def test_held_arrow_stays_down_between_leave_and_enter(self):
        halfway = ((0.4, 0.8), None)  # progress 0.5
        self.assertEqual(down(halfway), NOTHING)
        self.assertEqual(down(halfway, held=frozenset({"left"})), {"left"})

    def test_held_arrow_releases_below_leave(self):
        self.assertEqual(down(((0.42, 0.8), None), held=frozenset({"left"})), NOTHING)


class CalibrationFileTest(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "calibration.json"
            save_calibration(PAD, path)
            self.assertEqual(load_calibration(path), PAD)
