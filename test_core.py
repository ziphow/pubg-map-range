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


def test_physical_to_logical_dpi_125_center_is_zero():
    """125% 缩放：物理 1920x1200 -> 逻辑 1536x960，点击物理中心应得 0 米。"""
    import core

    dpr = 1.25
    geo = (0, 0, 1920 / dpr, 1200 / dpr)  # 逻辑几何 1536x960
    click_phys = (960, 600)                # pynput 物理中心
    pt = core.physical_to_logical(click_phys, dpr)
    assert abs(pt[0] - 768) < 1e-6 and abs(pt[1] - 480) < 1e-6
    base = (geo[0] + geo[2] / 2, geo[1] + geo[3] / 2)
    res = core.calc_all_distances(pt, base, (geo[2], geo[3]))
    assert abs(res[0]["meters"]) < 1e-6
    assert abs(res[1]["meters"]) < 1e-6


def test_old_bug_reproduction_matches_user_report():
    """回归证据：未换算时点中心会算出约 118/236 米（与用户截图一致）。"""
    import core

    dpr = 1.25
    geo_w, geo_h = 1920 / dpr, 1200 / dpr  # 1536x960 逻辑
    click_phys = (960, 600)                 # 物理中心
    # 旧逻辑：直接把物理点当逻辑点，base 用逻辑几何中心
    base = (geo_w / 2, geo_h / 2)
    res = core.calc_all_distances(click_phys, base, (geo_w, geo_h))
    assert 115 < res[0]["meters"] < 120   # 约 118m
    assert 232 < res[1]["meters"] < 240   # 约 236m


def test_physical_to_logical_no_dpi_change():
    """DPR=1 时坐标不变，不影响无缩放用户。"""
    import core
    assert core.physical_to_logical((960, 600), 1.0) == (960, 600)
    assert core.physical_to_logical((960, 600), None) == (960, 600)
    assert core.physical_to_logical((960, 600), 0) == (960, 600)


def test_physical_to_logical_dpi_150():
    """150% 缩放：物理中心换算后仍是逻辑中心，距离 0。"""
    import core
    dpr = 1.5
    geo_w, geo_h = 1920 / dpr, 1200 / dpr
    pt = core.physical_to_logical((960, 600), dpr)
    base = (geo_w / 2, geo_h / 2)
    assert abs(pt[0] - base[0]) < 1e-6 and abs(pt[1] - base[1]) < 1e-6
    res = core.calc_all_distances(pt, base, (geo_w, geo_h))
    assert abs(res[0]["meters"]) < 1e-6
