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





def test_overlay_content_fit_and_font_scaling(qapp):
    """结果页随内容自适应最小尺寸；缩小时字号联动变小；数据变少时窗口回缩。"""
    ov = Overlay(dict(config.DEFAULTS), qapp.primaryScreen().geometry())
    ov.show_distances(400, 800, 5.0, None)
    base_font = ov._font_size()

    # 高低差数据多 -> 窗口更高
    import mortar
    ov.show_distances(400, 800, 5.0, mortar.calc_adjustments(400, [10, 30, 50, 100]))
    assert ov.height() > 120
    wide_w = ov.width()

    # 缩小：同内容下字号与窗口一起变小
    ov.set_scale(0.6)
    assert ov._font_size() < base_font
    assert ov.width() < wide_w
    ov.save_size()

    # 切回无高低差（数据变少）-> 窗口自动回缩，不保持大尺寸
    ov.show_distances(400, 800, 5.0, None)
    assert ov.height() < 120
    ov.close()
    ov.controls.close()


def test_overlay_scale_clamped_and_saved(qapp):
    cfg = dict(config.DEFAULTS)
    saved = {}
    ov = Overlay(cfg, qapp.primaryScreen().geometry(), on_save=lambda c: saved.update(c))
    ov.set_scale(9.0)
    assert ov._scale <= 2.0
    ov.set_scale(0.01)
    assert ov._scale >= 0.4
    ov.save_size()
    assert 0.4 <= saved["overlay_scale"] <= 2.0
    ov.close()
    ov.controls.close()


def test_default_config_has_scale_and_close_action():
    assert config.DEFAULTS["overlay_scale"] == 1.0
    assert config.DEFAULTS["close_action"] == "minimize"


def test_settings_close_default_minimizes(qapp):
    """点 X 默认最小化到托盘：窗口隐藏但不销毁，不触发退出。"""
    import app as appmod

    class StubApp:
        def __init__(self):
            self.cfg = dict(config.DEFAULTS)
            self.mode = False
            self.geo = qapp.primaryScreen().geometry()
            self.overlay = Overlay(self.cfg, self.geo)
            self.quit_called = False
        def tray_icon(self):
            return appmod.App.tray_icon()
        def apply_hotkey(self, mods, key):
            pass
        def quit(self):
            self.quit_called = True

    stub = StubApp()
    win = appmod.SettingsWindow(stub)
    from PyQt6.QtGui import QCloseEvent
    ev = QCloseEvent()
    win.closeEvent(ev)
    assert ev.isAccepted() is False
    assert stub.quit_called is False
    win.close()
    stub.overlay.close()
    stub.overlay.controls.close()


def test_settings_close_can_quit(qapp):
    """配置为退出时，点 X 调用 app.quit()。"""
    import app as appmod

    class StubApp:
        def __init__(self):
            self.cfg = dict(config.DEFAULTS)
            self.cfg["close_action"] = "quit"
            self.mode = False
            self.geo = qapp.primaryScreen().geometry()
            self.overlay = Overlay(self.cfg, self.geo)
            self.quit_called = False
        def tray_icon(self):
            return appmod.App.tray_icon()
        def apply_hotkey(self, mods, key):
            pass
        def quit(self):
            self.quit_called = True

    stub = StubApp()
    win = appmod.SettingsWindow(stub)
    from PyQt6.QtGui import QCloseEvent
    win.closeEvent(QCloseEvent())
    assert stub.quit_called is True
    win.close()
    stub.overlay.close()
    stub.overlay.controls.close()


def test_overlay_background_transparent_with_text_shadow(qapp):
    """结果页必须全透明（不遮挡游戏画面），文字带描边阴影保证可读。"""
    ov = Overlay(dict(config.DEFAULTS), qapp.primaryScreen().geometry())
    sheet = ov._card.styleSheet()
    assert "background: transparent" in sheet
    assert "rgba(8, 14, 26" not in sheet  # 旧深色半透明背景不得回归
    # 三个固定标签均带图形阴影效果
    for lbl in (ov._z4, ov._z3, ov._elev_title):
        assert lbl.graphicsEffect() is not None
    # 动态高低差标签也带阴影
    import mortar
    ov.show_distances(400, 800, 5.0, mortar.calc_adjustments(400, [10, 30]))
    assert all(lbl.graphicsEffect() is not None for lbl in ov._elev_lines)
    ov.close()
    ov.controls.close()
