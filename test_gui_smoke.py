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
            self.quit_called = False
        def tray_icon(self):
            return appmod.App.tray_icon()
        def apply_hotkey(self, mods, key):
            pass
        def quit(self):
            self.quit_called = True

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
    assert config.DEFAULTS["snap_to_scale"] is True
    assert config.DEFAULTS["measure_button"] == "right"
    assert config.DEFAULTS["close_result_hotkey"] == "ctrl+g"


def test_settings_has_new_controls(qapp):
    """设置页需提供测距键、关闭结果快捷键、刻度对齐开关。"""
    import app as appmod

    class StubApp:
        def __init__(self):
            self.cfg = dict(config.DEFAULTS)
            self.mode = False
            self.geo = qapp.primaryScreen().geometry()
            self.overlay = Overlay(self.cfg, self.geo)
        def tray_icon(self):
            return appmod.App.tray_icon()
        def apply_hotkey(self, *args):
            pass
        def quit(self):
            pass

    stub = StubApp()
    win = appmod.SettingsWindow(stub)
    assert win.button_combo.currentData() == "right"
    assert win.close_edit.text() == "ctrl+g"
    assert win.snap_check.isChecked() is True
    win.close()
    stub.overlay.close(); stub.overlay.controls.close()


def test_on_click_snaps_to_game_scale(qapp, monkeypatch):
    """开启对齐显示最近游戏档位；关闭后显示原始测距值。"""
    import app as appmod

    class FakeGeo:
        def __init__(self, w, h):
            self._w, self._h = w, h
        def x(self): return 0
        def y(self): return 0
        def width(self): return self._w
        def height(self): return self._h

    class FakeScreen:
        def devicePixelRatio(self): return 1.0
        def geometry(self): return FakeGeo(1920, 1200)

    fake = FakeScreen()
    monkeypatch.setattr(appmod.QGuiApplication, "primaryScreen", staticmethod(lambda: fake))
    monkeypatch.setattr(appmod.QGuiApplication, "screenAt", staticmethod(lambda p: fake))

    class StubApp:
        def __init__(self):
            self.cfg = dict(config.DEFAULTS)
            self.geo = fake.geometry()
            self.overlay = Overlay(self.cfg, self.geo)
        def apply_hotkey(self, *args): pass
        def tray_icon(self): return appmod.App.tray_icon()

    stub = StubApp()
    appmod.App.on_click(stub, 1920, 600)  # 右边缘：原始四档 400、三档 800
    assert stub.overlay._z4.text().strip() == "四档  401 m"
    assert stub.overlay._z3.text().strip() == "三档  700 m"

    stub.cfg["snap_to_scale"] = False
    appmod.App.on_click(stub, 1920, 600)
    assert stub.overlay._z4.text().strip() == "四档  400 m"
    assert stub.overlay._z3.text().strip() == "三档  800 m"
    stub.overlay.close(); stub.overlay.controls.close()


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


def test_overlay_background_transparent_with_outline_text(qapp):
    """结果页必须全透明（不遮挡游戏画面），文字用自绘描边保证可读；
    禁止使用 QGraphicsDropShadowEffect（Windows 分层窗口下会导致内容不渲染）。"""
    from widgets import OutlineLabel
    ov = Overlay(dict(config.DEFAULTS), qapp.primaryScreen().geometry())
    sheet = ov._card.styleSheet()
    assert "background: transparent" in sheet
    assert "rgba(8, 14, 26" not in sheet  # 旧深色半透明背景不得回归
    for lbl in (ov._z4, ov._z3, ov._elev_title):
        assert isinstance(lbl, OutlineLabel)
        assert lbl.graphicsEffect() is None  # 不得再使用图形特效（会导致不可见）
    import mortar
    ov.show_distances(400, 800, 5.0, mortar.calc_adjustments(400, [10, 30]))
    assert all(isinstance(lbl, OutlineLabel) for lbl in ov._elev_lines)
    # 实际渲染一帧，确认绘制路径不抛异常且产生像素
    ov.resize(300, 120)
    ov.show()
    img = ov.grab().toImage()
    assert img.width() > 0 and img.height() > 0
    ov.close()
    ov.controls.close()


