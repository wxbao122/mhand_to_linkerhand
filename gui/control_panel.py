"""
控制面板组件

包含连接控制、映射参数调节、预设动作等功能
"""
import os
import sys
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel,
    QPushButton, QSlider, QComboBox, QLineEdit, QSpinBox,
    QDoubleSpinBox, QCheckBox, QGridLayout, QFrame
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.constants import (
    PRESET_ACTIONS, L25_CONFIG,
    MHAND_DEFAULT_IP, MHAND_DEFAULT_PORT,
    LINKERHAND_DEFAULT_CAN, LINKERHAND_DEFAULT_HAND_TYPE
)


class ConnectionPanel(QGroupBox):
    """连接控制面板"""

    # 信号
    mhand_connect_clicked = pyqtSignal(str, int)  # ip, port
    mhand_disconnect_clicked = pyqtSignal()
    linkerhand_connect_clicked = pyqtSignal(str, str)  # can, hand_type
    linkerhand_disconnect_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__("连接控制", parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # mHand连接
        mhand_group = QGroupBox("mHand数据手套")
        mhand_layout = QGridLayout(mhand_group)

        mhand_layout.addWidget(QLabel("IP:"), 0, 0)
        self.mhand_ip_edit = QLineEdit(MHAND_DEFAULT_IP)
        self.mhand_ip_edit.setMaximumWidth(120)
        mhand_layout.addWidget(self.mhand_ip_edit, 0, 1)

        mhand_layout.addWidget(QLabel("端口:"), 0, 2)
        self.mhand_port_spin = QSpinBox()
        self.mhand_port_spin.setRange(1, 65535)
        self.mhand_port_spin.setValue(MHAND_DEFAULT_PORT)
        self.mhand_port_spin.setMaximumWidth(80)
        mhand_layout.addWidget(self.mhand_port_spin, 0, 3)

        mhand_layout.addWidget(QLabel("手:"), 1, 0)
        self.mhand_hand_combo = QComboBox()
        self.mhand_hand_combo.addItems(["left", "right"])
        from config.constants import MHAND_DEFAULT_HAND_TYPE
        self.mhand_hand_combo.setCurrentText(MHAND_DEFAULT_HAND_TYPE)
        self.mhand_hand_combo.setMaximumWidth(80)
        mhand_layout.addWidget(self.mhand_hand_combo, 1, 1)

        self.mhand_connect_btn = QPushButton("连接")
        self.mhand_connect_btn.setObjectName("ConnectBtn")
        self.mhand_connect_btn.clicked.connect(self._on_mhand_connect)
        mhand_layout.addWidget(self.mhand_connect_btn, 0, 4)

        self.mhand_status = QLabel("未连接")
        self.mhand_status.setObjectName("StatusDisconnected")
        mhand_layout.addWidget(self.mhand_status, 2, 0, 1, 5)

        layout.addWidget(mhand_group)

        # LinkerHand连接
        linker_group = QGroupBox("LinkerHand机械手")
        linker_layout = QGridLayout(linker_group)

        linker_layout.addWidget(QLabel("CAN:"), 0, 0)
        self.linker_can_edit = QLineEdit(LINKERHAND_DEFAULT_CAN)
        self.linker_can_edit.setMaximumWidth(80)
        linker_layout.addWidget(self.linker_can_edit, 0, 1)

        linker_layout.addWidget(QLabel("手:"), 0, 2)
        self.linker_hand_combo = QComboBox()
        self.linker_hand_combo.addItems(["right", "left"])
        self.linker_hand_combo.setCurrentText(LINKERHAND_DEFAULT_HAND_TYPE)
        linker_layout.addWidget(self.linker_hand_combo, 0, 3)

        self.linker_connect_btn = QPushButton("连接")
        self.linker_connect_btn.setObjectName("ConnectBtn")
        self.linker_connect_btn.clicked.connect(self._on_linker_connect)
        linker_layout.addWidget(self.linker_connect_btn, 0, 4)

        self.linker_status = QLabel("未连接")
        self.linker_status.setObjectName("StatusDisconnected")
        linker_layout.addWidget(self.linker_status, 1, 0, 1, 5)

        self.simulation_check = QCheckBox("模拟模式 (无需硬件)")
        self.simulation_check.setToolTip("勾选后可测试mHand数据接收和3D仿真，无需连接实际硬件\n不勾选时滑块可直接控制3D模型")
        linker_layout.addWidget(self.simulation_check, 2, 0, 1, 5)

        # 提示标签
        tip_label = QLabel("💡 提示：不连接任何设备，滑块也可直接控制3D模型")
        tip_label.setStyleSheet("color: #666; font-size: 11px; padding: 5px;")
        linker_layout.addWidget(tip_label, 3, 0, 1, 5)

        layout.addWidget(linker_group)

        self.mhand_connected = False
        self.linker_connected = False

    def _on_mhand_connect(self):
        if not self.mhand_connected:
            ip = self.mhand_ip_edit.text()
            port = self.mhand_port_spin.value()
            self.mhand_connect_clicked.emit(ip, port)
        else:
            self.mhand_disconnect_clicked.emit()

    def _on_linker_connect(self):
        if not self.linker_connected:
            can = self.linker_can_edit.text()
            hand_type = self.linker_hand_combo.currentText()
            self.linkerhand_connect_clicked.emit(can, hand_type)
        else:
            self.linkerhand_disconnect_clicked.emit()

    def set_mhand_connected(self, connected):
        self.mhand_connected = connected
        if connected:
            self.mhand_connect_btn.setText("断开")
            self.mhand_status.setText("已连接")
            self.mhand_status.setObjectName("StatusConnected")
        else:
            self.mhand_connect_btn.setText("连接")
            self.mhand_status.setText("未连接")
            self.mhand_status.setObjectName("StatusDisconnected")
        self.mhand_status.style().unpolish(self.mhand_status)
        self.mhand_status.style().polish(self.mhand_status)

    def set_linker_connected(self, connected):
        self.linker_connected = connected
        if connected:
            self.linker_connect_btn.setText("断开")
            self.linker_status.setText("已连接")
            self.linker_status.setObjectName("StatusConnected")
        else:
            self.linker_connect_btn.setText("连接")
            self.linker_status.setText("未连接")
            self.linker_status.setObjectName("StatusDisconnected")
        self.linker_status.style().unpolish(self.linker_status)
        self.linker_status.style().polish(self.linker_status)

    @property
    def simulation_mode(self):
        return self.simulation_check.isChecked()


class MappingControlPanel(QGroupBox):
    """映射控制面板"""

    # 信号
    start_mapping_clicked = pyqtSignal()
    stop_mapping_clicked = pyqtSignal()
    calibrate_clicked = pyqtSignal()
    gain_changed = pyqtSignal(float)
    smooth_changed = pyqtSignal(float)

    def __init__(self, parent=None):
        super().__init__("映射控制", parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # 标定按钮
        self.calibrate_btn = QPushButton("🎯 标定手套")
        self.calibrate_btn.setObjectName("CalibrateBtn")
        self.calibrate_btn.setMinimumHeight(40)
        self.calibrate_btn.setToolTip("标定手套的张开和握紧状态，获得个性化映射")
        self.calibrate_btn.clicked.connect(self.calibrate_clicked)
        layout.addWidget(self.calibrate_btn)

        # 开始/停止按钮
        btn_layout = QHBoxLayout()

        self.start_btn = QPushButton("开始映射")
        self.start_btn.setObjectName("StartBtn")
        self.start_btn.setMinimumHeight(40)
        self.start_btn.clicked.connect(self.start_mapping_clicked)
        btn_layout.addWidget(self.start_btn)

        self.stop_btn = QPushButton("停止映射")
        self.stop_btn.setObjectName("StopBtn")
        self.stop_btn.setMinimumHeight(40)
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_mapping_clicked)
        btn_layout.addWidget(self.stop_btn)

        layout.addLayout(btn_layout)

        # 分隔线
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Sunken)
        layout.addWidget(line)

        # 参数调节
        param_layout = QGridLayout()

        # 增益
        param_layout.addWidget(QLabel("增益:"), 0, 0)
        self.gain_slider = QSlider(Qt.Horizontal)
        self.gain_slider.setRange(10, 300)
        self.gain_slider.setValue(100)
        self.gain_slider.valueChanged.connect(self._on_gain_changed)
        param_layout.addWidget(self.gain_slider, 0, 1)
        self.gain_label = QLabel("1.00")
        self.gain_label.setMinimumWidth(40)
        param_layout.addWidget(self.gain_label, 0, 2)

        # 平滑系数
        param_layout.addWidget(QLabel("平滑:"), 1, 0)
        self.smooth_slider = QSlider(Qt.Horizontal)
        self.smooth_slider.setRange(0, 90)
        self.smooth_slider.setValue(30)
        self.smooth_slider.valueChanged.connect(self._on_smooth_changed)
        param_layout.addWidget(self.smooth_slider, 1, 1)
        self.smooth_label = QLabel("0.30")
        self.smooth_label.setMinimumWidth(40)
        param_layout.addWidget(self.smooth_label, 1, 2)

        layout.addLayout(param_layout)

        self.mapping = False

    def _on_gain_changed(self, value):
        gain = value / 100.0
        self.gain_label.setText(f"{gain:.2f}")
        self.gain_changed.emit(gain)

    def _on_smooth_changed(self, value):
        smooth = value / 100.0
        self.smooth_label.setText(f"{smooth:.2f}")
        self.smooth_changed.emit(smooth)

    def set_mapping_state(self, running):
        self.mapping = running
        self.start_btn.setEnabled(not running)
        self.stop_btn.setEnabled(running)

    @property
    def gain(self):
        return self.gain_slider.value() / 100.0

    @property
    def smooth(self):
        return self.smooth_slider.value() / 100.0


