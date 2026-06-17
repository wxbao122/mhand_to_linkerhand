"""
mHand数据手套到LinkerHand机械手的实时映射程序

该程序从mHand数据手套接收UDP广播数据，将手指关节的四元数转换为角度，
然后映射到LinkerHand机械手进行控制。

使用前请确保:
1. mHandStudio软件已启动并开启数据广播
2. LinkerHand机械手已连接
3. 安装依赖: pip install numpy scipy

作者: Claude
日期: 2026-04-21
"""

import sys
import os
import math
import numpy as np
from scipy.spatial.transform import Rotation as R
from time import sleep
import threading
import argparse

# 添加mhand SDK路径
MHAND_SDK_PATH = os.path.join(os.path.dirname(os.path.realpath(__file__)),
                              '..', 'mhand', 'mHandStudio', 'mHandStudio',
                              'PluginsAndDocumentation', 'DataRead_Python_Windows_SDK',
                              'DataRead_Python_mHandPro_Demo')
sys.path.insert(0, MHAND_SDK_PATH)

from vdmocapsdk_dataread import (
    MocapData, udp_open, udp_close, udp_is_open, udp_remove,
    udp_send_request_connect, udp_recv_mocap_data,
    udp_set_position_in_initial_tpose
)
from vdmocapsdk_nodelist import LENGTH_HAND, NAMES_JOINT_HAND_RIGHT, NAMES_JOINT_HAND_LEFT

# ============================================================================
# 配置参数
# ============================================================================
class Config:
    # mHand广播配置
    MHAND_INDEX = 0
    MHAND_DST_IP = "127.0.0.1"  # mHandStudio广播IP，请根据实际情况修改
    MHAND_DST_PORT = 7000       # mHandStudio广播端口
    MHAND_LOCAL_PORT = 0        # 本地端口，0表示自动分配
    MHAND_WORLD_SPACE = 0       # 地理坐标系

    # LinkerHand配置
    LINKERHAND_IP = "192.168.1.100"  # LinkerHand IP地址，请根据实际情况修改
    LINKERHAND_PORT = 8888           # LinkerHand端口

    # 映射参数
    UPDATE_RATE = 50  # Hz
    SMOOTH_FACTOR = 0.3  # 平滑因子，0-1之间，越大越平滑

    # 手类型选择
    USE_RIGHT_HAND = True
    USE_LEFT_HAND = True

# mHand初始骨架位置（地理坐标系）
INITIAL_POSITION_BODY = [
    [0, 0, 1.022], [0.074, 0, 1.002], [0.097, 0, 0.593], [0.104, 0, 0.111],
    [0.114, 0.159, 0.005], [-0.074, 0, 1.002], [-0.097, 0.001, 0.593],
    [-0.104, 0, 0.111], [-0.114, 0.158, 0.004], [0, 0.033, 1.123],
    [0, 0.03, 1.246], [0, 0.014, 1.362], [0, -0.048, 1.475],
    [0, -0.048, 1.549], [0, -0.016, 1.682], [0.071, -0.061, 1.526],
    [0.178, -0.061, 1.526], [0.421, -0.061, 1.526], [0.682, -0.061, 1.526],
    [-0.071, -0.061, 1.526], [-0.178, -0.061, 1.526], [-0.421, -0.061, 1.526],
    [-0.682, -0.061, 1.526],
]
INITIAL_POSITION_HAND_RIGHT = [
    [0.682, -0.061, 1.526], [0.71, -0.024, 1.526], [0.728, -0.008, 1.526],
    [0.755, 0.013, 1.526], [0.707, -0.05, 1.526], [0.761, -0.024, 1.525],
    [0.812, -0.023, 1.525], [0.837, -0.022, 1.525], [0.709, -0.058, 1.526],
    [0.764, -0.046, 1.528], [0.816, -0.046, 1.528], [0.845, -0.046, 1.528],
    [0.709, -0.064, 1.526], [0.761, -0.069, 1.527], [0.812, -0.069, 1.527],
    [0.835, -0.069, 1.527], [0.708, -0.072, 1.526], [0.755, -0.089, 1.522],
    [0.791, -0.089, 1.522], [0.81, -0.089, 1.522],
]
INITIAL_POSITION_HAND_LEFT = [
    [-0.682, -0.061, 1.526], [-0.71, -0.024, 1.526], [-0.728, -0.008, 1.526],
    [-0.755, 0.013, 1.526], [-0.707, -0.05, 1.526], [-0.761, -0.024, 1.525],
    [-0.812, -0.023, 1.525], [-0.837, -0.022, 1.525], [-0.709, -0.058, 1.526],
    [-0.764, -0.046, 1.528], [-0.816, -0.046, 1.528], [-0.845, -0.046, 1.528],
    [-0.709, -0.064, 1.526], [-0.761, -0.069, 1.527], [-0.812, -0.069, 1.527],
    [-0.835, -0.069, 1.527], [-0.708, -0.072, 1.526], [-0.755, -0.089, 1.522],
    [-0.791, -0.089, 1.522], [-0.81, -0.089, 1.522],
]

