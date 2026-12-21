"""GUI 冒烟测试：需在虚拟显示下运行（xvfb-run -a python3 -m pytest test_gui_smoke.py）。"""
import os
import time

import pytest

from PyQt6.QtCore import QCoreApplication, Qt, QTimer
from PyQt6.QtWidgets import QApplication

import config
from overlay import Overlay


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def test_overlay_flags_mouse_transparent(qapp):
    ov = Overlay(dict(config.DEFAULTS), qapp.primaryScreen().geometry())
    flags = ov.windowFlags()
    assert flags & Qt.WindowType.WindowStaysOnTopHint
    assert flags & Qt.WindowType.WindowTransparentForInput
    ov.close()


def test_overlay_shows_and_overwrites_latest(qapp):
    ov = Overlay(dict(config.DEFAULTS), qapp.primaryScreen().geometry())
    ov.show_distances(400, 800, 0.5)
    assert "400" in ov._z4.text() and "800" in ov._z3.text()
    assert ov.isVisible()

    # 第二次点击覆盖最新结果并重启计时
    ov.show_distances(1234, 2468, 0.5)
    assert "1234" in ov._z4.text() and "2468" in ov._z3.text()

    loop = QCoreApplication.instance()
    QTimer.singleShot(800, loop.quit)
    loop.exec()
    assert not ov.isVisible(), "停留时间到应自动隐藏"
    ov.close()


def test_overlay_hides_immediately_on_short_timer(qapp):
    ov = Overlay(dict(config.DEFAULTS), qapp.primaryScreen().geometry())
    ov.show_distances(100, 200, 0.2)
    ov.clear_result()
    assert not ov.isVisible()
    ov.close()


def test_overlay_shows_elevation_adjustments(qapp):
    import mortar
    ov = Overlay(dict(config.DEFAULTS), qapp.primaryScreen().geometry())
    adj = mortar.calc_adjustments(400, [10, 30, 50, 100])
    ov.show_distances(400, 800, 0.3, adj)
    assert "高低差" in ov._elev_title.text()
    assert len(ov._elev_lines) == 4
    assert "高" in ov._elev_lines[0].text() and "低" in ov._elev_lines[0].text()
    ov.clear_result()
    assert not ov.isVisible()
    ov.close()


def test_overlay_no_elevation_when_disabled(qapp):
    ov = Overlay(dict(config.DEFAULTS), qapp.primaryScreen().geometry())
    ov.show_distances(400, 800, 0.3, None)
    assert not ov._elev_title.isVisible()
    assert len(ov._elev_lines) == 0
    ov.close()


def test_settings_window_creation_no_crash(qapp, monkeypatch):
    """回归：SettingsWindow 必须能构造，不能因 self.cfg 误用崩溃。"""
    import app as appmod

    class StubApp:
        def __init__(self):
            self.cfg = dict(config.DEFAULTS)
            self.mode = False
            self.geo = qapp.primaryScreen().geometry()
            self.overlay = Overlay(self.cfg, self.geo)
        def tray_icon(self):
            return appmod.App.tray_icon()
        def apply_hotkey(self, mods, key):
            pass

    stub = StubApp()
    win = appmod.SettingsWindow(stub)
    assert win.elev_check.isChecked() is False  # 默认关闭
    assert win.elev_edit.text() == "10,30,50,100"
    win.close()


def test_controlbar_countdown_and_active_close(qapp):
    """控制条显示剩余时间倒计时；点关闭后结果页与控制条立即隐藏。"""
    ov = Overlay(dict(config.DEFAULTS), qapp.primaryScreen().geometry())
    ov.show_distances(400, 800, 5.0)
    assert ov.isVisible()
    assert ov.controls.isVisible()
    assert "剩余" in ov.controls._label.text()
    ov.controls._deadline = __import__("time").monotonic() + 0.2
    ov.controls.close_result()
    assert not ov.isVisible()
    assert not ov.controls.isVisible()
    ov.close()
    ov.controls.close()


def test_overlay_size_persists_via_callback(qapp):
    """手柄调整尺寸后写回 cfg 并触发保存回调。"""
    cfg = dict(config.DEFAULTS)
    saved = {}
    ov = Overlay(cfg, qapp.primaryScreen().geometry(), on_save=lambda c: saved.update(c))
    ov.set_user_size(480, 360)
    assert cfg["overlay_width"] == 480 and cfg["overlay_height"] == 360
    ov.save_size()
    assert saved["overlay_width"] == 480 and saved["overlay_height"] == 360
    ov.close()
    ov.controls.close()


def test_overlay_uses_saved_size(qapp):
    """带保存尺寸的 cfg 构造后应使用该尺寸，不再自适应。"""
    cfg = dict(config.DEFAULTS)
    cfg["overlay_width"] = 444
    cfg["overlay_height"] = 333
    ov = Overlay(cfg, qapp.primaryScreen().geometry())
    assert ov.width() == 444 and ov.height() == 333
    ov.close()
    ov.controls.close()


def test_default_config_has_overlay_size_fields():
    assert config.DEFAULTS["overlay_width"] == 0
    assert config.DEFAULTS["overlay_height"] == 0