class PresetActionsPanel(QGroupBox):
    """预设动作面板"""

    preset_action_clicked = pyqtSignal(list)  # positions

    def __init__(self, parent=None):
        super().__init__("预设动作", parent)
        self._init_ui()

    def _init_ui(self):
        layout = QGridLayout(self)
        layout.setSpacing(10)

        row, col = 0, 0
        for name, positions in PRESET_ACTIONS.items():
            btn = QPushButton(name)
            btn.setMinimumHeight(40)
            btn.setMinimumWidth(80)
            btn.setStyleSheet("font-size: 14px; font-weight: bold;")
            btn.clicked.connect(lambda checked, pos=positions: self.preset_action_clicked.emit(pos))
            layout.addWidget(btn, row, col)

            col += 1
            if col >= 4:
                col = 0
                row += 1


class ManualControlPanel(QGroupBox):
    """手动滑块控制面板"""

    positions_changed = pyqtSignal(list)  # 25个位置值

    def __init__(self, parent=None):
        super().__init__("手动关节控制 (直接控制3D仿真)", parent)
        self.positions = [128] * 25
        self.sliders = {}
        self.value_labels = {}
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        # 主要关节列表（跳过预留位置11-14）
        main_joints = [
            (0, "拇指根部"), (1, "食指根部"), (2, "中指根部"), (3, "无名指根部"), (4, "小指根部"),
            (5, "拇指侧摆"), (6, "食指侧摆"), (7, "中指侧摆"), (8, "无名指侧摆"), (9, "小指侧摆"),
            (10, "拇指横滚"),
            (15, "拇指中部"), (16, "食指中部"), (17, "中指中部"), (18, "无名指中部"), (19, "小指中部"),
            (20, "拇指指尖"), (21, "食指指尖"), (22, "中指指尖"), (23, "无名指指尖"), (24, "小指指尖"),
        ]

        grid = QGridLayout()
        grid.setSpacing(6)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(4, 1)

        for i, (idx, name) in enumerate(main_joints):
            row = i // 2
            col_offset = (i % 2) * 3

            label = QLabel(f"{name}:")
            label.setMinimumWidth(65)
            label.setStyleSheet("font-size: 12px;")
            grid.addWidget(label, row, col_offset)

            slider = QSlider(Qt.Horizontal)
            slider.setRange(0, 255)
            slider.setValue(128)
            slider.setMinimumWidth(90)
            slider.valueChanged.connect(lambda v, idx=idx: self._on_slider_change(idx, v))
            self.sliders[idx] = slider
            grid.addWidget(slider, row, col_offset + 1)

            value_label = QLabel("128")
            value_label.setMinimumWidth(30)
            value_label.setAlignment(Qt.AlignCenter)
            value_label.setStyleSheet("font-size: 12px; font-weight: bold; color: #1890FF;")
            self.value_labels[idx] = value_label
            grid.addWidget(value_label, row, col_offset + 2)

        layout.addLayout(grid)

        # 快捷按钮
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)

        open_btn = QPushButton("🖐 全开")
        open_btn.setMinimumHeight(35)
        open_btn.clicked.connect(lambda: self._set_all(255))
        btn_layout.addWidget(open_btn)

        close_btn = QPushButton("✊ 握拳")
        close_btn.setMinimumHeight(35)
        close_btn.clicked.connect(lambda: self._set_all(0))
        btn_layout.addWidget(close_btn)

        mid_btn = QPushButton("↔ 居中")
        mid_btn.setMinimumHeight(35)
        mid_btn.clicked.connect(lambda: self._set_all(128))
        btn_layout.addWidget(mid_btn)

        layout.addLayout(btn_layout)

    def _on_slider_change(self, idx, value):
        """滑块值改变"""
        self.positions[idx] = value
        self.value_labels[idx].setText(str(value))
        self.positions_changed.emit(self.positions.copy())

    def _set_all(self, value):
        """设置所有关节到指定值"""
        for idx, slider in self.sliders.items():
            slider.blockSignals(True)
            slider.setValue(value)
            self.positions[idx] = value
            self.value_labels[idx].setText(str(value))
            slider.blockSignals(False)
        self.positions_changed.emit(self.positions.copy())

    def set_positions(self, positions):
        """外部设置位置"""
        self.positions = list(positions)
        for idx, slider in self.sliders.items():
            if idx < len(positions):
                slider.blockSignals(True)
                slider.setValue(positions[idx])
                self.value_labels[idx].setText(str(positions[idx]))
                slider.blockSignals(False)


