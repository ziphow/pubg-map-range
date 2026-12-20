"""PUBG 地图测距桌面版。

只读取全局鼠标坐标与屏幕尺寸，不捕获/识别任何屏幕内容。
CTRL+F（可自定义）切换测距模式；模式内左键点击计算两挡距离并显示在屏幕边。
"""
import sys
import threading

from pynput import keyboard, mouse
from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QGuiApplication, QIcon
from PyQt6.QtWidgets import QApplication, QInputDialog, QMenu, QSystemTrayIcon, QMessageBox

import config
import core
from overlay import Overlay, primary_geometry


class Bridge(QObject):
    """pynput 后台线程 -> Qt 主线程 的信号桥。"""
    clicked = pyqtSignal(int, int)
    mode_changed = pyqtSignal(bool)
    notify = pyqtSignal(str)


class App:
    def __init__(self):
        self.cfg = config.load()
        self.qt = QApplication(sys.argv)
        self.qt.setQuitOnLastWindowClosed(False)
        self.geo = primary_geometry()
        if self.geo is None:
            raise RuntimeError("未检测到显示器")

        self.overlay = Overlay(self.cfg, self.geo)
        self.bridge = Bridge()
        self.bridge.clicked.connect(self.on_click)
        self.bridge.mode_changed.connect(self.on_mode)
        self.bridge.notify.connect(self.on_notify)

        self.mode = False
        self._mods_held = set()
        self._hotkey_mods, self._hotkey_key = self._parse_hotkey_safe()

        self._build_tray()

        self.mouse_listener = mouse.Listener(on_click=self.on_mouse_click)
        self.key_listener = keyboard.Listener(on_press=self.on_key_press, on_release=self.on_key_release)

    def _parse_hotkey_safe(self):
        try:
            return config.parse_hotkey(self.cfg.get("hotkey", "ctrl+f"))
        except ValueError:
            return {"ctrl"}, "f"

    def _build_tray(self):
        icon = self._make_icon()
        self.tray = QSystemTrayIcon(icon)
        self.tray.setToolTip("PUBG 测距工具")
        menu = QMenu()
        self._mode_action = QAction("测距模式：关", menu)
        self._mode_action.setEnabled(False)
        menu.addAction(self._mode_action)
        menu.addSeparator()
        menu.addAction("设置停留时间…", self.ask_seconds)
        menu.addAction("设置快捷键…", self.ask_hotkey)
        menu.addAction("显示位置…", self.ask_position)
        menu.addSeparator()
        menu.addAction("重新标定基准点说明", self.show_help)
        menu.addSeparator()
        menu.addAction("退出", self.quit)
        self.tray.setContextMenu(menu)
        self.tray.show()

    @staticmethod
    def _make_icon():
        """生成一个简易像素图标，避免空图标在托盘不显示。"""
        from PyQt6.QtGui import QPixmap, QPainter, QColor
        pix = QPixmap(32, 32)
        pix.fill(QColor(12, 20, 36))
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QColor(34, 211, 238))
        p.drawLine(6, 26, 26, 6)
        p.drawEllipse(4, 20, 8, 8)
        p.drawEllipse(20, 4, 8, 8)
        p.end()
        return QIcon(pix)

    # ---- pynput 回调（后台线程，只发信号） ----
    @staticmethod
    def _norm_key(key):
        if hasattr(key, "char") and key.char:
            return key.char.lower()
        name = getattr(key, "name", "") or str(key)
        return name.lower().replace("key.", "")

    def on_key_press(self, key):
        text = self._norm_key(key)
        if text == "ctrl":
            self._mods_held.add("ctrl")
        elif text == "alt":
            self._mods_held.add("alt")
        elif text == "shift":
            self._mods_held.add("shift")

        if text == self._hotkey_key and self._mods_held >= self._hotkey_mods:
            self.mode = not self.mode
            self._mods_held.clear()  # 防止长按连发
            self.bridge.mode_changed.emit(self.mode)

    def on_key_release(self, key):
        text = self._norm_key(key)
        if text == "ctrl":
            self._mods_held.discard("ctrl")
        elif text == "alt":
            self._mods_held.discard("alt")
        elif text == "shift":
            self._mods_held.discard("shift")

    def on_mouse_click(self, x, y, button, pressed):
        if pressed and button == mouse.Button.left and self.mode:
            self.bridge.clicked.emit(int(x), int(y))

    # ---- Qt 主线程槽 ----
    def on_click(self, x, y):
        screen = QGuiApplication.screenAt(self._qt_point(x, y)) or QGuiApplication.primaryScreen()
        geo = screen.geometry()
        base = (geo.x() + geo.width() / 2, geo.y() + geo.height() / 2)
        results = core.calc_all_distances((x, y), base, (geo.width(), geo.height()))
        self.overlay.show_distances(
            results[0]["meters"],
            results[1]["meters"],
            float(self.cfg.get("display_seconds", 5.0)),
        )

    @staticmethod
    def _qt_point(x, y):
        from PyQt6.QtCore import QPoint
        return QPoint(int(x), int(y))

    def on_mode(self, active: bool):
        self._mode_action.setText("测距模式：开" if active else "测距模式：关")
        self.bridge.notify.emit("测距模式已开启，左键点击测距" if active else "测距模式已关闭")
        # 关闭模式不清除已显示的距离，停留计时由悬浮窗自行管理

    def on_notify(self, text):
        self.tray.showMessage("PUBG 测距", text, QSystemTrayIcon.MessageIcon.Information, 1500)

    # ---- 托盘设置 ----
    def ask_seconds(self):
        value, ok = QInputDialog.getDouble(
            None, "停留时间", "距离停留秒数：", float(self.cfg["display_seconds"]), 0.5, 60.0, 1
        )
        if ok:
            self.cfg["display_seconds"] = value
            config.save(self.cfg)

    def ask_hotkey(self):
        value, ok = QInputDialog.getText(None, "快捷键", "格式如 ctrl+f / alt+g：", text=self.cfg["hotkey"])
        if not ok:
            return
        try:
            mods, key = config.parse_hotkey(value)
        except ValueError as exc:
            QMessageBox.warning(None, "无效快捷键", str(exc))
            return
        self.cfg["hotkey"] = value.lower().replace(" ", "")
        self._hotkey_mods, self._hotkey_key = mods, key
        self._mods_held.clear()
        config.save(self.cfg)

    def ask_position(self):
        from PyQt6.QtWidgets import QInputDialog as QID
        items = ["右上", "左上", "右下", "左下"]
        current = ["top_right", "top_left", "bottom_right", "bottom_left"].index(self.cfg["position"])
        value, ok = QID.getItem(None, "显示位置", "屏幕边缘位置：", items, current=current, editable=False)
        if ok:
            keys = ["top_right", "top_left", "bottom_right", "bottom_left"]
            self.cfg["position"] = keys[items.index(value)]
            config.save(self.cfg)
            self.overlay._place(self.geo)

    def show_help(self):
        QMessageBox.information(
            None,
            "使用说明",
            "1. 游戏中按空格把自己置于地图中心\n"
            "2. 按快捷键开启测距模式\n"
            "3. 左键点击目标点，两挡距离显示在屏幕边\n"
            "4. 多次点击只保留最新结果；关闭模式不影响已显示结果的停留时间\n\n"
            "仅读取鼠标坐标与屏幕尺寸，不截屏、不识别画面。",
        )

    def quit(self):
        self.mouse_listener.stop()
        self.key_listener.stop()
        self.tray.hide()
        self.qt.quit()

    def run(self):
        self.mouse_listener.start()
        self.key_listener.start()
        self.bridge.notify.emit("已启动，按快捷键开启测距模式")
        sys.exit(self.qt.exec())


if __name__ == "__main__":
    App().run()
