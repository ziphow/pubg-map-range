"""置顶悬浮窗：内容区鼠标穿透不影响游戏；独立控制条提供倒计时、主动关闭、拖动移动与字号/尺寸联动。"""
import time
from typing import Callable, Dict, List, Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QGuiApplication
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from widgets import OutlineLabel

MIN_SCALE, MAX_SCALE = 0.4, 2.0


class MoveGrip(QLabel):
    """拖动移动整个结果页（内容区鼠标穿透，故移动入口放在控制条上）。"""

    def __init__(self, bar: "ControlBar"):
        super().__init__("✥")
        self.bar = bar
        self.setObjectName("movegrip")
        self.setToolTip("拖动移动结果页位置（自动保存）")
        self.setFixedWidth(20)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._start = None

    def mousePressEvent(self, event):
        ov = self.bar.overlay
        self._start = (event.globalPosition().x(), event.globalPosition().y(),
                       ov.x(), ov.y())

    def mouseMoveEvent(self, event):
        if not self._start:
            return
        gx, gy, x0, y0 = self._start
        ov = self.bar.overlay
        nx = x0 + (event.globalPosition().x() - gx)
        ny = y0 + (event.globalPosition().y() - gy)
        ov.move_to(int(nx), int(ny))

    def mouseReleaseEvent(self, event):
        if self._start:
            self.bar.overlay.save_position()
            self._start = None


class ResizeGrip(QLabel):
    """拖动调整字号：窗口始终贴合内容，缩小窗口即缩小字体。"""

    def __init__(self, bar: "ControlBar"):
        super().__init__("◢")
        self.bar = bar
        self.setObjectName("grip")
        self.setToolTip("拖动调整结果页大小（字体随之缩放，自动保存）")
        self.setFixedWidth(20)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._start = None

    def mousePressEvent(self, event):
        ov = self.bar.overlay
        self._start = (event.globalPosition().x(), ov._scale, max(1, ov.width()))

    def mouseMoveEvent(self, event):
        if not self._start:
            return
        px, scale0, w0 = self._start
        dx = event.globalPosition().x() - px
        # 字号与文本宽度近似线性，按宽度比例换算缩放系数
        self.bar.overlay.set_scale(scale0 * (w0 + dx) / w0)

    def mouseReleaseEvent(self, event):
        if self._start:
            self.bar.overlay.save_size()
            self._start = None


class ControlBar(QWidget):
    """独立可交互小窗口：剩余时间倒计时 + 主动关闭 + 移动手柄 + 尺寸手柄。"""

    def __init__(self, overlay: "Overlay"):
        super().__init__()
        self.overlay = overlay
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self._label = QLabel("")
        self._label.setObjectName("countdown")
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._close = QPushButton("×")
        self._close.setObjectName("close")
        self._close.setFixedSize(22, 22)
        self._close.setToolTip("关闭本次结果")
        self._close.clicked.connect(self.close_result)
        self._move = MoveGrip(self)
        self._grip = ResizeGrip(self)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 2, 3, 2)
        lay.setSpacing(2)
        lay.addWidget(self._label, 1)
        lay.addWidget(self._close)
        lay.addWidget(self._move)
        lay.addWidget(self._grip)
        self.setObjectName("bar")
        self.setStyleSheet(
            "#bar { background: rgba(8, 14, 26, 220); border: 1px solid rgba(120, 180, 220, 160);"
            " border-radius: 6px; }"
            " QLabel#countdown { color: #9fb4cf; font-size: 12px; }"
            " QLabel#grip, QLabel#movegrip { color: #9fb4cf; font-size: 14px; }"
            " QPushButton#close { color: #e8f2ff; background: transparent; border: none;"
            " font-size: 16px; }"
            " QPushButton#close:hover { color: #ff7b72; }"
        )

        self._timer = QTimer(self)
        self._timer.setInterval(100)
        self._timer.timeout.connect(self._tick)
        self._deadline = 0.0
        self.hide()

    def start(self, seconds: float):
        self._deadline = time.monotonic() + float(seconds)
        self._label.setText(f"剩余 {seconds:g} 秒")
        self._timer.start()
        self.show()
        self.raise_()
        self.overlay._place_controls()

    def _tick(self):
        remain = self._deadline - time.monotonic()
        if remain <= 0:
            self.close_result()
        else:
            self._label.setText(f"剩余 {remain:.1f} 秒")

    def close_result(self):
        self._timer.stop()
        self.overlay.clear_result()