# ============================================================================
# mHand手指节点索引映射
# ============================================================================
class MHandNodes:
    """mHand手套的手指节点索引"""
    HAND = 0           # 手掌（手腕关节）
    THUMB_0 = 1        # 大拇指根节（手掌中）
    THUMB_1 = 2        # 大拇指第一节
    THUMB_2 = 3        # 大拇指第二节（最后节）
    INDEX_0 = 4        # 食指根节（手掌中）
    INDEX_1 = 5        # 食指第一节
    INDEX_2 = 6        # 食指第二节
    INDEX_3 = 7        # 食指第三节（最后节）
    MIDDLE_0 = 8       # 中指根节（手掌中）
    MIDDLE_1 = 9       # 中指第一节
    MIDDLE_2 = 10      # 中指第二节
    MIDDLE_3 = 11      # 中指第三节（最后节）
    RING_0 = 12        # 无名指根节（手掌中）
    RING_1 = 13        # 无名指第一节
    RING_2 = 14        # 无名指第二节
    RING_3 = 15        # 无名指第三节（最后节）
    PINKY_0 = 16       # 小指根节（手掌中）
    PINKY_1 = 17       # 小指第一节
    PINKY_2 = 18       # 小指第二节
    PINKY_3 = 19       # 小指第三节（最后节）

