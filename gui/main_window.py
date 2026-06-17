"""
主窗口

整合所有组件的主应用窗口
支持三种模式：
1. 仅mHand - 3D仿真显示手套动作
2. 仅LinkerHand - 手动滑块控制机械手
3. 两者连接 - mHand控制机械手
"""
import os
import sys
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QSplitter,
    QApplication, QMessageBox
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QFont

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.constants import GUI_STYLESHEET, LINKERHAND_SDK_PATH, L25_CONFIG
from gui.control_panel import ControlPanel
from gui.data_panel import DataPanel
from gui.pybullet_widget import create_hand_widget
from core.mapper import MHandToL25Mapper
from core.mhand_receiver import MHandReceiver, SimulatedMHandReceiver
from core.data_recorder import DataRecorder, DataPlayer
from core.canbridge_client import LinkerHandCANBridge

# LinkerHand SDK导入 - 延迟到实际连接时
LINKERHAND_SDK_OK = False
LinkerHandApi = None
_sdk_dir = None  # 保存SDK目录，连接时需要切换到该目录

def try_import_linkerhand():
    """尝试导入LinkerHand SDK"""
    global LINKERHAND_SDK_OK, LinkerHandApi, _sdk_dir
    if LINKERHAND_SDK_OK:
        return True

    try:
        # SDK目录结构
        sdk_root = LINKERHAND_SDK_PATH
        sdk_linkerhand_dir = os.path.join(sdk_root, 'LinkerHand')

        if not os.path.exists(sdk_linkerhand_dir):
            print(f"[LinkerHand SDK] 目录不存在: {sdk_linkerhand_dir}")
            return False

        # 添加必要的路径
        for path in [sdk_root, sdk_linkerhand_dir]:
            if path not in sys.path:
                sys.path.insert(0, path)

        # 保存SDK目录
        _sdk_dir = sdk_linkerhand_dir

        # 切换到SDK目录并保持（SDK内部使用相对路径）
        os.chdir(sdk_linkerhand_dir)

        # 导入API
        from linker_hand_api import LinkerHandApi as LHA
        LinkerHandApi = LHA
        LINKERHAND_SDK_OK = True

        print("[LinkerHand SDK] 加载成功")
        return True

    except ImportError as e:
        print(f"[LinkerHand SDK] 导入失败: {e}")
        # 检查是否缺少依赖
        missing_deps = []
        try:
            import can
        except ImportError:
            missing_deps.append("python-can")
        try:
            import candle_driver
        except ImportError:
            missing_deps.append("python-can-candle (Windows CAN驱动)")

        if missing_deps:
            print(f"[LinkerHand SDK] 缺少依赖: {', '.join(missing_deps)}")
            print("请运行: pip install python-can python-can-candle")
        return False

    except Exception as e:
        print(f"[LinkerHand SDK] 加载失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def create_linkerhand_api(hand_type, hand_joint, can):
    """在正确的目录下创建LinkerHandApi实例"""
    global _sdk_dir
    if not LINKERHAND_SDK_OK or LinkerHandApi is None:
        raise RuntimeError("LinkerHand SDK未加载")

    # 确保在SDK目录下创建实例（SDK的__init__中有延迟导入）
    old_cwd = os.getcwd()
    try:
        if _sdk_dir:
            os.chdir(_sdk_dir)
        return LinkerHandApi(hand_type=hand_type, hand_joint=hand_joint, can=can)
    finally:
        os.chdir(old_cwd)


class SimulatedLinkerHand:
    """模拟LinkerHand"""

    def __init__(self, hand_type='right', hand_joint='L25', can='0'):
        self.hand_type = hand_type
        self.hand_joint = hand_joint
        self.last_pos = None

    def set_speed(self, speed):
        pass

    def finger_move(self, pose):
        self.last_pos = pose

    def get_state(self):
        return self.last_pos or [128] * 25

    def close_can(self):
        pass


class MainWindow(QMainWindow):
    """主窗口"""

    def __init__(self):
        super().__init__()

        # 组件
        self.mhand_receiver = None
        self.linker_hand = None
        self.mapper = MHandToL25Mapper()
        self.recorder = DataRecorder()
        self.player = DataPlayer()

        # 状态
        self.mapping_running = False
        self.recording = False
        self.playing = False
        self.current_positions = [128] * 25

        # 连接状态
        self.mhand_connected = False
        self.linker_connected = False

        self._init_ui()
        self._connect_signals()
        self._start_update_timer()

    def _init_ui(self):
        """初始化UI"""
        self.setWindowTitle("mHand to LinkerHand L25 Dashboard")
        self.setMinimumSize(1400, 900)
        self.setStyleSheet(GUI_STYLESHEET)

        # 中央组件
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)

        # 创建分割器
        splitter = QSplitter(Qt.Horizontal)

        # 左侧：控制面板
        self.control_panel = ControlPanel()
        self.control_panel.setMinimumWidth(380)
        self.control_panel.setMaximumWidth(420)
        splitter.addWidget(self.control_panel)

        # 中间：3D可视化
        viz_widget = QWidget()
        viz_layout = QVBoxLayout(viz_widget)
        viz_layout.setContentsMargins(0, 0, 0, 0)

        self.hand_widget = create_hand_widget(
            parent=viz_widget,
            hand_type='right',
            width=550,
            height=550
        )
        viz_layout.addWidget(self.hand_widget)
        splitter.addWidget(viz_widget)

        # 右侧：数据面板
        self.data_panel = DataPanel()
        self.data_panel.setMinimumWidth(350)
        self.data_panel.setMaximumWidth(450)
        splitter.addWidget(self.data_panel)

        # 设置分割器比例
        splitter.setSizes([400, 550, 400])

        main_layout.addWidget(splitter)

        # 刷新录制列表
        self._refresh_recordings()

    def _connect_signals(self):
        """连接信号"""
        cp = self.control_panel

        # 连接控制
        cp.connection_panel.mhand_connect_clicked.connect(self._on_mhand_connect)
        cp.connection_panel.mhand_disconnect_clicked.connect(self._on_mhand_disconnect)
        cp.connection_panel.linkerhand_connect_clicked.connect(self._on_linker_connect)
        cp.connection_panel.linkerhand_disconnect_clicked.connect(self._on_linker_disconnect)

        # 映射控制
        cp.mapping_panel.start_mapping_clicked.connect(self._start_mapping)
        cp.mapping_panel.stop_mapping_clicked.connect(self._stop_mapping)
        cp.mapping_panel.calibrate_clicked.connect(self._start_calibration)
        cp.mapping_panel.gain_changed.connect(lambda g: self.mapper.set_gain(g))
        cp.mapping_panel.smooth_changed.connect(lambda s: self.mapper.set_smooth(s))

        # 手动控制
        cp.manual_panel.positions_changed.connect(self._on_manual_control)

        # 预设动作
        cp.preset_panel.preset_action_clicked.connect(self._on_preset_action)

        # 录制控制
        cp.recording_panel.start_recording_clicked.connect(self._start_recording)
        cp.recording_panel.stop_recording_clicked.connect(self._stop_recording)
        cp.recording_panel.play_recording_clicked.connect(self._start_playback)
        cp.recording_panel.stop_playback_clicked.connect(self._stop_playback)
        cp.recording_panel.refresh_btn.clicked.connect(self._refresh_recordings)

    def _start_update_timer(self):
        """启动更新定时器"""
        self.update_timer = QTimer(self)
        self.update_timer.timeout.connect(self._update_loop)
        self.update_timer.start(16)  # ~60Hz，与mHand发送频率匹配

    def _update_loop(self):
        """主更新循环"""
        if self.mapping_running and self.mhand_receiver:
            data = self.mhand_receiver.get_latest_data()

            if data and data.get('quaternions') is not None:
                # 记录收到数据
                if not hasattr(self, '_data_log_count'):
                    self._data_log_count = 0

                self._data_log_count += 1
                if self._data_log_count % 60 == 1:  # 每60帧(约1秒)记录一次
                    self.data_panel.log_panel.log(
                        f"接收数据中... frame={data.get('frame', 0)}, "
                        f"quat[1]=({data['quaternions'][1][0]:.2f},{data['quaternions'][1][1]:.2f},"
                        f"{data['quaternions'][1][2]:.2f},{data['quaternions'][1][3]:.2f})",
                        "info"
                    )

                # 映射四元数到位置
                positions = self.mapper.map(data['quaternions'])
                self.current_positions = positions

                # 更新3D可视化（始终更新，不管是否连接机械手）
                self.hand_widget.set_positions(positions)

                # 更新数据面板
                self.data_panel.joint_panel.update_positions(positions)
                self.data_panel.status_panel.update_frame(data.get('frame', 0))
                self.data_panel.gesture_panel.update_gesture(data.get('gesture', 0))

                # 更新角度数据
                angles = self.mapper.get_raw_angles(data['quaternions'])
                self.data_panel.angle_panel.update_angles(angles)

                # 同步到手动控制面板
                self.control_panel.manual_panel.set_positions(positions)

                # 如果LinkerHand已连接，发送到机械手
                if self.linker_connected and self.linker_hand:
                    try:
                        self.linker_hand.finger_move(pose=positions)
                    except Exception as e:
                        pass

                # 录制
                if self.recording:
                    self.recorder.record_frame(
                        data['quaternions'],
                        positions,
                        data.get('gesture', 0)
                    )
                    self.data_panel.status_panel.set_recording_state(
                        True, len(self.recorder.data_buffer)
                    )
            else:
                # 没有收到有效数据
                if not hasattr(self, '_no_data_log_count'):
                    self._no_data_log_count = 0

                self._no_data_log_count += 1
                if self._no_data_log_count % 120 == 1:  # 每120帧(约2秒)记录一次
                    self.data_panel.log_panel.log(
                        f"等待数据... (data={data}, quaternions={'有' if data and data.get('quaternions') is not None else '无'})",
                        "warning"
                    )

    def _on_mhand_connect(self, ip, port):
        """连接mHand"""
        simulation = self.control_panel.connection_panel.simulation_mode
        hand_type = self.control_panel.connection_panel.mhand_hand_combo.currentText()

        # 显示连接中状态
        self.data_panel.log_panel.log(
            f"正在连接mHand ({'模拟' if simulation else f'{ip}:{port} ({hand_type}手)'})...",
            "info"
        )
        QApplication.processEvents()  # 强制刷新UI

        if simulation:
            self.data_panel.log_panel.log(f"创建模拟接收器 (hand_type={hand_type})", "info")
            self.mhand_receiver = SimulatedMHandReceiver(hand_type=hand_type)
        else:
            self.data_panel.log_panel.log(f"创建真实接收器 (ip={ip}, port={port}, hand_type={hand_type})", "info")
            self.mhand_receiver = MHandReceiver(ip=ip, port=port, hand_type=hand_type)

        self.data_panel.log_panel.log("调用 connect()...", "info")
        if self.mhand_receiver.connect():
            self.mhand_connected = True
            self.control_panel.connection_panel.set_mhand_connected(True)
            self.data_panel.log_panel.log("connect() 返回 True", "success")

            # 等待一下看是否收到数据
            import time
            time.sleep(0.5)

            # 检查是否真正收到数据
            data = self.mhand_receiver.get_latest_data()
            self.data_panel.log_panel.log(
                f"检查数据: data_received={data.get('data_received')}, "
                f"quaternions={'有' if data.get('quaternions') is not None else '无'}, "
                f"frame={data.get('frame', 0)}",
                "info"
            )

            if data.get('data_received'):
                self.data_panel.log_panel.log(
                    f"mHand已连接 ({hand_type}手)，数据正常接收中",
                    "success"
                )
            else:
                self.data_panel.log_panel.log(
                    f"mHand已连接但暂无数据，请确保mHandStudio已开启广播并移动手指",
                    "warning"
                )
        else:
            self.mhand_receiver = None
            self.mhand_connected = False
            self.data_panel.log_panel.log("connect() 返回 False - 连接失败", "error")
            QMessageBox.warning(self, "连接失败",
                "无法连接到mHand\n\n"
                "请检查:\n"
                "1. mHandStudio是否已启动\n"
                "2. 广播功能是否已开启\n"
                "3. IP和端口是否正确")

    def _on_mhand_disconnect(self):
        """断开mHand"""
        if self.mhand_receiver:
            self.mhand_receiver.disconnect()
            self.mhand_receiver = None
        self.mhand_connected = False
        self.control_panel.connection_panel.set_mhand_connected(False)
        self.data_panel.log_panel.log("mHand已断开", "info")

    def _on_linker_connect(self, can, hand_type):
        """连接LinkerHand"""
        simulation = self.control_panel.connection_panel.simulation_mode

        try:
            if simulation:
                # 模拟模式
                self.linker_hand = SimulatedLinkerHand(
                    hand_type=hand_type,
                    hand_joint='L25',
                    can=can
                )
                self.linker_connected = True
                self.control_panel.connection_panel.set_linker_connected(True)
                self.data_panel.log_panel.log("LinkerHand已连接 (模拟模式)", "success")
            else:
                # 优先尝试CANBridge (适用于已启动CANBridge的情况)
                canbridge_hand = LinkerHandCANBridge(
                    hand_type=hand_type,
                    host='127.0.0.1',
                    port=5260,
                    interface=can  # 使用用户输入的接口名，如 'can1'
                )
                if canbridge_hand.connect():
                    self.linker_hand = canbridge_hand
                    self.linker_connected = True
                    self.control_panel.connection_panel.set_linker_connected(True)
                    self.data_panel.log_panel.log(
                        f"LinkerHand已连接 (CANBridge {hand_type})", "success")
                else:
                    # CANBridge不可用，尝试直接连接SDK
                    self.data_panel.log_panel.log("CANBridge不可用，尝试直接连接...", "info")

                    if not try_import_linkerhand():
                        self.data_panel.log_panel.log("LinkerHand SDK加载失败", "error")
                        QMessageBox.warning(self, "连接失败",
                            "无法连接到LinkerHand\n\n"
                            "方式1: 启动CANBridge后重试\n"
                            "方式2: 关闭CANBridge后直接连接\n"
                            "方式3: 勾选'模拟模式'进行测试")
                        return

                    # 使用辅助函数创建实例
                    self.linker_hand = create_linkerhand_api(
                        hand_type=hand_type,
                        hand_joint='L25',
                        can=can
                    )
                    self.linker_connected = True
                    self.control_panel.connection_panel.set_linker_connected(True)
                    self.data_panel.log_panel.log(
                        f"LinkerHand已连接 (直连 {hand_type})", "success")

            # 设置速度
            if self.linker_hand:
                try:
                    self.linker_hand.set_speed(speed=[150, 200, 200, 200, 200])
                except:
                    pass

            # 更新3D手类型
            self.hand_widget.set_hand_type(hand_type)

        except Exception as e:
            self.linker_hand = None
            self.linker_connected = False
            error_msg = str(e)
            self.data_panel.log_panel.log(f"LinkerHand连接失败: {error_msg}", "error")
            QMessageBox.warning(self, "连接失败",
                f"无法连接到LinkerHand:\n{error_msg}\n\n"
                "请检查:\n"
                "1. CANBridge是否已启动\n"
                "2. CAN接口名称是否正确(如can1)\n"
                "3. 或勾选'模拟模式'测试")

    def _on_linker_disconnect(self):
        """断开LinkerHand"""
        if self.linker_hand:
            try:
                self.linker_hand.close_can()
            except:
                pass
            self.linker_hand = None
        self.linker_connected = False
        self.control_panel.connection_panel.set_linker_connected(False)
        self.data_panel.log_panel.log("LinkerHand已断开", "info")

    def _start_mapping(self):
        """开始映射"""
        if not self.mhand_connected:
            QMessageBox.warning(self, "提示", "请先连接mHand手套\n\n可勾选'模拟模式'进行测试")
            return

        self.data_panel.log_panel.log("开始映射...", "info")
        self.data_panel.log_panel.log(f"mhand_receiver={self.mhand_receiver}", "info")

        if self.mhand_receiver.start():
            self.mapping_running = True
            self.mapper.reset()
            self.control_panel.mapping_panel.set_mapping_state(True)
            self.data_panel.status_panel.set_mapping_state(True)

            self.data_panel.log_panel.log("映射已启动，等待数据...", "success")

            if self.linker_connected:
                self.data_panel.log_panel.log("映射已开始 (控制机械手)", "success")
            else:
                self.data_panel.log_panel.log("映射已开始 (仅3D仿真)", "success")
        else:
            self.data_panel.log_panel.log("启动映射失败", "error")
            print("[DEBUG] mhand_receiver.start() 返回 False")

    def _stop_mapping(self):
        """停止映射"""
        self.mapping_running = False
        if self.mhand_receiver:
            self.mhand_receiver.stop()
        self.control_panel.mapping_panel.set_mapping_state(False)
        self.data_panel.status_panel.set_mapping_state(False)
        self.data_panel.log_panel.log("映射已停止", "info")

    def _start_calibration(self):
        """开始标定流程"""
        if not self.mhand_connected:
            QMessageBox.warning(self, "提示", "请先连接mHand手套")
            return

        # 停止映射
        if self.mapping_running:
            self._stop_mapping()

        from PyQt5.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton, QProgressBar
        from PyQt5.QtCore import QTimer

        class CalibrationDialog(QDialog):
            def __init__(self, parent, mhand_receiver, mapper):
                super().__init__(parent)
                self.mhand_receiver = mhand_receiver
                self.mapper = mapper
                self.step = 0
                self.samples = []
                self.sample_count = 0
                self.max_samples = 90  # 1.5秒 @ 60Hz

                self.setWindowTitle("手套标定")
                self.setMinimumWidth(400)
                layout = QVBoxLayout(self)

                self.title_label = QLabel()
                self.title_label.setStyleSheet("font-size: 16px; font-weight: bold; padding: 10px;")
                layout.addWidget(self.title_label)

                self.instruction_label = QLabel()
                self.instruction_label.setWordWrap(True)
                self.instruction_label.setStyleSheet("padding: 10px;")
                layout.addWidget(self.instruction_label)

                self.progress = QProgressBar()
                self.progress.setVisible(False)
                layout.addWidget(self.progress)

                self.next_btn = QPushButton("开始")
                self.next_btn.setMinimumHeight(40)
                self.next_btn.clicked.connect(self.next_step)
                layout.addWidget(self.next_btn)

                self.timer = QTimer()
                self.timer.timeout.connect(self.collect_sample)

                self.show_step()

            def show_step(self):
                if self.step == 0:
                    self.title_label.setText("步骤 1: 标定张开状态")
                    self.instruction_label.setText(
                        "请将手套完全张开，五指尽量伸直分开\n\n"
                        "准备好后点击'开始采集'按钮"
                    )
                    self.next_btn.setText("开始采集")
                    self.progress.setVisible(False)
                elif self.step == 1:
                    self.title_label.setText("步骤 1: 标定张开状态")
                    self.instruction_label.setText("正在采集张开状态数据，请保持手势...")
                    self.next_btn.setEnabled(False)
                    self.progress.setVisible(True)
                    self.progress.setMaximum(self.max_samples)
                    self.progress.setValue(0)
                    self.samples = []
                    self.sample_count = 0
                    self.timer.start(16)
                elif self.step == 2:
                    self.title_label.setText("步骤 2: 标定握紧状态")
                    self.instruction_label.setText(
                        "请将手套完全握拳，五指尽量用力握紧\n\n"
                        "准备好后点击'开始采集'按钮"
                    )
                    self.next_btn.setText("开始采集")
                    self.next_btn.setEnabled(True)
                    self.progress.setVisible(False)
                elif self.step == 3:
                    self.title_label.setText("步骤 2: 标定握紧状态")
                    self.instruction_label.setText("正在采集握紧状态数据，请保持手势...")
                    self.next_btn.setEnabled(False)
                    self.progress.setVisible(True)
                    self.progress.setMaximum(self.max_samples)
                    self.progress.setValue(0)
                    self.samples = []
                    self.sample_count = 0
                    self.timer.start(16)
                elif self.step == 4:
                    self.title_label.setText("标定完成！")
                    self.instruction_label.setText(
                        "手套标定已完成\n\n"
                        "映射器已使用您的个性化参数"
                    )
                    self.next_btn.setText("完成")
                    self.progress.setVisible(False)

            def collect_sample(self):
                data = self.mhand_receiver.get_latest_data()
                if data and data.get('quaternions') is not None:
                    self.samples.append(data['quaternions'])
                    self.sample_count += 1
                    self.progress.setValue(self.sample_count)

                    if self.sample_count >= self.max_samples:
                        self.timer.stop()
                        self.finish_collection()

            def finish_collection(self):
                if not self.samples:
                    QMessageBox.warning(self, "错误", "未能采集到有效数据")
                    self.reject()
                    return

                # 使用最后一帧数据
                quats = self.samples[-1]

                if self.step == 1:
                    self.mapper.calibrate_open(quats)
                    self.step = 2
                    self.show_step()
                elif self.step == 3:
                    self.mapper.calibrate_closed(quats)
                    self.step = 4
                    self.show_step()

            def next_step(self):
                if self.step == 0:
                    self.step = 1
                    self.show_step()
                elif self.step == 2:
                    self.step = 3
                    self.show_step()
                elif self.step == 4:
                    self.accept()

        dialog = CalibrationDialog(self, self.mhand_receiver, self.mapper)
        if dialog.exec_():
            self.data_panel.log_panel.log("手套标定完成", "success")
        else:
            self.data_panel.log_panel.log("标定已取消", "info")

    def _on_preset_action(self, positions):
        """执行预设动作"""
        self.current_positions = list(positions)
        self.hand_widget.set_positions(positions)
        self.data_panel.joint_panel.update_positions(positions)

        # 同步到手动控制面板
        self.control_panel.manual_panel.set_positions(positions)

        # 如果LinkerHand已连接，发送到机械手
        if self.linker_connected and self.linker_hand:
            try:
                self.linker_hand.finger_move(pose=positions)
                self.data_panel.log_panel.log("预设动作已发送到机械手", "info")
            except Exception as e:
                self.data_panel.log_panel.log(f"执行动作失败: {e}", "error")

    def _on_manual_control(self, positions):
        """手动控制回调 - 始终更新3D仿真，无需连接硬件"""
        if self.mapping_running:
            # 映射运行时禁用手动控制
            return

        self.current_positions = list(positions)

        # 始终更新3D显示（不需要任何硬件连接）
        self.hand_widget.set_positions(positions)
        self.data_panel.joint_panel.update_positions(positions)

        # 如果LinkerHand已连接，发送到机械手
        if self.linker_connected and self.linker_hand:
            try:
                self.linker_hand.finger_move(pose=positions)
            except Exception as e:
                pass

    def _start_recording(self):
        """开始录制"""
        if not self.mapping_running:
            QMessageBox.warning(self, "提示", "请先开始映射")
            return

        self.recorder.start_recording()
        self.recording = True
        self.control_panel.recording_panel.set_recording_state(True)
        self.data_panel.log_panel.log("开始录制", "info")

    def _stop_recording(self):
        """停止录制"""
        filepath = self.recorder.stop_recording()
        self.recording = False
        self.control_panel.recording_panel.set_recording_state(False)
        self.data_panel.status_panel.set_recording_state(False)
        self._refresh_recordings()
        self.data_panel.log_panel.log(f"录制已保存: {filepath}", "success")

    def _start_playback(self, filepath):
        """开始回放"""
        if self.mapping_running:
            QMessageBox.warning(self, "提示", "请先停止映射")
            return

        if not self.player.load(filepath):
            self.data_panel.log_panel.log("加载录制文件失败", "error")
            return

        def on_frame(frame):
            positions = frame['linkerhand_positions']
            self.current_positions = positions
            self.hand_widget.set_positions(positions)
            self.data_panel.joint_panel.update_positions(positions)
            self.data_panel.gesture_panel.update_gesture(frame['gesture'])
            self.control_panel.manual_panel.set_positions(positions)

            if self.linker_connected and self.linker_hand:
                try:
                    self.linker_hand.finger_move(pose=positions)
                except:
                    pass

        def on_finish():
            self.playing = False
            self.control_panel.recording_panel.set_playback_state(False)
            self.data_panel.log_panel.log("回放结束", "info")

        self.player.play(on_frame=on_frame, on_finish=on_finish)
        self.playing = True
        self.control_panel.recording_panel.set_playback_state(True)
        self.data_panel.log_panel.log("开始回放", "info")

    def _stop_playback(self):
        """停止回放"""
        self.player.stop()
        self.playing = False
        self.control_panel.recording_panel.set_playback_state(False)
        self.data_panel.log_panel.log("回放已停止", "info")

    def _refresh_recordings(self):
        """刷新录制列表"""
        recordings = self.recorder.get_recordings()
        self.control_panel.recording_panel.set_recordings(recordings)

    def closeEvent(self, event):
        """关闭事件"""
        # 停止映射
        if self.mapping_running:
            self._stop_mapping()

        # 停止录制
        if self.recording:
            self._stop_recording()

        # 停止回放
        if self.playing:
            self._stop_playback()

        # 断开连接
        self._on_mhand_disconnect()
        self._on_linker_disconnect()

        # 关闭3D组件
        self.hand_widget.close()

        super().closeEvent(event)
