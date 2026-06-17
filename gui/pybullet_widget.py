"""
PyBullet 3D渲染组件

在PyQt5中嵌入PyBullet渲染的LinkerHand L25机械手模型
"""
import os
import sys
import numpy as np
from threading import Thread, Lock, Event
import time

from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel
from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtCore import Qt, QTimer, pyqtSignal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.constants import L25_RIGHT_URDF, L25_LEFT_URDF, L25_CONFIG

# 尝试导入PyBullet
try:
    import pybullet as p
    import pybullet_data
    PYBULLET_OK = True
except ImportError:
    print("[PyBullet] 导入失败，请安装: pip install pybullet")
    PYBULLET_OK = False


class PyBulletHandWidget(QWidget):
    """PyBullet机械手3D渲染组件"""

    frame_ready = pyqtSignal(QImage)

    def __init__(self, parent=None, hand_type='right', width=400, height=400):
        super().__init__(parent)
        self.hand_type = hand_type
        self.render_width = width
        self.render_height = height

        self.physics_client = None
        self.hand_id = None
        self.joint_indices = {}
        self.joint_limits = {}

        self.positions = [128] * 25
        self.lock = Lock()
        self.running = False
        self.render_thread = None
        self.stop_event = Event()

        self._init_ui()

        if PYBULLET_OK:
            self._init_pybullet()
            self._start_render_thread()

    def _init_ui(self):
        """初始化UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setMinimumSize(self.render_width, self.render_height)
        self.image_label.setStyleSheet("background-color: #2D2D2D;")

        if not PYBULLET_OK:
            self.image_label.setText("PyBullet未安装\npip install pybullet")
            self.image_label.setStyleSheet("background-color: #2D2D2D; color: white;")

        layout.addWidget(self.image_label)

        self.frame_ready.connect(self._update_image)

    def _init_pybullet(self):
        """初始化PyBullet"""
        try:
            # 使用DIRECT模式（无窗口渲染）
            self.physics_client = p.connect(p.DIRECT)
            p.setAdditionalSearchPath(pybullet_data.getDataPath())

            # 设置重力和时间步长
            p.setGravity(0, 0, -10)
            p.setTimeStep(1/240)

            # 加载URDF
            urdf_path = L25_RIGHT_URDF if self.hand_type == 'right' else L25_LEFT_URDF

            if not os.path.exists(urdf_path):
                print(f"[PyBullet] URDF文件不存在: {urdf_path}")
                self.image_label.setText(f"URDF文件不存在:\n{urdf_path}")
                self.image_label.setStyleSheet("background-color: #2D2D2D; color: #FF6B6B;")
                return

            # 设置URDF搜索路径为URDF所在目录（用于找到mesh文件）
            urdf_dir = os.path.dirname(urdf_path)
            p.setAdditionalSearchPath(urdf_dir)

            # 加载机械手
            self.hand_id = p.loadURDF(
                urdf_path,
                basePosition=[0, 0, 0],
                baseOrientation=p.getQuaternionFromEuler([np.pi/2, 0, 0]),
                useFixedBase=True,
                flags=p.URDF_USE_SELF_COLLISION
            )

            # 获取关节信息
            num_joints = p.getNumJoints(self.hand_id)
            for i in range(num_joints):
                joint_info = p.getJointInfo(self.hand_id, i)
                joint_name = joint_info[1].decode('utf-8')
                joint_type = joint_info[2]

                if joint_type != p.JOINT_FIXED:
                    self.joint_indices[joint_name] = i
                    self.joint_limits[joint_name] = {
                        'lower': joint_info[8],
                        'upper': joint_info[9]
                    }

            print(f"[PyBullet] 已加载URDF，{len(self.joint_indices)}个可动关节")

            # 设置相机视角
            self._setup_camera()

        except Exception as e:
            print(f"[PyBullet] 初始化失败: {e}")
            import traceback
            traceback.print_exc()

    def _setup_camera(self):
        """设置相机视角"""
        # 适合观察手掌的视角 - 调整角度让大拇指更清晰
        self.view_matrix = p.computeViewMatrix(
            cameraEyePosition=[0.35, 0.2, 0.15],  # 稍微侧向观察
            cameraTargetPosition=[0, 0, 0.08],
            cameraUpVector=[0, 0, 1]
        )
        self.projection_matrix = p.computeProjectionMatrixFOV(
            fov=50,  # 稍窄的视角
            aspect=self.render_width / self.render_height,
            nearVal=0.01,
            farVal=10
        )

    def _start_render_thread(self):
        """启动渲染线程"""
        self.running = True
        self.stop_event.clear()
        self.render_thread = Thread(target=self._render_loop, daemon=True)
        self.render_thread.start()

    def _render_loop(self):
        """渲染循环"""
        while self.running and not self.stop_event.is_set():
            try:
                self._update_joints()
                image = self._render_frame()
                if image is not None:
                    self.frame_ready.emit(image)
                time.sleep(0.033)  # ~30 FPS
            except Exception as e:
                print(f"[PyBullet] 渲染错误: {e}")
                time.sleep(0.1)

    def _update_joints(self):
        """更新关节位置"""
        if self.hand_id is None:
            return

        with self.lock:
            positions = self.positions.copy()

        # 将0-255映射到关节角度
        urdf_joint_map = L25_CONFIG.urdf_joint_map

        for pos_idx, joint_name in urdf_joint_map.items():
            if joint_name in self.joint_indices:
                joint_idx = self.joint_indices[joint_name]
                limits = self.joint_limits[joint_name]

                # 位置值 0-255 映射到关节角度范围
                pos_val = positions[pos_idx]

                if joint_name in ('thumb_cmc_yaw', 'thumb_cmc_roll'):
                    # 侧摆/横滚：128=自然位置(0), >128向一侧偏转
                    t = max(0.0, (pos_val - 128) / 127.0)
                    angle = t * limits['upper']
                else:
                    # 弯曲关节：255=张开(lower=0), 0=握紧(upper)
                    angle = limits['lower'] + (255 - pos_val) / 255.0 * (limits['upper'] - limits['lower'])

                p.setJointMotorControl2(
                    self.hand_id,
                    joint_idx,
                    p.POSITION_CONTROL,
                    targetPosition=angle,
                    force=10
                )

        # 步进模拟
        for _ in range(4):
            p.stepSimulation()

    def _render_frame(self):
        """渲染一帧"""
        if self.physics_client is None:
            return None

        try:
            # 获取渲染图像
            _, _, rgb_pixels, _, _ = p.getCameraImage(
                width=self.render_width,
                height=self.render_height,
                viewMatrix=self.view_matrix,
                projectionMatrix=self.projection_matrix,
                renderer=p.ER_TINY_RENDERER
            )

            # 转换为QImage
            rgb_array = np.array(rgb_pixels, dtype=np.uint8).reshape(
                self.render_height, self.render_width, 4
            )
            # RGBA to RGB
            rgb_array = rgb_array[:, :, :3]

            # 确保数组是连续的并转换为bytes
            rgb_array = np.ascontiguousarray(rgb_array)

            # 创建QImage
            height, width, channel = rgb_array.shape
            bytes_per_line = 3 * width
            q_image = QImage(
                rgb_array.tobytes(),  # 使用tobytes()转换
                width, height,
                bytes_per_line,
                QImage.Format_RGB888
            )

            return q_image.copy()  # 返回副本，确保数据有效

        except Exception as e:
            print(f"[PyBullet] 渲染帧失败: {e}")
            return None

    def _update_image(self, q_image):
        """更新显示图像"""
        pixmap = QPixmap.fromImage(q_image)
        self.image_label.setPixmap(pixmap.scaled(
            self.image_label.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        ))

    def set_positions(self, positions):
        """设置关节位置"""
        with self.lock:
            self.positions = list(positions)

    def set_hand_type(self, hand_type):
        """切换左右手"""
        if hand_type == self.hand_type:
            return

        self.hand_type = hand_type
        # 重新加载URDF
        if self.hand_id is not None:
            p.removeBody(self.hand_id)
            self.hand_id = None
            self.joint_indices = {}
            self.joint_limits = {}
            self._init_pybullet()

    def closeEvent(self, event):
        """关闭事件"""
        self.running = False
        self.stop_event.set()
        if self.render_thread and self.render_thread.is_alive():
            self.render_thread.join(timeout=1.0)

        if self.physics_client is not None:
            p.disconnect(self.physics_client)
            self.physics_client = None

        super().closeEvent(event)


class SimplifiedHandWidget(QWidget):
    """简化的2D手指示意图组件（作为PyBullet的后备方案）"""

    def __init__(self, parent=None, hand_type='right'):
        super().__init__(parent)
        self.hand_type = hand_type
        self.positions = [128] * 25

        self._init_ui()

        # 定时刷新
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(33)  # ~30 FPS

    def _init_ui(self):
        """初始化UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)

        self.setMinimumSize(300, 300)
        self.setStyleSheet("background-color: #2D2D2D;")

    def set_positions(self, positions):
        """设置关节位置"""
        self.positions = list(positions)
        self.update()  # 立即触发重绘

    def set_hand_type(self, hand_type):
        """切换左右手"""
        self.hand_type = hand_type

    def close(self):
        """关闭组件"""
        self.timer.stop()
        super().close()

    def paintEvent(self, event):
        """绘制手指示意图"""
        from PyQt5.QtGui import QPainter, QPen, QBrush, QColor, QFont

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # 背景
        painter.fillRect(self.rect(), QColor('#2D2D2D'))

        # 绘制手指条形图
        finger_names = ['拇指', '食指', '中指', '无名指', '小指']
        bar_width = 40
        bar_height = 150
        spacing = 20
        start_x = (self.width() - (bar_width + spacing) * 5) // 2
        start_y = 50

        painter.setFont(QFont('Microsoft YaHei', 9))

        for i, name in enumerate(finger_names):
            x = start_x + i * (bar_width + spacing)

            # 绘制背景条
            painter.setPen(QPen(QColor('#555555'), 1))
            painter.setBrush(QBrush(QColor('#404040')))
            painter.drawRect(x, start_y, bar_width, bar_height)

            # 计算弯曲程度 (根部 + 中部 + 指尖)
            root_pos = self.positions[i]  # 根部
            mid_pos = self.positions[15 + i] if i < 5 else 128  # 中部
            tip_pos = self.positions[20 + i] if i < 5 else 128  # 指尖

            avg_pos = (root_pos + mid_pos + tip_pos) / 3

            # 绘制填充条
            fill_height = int((255 - avg_pos) / 255 * bar_height)
            color = QColor(
                int(255 * (255 - avg_pos) / 255),
                int(255 * avg_pos / 255),
                100
            )
            painter.setBrush(QBrush(color))
            painter.drawRect(x, start_y + bar_height - fill_height, bar_width, fill_height)

            # 绘制标签
            painter.setPen(QPen(QColor('white')))
            painter.drawText(x, start_y + bar_height + 20, bar_width, 20,
                           Qt.AlignCenter, name)
            painter.drawText(x, start_y + bar_height + 40, bar_width, 20,
                           Qt.AlignCenter, f"{int(avg_pos)}")

        # 绘制侧摆指示
        painter.drawText(10, self.height() - 50, "侧摆:")
        spread_text = f"拇:{self.positions[5]} 食:{self.positions[6]} 中:{self.positions[7]} 无:{self.positions[8]} 小:{self.positions[9]}"
        painter.drawText(50, self.height() - 50, spread_text)

        painter.end()


def create_hand_widget(parent=None, hand_type='right', width=400, height=400):
    """创建手部可视化组件（自动选择PyBullet或简化版）"""
    if PYBULLET_OK:
        try:
            widget = PyBulletHandWidget(parent, hand_type, width, height)
            # 检查是否成功初始化
            if widget.hand_id is not None:
                return widget
            else:
                print("[PyBullet] URDF加载失败，使用简化版")
                widget.close()
        except Exception as e:
            print(f"[PyBullet] 初始化异常: {e}，使用简化版")

    return SimplifiedHandWidget(parent, hand_type)