# ============================================================================
# LinkerHand机械手控制接口（模拟/实际）
# ============================================================================
class LinkerHandController:
    """
    LinkerHand机械手控制器

    注意：这是一个基础实现，实际使用时请根据linker_hand_python_sdk进行修改
    下载SDK: https://github.com/linker-bot/linker_hand_python_sdk
    """

    def __init__(self, ip=Config.LINKERHAND_IP, port=Config.LINKERHAND_PORT,
                 simulation=True, hand_type="right"):
        """
        初始化LinkerHand控制器

        Args:
            ip: LinkerHand IP地址
            port: LinkerHand端口
            simulation: 是否为模拟模式
            hand_type: 手类型，"right" 或 "left"
        """
        self.ip = ip
        self.port = port
        self.simulation = simulation
        self.hand_type = hand_type
        self.connected = False

        # LinkerHand关节角度范围（度）
        # Joint1: 拇指弯曲, Joint2: 拇指横摆, Joint3: 食指弯曲
        # Joint4: 中指弯曲, Joint5: 无名指弯曲, Joint6: 小拇指弯曲
        # Joint7: 食指横摆, Joint8: 无名指横摆, Joint9: 小拇指横摆
        # Joint1_rotation: 拇指旋转
        self.joint_limits = {
            'Joint1': (0, 90),      # 拇指弯曲
            'Joint2': (-30, 30),    # 拇指横摆
            'Joint3': (0, 90),      # 食指弯曲
            'Joint4': (0, 90),      # 中指弯曲
            'Joint5': (0, 90),      # 无名指弯曲
            'Joint6': (0, 90),      # 小拇指弯曲
            'Joint7': (-15, 15),    # 食指横摆
            'Joint8': (-15, 15),    # 无名指横摆
            'Joint9': (-15, 15),    # 小拇指横摆
            'Joint1_rotation': (-45, 45),  # 拇指旋转
        }

        # 当前关节角度
        self.current_angles = {
            'Joint1': 0, 'Joint2': 0, 'Joint3': 0, 'Joint4': 0, 'Joint5': 0,
            'Joint6': 0, 'Joint7': 0, 'Joint8': 0, 'Joint9': 0, 'Joint1_rotation': 0
        }

    def connect(self):
        """连接到LinkerHand"""
        if self.simulation:
            print(f"[LinkerHand-{self.hand_type}] 模拟模式 - 已连接")
            self.connected = True
            return True

        try:
            # 实际连接代码
            # 请根据 linker_hand_python_sdk 实现
            # from linker_hand import LinkerHand
            # self.hand = LinkerHand(self.ip, self.port)
            # self.hand.connect()
            print(f"[LinkerHand-{self.hand_type}] 连接到 {self.ip}:{self.port}")
            self.connected = True
            return True
        except Exception as e:
            print(f"[LinkerHand-{self.hand_type}] 连接失败: {e}")
            return False

    def disconnect(self):
        """断开连接"""
        if self.connected:
            if not self.simulation:
                # 实际断开连接代码
                pass
            self.connected = False
            print(f"[LinkerHand-{self.hand_type}] 已断开连接")

    def set_joint_angles(self, angles_dict):
        """
        设置关节角度

        Args:
            angles_dict: 关节角度字典，如 {'Joint1': 45, 'Joint3': 30, ...}
        """
        if not self.connected:
            return False

        # 限制角度范围
        for joint, angle in angles_dict.items():
            if joint in self.joint_limits:
                min_val, max_val = self.joint_limits[joint]
                angles_dict[joint] = max(min_val, min(max_val, angle))
                self.current_angles[joint] = angles_dict[joint]

        if self.simulation:
            # 模拟模式下打印角度
            angles_str = ', '.join([f"{k}:{v:.1f}" for k, v in angles_dict.items() if v != 0])
            if angles_str:
                print(f"[LinkerHand-{self.hand_type}] 角度: {angles_str}")
            return True

        # 实际发送命令到LinkerHand
        # 请根据 linker_hand_python_sdk 实现
        # self.hand.set_angles(angles_dict)
        return True

    def get_current_angles(self):
        """获取当前关节角度"""
        return self.current_angles.copy()

# ============================================================================
# 四元数到欧拉角转换工具
# ============================================================================
def quaternion_to_euler(quat):
    """
    将四元数(wxyz)转换为欧拉角(度)

    Args:
        quat: 四元数 [w, x, y, z]

    Returns:
        欧拉角 [roll, pitch, yaw] (度)
    """
    w, x, y, z = quat
    # 使用scipy进行转换
    r = R.from_quat([x, y, z, w])  # scipy使用xyzw格式
    euler = r.as_euler('xyz', degrees=True)
    return euler

def quaternion_to_bend_angle(quat_parent, quat_child):
    """
    计算两个相邻关节之间的弯曲角度

    Args:
        quat_parent: 父关节四元数 [w, x, y, z]
        quat_child: 子关节四元数 [w, x, y, z]

    Returns:
        弯曲角度（度）
    """
    # 转换为scipy格式
    r_parent = R.from_quat([quat_parent[1], quat_parent[2], quat_parent[3], quat_parent[0]])
    r_child = R.from_quat([quat_child[1], quat_child[2], quat_child[3], quat_child[0]])

    # 计算相对旋转
    r_relative = r_parent.inv() * r_child

    # 获取欧拉角（主要关注弯曲方向）
    euler = r_relative.as_euler('xyz', degrees=True)

    # 返回主要弯曲角度（通常是x轴旋转）
    return euler[0]