def test_overlay_position_moves_and_persists(qapp):
    """拖动后位置写回配置并触发保存回调；下次按保存位置显示。"""
    cfg = dict(config.DEFAULTS)
    saved = {}
    ov = Overlay(cfg, qapp.primaryScreen().geometry(), on_save=lambda c: saved.update(c))
    ov.move_to(321, 234)
    assert (ov.x(), ov.y()) == (321, 234)
    assert cfg.get("overlay_pos") == [321, 234]
    ov.save_position()
    assert saved.get("overlay_pos") == [321, 234]

    # 用保存位置重新构造 -> 应落在同一位置
    cfg2 = dict(config.DEFAULTS)
    cfg2["overlay_pos"] = [321, 234]
    ov2 = Overlay(cfg2, qapp.primaryScreen().geometry())
    assert (ov2.x(), ov2.y()) == (321, 234)

    # 越界位置回退到角位
    cfg3 = dict(config.DEFAULTS)
    cfg3["overlay_pos"] = [-5000, -5000]
    ov3 = Overlay(cfg3, qapp.primaryScreen().geometry())
    assert ov3.x() >= 0 and ov3.y() >= 0

    ov.close(); ov.controls.close()
    ov2.close(); ov2.controls.close()
    ov3.close(); ov3.controls.close()


def test_controlbar_has_move_and_resize_grips(qapp):
    """控制条需同时提供移动手柄与尺寸手柄。"""
    ov = Overlay(dict(config.DEFAULTS), qapp.primaryScreen().geometry())
    ov.show_distances(400, 800, 5.0)
    assert ov.controls._move.isVisible() and ov.controls._grip.isVisible()
    ov.close(); ov.controls.close()


def test_settings_has_quit_button(qapp):
    """设置窗口提供退出程序按钮，点击调用 app.quit()。"""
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
    btn = win.findChild(appmod.QPushButton, "quitBtn")
    assert btn is not None and btn.text() == "退出程序"
    win.close()
    stub.overlay.close(); stub.overlay.controls.close()


def test_settings_unsaved_detection(qapp):
    """修改表单字段应被识别为未保存；改回后不再算未保存。"""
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
    assert win._has_unsaved_changes() is False
    win.seconds_spin.setValue(9.0)
    assert win._has_unsaved_changes() is True
    win.seconds_spin.setValue(float(stub.cfg["display_seconds"]))
    assert win._has_unsaved_changes() is False
    win.close()
    stub.overlay.close(); stub.overlay.controls.close()


def test_close_event_with_unsaved_cancel_keeps_window(qapp, monkeypatch):
    """有未保存修改且用户选「取消」时，closeEvent 应忽略（窗口不关闭、不退出）。"""
    import app as appmod
    from PyQt6.QtGui import QCloseEvent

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
    win.seconds_spin.setValue(9.0)  # 制造未保存修改
    monkeypatch.setattr(win, "_confirm_unsaved", lambda: "cancel")
    ev = QCloseEvent()
    win.closeEvent(ev)
    assert ev.isAccepted() is False
    assert stub.quit_called is False

    # 选「不保存退出」且 close_action=quit -> 触发退出
    stub.cfg["close_action"] = "quit"
    monkeypatch.setattr(win, "_confirm_unsaved", lambda: "discard")
    win.closeEvent(QCloseEvent())
    assert stub.quit_called is True
    win.close()
    stub.overlay.close(); stub.overlay.controls.close()


def test_overlay_pos_never_escapes_screen(qapp):
    """拖动/保存的位置必须始终夹在屏幕内（含窗口宽高），异常值不导致错位。"""
    import mortar
    geo = qapp.primaryScreen().geometry()
    cfg = dict(config.DEFAULTS)
    ov = Overlay(cfg, geo)

    # 1) 拖到屏幕外 -> 必须被钳位回屏幕内
    ov.move_to(geo.x() - 500, geo.y() - 500)
    assert ov.x() >= geo.x() and ov.y() >= geo.y()
    ov.move_to(geo.x() + geo.width() + 500, geo.y() + geo.height() + 500)
    assert ov.x() + ov.width() <= geo.x() + geo.width()
    assert ov.y() + ov.height() <= geo.y() + geo.height()

    # 2) 内容变高后（开高低差），窗口不得溢出屏幕底部
    ov.show_distances(400, 800, 5.0, mortar.calc_adjustments(400, [10, 30, 50, 100]))
    assert ov.y() + ov.height() <= geo.y() + geo.height()
    ov.close(); ov.controls.close()