class RecordingPanel(QGroupBox):
    """录制控制面板"""

    start_recording_clicked = pyqtSignal()
    stop_recording_clicked = pyqtSignal()
    play_recording_clicked = pyqtSignal(str)  # filepath
    stop_playback_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__("数据录制/回放", parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        # 录制按钮
        record_layout = QHBoxLayout()
        self.record_btn = QPushButton("开始录制")
        self.record_btn.clicked.connect(self._on_record_clicked)
        record_layout.addWidget(self.record_btn)

        self.record_status = QLabel("")
        record_layout.addWidget(self.record_status)
        layout.addLayout(record_layout)

        # 回放控制
        playback_layout = QHBoxLayout()
        self.play_btn = QPushButton("播放")
        self.play_btn.clicked.connect(self._on_play_clicked)
        self.play_btn.setEnabled(False)
        playback_layout.addWidget(self.play_btn)

        self.recording_combo = QComboBox()
        self.recording_combo.setMinimumWidth(150)
        playback_layout.addWidget(self.recording_combo)

        self.refresh_btn = QPushButton("刷新")
        self.refresh_btn.clicked.connect(self._refresh_recordings)
        playback_layout.addWidget(self.refresh_btn)
        layout.addLayout(playback_layout)

        self.recording = False
        self.playing = False

    def _on_record_clicked(self):
        if not self.recording:
            self.start_recording_clicked.emit()
        else:
            self.stop_recording_clicked.emit()

    def _on_play_clicked(self):
        if not self.playing:
            filepath = self.recording_combo.currentData()
            if filepath:
                self.play_recording_clicked.emit(filepath)
        else:
            self.stop_playback_clicked.emit()

    def _refresh_recordings(self):
        pass  # 由主窗口实现

    def set_recordings(self, recordings):
        """设置录制文件列表"""
        self.recording_combo.clear()
        for rec in recordings:
            display = f"{rec['filename']} ({rec['frame_count']}帧, {rec['duration']:.1f}s)"
            self.recording_combo.addItem(display, rec['filepath'])
        self.play_btn.setEnabled(len(recordings) > 0)

    def set_recording_state(self, recording):
        self.recording = recording
        if recording:
            self.record_btn.setText("停止录制")
            self.record_status.setText("录制中...")
        else:
            self.record_btn.setText("开始录制")
            self.record_status.setText("")

    def set_playback_state(self, playing):
        self.playing = playing
        if playing:
            self.play_btn.setText("停止")
        else:
            self.play_btn.setText("播放")


class ControlPanel(QWidget):
    """整合的控制面板"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(10)

        # 连接控制
        self.connection_panel = ConnectionPanel()
        layout.addWidget(self.connection_panel)

        # 映射控制
        self.mapping_panel = MappingControlPanel()
        layout.addWidget(self.mapping_panel)

        # 手动控制
        self.manual_panel = ManualControlPanel()
        layout.addWidget(self.manual_panel)

        # 预设动作
        self.preset_panel = PresetActionsPanel()
        layout.addWidget(self.preset_panel)

        # 录制控制
        self.recording_panel = RecordingPanel()
        layout.addWidget(self.recording_panel)

        layout.addStretch()
