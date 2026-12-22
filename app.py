"""PUBG 地图测距桌面版。

只读取全局鼠标坐标与屏幕尺寸，不捕获/识别任何屏幕内容。
快捷键（默认 Ctrl+F，可自定义）切换测距模式；模式内右键点击（可自定义）计算两挡距离并显示在屏幕边。
Ctrl+G（可自定义）可随时关闭当前显示的结果。
"""
import sys

from pynput import keyboard, mouse
from PyQt6.QtCore import QObject, QPoint, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QGuiApplication, QIcon
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QMenu, QMessageBox, QPushButton,
    QSystemTrayIcon, QTabWidget, QTextBrowser, QVBoxLayout, QWidget,
)

import app_icon
import config
import core
import hotkey
import mortar
from overlay import Overlay, primary_geometry

# 白色主题（QSS），仅作用于设置窗口与通用控件；结果页坚持透明背景，不受此主题影响。
LIGHT_QSS = """
QWidget { background: #ffffff; color: #1e293b; font-family: 'Microsoft YaHei', 'Segoe UI', sans-serif; font-size: 13px; }
QTabWidget::pane { border: 1px solid #e2e8f0; border-radius: 8px; background: #f8fafc; margin-top: 4px; }
QTabBar::tab { background: #f1f5f9; color: #64748b; padding: 8px 18px; border-top-left-radius: 6px; border-top-right-radius: 6px; margin-right: 2px; }
QTabBar::tab:selected { background: #2563eb; color: #ffffff; font-weight: 700; }
QTabBar::tab:hover:!selected { color: #1e293b; }
QGroupBox { border: 1px solid #e2e8f0; border-radius: 8px; margin-top: 12px; padding-top: 10px; font-weight: 700; color: #2563eb; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; }
QLineEdit, QComboBox, QDoubleSpinBox { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 5px; padding: 5px 8px; color: #1e293b; selection-background-color: #2563eb; selection-color: #ffffff; }
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus { border-color: #2563eb; }
QComboBox::drop-down { border: none; width: 20px; }
QComboBox QAbstractItemView { background: #ffffff; color: #1e293b; border: 1px solid #cbd5e1; selection-background-color: #2563eb; selection-color: #ffffff; }
QPushButton { background: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 6px; padding: 7px 16px; color: #1e293b; }
QPushButton:hover { background: #e2e8f0; border-color: #2563eb; }
QPushButton:checked { background: #2563eb; color: #ffffff; font-weight: 700; border-color: #2563eb; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid #cbd5e1; border-radius: 3px; background: #ffffff; }
QCheckBox::indicator:checked { background: #2563eb; border-color: #2563eb; }
QTextBrowser { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 8px; }
QMenu { background: #ffffff; color: #1e293b; border: 1px solid #cbd5e1; }
QMenu::item:selected { background: #2563eb; color: #ffffff; }
QToolTip { background: #ffffff; color: #1e293b; border: 1px solid #cbd5e1; }
"""


class Bridge(QObject):
    """pynput 后台线程 -> Qt 主线程 的信号桥。"""
    clicked = pyqtSignal(int, int)
    mode_changed = pyqtSignal(bool)
    notify = pyqtSignal(str)
    dismiss = pyqtSignal()  # 快捷键关闭当前测距结果（必须回主线程操作控件）