# ============================================================================
# mHand到LinkerHand的映射器
# ============================================================================
class MHandToLinkerHandMapper:
    """将mHand数据映射到LinkerHand控制命令"""

    def __init__(self, smooth_factor=Config.SMOOTH_FACTOR):
        """
        初始化映射器

        Args:
            smooth_factor: 平滑因子，用于低通滤波
        """
        self.smooth_factor = smooth_factor
        self.prev_angles = {}

    def map_hand_data(self, quaternions, is_right_hand=True):
        """
        将mHand四元数数据映射到LinkerHand关节角度

        Args:
            quaternions: 手指关节四元数数组，shape=(20, 4)，格式为wxyz
            is_right_hand: 是否为右手

        Returns:
            LinkerHand关节角度字典
        """
        angles = {}

        # 获取各手指关节的四元数
        # 大拇指
        thumb_quat_0 = list(quaternions[MHandNodes.THUMB_0])
        thumb_quat_1 = list(quaternions[MHandNodes.THUMB_1])
        thumb_quat_2 = list(quaternions[MHandNodes.THUMB_2])

        # 食指
        index_quat_0 = list(quaternions[MHandNodes.INDEX_0])
        index_quat_1 = list(quaternions[MHandNodes.INDEX_1])
        index_quat_2 = list(quaternions[MHandNodes.INDEX_2])
        index_quat_3 = list(quaternions[MHandNodes.INDEX_3])

        # 中指
        middle_quat_0 = list(quaternions[MHandNodes.MIDDLE_0])
        middle_quat_1 = list(quaternions[MHandNodes.MIDDLE_1])
        middle_quat_2 = list(quaternions[MHandNodes.MIDDLE_2])
        middle_quat_3 = list(quaternions[MHandNodes.MIDDLE_3])

        # 无名指
        ring_quat_0 = list(quaternions[MHandNodes.RING_0])
        ring_quat_1 = list(quaternions[MHandNodes.RING_1])
        ring_quat_2 = list(quaternions[MHandNodes.RING_2])
        ring_quat_3 = list(quaternions[MHandNodes.RING_3])

        # 小指
        pinky_quat_0 = list(quaternions[MHandNodes.PINKY_0])
        pinky_quat_1 = list(quaternions[MHandNodes.PINKY_1])
        pinky_quat_2 = list(quaternions[MHandNodes.PINKY_2])
        pinky_quat_3 = list(quaternions[MHandNodes.PINKY_3])

        # 计算大拇指角度
        thumb_bend = self._calculate_finger_bend(thumb_quat_0, thumb_quat_1, thumb_quat_2)
        thumb_euler_0 = quaternion_to_euler(thumb_quat_0)
        angles['Joint1'] = abs(thumb_bend)  # 拇指弯曲
        angles['Joint2'] = thumb_euler_0[2] * 0.5  # 拇指横摆（yaw方向）
        angles['Joint1_rotation'] = thumb_euler_0[0] * 0.3  # 拇指旋转

        # 计算食指角度
        index_bend = self._calculate_finger_bend(index_quat_0, index_quat_1, index_quat_2, index_quat_3)
        index_euler_0 = quaternion_to_euler(index_quat_0)
        angles['Joint3'] = abs(index_bend)  # 食指弯曲
        angles['Joint7'] = index_euler_0[2] * 0.3  # 食指横摆

        # 计算中指角度
        middle_bend = self._calculate_finger_bend(middle_quat_0, middle_quat_1, middle_quat_2, middle_quat_3)
        angles['Joint4'] = abs(middle_bend)  # 中指弯曲

        # 计算无名指角度
        ring_bend = self._calculate_finger_bend(ring_quat_0, ring_quat_1, ring_quat_2, ring_quat_3)
        ring_euler_0 = quaternion_to_euler(ring_quat_0)
        angles['Joint5'] = abs(ring_bend)  # 无名指弯曲
        angles['Joint8'] = ring_euler_0[2] * 0.3  # 无名指横摆

        # 计算小指角度
        pinky_bend = self._calculate_finger_bend(pinky_quat_0, pinky_quat_1, pinky_quat_2, pinky_quat_3)
        pinky_euler_0 = quaternion_to_euler(pinky_quat_0)
        angles['Joint6'] = abs(pinky_bend)  # 小拇指弯曲
        angles['Joint9'] = pinky_euler_0[2] * 0.3  # 小拇指横摆

        # 应用平滑滤波
        hand_key = 'right' if is_right_hand else 'left'
        if hand_key not in self.prev_angles:
            self.prev_angles[hand_key] = angles.copy()

        smoothed_angles = {}
        for joint, angle in angles.items():
            prev = self.prev_angles[hand_key].get(joint, angle)
            smoothed = prev * self.smooth_factor + angle * (1 - self.smooth_factor)
            smoothed_angles[joint] = smoothed
            self.prev_angles[hand_key][joint] = smoothed

        return smoothed_angles

    def _calculate_finger_bend(self, *quats):
        """
        计算手指的总弯曲角度

        Args:
            quats: 手指各关节的四元数序列

        Returns:
            总弯曲角度（度）
        """
        total_bend = 0
        for i in range(len(quats) - 1):
            bend = quaternion_to_bend_angle(quats[i], quats[i + 1])
            total_bend += abs(bend)
        return total_bend

