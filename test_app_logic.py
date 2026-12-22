"""主程序交互逻辑测试：快捷键解析、热键匹配、点击测距换算。"""
import config
import core


def test_hotkey_parsing():
    assert config.parse_hotkey("ctrl+f") == ({"ctrl"}, "f")
    assert config.parse_hotkey("alt+shift+g") == ({"alt", "shift"}, "g")
    assert config.parse_hotkey("CTRL+F") == ({"ctrl"}, "f")


def test_invalid_hotkey_rejected():
    for bad in ("ctrl", "f1", "ctrl+shift"):
        try:
            config.parse_hotkey(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"{bad} 应被拒绝")


def test_click_to_distance_full_screen_1920():
    """1920x1200 屏幕，按空格置中(960,600)，点击右边缘 -> 四档400m/三档800m"""
    size = (1920, 1200)
    base = (960, 600)
    res = core.calc_all_distances((1920, 600), base, size)
    assert abs(res[0]["meters"] - 400) < 1e-9
    assert abs(res[1]["meters"] - 800) < 1e-9


def test_click_distance_independent_of_screen_size():
    """不同分辨率下点击相对位置相同，结果应一致"""
    for size in ((1920, 1200), (1280, 800), (2560, 1600)):
        w, h = size
        res = core.calc_all_distances((w, h // 2), (w // 2, h // 2), size)
        assert abs(res[0]["meters"] - 400) < 1e-9
        assert abs(res[1]["meters"] - 800) < 1e-9


def test_multi_monitor_uses_clicked_screen_center():
    """点击落在副屏时，基准点应取副屏中心而非主屏"""
    primary = (1920, 1200)      # 0..1920
    secondary_geo = (1920, 0, 1280, 800)  # x,y,w,h -> center (2560,400)
    sx, sy, sw, sh = secondary_geo
    base = (sx + sw / 2, sy + sh / 2)
    res = core.calc_all_distances((sx + sw, sy + sh / 2), base, (sw, sh))
    assert abs(res[0]["meters"] - 400) < 1e-9


def test_config_sanitize_bad_overlay_pos(tmp_path, monkeypatch):
    """配置被写坏时（overlay_pos 非法），load 必须清洗为安全默认值。"""
    import json
    import config as cfgmod

    p = tmp_path / "config.json"
    p.write_text(json.dumps({
        "overlay_pos": ["a", "b"],
        "display_seconds": "xx",
        "overlay_scale": None,
        "elevation_levels": "notalist",
    }), encoding="utf-8")
    monkeypatch.setattr(cfgmod, "config_path", lambda: str(p))
    cfg = cfgmod.load()
    assert cfg["overlay_pos"] == []
    assert cfg["display_seconds"] == 5.0
    assert cfg["overlay_scale"] == 1.0
    assert cfg["elevation_levels"] == [10, 30, 50, 100]

    p.write_text(json.dumps({"overlay_pos": [100, 200]}), encoding="utf-8")
    cfg = cfgmod.load()
    assert cfg["overlay_pos"] == [100, 200]


def test_config_save_is_atomic(tmp_path, monkeypatch):
    """保存后不应留下 .tmp 临时文件，且内容可被完整读回。"""
    import json
    import config as cfgmod

    p = tmp_path / "config.json"
    monkeypatch.setattr(cfgmod, "config_path", lambda: str(p))
    cfgmod.save({"overlay_pos": [5, 6], "hotkey": "alt+g"})
    assert p.exists()
    assert not (tmp_path / "config.json.tmp").exists()
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["overlay_pos"] == [5, 6]


def test_new_config_defaults():
    """测距键默认右键、关闭结果默认 Ctrl+G、刻度对齐默认开启。"""
    assert config.DEFAULTS["measure_button"] == "right"
    assert config.DEFAULTS["close_result_hotkey"] == "ctrl+g"
    assert config.DEFAULTS["snap_to_scale"] is True


def test_config_sanitize_new_fields(tmp_path, monkeypatch):
    """坏配置回退：非法鼠标键 / 快捷键 / 非布尔刻度开关。"""
    import json
    import config as cfgmod

    p = tmp_path / "config.json"
    p.write_text(json.dumps({
        "measure_button": "side",
        "close_result_hotkey": "ctrl+shift",
        "snap_to_scale": "false",
    }), encoding="utf-8")
    monkeypatch.setattr(cfgmod, "config_path", lambda: str(p))
    cfg = cfgmod.load()
    assert cfg["measure_button"] == "right"
    assert cfg["close_result_hotkey"] == "ctrl+g"
    assert cfg["snap_to_scale"] is False

    p.write_text(json.dumps({"snap_to_scale": "true", "measure_button": "left"}), encoding="utf-8")
    cfg = cfgmod.load()
    assert cfg["snap_to_scale"] is True
    assert cfg["measure_button"] == "left"
