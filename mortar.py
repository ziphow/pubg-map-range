"""迫击炮高低差补偿（抛物线弹道模型，精确到 1 米）。

模型来源：PUBG 迫击炮弹道符合斜抛运动，最大平地射程 M=700m（45°仰角），
社区实测与 MortarAid4PUBG 开源工具均验证。设水平距离 L、高低差 H（目标高于炮位为正），
tanβ = H/L，则迫击炮应设置的密位：

    R = (L + tanβ·(M - sqrt(M² - 2·L·M·tanβ - L²))) / (tan²β + 1)

判别式 < 0 表示超出迫击炮能力，返回 None。
"""
import math
from typing import List, Optional

MAX_RANGE = 700.0          # 迫击炮最大平地射程（米）
MIN_RANGE = 121.0          # 迫击炮最小射程（仅用于提示，不强制）
DEFAULT_HEIGHTS = (10, 30, 50, 100)


def adjusted_range(horizontal: float, height: float) -> Optional[int]:
    """给定水平距离与高低差，返回应设置的迫击炮密位（整数米）；不可达返回 None。"""
    L = float(horizontal)
    H = float(height)
    if L <= 0 or L > MAX_RANGE:
        return None
    tan_beta = H / L
    disc = MAX_RANGE ** 2 - 2 * L * MAX_RANGE * tan_beta - L ** 2
    if disc < 0:
        return None
    R = (L + tan_beta * (MAX_RANGE - math.sqrt(disc))) / (tan_beta ** 2 + 1)
    if not math.isfinite(R) or R < MIN_RANGE or R > MAX_RANGE:
        return None
    return int(round(R))


def level_range(horizontal: float) -> Optional[int]:
    """平地（无高低差）时的设置值，等于水平距离。"""
    return adjusted_range(horizontal, 0.0)


def calc_adjustments(horizontal: float, heights: List[float]) -> list:
    """对每个高度差档位给出「目标更高(up)」与「目标更低(down)」两个设置值。"""
    out = []
    for h in heights:
        out.append({
            "height": h,
            "up": adjusted_range(horizontal, abs(h)),
            "down": adjusted_range(horizontal, -abs(h)),
        })
    return out
