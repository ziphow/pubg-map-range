"""快捷键解析与按键归一化（纯逻辑，便于测试）。

Windows 上 pynput 在修饰键按下时，字母键的 char 会变成控制字符：
Ctrl+F 的 char 是 '\\x06' 而非 'f'，必须映射回字母才能匹配。
"""
from typing import Set, Tuple

CONTROL_TO_LETTER = {chr(i): chr(i + 96) for i in range(1, 27)}


def normalize_key(key) -> str:
    """把 pynput 的 Key 对象归一化为 'ctrl'/'alt'/'shift'/'f' 等字符串。"""
    char = getattr(key, "char", None)
    if char:
        c = char.lower()
        return CONTROL_TO_LETTER.get(c, c)
    name = (getattr(key, "name", None) or str(key)).lower()
    for mod in ("ctrl", "alt", "shift"):
        if name.startswith(mod):
            return mod
    return name.replace("key.", "")


def parse_hotkey(combo: str) -> Tuple[Set[str], str]:
    """'ctrl+f' -> ({'ctrl'}, 'f')；'alt+shift+g' -> ({'alt','shift'}, 'g')。"""
    parts = [p.strip().lower() for p in combo.split("+") if p.strip()]
    mods, key = set(), None
    for p in parts:
        if p in ("ctrl", "control"):
            mods.add("ctrl")
        elif p == "alt":
            mods.add("alt")
        elif p == "shift":
            mods.add("shift")
        else:
            key = p
    if key is None or len(key) != 1:
        raise ValueError("快捷键需为 'ctrl+f' 这类形式，主键为单个字母")
    return mods, key
