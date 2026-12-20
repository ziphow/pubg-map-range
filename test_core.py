import math
import pytest
from core import LEVELS, calc_distance_meters, calc_all_distances

Z4 = LEVELS['zoom4']
Z3 = LEVELS['zoom3']
SCREEN = (1920, 1200)
CENTER = (960, 600)


def test_click_at_base_is_zero():
    assert calc_distance_meters(CENTER, CENTER, SCREEN, Z4) == 0


def test_zoom4_right_edge_is_400m():
    assert abs(calc_distance_meters((1920, 600), CENTER, SCREEN, Z4) - 400) < 1e-9


def test_zoom3_right_edge_is_800m():
    assert abs(calc_distance_meters((1920, 600), CENTER, SCREEN, Z3) - 800) < 1e-9


def test_zoom4_top_edge_is_250m():
    assert abs(calc_distance_meters((960, 0), CENTER, SCREEN, Z4) - 250) < 1e-9


def test_zoom3_top_left_is_pythagorean():
    expected = math.sqrt(800 ** 2 + 500 ** 2)
    assert abs(calc_distance_meters((0, 0), CENTER, SCREEN, Z3) - expected) < 1e-9


def test_resolution_independent():
    assert abs(calc_distance_meters((960, 300), (480, 300), (960, 600), Z4) - 400) < 1e-9


def test_offset_base():
    assert abs(calc_distance_meters((100, 700), (100, 100), SCREEN, Z4) - 250) < 1e-9


def test_calc_all_distances_returns_both_levels():
    res = calc_all_distances((1920, 600), CENTER, SCREEN)
    assert len(res) == 2
    assert res[0]['id'] == 'zoom4' and abs(res[0]['meters'] - 400) < 1e-9
    assert res[1]['id'] == 'zoom3' and abs(res[1]['meters'] - 800) < 1e-9


def test_zero_size_is_finite_zero():
    assert calc_distance_meters((10, 10), (0, 0), (0, 0), Z4) == 0


def test_negative_size_is_zero():
    assert calc_distance_meters((10, 10), (0, 0), (-1, -1), Z4) == 0
