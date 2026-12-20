"""距离换算核心：只依赖鼠标坐标与屏幕尺寸，不读取任何屏幕内容。

标定（8x8 地图，淡白线每格 100m）：
  四档：全屏宽 800m / 高 500m
  三档：全屏宽 1600m / 高 1000m
X/Y 比例尺一致（16:10），用勾股定理合成直线距离。与分辨率无关。
"""
from typing import Dict, Sequence, Tuple

LEVELS: Dict[str, dict] = {
    "zoom4": {"id": "zoom4", "label": "四档", "width": 800, "height": 500},
    "zoom3": {"id": "zoom3", "label": "三档", "width": 1600, "height": 1000},
}


def calc_distance_meters(
    point: Tuple[float, float],
    base: Tuple[float, float],
    size: Tuple[float, float],
    level: dict,
) -> float:
    w, h = size
    if w <= 0 or h <= 0:
        return 0.0
    dx = point[0] - base[0]
    dy = point[1] - base[1]
    sx = level["width"] / w
    sy = level["height"] / h
    return math_hypot(dx * sx, dy * sy)


def math_hypot(a: float, b: float) -> float:
    return (a * a + b * b) ** 0.5


def calc_all_distances(
    point: Tuple[float, float],
    base: Tuple[float, float],
    size: Tuple[float, float],
    levels: Sequence[dict] = (LEVELS["zoom4"], LEVELS["zoom3"]),
) -> list:
    return [
        {
            "id": lv["id"],
            "label": lv["label"],
            "meters": calc_distance_meters(point, base, size, lv),
        }
        for lv in levels
    ]
