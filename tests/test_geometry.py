import math

import numpy as np
import pytest

from pitchgraph.features.geometry import angle, distance, zone

PITCH = {
    "length_m": 105.0,
    "width_m": 68.0,
    "goal_width_m": 7.32,
    "six_yard_depth_m": 5.5,
    "six_yard_half_width_m": 9.16,
    "box_depth_m": 16.5,
    "box_half_width_m": 20.16,
    "edge_depth_m": 25.0,
}


def x_at(metres):
    return 1 - metres / PITCH["length_m"]


def y_at(metres):
    return 0.5 + metres / PITCH["width_m"]


def test_penalty_spot_distance():
    assert distance([x_at(11)], [0.5], PITCH)[0] == pytest.approx(11.0)


def test_penalty_spot_angle():
    assert angle([x_at(11)], [0.5], PITCH)[0] == pytest.approx(2 * math.atan(3.66 / 11))


def test_goal_line_between_posts_is_pi():
    assert angle([1.0], [y_at(1.0)], PITCH)[0] == pytest.approx(math.pi)


def test_goal_line_outside_posts_is_zero():
    assert angle([1.0], [y_at(10.0)], PITCH)[0] == pytest.approx(0.0, abs=1e-9)


def test_angle_is_symmetric():
    left = angle([x_at(14)], [y_at(-6)], PITCH)[0]
    right = angle([x_at(14)], [y_at(6)], PITCH)[0]
    assert left == pytest.approx(right)


def test_angle_decreases_with_distance():
    values = angle([x_at(d) for d in (6, 11, 18, 25, 35)], [0.5] * 5, PITCH)
    assert np.all(np.diff(values) < 0)


def test_angle_in_range_on_random_points():
    rng = np.random.default_rng(0)
    values = angle(rng.uniform(0.5, 1, 1000), rng.uniform(0, 1, 1000), PITCH)
    assert np.all((values >= 0) & (values <= math.pi))


@pytest.mark.parametrize(
    ("metres_x", "metres_y", "expected"),
    [
        (3, 0, "six_yard_box"),
        (11, 0, "central_box"),
        (12, 15, "wide_box"),
        (20, 0, "edge_of_box"),
        (30, 0, "long_range"),
    ],
)
def test_zones(metres_x, metres_y, expected):
    assert zone([x_at(metres_x)], [y_at(metres_y)], PITCH)[0] == expected