CALIBRATION_TEXT = """<h3>使用前必读：游戏设置</h3>
<p><b>必须把游戏内「地图缩放灵敏度」调到最大（10）</b>。地图缩放是固定挡位而非连续：灵敏度越小挡位越多，调到 10 时挡位最少、共 <b>四档</b>，各挡差异明显易区分。本工具<b>只适配灵敏度=10</b>，其他灵敏度尚未适配。</p>
<h3>为什么只显示三档和四档？</h3>
<ul>
<li>第一、二档放大太小，按空格键经常<b>无法把自己置于地图中心</b>，基准点不可靠；</li>
<li>本工具主要服务于<b>迫击炮</b>测距，迫击炮射程 <b>121~700 米</b>；游戏内滚轮调的是<b>炮管仰角</b>，距离读数并非逐米均匀变化（最小 121 米，滚一格就是 133 米）；</li>
<li>第一、二档下屏幕一小段距离就好几千米，对迫击炮测距没有意义。</li>
</ul>
<h3>迫击炮怎么用本工具的结果</h3>
<p>进入射击模式后用<b>鼠标滚轮</b>设置炮击距离，<b>鼠标左右滑动</b>选方向。把工具显示的米数设为炮击距离即可。平地打平地时设置值 = 测得的水平距离。</p>
<p><b>结果对齐游戏刻度（默认开启）：</b>游戏实际只能设出 81 个固定档位（121、133、145、157……700），近端每格约 12 米、远端不足 1 米，不是逐米连续可调。本工具默认把显示值吸附到最近档位，避免给出游戏里根本设不出来的数字；高低差补偿值同样会吸附。如需查看原始测距值（例如点地图中心校验 0 米），可在「测距设置」中关闭「结果对齐游戏刻度」。</p>
<h3>高低差补偿（可选，默认关闭）</h3>
<p>炮弹轨迹是<b>抛物线</b>，高低差会影响落点：<b>目标比自己高 → 要设得更远；目标比自己低 → 要设得更近</b>。开启后按目测高低差选对应档位（默认 ±10/30/50/100 米，可自定义数值和数量），每档给出「高 / 低」两个设置值，精确到 1 米。</p>
<p>模型依据：斜抛运动 + 最大射程 700m（45°仰角），经社区实测（460m 水平 / 118m 高差 → 应设约 519m）验证。超出迫击炮能力时显示「超出」。</p>
<h3>为什么可以这样测？</h3>
<p>PUBG 地图缩放比例是<b>固定挡位</b>：无论滚轮怎么滚，只能在几个预设缩放间切换，不会停在任意比例。只要确定挡位，就能用该挡位固定的米/像素比例把鼠标点击距离换算成实际米数——这正是本工具<b>无需截屏、只靠鼠标坐标</b>即可测距的原因。</p>
<h3>标定依据（8×8 地图）</h3>
<p>淡白线每格 <b>100 m</b>，黑线每格 <b>1000 m</b>。（截图实测 1920×1200，16:10）</p>
<table border='1' cellpadding='5' cellspacing='0'>
<tr><th>挡位</th><th>全图宽</th><th>全图高</th><th>米/像素</th></tr>
<tr><td>四档（放大四次）</td><td>8格 = 800 m</td><td>5格 = 500 m</td><td>0.4167</td></tr>
<tr><td>三档（放大三次）</td><td>16格 = 1600 m</td><td>10格 = 1000 m</td><td>0.8333</td></tr>
</table>
<p><b>与分辨率无关</b>：按相对比例换算，屏幕多大都按同一比例；X/Y 比例尺一致，直线距离准确。已适配 Windows 显示缩放（125%/150% 等）：点击屏幕正中心会显示 0 米。</p>
<h3>操作步骤</h3>
<ol>
<li>游戏设置中把地图缩放灵敏度调到 <b>10</b></li>
<li>游戏中按 <b>空格</b> 把自己置于地图中心</li>
<li>按快捷键（默认 <b>Ctrl+F</b>，可改）开启测距模式</li>
<li><b>右键</b>点击目标点（测距键可改为左键/中键），两挡距离立即显示在屏幕边，按迫击炮需要取用</li>
<li>多次点击只保留最新；关闭模式不影响已显示结果的停留时间</li>
<li>按快捷键（默认 <b>Ctrl+G</b>，可改）可随时关闭当前结果，效果同控制条上的 ×</li>
<li>结果页下方控制条显示剩余秒数倒计时，可随时点 × 主动关闭；拖动 ✥ 可移动结果页位置，拖动 ◢ 可调整字号与窗口大小（均自动保存，下次沿用）</li>
<li>结果页始终贴合内容最小尺寸：开启高低差时自动变大、关闭时自动回缩；结果为透明背景 + 描边文字，不遮挡游戏画面</li>
<li>关闭设置窗口时默认最小化到系统托盘；如需退出程序，可点「退出程序」按钮，或在「测距设置」中将「关闭窗口时」设为「退出程序」</li>
<li>若设置已修改但未保存，关闭窗口时会提示选择「保存并退出 / 不保存退出 / 取消」</li>
</ol>
<h3>相关项目</h3>
<p>需要<b>在具体地图上任意标点测距</b>或查看资源分布（车辆、密室、复活基站等），请访问 <a href='https://github.com/ziphow/pubg-map-toolkit'>ziphow/pubg-map-toolkit</a>。它是网页版、功能更全，但需在网页与游戏间来回切换；本工具专注游戏内即时迫击炮测距，无需切屏。</p>
<h3>隐私与安全</h3>
<p>本工具<b>只读取鼠标坐标与屏幕尺寸</b>，不截屏、不识别画面内容、不注入游戏进程、不修改内存。</p>
<p>注意：全局鼠标钩子行为特征接近雷达类工具，BattlEye 存在误报可能，建议先在训练场验证，风险自负。</p>
"""


