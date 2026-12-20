"""置顶悬浮窗：显示最近一次点击的两挡距离，鼠标穿透不影响游戏点击。"""
from typing import Dict

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget


class Overlay(QWidget):
    def __init__(self, cfg: Dict, screen_geometry):
        super().__init__()
        self.cfg = cfg
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.clear_result)

        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput  # 鼠标事件穿透到游戏
        )
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self._card = QFrame(self)
        self._card.setObjectName("card")
        font_size = int(cfg.get("font_size", 26))
        self._card.setStyleSheet(
            "#card { background: rgba(8, 14, 26, 200); border: 1px solid rgba(120, 180, 220, 160);"
            " border-radius: 10px; }"
            f" QLabel {{ color: #e8f2ff; font-size: {font_size}px; font-weight: 700; }}"
            " QLabel.small { color: #9fb4cf; font-size: 12px; font-weight: 400; }"
        )

        self._z4 = QLabel("")
        self._z3 = QLabel("")
        self._z4.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._z3.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._hint = QLabel("")
        self._hint.setObjectName("small")
        self._hint.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout = QVBoxLayout(self._card)
        layout.setContentsMargins(18, 12, 18, 12)
        layout.setSpacing(4)
        layout.addWidget(self._z4)
        layout.addWidget(self._z3)
        layout.addWidget(self._hint)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self._card)
        self.adjustSize()

        self._place(screen_geometry)
        self.hide()

    def _place(self, geo):
        margin = 40
        pos = self.cfg.get("position", "top_right")
        self.adjustSize()
        x = geo.x() + (geo.width() - self.width() - margin if "right" in pos else margin)
        y = geo.y() + (geo.height() - self.height() - margin if "bottom" in pos else margin)
        self.move(int(x), int(y))

    def show_distances(self, meters_z4: float, meters_z3: float, seconds: float):
        """显示一次点击的结果；多次点击只保留最新并重置停留计时。"""
        self._z4.setText(f"四档  {meters_z4:.0f} m")
        self._z3.setText(f"三档  {meters_z3:.0f} m")
        self._hint.setText(f"{seconds:g} 秒后消失")
        self.adjustSize()
        self.show()
        self.raise_()
        self._timer.start(max(1, int(seconds * 1000)))

    def clear_result(self):
        self.hide()


def primary_geometry():
    screen = QGuiApplication.primaryScreen()
    return screen.geometry() if screen else None