# ============================================================================
# 主映射控制器
# ============================================================================
class MHandToLinkerHandController:
    """mHand到LinkerHand的主控制器"""

    def __init__(self, simulation=True):
        """
        初始化控制器

        Args:
            simulation: 是否为模拟模式
        """
        self.simulation = simulation
        self.running = False
        self.mocap_data = MocapData()
        self.mapper = MHandToLinkerHandMapper()

        # 初始化LinkerHand控制器
        if Config.USE_RIGHT_HAND:
            self.right_hand_ctrl = LinkerHandController(
                simulation=simulation, hand_type="right"
            )
        else:
            self.right_hand_ctrl = None

        if Config.USE_LEFT_HAND:
            self.left_hand_ctrl = LinkerHandController(
                simulation=simulation, hand_type="left"
            )
        else:
            self.left_hand_ctrl = None

    def start(self):
        """启动映射"""
        print("=" * 60)
        print("mHand数据手套 -> LinkerHand机械手 映射程序")
        print("=" * 60)
        print(f"mHand广播地址: {Config.MHAND_DST_IP}:{Config.MHAND_DST_PORT}")
        print(f"更新频率: {Config.UPDATE_RATE} Hz")
        print(f"模拟模式: {self.simulation}")
        print("=" * 60)

        # 连接LinkerHand
        if self.right_hand_ctrl:
            if not self.right_hand_ctrl.connect():
                print("右手LinkerHand连接失败")
                return False

        if self.left_hand_ctrl:
            if not self.left_hand_ctrl.connect():
                print("左手LinkerHand连接失败")
                return False

        # 初始化mHand UDP连接
        if not self._init_mhand():
            print("mHand初始化失败")
            return False

        self.running = True

        print("\n开始接收数据，按Ctrl+C停止...")
        print("-" * 60)

        try:
            self._main_loop()
        except KeyboardInterrupt:
            print("\n用户中断")
        finally:
            self.stop()

        return True

    def _init_mhand(self):
        """初始化mHand连接"""
        # 打开UDP
        if not udp_is_open(Config.MHAND_INDEX):
            if not udp_open(Config.MHAND_INDEX, Config.MHAND_LOCAL_PORT):
                print("无法打开UDP端口")
                return False

        # 设置重定向骨架
        udp_set_position_in_initial_tpose(
            Config.MHAND_INDEX, Config.MHAND_DST_IP, Config.MHAND_DST_PORT,
            Config.MHAND_WORLD_SPACE, INITIAL_POSITION_BODY,
            INITIAL_POSITION_HAND_RIGHT, INITIAL_POSITION_HAND_LEFT
        )

        # 请求连接
        if not udp_send_request_connect(Config.MHAND_INDEX, Config.MHAND_DST_IP, Config.MHAND_DST_PORT):
            print("无法连接到mHandStudio广播")
            return False

        print("mHand连接成功")
        return True

    def _main_loop(self):
        """主循环"""
        update_interval = 1.0 / Config.UPDATE_RATE
        frame_count = 0

        while self.running:
            # 接收mHand数据
            if udp_recv_mocap_data(Config.MHAND_INDEX, Config.MHAND_DST_IP,
                                  Config.MHAND_DST_PORT, self.mocap_data):
                if self.mocap_data.isUpdate:
                    frame_count += 1

                    # 处理右手
                    if self.right_hand_ctrl:
                        right_quats = np.array([
                            [self.mocap_data.quaternion_rHand[i][j] for j in range(4)]
                            for i in range(LENGTH_HAND)
                        ])
                        right_angles = self.mapper.map_hand_data(right_quats, is_right_hand=True)
                        self.right_hand_ctrl.set_joint_angles(right_angles)

                    # 处理左手
                    if self.left_hand_ctrl:
                        left_quats = np.array([
                            [self.mocap_data.quaternion_lHand[i][j] for j in range(4)]
                            for i in range(LENGTH_HAND)
                        ])
                        left_angles = self.mapper.map_hand_data(left_quats, is_right_hand=False)
                        self.left_hand_ctrl.set_joint_angles(left_angles)

                    # 每100帧打印一次状态
                    if frame_count % 100 == 0:
                        print(f"[状态] 已处理 {frame_count} 帧，"
                              f"右手手势={self.mocap_data.gestureResultR}, "
                              f"左手手势={self.mocap_data.gestureResultL}")

            sleep(update_interval)

    def stop(self):
        """停止映射"""
        self.running = False

        # 断开LinkerHand连接
        if self.right_hand_ctrl:
            self.right_hand_ctrl.disconnect()
        if self.left_hand_ctrl:
            self.left_hand_ctrl.disconnect()

        # 关闭mHand连接
        if udp_remove(Config.MHAND_INDEX, Config.MHAND_DST_IP, Config.MHAND_DST_PORT):
            udp_close(Config.MHAND_INDEX)

        print("映射程序已停止")