class Overlay(QWidget):
    def __init__(self, cfg: Dict, screen_geometry, on_save: Optional[Callable[[Dict], None]] = None):
        super().__init__()
        self.cfg = cfg
        self._on_save = on_save
        self._base_font = max(8, int(cfg.get("font_size", 26)))
        self._scale = self._clamp(cfg.get("overlay_scale", 1.0))
        self._font_now = self._base_font

        self._card = QFrame(self)
        self._card.setObjectName("card")

        self._z4 = OutlineLabel("")
        self._z3 = OutlineLabel("")
        self._z4.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._z3.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._z4.set_colors(QColor(255, 255, 255))
        self._z3.set_colors(QColor(224, 242, 254))

        self._elev_title = OutlineLabel("")
        self._elev_title.setObjectName("elev")
        self._elev_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._elev_title.set_colors(QColor(253, 224, 71))
        self._elev_lines: List[OutlineLabel] = []

        layout = QVBoxLayout(self._card)
        layout.setContentsMargins(18, 12, 18, 12)
        layout.setSpacing(4)
        layout.addWidget(self._z4)
        layout.addWidget(self._z3)
        layout.addWidget(self._elev_title)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self._card)
        self._layout = layout
        self._apply_font()

        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput  # 内容区鼠标穿透到游戏
        )
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self.controls = ControlBar(self)
        self.adjustSize()
        self._place(screen_geometry)
        self.hide()

    @staticmethod
    def _clamp(value):
        try:
            return max(MIN_SCALE, min(MAX_SCALE, float(value)))
        except (TypeError, ValueError):
            return 1.0

    def _font_size(self) -> int:
        return self._font_now

    def _apply_font(self):
        """按缩放系数刷新字号；窗口随后 adjustSize 贴合内容。"""
        fs = max(7, round(self._base_font * self._scale))
        elev = max(7, round(15 * self._scale))
        self._font_now = fs
        # 背景保持全透明（不遮挡游戏画面），文字由 OutlineLabel 自绘描边
        self._card.setStyleSheet(
            "#card { background: transparent; border: none; }"
            f" QLabel {{ font-size: {fs}px; font-weight: 700; }}"
            f" QLabel.elev {{ font-size: {elev}px; font-weight: 600; }}"
        )

    def set_scale(self, scale):
        """设定字号缩放（0.4~2.0），窗口立即按新字号贴合内容。"""
        self._scale = self._clamp(scale)
        self._apply_font()
        self.adjustSize()
        self.cfg["overlay_scale"] = self._scale
        self._keep_on_screen()

    def save_size(self):
        """拖动结束后持久化缩放系数，下次启动沿用。"""
        if self._on_save:
            self._on_save(self.cfg)

    def _screen_geo(self):
        """当前窗口所在屏幕的几何；离屏时退回主屏。"""
        screen = QGuiApplication.screenAt(self.pos()) or QGuiApplication.primaryScreen()
        return screen.geometry() if screen else None

    def _clamp_xy(self, x, y, geo):
        """把窗口左上角钳进屏幕内（含窗口宽高），并强制窗口至少部分可见。"""
        if geo is None or self.width() <= 0 or self.height() <= 0:
            return int(x), int(y)
        x = max(geo.x(), min(int(x), geo.x() + geo.width() - self.width()))
        y = max(geo.y(), min(int(y), geo.y() + geo.height() - self.height()))
        return x, y

    def move_to(self, x: int, y: int):
        """移动到指定全局坐标（拖动时实时更新），始终钳在屏幕内并写回配置。"""
        x, y = self._clamp_xy(x, y, self._screen_geo())
        self.move(int(x), int(y))
        self.cfg["overlay_pos"] = [int(self.x()), int(self.y())]
        self._place_controls()

    def save_position(self):
        """拖动移动结束后持久化位置，下次启动沿用。"""
        if self._on_save:
            self._on_save(self.cfg)

    @staticmethod
    def _parse_saved_pos(saved):
        """解析配置里的 overlay_pos；格式非法/非数字一律返回 None（回退角位）。"""
        if not isinstance(saved, (list, tuple)) or len(saved) != 2:
            return None
        try:
            return int(saved[0]), int(saved[1])
        except (TypeError, ValueError):
            return None

    def _place(self, geo):
        margin = 40
        self.adjustSize()
        pos = self._parse_saved_pos(self.cfg.get("overlay_pos"))
        if pos is not None:
            x, y = pos
            # 保存位置越界（屏幕变化/曾被拖出屏外）-> 回退到角位
            if geo is not None:
                in_x = geo.x() - self.width() < x < geo.x() + geo.width()
                in_y = geo.y() - self.height() < y < geo.y() + geo.height()
                if not (in_x and in_y):
                    pos = None
        if pos is None:
            corner = self.cfg.get("position", "top_right")
            x = geo.x() + (geo.width() - self.width() - margin if "right" in corner else margin)
            y = geo.y() + (geo.height() - self.height() - margin if "bottom" in corner else margin)
        else:
            x, y = pos
        x, y = self._clamp_xy(x, y, geo)
        self.move(int(x), int(y))
        self._place_controls()

    def _keep_on_screen(self):
        """内容尺寸变化（开高低差/改字号）后，重新把窗口钳回屏幕内并保存位置。"""
        geo = self._screen_geo()
        if geo is None:
            return
        x, y = self._clamp_xy(self.x(), self.y(), geo)
        if (x, y) != (self.x(), self.y()):
            self.move(int(x), int(y))
            self.cfg["overlay_pos"] = [int(x), int(y)]
        self._place_controls()

    def _place_controls(self):
        bar = self.controls
        bar.adjustSize()
        h = bar.height()
        screen = QGuiApplication.screenAt(self.pos()) or QGuiApplication.primaryScreen()
        geo = screen.geometry() if screen else None
        bw = max(self.width(), 200)
        y = self.y() + self.height() + 4
        if geo is not None and y + h > geo.y() + geo.height():
            y = self.y() - h - 4  # 结果页贴底时翻到上方
            if y < geo.y():
                y = geo.y()  # 顶部也放不下时贴屏幕顶
        x = self.x()
        if geo is not None:
            x = max(geo.x(), min(x, geo.x() + geo.width() - bw))
        bar.move(int(x), int(y))
        bar.resize(bw, h)

    def show_distances(self, meters_z4, meters_z3, seconds, adjustments: Optional[list] = None):
        """显示一次点击结果；内容多少决定窗口大小，始终贴合内容最小尺寸。"""
        self._z4.setText(f"四档  {meters_z4:.0f} m")
        self._z3.setText(f"三档  {meters_z3:.0f} m")

        for lbl in self._elev_lines:
            self._layout.removeWidget(lbl)
            lbl.deleteLater()
        self._elev_lines.clear()

        if adjustments:
            self._elev_title.setText("高低差补偿（高 / 低）")
            self._elev_title.show()
            for adj in adjustments:
                up = adj.get("up")
                down = adj.get("down")
                hg = adj.get("height")
                up_s = f"{up} m" if up is not None else "超出"
                down_s = f"{down} m" if down is not None else "超出"
                lbl = OutlineLabel(f"±{hg:g}m：高 {up_s}  /  低 {down_s}")
                lbl.setObjectName("elev")
                lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                lbl.set_colors(QColor(253, 224, 71))
                self._layout.addWidget(lbl)
                self._elev_lines.append(lbl)
        else:
            self._elev_title.hide()

        self.adjustSize()  # 数据变少即回缩，不保留旧的大尺寸
        self._keep_on_screen()  # 尺寸变化后重新钳位，防止贴边时溢出屏幕
        self.show()
        self.raise_()
        self.controls.start(seconds)

    def clear_result(self):
        self.hide()
        self.controls._timer.stop()
        self.controls.hide()


def primary_geometry():
    screen = QGuiApplication.primaryScreen()
    return screen.geometry() if screen else None