def test_overlay_bad_saved_pos_recovers(qapp):
    """config 里被污染的 overlay_pos（越界/非数字/错误长度）必须回退到角位。"""
    geo = qapp.primaryScreen().geometry()
    for bad in ([99999, 99999], [-99999, -99999], [10, 10],
                ["a", "b"], [1], None):
        cfg = dict(config.DEFAULTS)
        cfg["overlay_pos"] = bad
        ov = Overlay(cfg, geo)
        if isinstance(bad, (list, tuple)) and len(bad) == 2:
            x, y = ov.x(), ov.y()
            assert geo.x() <= x <= geo.x() + geo.width(), f"bad x for {bad}"
            assert geo.y() <= y <= geo.y() + geo.height(), f"bad y for {bad}"
        else:
            # 回退角位：必须仍在屏幕内
            assert geo.x() <= ov.x() <= geo.x() + geo.width()
            assert geo.y() <= ov.y() <= geo.y() + geo.height()
        ov.close(); ov.controls.close()


def test_overlay_edge_cases_after_scale_and_elevation(qapp):
    """贴屏幕边后：放大字号/开启高低差不得把窗口或控制条挤出屏幕。"""
    import mortar
    geo = qapp.primaryScreen().geometry()
    ov = Overlay(dict(config.DEFAULTS), geo)
    ov.show_distances(400, 800, 5.0, None)
    # 拖到右下角
    ov.move_to(geo.x() + geo.width(), geo.y() + geo.height())
    # 放大字号
    ov.set_scale(1.6)
    assert ov.x() + ov.width() <= geo.x() + geo.width()
    assert ov.y() + ov.height() <= geo.y() + geo.height()
    # 开高低差（内容变高）
    ov.show_distances(400, 800, 5.0, mortar.calc_adjustments(400, [10, 30, 50, 100]))
    assert ov.y() + ov.height() <= geo.y() + geo.height()
    # 控制条必须在屏幕内
    bar = ov.controls
    assert bar.x() >= geo.x() and bar.x() + bar.width() <= geo.x() + geo.width()
    assert bar.y() >= geo.y() and bar.y() + bar.height() <= geo.y() + geo.height()
    ov.close(); bar.close()


def test_on_click_physical_center_with_dpi_is_zero(qapp, monkeypatch):
    """端到端：125% DPI 下点击物理屏幕中心，overlay 应显示 0 米。

    刻度对齐会把 0 吸附成 121，故此处关闭对齐，单独校验坐标系换算。
    """
    import app as appmod

    class FakeGeo:
        def __init__(self, w, h):
            self._w, self._h = w, h
        def x(self): return 0
        def y(self): return 0
        def width(self): return self._w
        def height(self): return self._h

    class FakeScreen:
        def devicePixelRatio(self): return 1.25
        def geometry(self): return FakeGeo(1920 / 1.25, 1200 / 1.25)  # 逻辑 1536x960

    fake = FakeScreen()
    monkeypatch.setattr(appmod.QGuiApplication, "primaryScreen", staticmethod(lambda: fake))
    monkeypatch.setattr(appmod.QGuiApplication, "screenAt", staticmethod(lambda p: fake))

    class StubApp:
        def __init__(self):
            self.cfg = dict(config.DEFAULTS)
            self.cfg["snap_to_scale"] = False  # 校验原始坐标，不吸附
            self.geo = fake.geometry()
            self.overlay = Overlay(self.cfg, self.geo)
            self.captured = None
        def apply_hotkey(self, mods, key): pass
        def tray_icon(self): return appmod.App.tray_icon()

    stub = StubApp()
    # 直接复用 App.on_click 的实现逻辑（不构造完整 App 以免启动监听器）
    appmod.App.on_click(stub, 960, 600)  # 物理中心
    # overlay 的标签文字应为 0 m
    assert stub.overlay._z4.text().strip() == "四档  0 m"
    assert stub.overlay._z3.text().strip() == "三档  0 m"
    stub.overlay.close(); stub.overlay.controls.close()
