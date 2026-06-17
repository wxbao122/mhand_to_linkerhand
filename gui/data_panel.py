"""
数据显示面板组件

显示实时数据、关节位置、手势识别结果等信息
"""
import os
import sys
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel,
    QTableWidget, QTableWidgetItem, QProgressBar, QTextEdit,
    QGridLayout, QScrollArea, QFrame, QTabWidget
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont, QColor

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.constants import L25_CONFIG


class JointPositionPanel(QGroupBox):
    """关节位置显示面板"""

    def __init__(self, parent=None):
        super().__init__("关节位置 (0-255)", parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        # 创建滚动区域
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        content = QWidget()
        grid = QGridLayout(content)
        grid.setSpacing(5)

        self.position_labels = []
        self.position_bars = []

        joint_names = L25_CONFIG.joint_names

        for i, name in enumerate(joint_names):
            row = i // 2
            col_base = (i % 2) * 3

            # 关节名
            name_label = QLabel(f"{name}:")
            name_label.setMinimumWidth(80)
            name_label.setFont(QFont('Microsoft YaHei', 9))
            grid.addWidget(name_label, row, col_base)

            # 进度条
            bar = QProgressBar()
            bar.setRange(0, 255)
            bar.setValue(128)
            bar.setMaximumHeight(18)
            bar.setMinimumWidth(80)
            bar.setTextVisible(False)
            grid.addWidget(bar, row, col_base + 1)

            # 数值
            value_label = QLabel("128")
            value_label.setMinimumWidth(35)
            value_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            grid.addWidget(value_label, row, col_base + 2)

            self.position_bars.append(bar)
            self.position_labels.append(value_label)

        scroll.setWidget(content)
        layout.addWidget(scroll)

    def update_positions(self, positions):
        """更新关节位置显示"""
        if positions is None or len(positions) != 25:
            return

        for i, pos in enumerate(positions):
            if i < len(self.position_bars):
                self.position_bars[i].setValue(int(pos))
                self.position_labels[i].setText(str(int(pos)))


class RawAnglePanel(QGroupBox):
    """原始角度数据显示面板"""

    def __init__(self, parent=None):
        super().__init__("手指角度数据", parent)
        self._init_ui()

    def _init_ui(self):
        layout = QGridLayout(self)
        layout.setSpacing(8)

        # 表头
        headers = ["手指", "弯曲°", "横摆°", "旋转°"]
        for col, header in enumerate(headers):
            label = QLabel(header)
            label.setFont(QFont('Microsoft YaHei', 9, QFont.Bold))
            label.setAlignment(Qt.AlignCenter)
            layout.addWidget(label, 0, col)

        # 手指数据
        fingers = ["拇指", "食指", "中指", "无名指", "小指"]
        self.angle_labels = {}

        for row, finger in enumerate(fingers, 1):
            # 手指名
            name_label = QLabel(finger)
            name_label.setAlignment(Qt.AlignCenter)
            layout.addWidget(name_label, row, 0)

            # 弯曲角度
            bend_label = QLabel("--")
            bend_label.setAlignment(Qt.AlignCenter)
            layout.addWidget(bend_label, row, 1)

            # 横摆角度
            spread_label = QLabel("--")
            spread_label.setAlignment(Qt.AlignCenter)
            layout.addWidget(spread_label, row, 2)

            # 旋转角度（仅拇指）
            roll_label = QLabel("--" if finger == "拇指" else "")
            roll_label.setAlignment(Qt.AlignCenter)
            layout.addWidget(roll_label, row, 3)

            self.angle_labels[finger.lower()] = {
                'bend': bend_label,
                'spread': spread_label,
                'roll': roll_label
            }

    def update_angles(self, angles):
        """更新角度数据显示"""
        if angles is None:
            return

        finger_map = {
            'thumb': '拇指',
            'index': '食指',
            'middle': '中指',
            'ring': '无名指',
            'pinky': '小指'
        }

        for en_name, cn_name in finger_map.items():
            if en_name in angles:
                data = angles[en_name]
                key = cn_name.lower()
                if key in self.angle_labels:
                    labels = self.angle_labels[key]
                    if 'bend' in data:
                        labels['bend'].setText(f"{data['bend']:.1f}")
                    if 'spread' in data:
                        labels['spread'].setText(f"{data['spread']:.1f}")
                    if 'roll' in data and en_name == 'thumb':
                        labels['roll'].setText(f"{data['roll']:.1f}")


class GesturePanel(QGroupBox):
    """手势识别结果显示面板"""

    GESTURE_NAMES = {
        0: "无手势",
        1: "拳头",
        2: "手掌张开",
        3: "OK",
        4: "点赞",
        5: "数字1",
        6: "数字2",
        7: "数字3",
        8: "数字4",
        9: "数字5",
    }

    def __init__(self, parent=None):
        super().__init__("手势识别", parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        # 手势名称
        self.gesture_label = QLabel("--")
        self.gesture_label.setFont(QFont('Microsoft YaHei', 24, QFont.Bold))
        self.gesture_label.setAlignment(Qt.AlignCenter)
        self.gesture_label.setMinimumHeight(60)
        layout.addWidget(self.gesture_label)

        # 手势ID
        self.gesture_id_label = QLabel("ID: --")
        self.gesture_id_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.gesture_id_label)

    def update_gesture(self, gesture_id):
        """更新手势显示"""
        name = self.GESTURE_NAMES.get(gesture_id, f"未知({gesture_id})")
        self.gesture_label.setText(name)
        self.gesture_id_label.setText(f"ID: {gesture_id}")


class StatusPanel(QGroupBox):
    """状态信息面板"""

    def __init__(self, parent=None):
        super().__init__("状态信息", parent)
        self._init_ui()

    def _init_ui(self):
        layout = QGridLayout(self)
        layout.setSpacing(8)

        # 帧计数
        layout.addWidget(QLabel("帧数:"), 0, 0)
        self.frame_label = QLabel("0")
        layout.addWidget(self.frame_label, 0, 1)

        # FPS
        layout.addWidget(QLabel("FPS:"), 0, 2)
        self.fps_label = QLabel("--")
        layout.addWidget(self.fps_label, 0, 3)

        # 映射状态
        layout.addWidget(QLabel("映射:"), 1, 0)
        self.mapping_label = QLabel("停止")
        self.mapping_label.setObjectName("StatusWarning")
        layout.addWidget(self.mapping_label, 1, 1)

        # 录制状态
        layout.addWidget(QLabel("录制:"), 1, 2)
        self.recording_label = QLabel("--")
        layout.addWidget(self.recording_label, 1, 3)

        self.last_frame = 0
        self.fps_timer = QTimer(self)
        self.fps_timer.timeout.connect(self._update_fps)
        self.fps_timer.start(1000)

    def _update_fps(self):
        current_frame = int(self.frame_label.text())
        fps = current_frame - self.last_frame
        self.last_frame = current_frame
        self.fps_label.setText(str(fps))

    def update_frame(self, frame):
        self.frame_label.setText(str(frame))

    def set_mapping_state(self, running):
        if running:
            self.mapping_label.setText("运行中")
            self.mapping_label.setObjectName("StatusConnected")
        else:
            self.mapping_label.setText("停止")
            self.mapping_label.setObjectName("StatusWarning")
        self.mapping_label.style().unpolish(self.mapping_label)
        self.mapping_label.style().polish(self.mapping_label)

    def set_recording_state(self, recording, frames=0):
        if recording:
            self.recording_label.setText(f"录制中 ({frames}帧)")
        else:
            self.recording_label.setText("--")


class LogPanel(QGroupBox):
    """日志面板"""

    def __init__(self, parent=None):
        super().__init__("日志", parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumHeight(100)
        self.log_text.setStyleSheet("font-family: Consolas; font-size: 10px;")
        layout.addWidget(self.log_text)

    def log(self, message, level="info"):
        """添加日志"""
        import time
        timestamp = time.strftime("%H:%M:%S")

        color_map = {
            "info": "#333333",
            "success": "#52C41A",
            "warning": "#FAAD14",
            "error": "#FF4D4F"
        }
        color = color_map.get(level, "#333333")

        html = f'<span style="color: {color}">[{timestamp}] {message}</span><br>'
        self.log_text.insertHtml(html)

        # 滚动到底部
        scrollbar = self.log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def clear(self):
        self.log_text.clear()


class DataPanel(QWidget):
    """整合的数据显示面板"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(10)

        # 状态面板
        self.status_panel = StatusPanel()
        layout.addWidget(self.status_panel)

        # 标签页
        tabs = QTabWidget()

        # 关节位置标签页
        self.joint_panel = JointPositionPanel()
        tabs.addTab(self.joint_panel, "关节位置")

        # 角度数据标签页
        self.angle_panel = RawAnglePanel()
        tabs.addTab(self.angle_panel, "角度数据")

        layout.addWidget(tabs)

        # 手势识别
        self.gesture_panel = GesturePanel()
        layout.addWidget(self.gesture_panel)

        # 日志
        self.log_panel = LogPanel()
        layout.addWidget(self.log_panel)
