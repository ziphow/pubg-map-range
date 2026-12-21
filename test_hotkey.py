"""快捷键归一化测试：覆盖 Ctrl+F 失效的确切场景。"""
import pytest
from hotkey import normalize_key, parse_hotkey, CONTROL_TO_LETTER


class FakeKey:
    def __init__(self, char=None, name=None):
        if char is not None:
            self.char = char
        if name is not None:
            self.name = name

    def __str__(self):
        return f"Key.{self.name}" if hasattr(self, "name") else repr(self.char)


def test_ctrl_f_control_char_maps_to_f():
    """Windows 下 Ctrl+F 的 char 是 \\x06，必须归一化为 'f'。"""
    assert normalize_key(FakeKey(char="\x06")) == "f"
    assert CONTROL_TO_LETTER["\x06"] == "f"


def test_all_control_chars_map_to_letters():
    for i in range(1, 27):
        assert CONTROL_TO_LETTER[chr(i)] == chr(i + 96)


def test_plain_letter_unchanged():
    assert normalize_key(FakeKey(char="g")) == "g"
    assert normalize_key(FakeKey(char="F")) == "f"


def test_modifier_left_right_normalized():
    assert normalize_key(FakeKey(name="ctrl_l")) == "ctrl"
    assert normalize_key(FakeKey(name="ctrl_r")) == "ctrl"
    assert normalize_key(FakeKey(name="shift_l")) == "shift"
    assert normalize_key(FakeKey(name="alt_gr")) == "alt"


def test_parse_hotkey_basic():
    assert parse_hotkey("ctrl+f") == ({"ctrl"}, "f")
    assert parse_hotkey("ALT+SHIFT+G") == ({"alt", "shift"}, "g")


def test_parse_hotkey_rejects_invalid():
    for bad in ("ctrl", "f1", "ctrl+shift", ""):
        with pytest.raises(ValueError):
            parse_hotkey(bad)


def test_ctrl_f_full_pipeline():
    """端到端逻辑：Ctrl 按下 + F(控制字符) => 命中 ctrl+f 热键。"""
    mods, key = parse_hotkey("ctrl+f")
    held = set()
    held.add(normalize_key(FakeKey(name="ctrl")))
    pressed = normalize_key(FakeKey(char="\x06"))
    assert held >= mods and pressed == key
