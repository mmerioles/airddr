import tempfile
import unittest
from pathlib import Path

import numpy

from airddr.zones import (
    PAD_POSITION,
    Calibration,
    arrows_down,
    fit_error,
    image_from_pad,
    load_calibration,
    panel_corners,
    project,
    save_calibration,
)

# A camera off to one side looking down at the floor: skewed, and far panels look smaller.
CAMERA = numpy.array([[0.15, 0.04, 0.5], [0.02, 0.08, 0.75], [0.0, 0.25, 1.0]])
PAD = Calibration({name: project(CAMERA, position) for name, position in PAD_POSITION.items()})
PAD_FROM_IMAGE = numpy.linalg.inv(image_from_pad(PAD))
NOTHING = frozenset()


def seen(pad_position):
    """Where the camera sees a foot standing at this place on the pad."""
    return project(CAMERA, pad_position)


def down(feet_on_pad, held=NOTHING):
    feet = tuple(None if foot is None else seen(foot) for foot in feet_on_pad)
    return arrows_down(PAD_FROM_IMAGE, feet, held, enter=0.6, leave=0.45)


class ArrowsDownTest(unittest.TestCase):
    def test_feet_at_rest_press_nothing(self):
        self.assertEqual(down(((-0.4, 0.0), (0.4, 0.0))), NOTHING)

    def test_every_panel_presses_its_arrow_through_the_perspective(self):
        for name in ("left", "down", "up", "right"):
            self.assertEqual(down((PAD_POSITION[name], (0.0, 0.0))), {name})

    def test_either_foot_can_press_any_arrow(self):
        self.assertEqual(down(((0.3, 0.0), (-1.0, 0.0))), {"left"})

    def test_two_feet_press_two_arrows(self):
        self.assertEqual(down(((-1.0, 0.0), (0.0, 1.0))), {"left", "up"})

    def test_both_feet_on_one_panel_press_it_once(self):
        self.assertEqual(down(((-0.9, -0.2), (-0.9, 0.2))), {"left"})

    def test_hidden_feet_press_nothing(self):
        self.assertEqual(down((None, None), held=frozenset({"left"})), NOTHING)

    def test_held_arrow_stays_down_between_leave_and_enter(self):
        edge = ((-0.5, 0.0), None)
        self.assertEqual(down(edge), NOTHING)
        self.assertEqual(down(edge, held=frozenset({"left"})), {"left"})

    def test_held_arrow_releases_below_leave(self):
        self.assertEqual(down(((-0.4, 0.0), None), held=frozenset({"left"})), NOTHING)


class FitTest(unittest.TestCase):
    def test_a_flat_pad_fits_exactly(self):
        self.assertLess(fit_error(PAD), 1e-6)

    def test_a_spot_in_the_wrong_place_does_not_fit(self):
        bent = Calibration({**PAD.image_points, "up": PAD.image_points["left"]})
        self.assertGreater(fit_error(bent), 0.25)


class PanelCornersTest(unittest.TestCase):
    def test_arrow_panel_starts_at_the_trigger_edge(self):
        corners = panel_corners("left", enter=0.6)
        self.assertEqual(max(corner[0] for corner in corners), -0.6)
        self.assertEqual({corner[1] for corner in corners}, {-0.6, 0.6})

    def test_centre_panel_reaches_every_trigger_edge(self):
        self.assertEqual(panel_corners("center", 0.6)[0], (-0.6, -0.6))
        self.assertEqual(panel_corners("center", 0.6)[2], (0.6, 0.6))


class CalibrationFileTest(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "calibration.json"
            save_calibration(PAD, path)
            self.assertEqual(load_calibration(path), PAD)
