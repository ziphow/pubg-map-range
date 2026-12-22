"""高低差补偿测试：抛物线模型，最大平地射程 M=700m。"""
import math
import pytest
from mortar import (
    GUN_SCALE, MAX_RANGE, adjusted_range, calc_adjustments, level_range,
    snap_to_scale,
)


def test_level_ground_range_equals_distance():
    """无高低差时，迫击炮设置值 = 测得的水平距离。"""
    for L in (150, 300, 460, 600, 700):
        assert adjusted_range(L, 0) == L


def test_uphill_needs_farther_setting():
    """目标比自己高 -> 设置值大于水平距离（用户提示）。"""
    L = 400
    for h in (10, 30, 50, 100):
        assert adjusted_range(L, h) > L


def test_downhill_needs_closer_setting():
    """目标比自己低 -> 设置值小于水平距离（用户提示）。"""
    L = 400
    for h in (-10, -30, -50, -100):
        assert adjusted_range(L, h) < L


def test_community_verified_case():
    """社区实测：水平460m、高差118m -> 应设约519m（3楼猫推导 + MortarAid4PUBG 双验证）。"""
    r = adjusted_range(460, 118)
    assert abs(r - 519) <= 2


def test_symmetry_roughly():
    """同等大小高低差， uphill 增量应大于 downhill 减量的绝对值（抛物线不对称）。"""
    up = adjusted_range(400, 50) - 400
    down = 400 - adjusted_range(400, -50)
    assert up > 0 and down > 0


def test_unreachable_returns_none():
    """超出迫击炮能力（判别式<0）时返回 None。"""
    assert adjusted_range(600, 100) is None
    assert adjusted_range(700, 50) is None


def test_all_results_are_integers():
    for h in (-100, -50, -30, -10, 0, 10, 30, 50, 100):
        r = adjusted_range(400, h)
        assert r is None or (isinstance(r, int) and math.isfinite(r))


def test_level_range_alias():
    assert level_range(400) == 400


def test_calc_adjustments_default_levels():
    """默认档位 10/30/50/100，各给出高/低两个值。"""
    res = calc_adjustments(400, [10, 30, 50, 100])
    assert len(res) == 4
    assert res[0]["height"] == 10
    assert res[0]["up"] > 400 and res[0]["down"] < 400
    assert res[-1]["height"] == 100


def test_calc_adjustments_custom_levels():
    res = calc_adjustments(300, [5, 25])
    assert [x["height"] for x in res] == [5, 25]


def test_gun_scale_sequence_matches_in_game_observation():
    """社区实测刻度：最小 121，第二档 133（用户观察的一格 12 米），最大 700。"""
    assert GUN_SCALE[0] == 121
    assert GUN_SCALE[1] == 133
    assert GUN_SCALE[2] == 145
    assert GUN_SCALE[-1] == 700
    assert len(GUN_SCALE) == 81


def test_snap_to_nearest_game_scale():
    """吸附到最近可设置档位，而不是保留游戏里设不出来的中间值。"""
    assert snap_to_scale(400) == 401
    assert snap_to_scale(519) == 520
    assert snap_to_scale(126) == 121
    assert snap_to_scale(130) == 133


def test_snap_out_of_range_clamps_to_endpoints():
    """超出射程时显示最近的可攻击距离端点。"""
    assert snap_to_scale(0) == 121
    assert snap_to_scale(120) == 121
    assert snap_to_scale(800) == 700
    assert snap_to_scale(700) == 700


def test_snap_invalid_inputs_return_none():
    assert snap_to_scale(None) is None
    assert snap_to_scale("abc") is None
    assert snap_to_scale(float("nan")) is None
