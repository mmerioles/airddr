import math
import tempfile
import unittest
from pathlib import Path

import numpy

from airddr.zones import (
    PAD_POSITION,
    Calibration,
    arrows_down,
    fit_error,
    fit_view,
    floor_view,
    image_from_pad,
    load_calibration,
    panel_corners,
    project,
    save_calibration,
)

# A camera looking 30 degrees down at a pad that is off to one side and turned a little.
VIEW = (math.radians(30), 0.15, 0.5, 4.0, 7.0)
ASPECT = 4 / 3
CAMERA = floor_view(*VIEW, ASPECT)
PAD = Calibration(
    {name: project(CAMERA, position) for name, position in PAD_POSITION.items()}, ASPECT
)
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
    def test_recovers_the_camera_tilt_and_pad_placement(self):
        for fitted, true in zip(fit_view(PAD), VIEW):
            self.assertAlmostEqual(fitted, true, places=3)

    def test_a_sloppy_step_moves_the_pad_but_keeps_it_flat_on_the_floor(self):
        left = PAD.image_points["left"]
        sloppy = Calibration({**PAD.image_points, "left": (left[0], left[1] - 0.03)}, ASPECT)
        matrix = image_from_pad(sloppy)
        # On a level floor the two side edges of the pad vanish at one horizon line.
        horizon = [
            numpy.cross(
                numpy.cross(matrix @ (side, -1, 1), matrix @ (side, 1, 1)),
                numpy.cross(matrix @ (-side, -1, 1), matrix @ (-side, 1, 1)),
            )
            for side in (0.5, 1.5)
        ]
        self.assertAlmostEqual(horizon[0][1] / horizon[0][2], horizon[1][1] / horizon[1][2])
        self.assertLess(fit_error(sloppy), 0.35)

    def test_front_and_back_swapped_does_not_fit(self):
        points = PAD.image_points
        swapped = Calibration({**points, "up": points["down"], "down": points["up"]}, ASPECT)
        self.assertGreater(fit_error(swapped), 0.35)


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
