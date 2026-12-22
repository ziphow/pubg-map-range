"""用户配置：快捷键、停留时间、显示位置。存于 exe 同目录的 config.json。"""
import json
import os
import sys
from typing import Dict

DEFAULTS: Dict = {
    "hotkey": "ctrl+f",          # 开启/关闭测距模式
    "measure_button": "right",   # 测距触发键：left / right / middle（默认右键）
    "close_result_hotkey": "ctrl+g",  # 主动关闭测距结果的快捷键
    "snap_to_scale": True,       # 显示值吸附到游戏迫击炮可设置档位（默认开启）
    "display_seconds": 5.0,       # 距离在屏幕上的停留时间（秒）
    "position": "top_right",      # top_left / top_right / bottom_left / bottom_right
    "overlay_opacity": 0.9,
    "font_size": 26,
    "elevation_enabled": False,               # 是否考虑高低差（默认不考虑）
    "elevation_levels": [10, 30, 50, 100],    # 高低差档位（米），可自定义数量与数值
    "overlay_scale": 1.0,                     # 结果页字号缩放系数（0.4~2.0），窗口随内容自适应
    "close_action": "minimize",               # 关闭窗口：minimize=最小化到托盘 / quit=退出程序
    "overlay_pos": [],                        # 结果页自定义位置 [x, y]，空=按 position 角位放置；拖动后自动保存
}
POSITIONS = ("top_left", "top_right", "bottom_left", "bottom_right")


def config_path() -> str:
    base = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "config.json")


def _sanitize(cfg: Dict) -> Dict:
    """修正配置里的非法值（如被写坏的 overlay_pos），避免启动后位置异常。"""
    # 测距键只允许三种鼠标键，写坏时回退默认右键
    if cfg.get("measure_button") not in ("left", "right", "middle"):
        cfg["measure_button"] = "right"
    # 关闭结果快捷键必须是可解析的组合键
    try:
        parse_hotkey(cfg.get("close_result_hotkey", "ctrl+g"))
    except (ValueError, AttributeError):
        cfg["close_result_hotkey"] = "ctrl+g"
    # 刻度对齐开关：兼容布尔、数字与常见字符串写法
    snap = cfg.get("snap_to_scale", True)
    if isinstance(snap, str):
        cfg["snap_to_scale"] = snap.strip().lower() in ("1", "true", "yes", "on")
    else:
        cfg["snap_to_scale"] = bool(snap)

    pos = cfg.get("overlay_pos")
    ok = isinstance(pos, (list, tuple)) and len(pos) == 2
    if ok:
        try:
            cfg["overlay_pos"] = [int(pos[0]), int(pos[1])]
        except (TypeError, ValueError):
            ok = False
    if not ok:
        cfg["overlay_pos"] = []
    try:
        cfg["display_seconds"] = float(cfg.get("display_seconds", 5.0))
    except (TypeError, ValueError):
        cfg["display_seconds"] = 5.0
    try:
        cfg["overlay_scale"] = float(cfg.get("overlay_scale", 1.0))
    except (TypeError, ValueError):
        cfg["overlay_scale"] = 1.0
    levels = cfg.get("elevation_levels")
    if not isinstance(levels, (list, tuple)) or not levels:
        cfg["elevation_levels"] = list(DEFAULTS["elevation_levels"])
    return cfg


def load() -> Dict:
    cfg = dict(DEFAULTS)
    path = config_path()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                for k in DEFAULTS:
                    if k in data:
                        cfg[k] = data[k]
        except (OSError, ValueError):
            pass
    return _sanitize(cfg)


def save(cfg: Dict) -> None:
    """原子写入：先写临时文件再替换，避免半写导致配置损坏。"""
    path = config_path()
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def parse_hotkey(combo: str):
    """把 'ctrl+f' / 'alt+shift+g' 解析成 (修饰键集合, 主键字符)。"""
    parts = [p.strip().lower() for p in combo.split("+") if p.strip()]
    mods = set()
    key = None
    for p in parts:
        if p in ("ctrl", "control"):
            mods.add("ctrl")
        elif p == "alt":
            mods.add("alt")
        elif p in ("shift",):
            mods.add("shift")
        else:
            key = p
    if key is None or len(key) != 1:
        raise ValueError("快捷键需为 'ctrl+f' 这类形式，主键为单个字母")
    return mods, key
