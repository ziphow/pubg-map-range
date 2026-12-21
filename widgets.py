"""自绘描边文字控件。

透明背景的置顶悬浮窗（WA_TranslucentBackground + WindowTransparentForInput）上，
QLabel + QGraphicsDropShadowEffect 在 Windows 分层窗口会导致内容整体不渲染。
改为 QLabel 子类自行 paintEvent：先用描边色画扩边字形，再用填充色画字形，
不依赖图形特效，跨平台稳定。
"""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QLabel


class OutlineLabel(QLabel):
    """带黑色描边的文字，保证在亮色/暗色游戏画面上都清晰可读。"""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self._fill = QColor(255, 255, 255)
        self._outline = QColor(0, 0, 0, 235)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def set_colors(self, fill: QColor, outline: QColor = None):
        self._fill = QColor(fill)
        if outline is not None:
            self._outline = QColor(outline)
        self.update()

    def paintEvent(self, event):
        text = self.text()
        if not text:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        font = QFont(self.font())
        fm = painter.fontMetrics()
        lines = text.split("\n")
        line_h = fm.lineSpacing()
        total_h = line_h * len(lines)
        y = (self.height() - total_h) / 2.0 + fm.ascent()

        outline_w = max(2.0, fm.height() * 0.13)
        align = int(self.alignment()) & int(
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignRight
        )
        for line in lines:
            w = fm.horizontalAdvance(line)
            if align == int(Qt.AlignmentFlag.AlignRight):
                x = self.width() - w - 2
            elif align == int(Qt.AlignmentFlag.AlignHCenter):
                x = (self.width() - w) / 2.0
            else:
                x = 2.0
            path = QPainterPath()
            path.addText(x, y, font, line)
            # 粗描边 + 圆角连接，再填充
            pen = QPen(self._outline)
            pen.setWidthF(outline_w)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self._fill)
            painter.drawPath(path)
            y += line_h
        painter.end()