# ============================================================================
# 入口点
# ============================================================================
def main():
    parser = argparse.ArgumentParser(description='mHand到LinkerHand映射程序')
    parser.add_argument('--mhand-ip', default=Config.MHAND_DST_IP,
                       help='mHandStudio广播IP地址')
    parser.add_argument('--mhand-port', type=int, default=Config.MHAND_DST_PORT,
                       help='mHandStudio广播端口')
    parser.add_argument('--linkerhand-ip', default=Config.LINKERHAND_IP,
                       help='LinkerHand IP地址')
    parser.add_argument('--linkerhand-port', type=int, default=Config.LINKERHAND_PORT,
                       help='LinkerHand端口')
    parser.add_argument('--simulation', action='store_true', default=True,
                       help='模拟模式（不实际控制机械手）')
    parser.add_argument('--real', action='store_true',
                       help='实际控制模式')
    parser.add_argument('--rate', type=int, default=Config.UPDATE_RATE,
                       help='更新频率(Hz)')
    parser.add_argument('--right-only', action='store_true',
                       help='仅控制右手')
    parser.add_argument('--left-only', action='store_true',
                       help='仅控制左手')

    args = parser.parse_args()

    # 更新配置
    Config.MHAND_DST_IP = args.mhand_ip
    Config.MHAND_DST_PORT = args.mhand_port
    Config.LINKERHAND_IP = args.linkerhand_ip
    Config.LINKERHAND_PORT = args.linkerhand_port
    Config.UPDATE_RATE = args.rate

    if args.right_only:
        Config.USE_LEFT_HAND = False
    if args.left_only:
        Config.USE_RIGHT_HAND = False

    simulation = not args.real

    # 创建并启动控制器
    controller = MHandToLinkerHandController(simulation=simulation)
    controller.start()

if __name__ == "__main__":
    main()
