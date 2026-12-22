"""迫击炮高低差补偿（抛物线弹道模型，精确到 1 米）。

模型来源：PUBG 迫击炮弹道符合斜抛运动，最大平地射程 M=700m（45°仰角），
社区实测与 MortarAid4PUBG 开源工具均验证。设水平距离 L、高低差 H（目标高于炮位为正），
tanβ = H/L，则迫击炮应设置的密位：

    R = (L + tanβ·(M - sqrt(M² - 2·L·M·tanβ - L²))) / (tan²β + 1)

判别式 < 0 表示超出迫击炮能力，返回 None。
"""
import math
from typing import List, Optional, Tuple

MAX_RANGE = 700.0          # 迫击炮最大平地射程（米）
MIN_RANGE = 121.0          # 迫击炮最小射程（仅用于提示，不强制）
DEFAULT_HEIGHTS = (10, 30, 50, 100)

# 游戏内迫击炮可设置的全部距离档位（81 档，121~700m）。
# 来源：社区实测刻度序列，开源工具 MortarAid4PUBG 的 PJP_SCALE。
# 游戏调的是炮管仰角，距离读数按 sin(2θ) 映射，因此档位并非等距：
# 近端约 12m/档，远端不足 1m/档；121 与 133 之间没有中间档。
GUN_SCALE: Tuple[int, ...] = (
    121, 133, 145, 157, 169, 181, 193, 204, 216, 228,
    239, 250, 262, 273, 284, 295, 307, 317, 328, 339,
    350, 360, 371, 381, 391, 401, 411, 421, 431, 440,
    450, 459, 468, 477, 486, 495, 503, 512, 520, 528,
    536, 544, 551, 559, 566, 573, 580, 587, 593, 600,
    606, 612, 618, 624, 629, 634, 639, 644, 649, 653,
    658, 662, 666, 669, 673, 676, 679, 682, 685, 687,
    689, 691, 693, 695, 696, 697, 698, 699, 699, 700,
    700,
)


def snap_to_scale(value) -> Optional[int]:
    """把任意米数吸附到游戏里真正能设出来的最近档位。

    超出射程时吸附到端点（121 或 700），因为那是游戏能设置的最近可攻击距离。
    None / 非法输入原样返回 None，方便上层显示「超出」。
    """
    if value is None:
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(v):
        return None
    return min(GUN_SCALE, key=lambda s: (abs(s - v), s))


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