class SettingsWindow(QWidget):
    """整合式设置窗口：地图/快捷键/停留时间/位置/标定说明。"""

    def __init__(self, app: "App"):
        super().__init__()
        self.app = app
        self.setWindowTitle("PUBG 地图测距工具")
        self.setWindowIcon(app.tray_icon())
        self.resize(560, 520)
        self._build()

    def _build(self):
        tabs = QTabWidget()
        tabs.addTab(self._tab_settings(), "测距设置")
        tabs.addTab(self._tab_calibration(), "标定与使用说明")
        layout = QVBoxLayout(self)
        layout.addWidget(tabs)

    def _tab_settings(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        grp = QGroupBox("地图")
        f = QFormLayout(grp)
        self.map_combo = QComboBox()
        self.map_combo.addItem("Erangel / Miramar · 8×8 km（已标定）", "8x8")
        self.map_combo.addItem("Sanhok / Vikendi · 4×4 km（待标定）", "4x4")
        self.map_combo.addItem("Karakin · 3×3 km（待标定）", "3x3")
        self.map_combo.setCurrentIndex(0)
        f.addRow("当前地图：", self.map_combo)
        layout.addWidget(grp)

        grp2 = QGroupBox("测距参数")
        f2 = QFormLayout(grp2)
        self.hotkey_edit = QLineEdit(self.app.cfg.get("hotkey", "ctrl+f"))
        self.hotkey_edit.setPlaceholderText("如 ctrl+f / alt+g")
        f2.addRow("开关测距：", self.hotkey_edit)

        self.button_combo = QComboBox()
        for label, key in (("右键（默认）", "right"), ("左键", "left"), ("中键", "middle")):
            self.button_combo.addItem(label, key)
        btn_keys = ("right", "left", "middle")
        cur_btn = self.app.cfg.get("measure_button", "right")
        self.button_combo.setCurrentIndex(btn_keys.index(cur_btn) if cur_btn in btn_keys else 0)
        f2.addRow("测距键：", self.button_combo)

        self.close_edit = QLineEdit(self.app.cfg.get("close_result_hotkey", "ctrl+g"))
        self.close_edit.setPlaceholderText("如 ctrl+g / alt+c")
        f2.addRow("关闭结果：", self.close_edit)

        self.snap_check = QCheckBox("结果对齐游戏刻度（默认开启）")
        self.snap_check.setChecked(bool(self.app.cfg.get("snap_to_scale", True)))
        self.snap_check.setToolTip(
            "开启后显示迫击炮可设置的最近档位；关闭则显示原始测距值（如点中心 0 米）"
        )
        f2.addRow(self.snap_check)

        self.seconds_spin = QDoubleSpinBox()
        self.seconds_spin.setRange(0.5, 60.0)
        self.seconds_spin.setSingleStep(0.5)
        self.seconds_spin.setValue(float(self.app.cfg.get("display_seconds", 5.0)))
        self.seconds_spin.setSuffix(" 秒")
        f2.addRow("距离停留：", self.seconds_spin)
        self.pos_combo = QComboBox()
        pos_items = [("右上", "top_right"), ("左上", "top_left"), ("右下", "bottom_right"), ("左下", "bottom_left")]
        for label, key in pos_items:
            self.pos_combo.addItem(label, key)
        cur = self.app.cfg.get("position", "top_right")
        self.pos_combo.setCurrentIndex([k for _, k in pos_items].index(cur) if cur in [k for _, k in pos_items] else 0)
        f2.addRow("显示位置：", self.pos_combo)
        self.close_combo = QComboBox()
        close_items = [("最小化到系统托盘（默认）", "minimize"), ("退出程序", "quit")]
        for label, key in close_items:
            self.close_combo.addItem(label, key)
        cur_close = self.app.cfg.get("close_action", "minimize")
        self.close_combo.setCurrentIndex(1 if cur_close == "quit" else 0)
        f2.addRow("关闭窗口时：", self.close_combo)
        layout.addWidget(grp2)

        grp3 = QGroupBox("迫击炮高低差补偿（可选）")
        f3 = QFormLayout(grp3)
        self.elev_check = QCheckBox("考虑高低差（默认关闭）")
        self.elev_check.setChecked(bool(self.app.cfg.get("elevation_enabled", False)))
        f3.addRow(self.elev_check)
        self.elev_edit = QLineEdit(",".join(str(x) for x in self.app.cfg.get("elevation_levels", mortar.DEFAULT_HEIGHTS)))
        self.elev_edit.setPlaceholderText("如 10,30,50,100（米），逗号分隔，数量不限")
        f3.addRow("高低差档位：", self.elev_edit)
        elev_tip = QLabel("每档给出「目标更高 / 目标更低」两个迫击炮设置值，精确到 1 米。目标高→设远一点，目标低→设近一点。")
        elev_tip.setWordWrap(True)
        f3.addRow(elev_tip)
        layout.addWidget(grp3)

        self.mode_btn = QPushButton("开启测距模式")
        self.mode_btn.setCheckable(True)
        self.mode_btn.setChecked(self.app.mode)
        self.mode_btn.clicked.connect(self._toggle_mode)
        layout.addWidget(self.mode_btn)

        apply_btn = QPushButton("应用设置")
        apply_btn.clicked.connect(self._apply)
        layout.addWidget(apply_btn)

        quit_btn = QPushButton("退出程序")
        quit_btn.setObjectName("quitBtn")
        quit_btn.setToolTip("关闭并退出本工具")
        quit_btn.clicked.connect(self.app.quit)
        layout.addWidget(quit_btn)

        tip = QLabel("提示：程序启动即显示本窗口；按快捷键可随时开关测距模式；关闭本窗口不会退出程序，程序将在系统托盘中继续运行。结果页下方控制条显示倒计时，可主动关闭，拖动 ✥ 移动位置、拖动 ◢ 调整大小（均自动保存）。")
        tip.setWordWrap(True)
        layout.addWidget(tip)
        return page

    def _tab_calibration(self):
        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setHtml(CALIBRATION_TEXT)
        return browser

    def _toggle_mode(self, checked: bool):
        if self.app.mode != checked:
            self.app.toggle_mode()

    def sync_mode(self, active: bool):
        self.mode_btn.setChecked(active)
        self.mode_btn.setText("关闭测距模式" if active else "开启测距模式")

    def closeEvent(self, event):
        """关闭窗口：默认最小化到系统托盘（保留测距模式），可选退出程序。

        无论哪种方式，若表单有未保存的修改，先弹窗让用户选择：
        保存并退出 / 不保存退出 / 取消。
        """
        if self._has_unsaved_changes():
            choice = self._confirm_unsaved()
            if choice == "cancel":
                event.ignore()
                return
            if choice == "save":
                self._apply()  # 保存（校验失败时不退出）
                if self._has_unsaved_changes():
                    event.ignore()
                    return
        if self.app.cfg.get("close_action", "minimize") == "quit":
            self.app.quit()
        else:
            self.hide()
            event.ignore()  # 不销毁窗口，仅隐藏；程序继续常驻托盘

    def _apply(self):
        hk = self.hotkey_edit.text().strip().lower().replace(" ", "")
        close_hk = self.close_edit.text().strip().lower().replace(" ", "")
        try:
            mods, key = hotkey.parse_hotkey(hk)
            close_mods, close_key = hotkey.parse_hotkey(close_hk)
        except ValueError as exc:
            QMessageBox.warning(self, "无效快捷键", str(exc))
            return
        levels_text = self.elev_edit.text().strip()
        try:
            levels = [float(x.strip()) for x in levels_text.split(",") if x.strip()]
            if not levels or len(levels) > 12 or any(x <= 0 for x in levels):
                raise ValueError
        except ValueError:
            QMessageBox.warning(self, "无效档位", "高低差档位需为 1~12 个正数，用逗号分隔，如 10,30,50,100")
            return
        self.app.cfg["hotkey"] = hk
        self.app.cfg["measure_button"] = self.button_combo.currentData()
        self.app.cfg["close_result_hotkey"] = close_hk
        self.app.cfg["snap_to_scale"] = self.snap_check.isChecked()
        self.app.cfg["display_seconds"] = self.seconds_spin.value()
        self.app.cfg["position"] = self.pos_combo.currentData()
        self.app.cfg["close_action"] = self.close_combo.currentData()
        self.app.cfg["elevation_enabled"] = self.elev_check.isChecked()
        self.app.cfg["elevation_levels"] = levels
        try:
            self.app.apply_hotkey(mods, key, close_mods, close_key)
        except TypeError:  # 兼容旧接口与测试桩
            self.app.apply_hotkey(mods, key)
        config.save(self.app.cfg)
        self.app.overlay._place(self.app.geo)
        QMessageBox.information(self, "已保存", "设置已保存并生效。")

    def _has_unsaved_changes(self) -> bool:
        """检查表单当前值是否与已保存配置不同。"""
        cfg = self.app.cfg
        hk = self.hotkey_edit.text().strip().lower().replace(" ", "")
        close_hk = self.close_edit.text().strip().lower().replace(" ", "")
        pos = self.pos_combo.currentData()
        try:
            levels = [float(x.strip()) for x in self.elev_edit.text().strip().split(",") if x.strip()]
        except ValueError:
            return True  # 无法解析的输入视为未保存修改
        return (
            hk != cfg.get("hotkey", "ctrl+f")
            or close_hk != cfg.get("close_result_hotkey", "ctrl+g")
            or self.button_combo.currentData() != cfg.get("measure_button", "right")
            or self.snap_check.isChecked() != bool(cfg.get("snap_to_scale", True))
            or abs(self.seconds_spin.value() - float(cfg.get("display_seconds", 5.0))) > 1e-6
            or pos != cfg.get("position", "top_right")
            or self.close_combo.currentData() != cfg.get("close_action", "minimize")
            or self.elev_check.isChecked() != bool(cfg.get("elevation_enabled", False))
            or levels != list(cfg.get("elevation_levels", mortar.DEFAULT_HEIGHTS))
        )

    def _confirm_unsaved(self) -> str:
        """有未保存修改时询问如何处理：返回 'save' / 'discard' / 'cancel'。"""
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("有未保存的修改")
        box.setText("设置已修改但尚未保存。是否先保存再退出？")
        save_btn = box.addButton("保存并退出", QMessageBox.ButtonRole.AcceptRole)
        discard_btn = box.addButton("不保存退出", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        if clicked is save_btn:
            return "save"
        if clicked is discard_btn:
            return "discard"
        return "cancel"


class App:
    def __init__(self):
        self.cfg = config.load()
        self.qt = QApplication(sys.argv)
        self.qt.setQuitOnLastWindowClosed(False)
        self.qt.setStyleSheet(LIGHT_QSS)
        self.geo = primary_geometry()
        if self.geo is None:
            raise RuntimeError("未检测到显示器")

        self.overlay = Overlay(self.cfg, self.geo, on_save=config.save)
        self.bridge = Bridge()
        self.bridge.clicked.connect(self.on_click)
        self.bridge.mode_changed.connect(self.on_mode)
        self.bridge.notify.connect(self.on_notify)
        self.bridge.dismiss.connect(self._dismiss_result)

        self.mode = False
        self._mods_held = set()
        (self._hotkey_mods, self._hotkey_key,
         self._close_mods, self._close_key) = self._parse_hotkeys()

        self._build_tray()
        self.window = SettingsWindow(self)

        self.mouse_listener = mouse.Listener(on_click=self.on_mouse_click)
        self.key_listener = keyboard.Listener(on_press=self.on_key_press, on_release=self.on_key_release)

    def _parse_hotkeys(self):
        """解析两个可配置快捷键；坏配置分别回退到各自默认值。"""

        def parse(field, default):
            try:
                return hotkey.parse_hotkey(self.cfg.get(field, default))
            except (ValueError, AttributeError):
                return hotkey.parse_hotkey(default)

        mods, key = parse("hotkey", "ctrl+f")
        close_mods, close_key = parse("close_result_hotkey", "ctrl+g")
        return mods, key, close_mods, close_key

    def apply_hotkey(self, mods, key, close_mods=None, close_key=None):
        self._hotkey_mods, self._hotkey_key = mods, key
        if close_mods is not None and close_key is not None:
            self._close_mods, self._close_key = close_mods, close_key
        self._mods_held.clear()

    def _dismiss_result(self):
        """关闭当前结果页（由快捷键触发，已回到 Qt 主线程）。"""
        self.overlay.clear_result()

    def _build_tray(self):
        self.tray = QSystemTrayIcon(self.tray_icon())
        self.tray.setToolTip("PUBG 测距工具")
        menu = QMenu()
        self._mode_action = QAction("测距模式：关", menu)
        self._mode_action.setEnabled(False)
        menu.addAction(self._mode_action)
        menu.addSeparator()
        menu.addAction("打开设置页面", self.show_window)
        menu.addSeparator()
        menu.addAction("退出", self.quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    @staticmethod
    def tray_icon():
        return app_icon.app_icon()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show_window()

    def show_window(self):
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    # ---- pynput 回调（后台线程，只发信号） ----
    def on_key_press(self, key):
        text = hotkey.normalize_key(key)
        if text in ("ctrl", "alt", "shift"):
            self._mods_held.add(text)

        # 关闭结果的快捷键随时生效，不依赖测距模式是否开启
        if text == self._close_key and self._mods_held >= self._close_mods:
            self.bridge.dismiss.emit()
            self._mods_held.clear()  # 防止长按连发
            return

        if text == self._hotkey_key and self._mods_held >= self._hotkey_mods:
            self.toggle_mode()
            self._mods_held.clear()  # 防止长按连发

    def on_key_release(self, key):
        text = hotkey.normalize_key(key)
        if text in ("ctrl", "alt", "shift"):
            self._mods_held.discard(text)

    def toggle_mode(self):
        self.mode = not self.mode
        self.bridge.mode_changed.emit(self.mode)

    def on_mouse_click(self, x, y, button, pressed):
        if not pressed or not self.mode:
            return
        buttons = {
            "left": mouse.Button.left,
            "right": mouse.Button.right,
            "middle": mouse.Button.middle,
        }
        target = buttons.get(self.cfg.get("measure_button", "right"), mouse.Button.right)
        if button == target:
            self.bridge.clicked.emit(int(x), int(y))

    # ---- Qt 主线程槽 ----
    def on_click(self, x, y):
        # pynput 给物理像素；screenAt 需要逻辑坐标，先用主屏 DPR 粗定位屏幕
        primary = QGuiApplication.primaryScreen()
        coarse = QPoint(int(x / (primary.devicePixelRatio() or 1.0)),
                        int(y / (primary.devicePixelRatio() or 1.0)))
        screen = QGuiApplication.screenAt(coarse) or primary
        dpr = screen.devicePixelRatio() or 1.0
        logical = core.physical_to_logical((x, y), dpr)  # 物理 -> 逻辑，与 geometry 同系
        geo = screen.geometry()
        base = (geo.x() + geo.width() / 2, geo.y() + geo.height() / 2)
        results = core.calc_all_distances(logical, base, (geo.width(), geo.height()))
        horizontal = results[0]["meters"]  # 四档水平距离，用于迫击炮补偿基准
        adjustments = None
        if self.cfg.get("elevation_enabled", False):
            levels = self.cfg.get("elevation_levels", mortar.DEFAULT_HEIGHTS)
            adjustments = mortar.calc_adjustments(horizontal, levels)

        # 默认把结果吸附到游戏迫击炮真正能设置的档位；可在设置里关闭看原始测距值
        snap = bool(self.cfg.get("snap_to_scale", True))
        if snap:
            adjustments = [
                {
                    "height": a["height"],
                    "up": mortar.snap_to_scale(a["up"]),
                    "down": mortar.snap_to_scale(a["down"]),
                }
                for a in (adjustments or [])
            ] or None

        def display(m):
            return mortar.snap_to_scale(m) if snap else m

        self.overlay.show_distances(
            display(results[0]["meters"]),
            display(results[1]["meters"]),
            float(self.cfg.get("display_seconds", 5.0)),
            adjustments,
        )

    def on_mode(self, active: bool):
        self._mode_action.setText("测距模式：开" if active else "测距模式：关")
        self.window.sync_mode(active)
        btn_label = {"left": "左键", "right": "右键", "middle": "中键"}.get(
            self.cfg.get("measure_button", "right"), "右键"
        )
        self.bridge.notify.emit(
            f"测距模式已开启，{btn_label}点击测距" if active else "测距模式已关闭"
        )
        # 关闭模式不清除已显示的距离，停留计时由悬浮窗自行管理

    def on_notify(self, text):
        self.tray.showMessage("PUBG 测距", text, QSystemTrayIcon.MessageIcon.Information, 1500)

    def quit(self):
        self.mouse_listener.stop()
        self.key_listener.stop()
        self.overlay.clear_result()
        self.tray.hide()
        self.qt.quit()

    def run(self):
        self.mouse_listener.start()
        self.key_listener.start()
        self.show_window()  # 双击运行时默认打开设置窗口
        self.bridge.notify.emit("程序已启动，按快捷键开启测距；关闭窗口不会退出程序，将在系统托盘中继续运行")
        sys.exit(self.qt.exec())


if __name__ == "__main__":
    App().run()
