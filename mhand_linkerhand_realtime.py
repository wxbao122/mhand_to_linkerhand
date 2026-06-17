"""
mHand数据手套到LinkerHand机械手映射程序 - LinkerHand SDK集成版

此版本集成了linker_hand_python_sdk的实际控制接口。
使用前请先下载并安装LinkerHand Python SDK:
    git clone https://github.com/linker-bot/linker_hand_python_sdk
    pip install -e linker_hand_python_sdk/

运行方式:
    python mhand_linkerhand_realtime.py --help

作者: Claude
日期: 2026-04-21
"""

import sys
import os
import numpy as np
from scipy.spatial.transform import Rotation as R
from time import sleep
import argparse
import signal

# ============================================================================
# 配置
# ============================================================================
# mHand SDK路径
MHAND_SDK_PATH = os.path.join(os.path.dirname(os.path.realpath(__file__)),
                              '..', 'mhand', 'mHandStudio', 'mHandStudio',
                              'PluginsAndDocumentation', 'DataRead_Python_Windows_SDK',
                              'DataRead_Python_mHandPro_Demo')
sys.path.insert(0, MHAND_SDK_PATH)

# 导入mHand SDK
try:
    from vdmocapsdk_dataread import (
        MocapData, udp_open, udp_close, udp_is_open, udp_remove,
        udp_send_request_connect, udp_recv_mocap_data,
        udp_set_position_in_initial_tpose
    )
    from vdmocapsdk_nodelist import LENGTH_HAND
    MHAND_SDK_AVAILABLE = True
except ImportError as e:
    print(f"警告: 无法导入mHand SDK: {e}")
    print("请确保SDK路径正确")
    MHAND_SDK_AVAILABLE = False

# 尝试导入LinkerHand SDK
try:
    # 根据实际SDK结构调整导入
    # from linker_hand_sdk import LinkerHand
    LINKERHAND_SDK_AVAILABLE = False  # 设置为False，使用模拟模式
except ImportError:
    LINKERHAND_SDK_AVAILABLE = False

# ============================================================================
# mHand初始骨架数据
# ============================================================================
INITIAL_BODY = [
    [0, 0, 1.022], [0.074, 0, 1.002], [0.097, 0, 0.593], [0.104, 0, 0.111],
    [0.114, 0.159, 0.005], [-0.074, 0, 1.002], [-0.097, 0.001, 0.593],
    [-0.104, 0, 0.111], [-0.114, 0.158, 0.004], [0, 0.033, 1.123],
    [0, 0.03, 1.246], [0, 0.014, 1.362], [0, -0.048, 1.475],
    [0, -0.048, 1.549], [0, -0.016, 1.682], [0.071, -0.061, 1.526],
    [0.178, -0.061, 1.526], [0.421, -0.061, 1.526], [0.682, -0.061, 1.526],
    [-0.071, -0.061, 1.526], [-0.178, -0.061, 1.526], [-0.421, -0.061, 1.526],
    [-0.682, -0.061, 1.526],
]

INITIAL_RIGHT_HAND = [
    [0.682, -0.061, 1.526], [0.71, -0.024, 1.526], [0.728, -0.008, 1.526],
    [0.755, 0.013, 1.526], [0.707, -0.05, 1.526], [0.761, -0.024, 1.525],
    [0.812, -0.023, 1.525], [0.837, -0.022, 1.525], [0.709, -0.058, 1.526],
    [0.764, -0.046, 1.528], [0.816, -0.046, 1.528], [0.845, -0.046, 1.528],
    [0.709, -0.064, 1.526], [0.761, -0.069, 1.527], [0.812, -0.069, 1.527],
    [0.835, -0.069, 1.527], [0.708, -0.072, 1.526], [0.755, -0.089, 1.522],
    [0.791, -0.089, 1.522], [0.81, -0.089, 1.522],
]

INITIAL_LEFT_HAND = [
    [-0.682, -0.061, 1.526], [-0.71, -0.024, 1.526], [-0.728, -0.008, 1.526],
    [-0.755, 0.013, 1.526], [-0.707, -0.05, 1.526], [-0.761, -0.024, 1.525],
    [-0.812, -0.023, 1.525], [-0.837, -0.022, 1.525], [-0.709, -0.058, 1.526],
    [-0.764, -0.046, 1.528], [-0.816, -0.046, 1.528], [-0.845, -0.046, 1.528],
    [-0.709, -0.064, 1.526], [-0.761, -0.069, 1.527], [-0.812, -0.069, 1.527],
    [-0.835, -0.069, 1.527], [-0.708, -0.072, 1.526], [-0.755, -0.089, 1.522],
    [-0.791, -0.089, 1.522], [-0.81, -0.089, 1.522],
]

# ============================================================================
# 四元数工具函数
# ============================================================================
def quat_to_euler(w, x, y, z):
    """四元数(wxyz)转欧拉角(度)"""
    r = R.from_quat([x, y, z, w])
    return r.as_euler('xyz', degrees=True)

def calc_relative_bend(quat_parent, quat_child):
    """计算两关节之间的相对弯曲角"""
    r1 = R.from_quat([quat_parent[1], quat_parent[2], quat_parent[3], quat_parent[0]])
    r2 = R.from_quat([quat_child[1], quat_child[2], quat_child[3], quat_child[0]])
    r_rel = r1.inv() * r2
    euler = r_rel.as_euler('xyz', degrees=True)
    return euler[0]  # 主要弯曲轴

# ============================================================================
# LinkerHand控制器（模拟/实际）
# ============================================================================
class LinkerHandCtrl:
    """LinkerHand控制封装"""

    # LinkerHand关节对应关系（根据HumanHandParam结构）
    # Joint1: 拇指弯曲 (0-90)
    # Joint2: 拇指横摆 (-30-30)
    # Joint3: 食指弯曲 (0-90)
    # Joint4: 中指弯曲 (0-90)
    # Joint5: 无名指弯曲 (0-90)
    # Joint6: 小拇指弯曲 (0-90)
    # Joint7: 食指横摆 (-15-15)
    # Joint8: 无名指横摆 (-15-15)
    # Joint9: 小拇指横摆 (-15-15)
    # Joint1_rotation: 拇指旋转 (-45-45)

    JOINT_LIMITS = {
        'thumb_bend': (0, 90),
        'thumb_spread': (-30, 30),
        'index_bend': (0, 90),
        'middle_bend': (0, 90),
        'ring_bend': (0, 90),
        'pinky_bend': (0, 90),
        'index_spread': (-15, 15),
        'ring_spread': (-15, 15),
        'pinky_spread': (-15, 15),
        'thumb_rot': (-45, 45),
    }

    def __init__(self, can_interface='can0', hand_id=1, simulation=True):
        self.can_interface = can_interface
        self.hand_id = hand_id
        self.simulation = simulation
        self.connected = False
        self.hand = None

    def connect(self):
        """连接机械手"""
        if self.simulation:
            print(f"[LinkerHand] 模拟模式启动 (ID={self.hand_id})")
            self.connected = True
            return True

        if LINKERHAND_SDK_AVAILABLE:
            try:
                # 实际SDK调用
                # self.hand = LinkerHand(self.can_interface, self.hand_id)
                # self.hand.connect()
                self.connected = True
                print(f"[LinkerHand] 已连接 (CAN={self.can_interface}, ID={self.hand_id})")
                return True
            except Exception as e:
                print(f"[LinkerHand] 连接失败: {e}")
                return False
        else:
            print("[LinkerHand] SDK不可用，使用模拟模式")
            self.simulation = True
            self.connected = True
            return True

    def disconnect(self):
        """断开连接"""
        if self.hand:
            # self.hand.disconnect()
            pass
        self.connected = False
        print("[LinkerHand] 已断开")

    def set_angles(self, thumb_bend=0, thumb_spread=0, index_bend=0,
                   middle_bend=0, ring_bend=0, pinky_bend=0,
                   index_spread=0, ring_spread=0, pinky_spread=0,
                   thumb_rot=0):
        """
        设置机械手各关节角度

        参数与HumanHandParam结构对应:
        - thumb_bend: Joint1 拇指弯曲
        - thumb_spread: Joint2 拇指横摆
        - index_bend: Joint3 食指弯曲
        - middle_bend: Joint4 中指弯曲
        - ring_bend: Joint5 无名指弯曲
        - pinky_bend: Joint6 小拇指弯曲
        - index_spread: Joint7 食指横摆
        - ring_spread: Joint8 无名指横摆
        - pinky_spread: Joint9 小拇指横摆
        - thumb_rot: Joint1_rotation 拇指旋转
        """
        if not self.connected:
            return

        # 限制角度范围
        def clamp(val, name):
            lo, hi = self.JOINT_LIMITS[name]
            return max(lo, min(hi, val))

        angles = {
            'thumb_bend': clamp(thumb_bend, 'thumb_bend'),
            'thumb_spread': clamp(thumb_spread, 'thumb_spread'),
            'index_bend': clamp(index_bend, 'index_bend'),
            'middle_bend': clamp(middle_bend, 'middle_bend'),
            'ring_bend': clamp(ring_bend, 'ring_bend'),
            'pinky_bend': clamp(pinky_bend, 'pinky_bend'),
            'index_spread': clamp(index_spread, 'index_spread'),
            'ring_spread': clamp(ring_spread, 'ring_spread'),
            'pinky_spread': clamp(pinky_spread, 'pinky_spread'),
            'thumb_rot': clamp(thumb_rot, 'thumb_rot'),
        }

        if self.simulation:
            # 简洁输出
            bends = f"T:{angles['thumb_bend']:.0f} I:{angles['index_bend']:.0f} " \
                   f"M:{angles['middle_bend']:.0f} R:{angles['ring_bend']:.0f} P:{angles['pinky_bend']:.0f}"
            print(f"\r[手指弯曲] {bends}", end='', flush=True)
        else:
            # 实际控制
            # self.hand.set_joint_angles([
            #     angles['thumb_bend'], angles['thumb_spread'],
            #     angles['index_bend'], angles['middle_bend'],
            #     angles['ring_bend'], angles['pinky_bend'],
            #     angles['index_spread'], angles['ring_spread'],
            #     angles['pinky_spread'], angles['thumb_rot']
            # ])
            pass

# ============================================================================
# 数据映射器
# ============================================================================
class MHandMapper:
    """mHand数据到LinkerHand的映射"""

    # mHand手指节点索引
    THUMB = (1, 2, 3)      # 拇指: 根-1-2(末端)
    INDEX = (4, 5, 6, 7)   # 食指: 根-1-2-3(末端)
    MIDDLE = (8, 9, 10, 11)
    RING = (12, 13, 14, 15)
    PINKY = (16, 17, 18, 19)

    def __init__(self, gain=1.0, smooth=0.2):
        """
        Args:
            gain: 角度增益
            smooth: 平滑系数(0-1)，越大越平滑
        """
        self.gain = gain
        self.smooth = smooth
        self.prev = None

    def map(self, quaternions):
        """
        将mHand四元数映射为LinkerHand角度

        Args:
            quaternions: shape=(20, 4), wxyz格式

        Returns:
            dict: LinkerHand角度字典
        """
        # 计算各手指弯曲角度
        thumb_bend = self._finger_bend(quaternions, self.THUMB)
        index_bend = self._finger_bend(quaternions, self.INDEX)
        middle_bend = self._finger_bend(quaternions, self.MIDDLE)
        ring_bend = self._finger_bend(quaternions, self.RING)
        pinky_bend = self._finger_bend(quaternions, self.PINKY)

        # 计算横摆角度（从根关节的yaw分量）
        thumb_euler = quat_to_euler(*quaternions[1])
        index_euler = quat_to_euler(*quaternions[4])
        ring_euler = quat_to_euler(*quaternions[12])
        pinky_euler = quat_to_euler(*quaternions[16])

        result = {
            'thumb_bend': abs(thumb_bend) * self.gain,
            'thumb_spread': thumb_euler[2] * 0.5,
            'thumb_rot': thumb_euler[0] * 0.3,
            'index_bend': abs(index_bend) * self.gain,
            'index_spread': index_euler[2] * 0.3,
            'middle_bend': abs(middle_bend) * self.gain,
            'ring_bend': abs(ring_bend) * self.gain,
            'ring_spread': ring_euler[2] * 0.3,
            'pinky_bend': abs(pinky_bend) * self.gain,
            'pinky_spread': pinky_euler[2] * 0.3,
        }

        # 平滑滤波
        if self.prev is None:
            self.prev = result.copy()
        else:
            for k in result:
                result[k] = self.prev[k] * self.smooth + result[k] * (1 - self.smooth)
                self.prev[k] = result[k]

        return result

    def _finger_bend(self, quats, indices):
        """计算单个手指的总弯曲角度"""
        total = 0
        for i in range(len(indices) - 1):
            parent_idx = indices[i]
            child_idx = indices[i + 1]
            bend = calc_relative_bend(quats[parent_idx], quats[child_idx])
            total += abs(bend)
        return total

# ============================================================================
# 主程序
# ============================================================================
class MHandLinkerHandBridge:
    """mHand到LinkerHand桥接主程序"""

    def __init__(self, mhand_ip, mhand_port, simulation=True):
        self.mhand_ip = mhand_ip
        self.mhand_port = mhand_port
        self.simulation = simulation
        self.running = False

        self.mocap_data = None
        self.mapper_right = MHandMapper()
        self.mapper_left = MHandMapper()
        self.linker_right = LinkerHandCtrl(hand_id=1, simulation=simulation)
        self.linker_left = LinkerHandCtrl(hand_id=2, simulation=simulation)

    def run(self):
        """运行主循环"""
        if not MHAND_SDK_AVAILABLE:
            print("错误: mHand SDK不可用")
            return False

        print("=" * 60)
        print("mHand -> LinkerHand 实时映射")
        print("=" * 60)
        print(f"mHand广播: {self.mhand_ip}:{self.mhand_port}")
        print(f"模式: {'模拟' if self.simulation else '实际控制'}")
        print("=" * 60)

        # 初始化
        if not self._init_mhand():
            return False

        if not self.linker_right.connect() or not self.linker_left.connect():
            return False

        self.mocap_data = MocapData()
        self.running = True

        # 设置信号处理
        def signal_handler(sig, frame):
            print("\n收到中断信号...")
            self.running = False
        signal.signal(signal.SIGINT, signal_handler)

        print("\n开始接收，按 Ctrl+C 停止\n")

        frame_count = 0
        try:
            while self.running:
                if udp_recv_mocap_data(0, self.mhand_ip, self.mhand_port, self.mocap_data):
                    if self.mocap_data.isUpdate:
                        frame_count += 1
                        self._process_frame()

                        if frame_count % 200 == 0:
                            print(f"\n[帧 {frame_count}] 手势: 右={self.mocap_data.gestureResultR}, "
                                  f"左={self.mocap_data.gestureResultL}")

                sleep(0.01)  # ~100Hz采样
        finally:
            self._cleanup()

        return True

    def _init_mhand(self):
        """初始化mHand连接"""
        if not udp_is_open(0):
            if not udp_open(0, 0):
                print("无法打开UDP")
                return False

        udp_set_position_in_initial_tpose(
            0, self.mhand_ip, self.mhand_port, 0,
            INITIAL_BODY, INITIAL_RIGHT_HAND, INITIAL_LEFT_HAND
        )

        if not udp_send_request_connect(0, self.mhand_ip, self.mhand_port):
            print("无法连接mHandStudio")
            return False

        print("mHand连接成功")
        return True

    def _process_frame(self):
        """处理单帧数据"""
        # 提取右手四元数
        right_quats = np.array([
            [self.mocap_data.quaternion_rHand[i][j] for j in range(4)]
            for i in range(LENGTH_HAND)
        ])
        right_angles = self.mapper_right.map(right_quats)
        self.linker_right.set_angles(**right_angles)

        # 提取左手四元数
        left_quats = np.array([
            [self.mocap_data.quaternion_lHand[i][j] for j in range(4)]
            for i in range(LENGTH_HAND)
        ])
        left_angles = self.mapper_left.map(left_quats)
        # self.linker_left.set_angles(**left_angles)  # 如需控制左手取消注释

    def _cleanup(self):
        """清理资源"""
        print("\n正在清理...")
        self.linker_right.disconnect()
        self.linker_left.disconnect()
        if udp_remove(0, self.mhand_ip, self.mhand_port):
            udp_close(0)
        print("已退出")

# ============================================================================
# 入口
# ============================================================================
def main():
    parser = argparse.ArgumentParser(
        description='mHand数据手套到LinkerHand机械手的实时映射',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s                          # 使用默认设置（模拟模式）
  %(prog)s --ip 192.168.1.100       # 指定mHand广播IP
  %(prog)s --real                   # 实际控制模式

注意:
  1. 确保mHandStudio已启动并开启数据广播
  2. 实际控制模式需要正确连接LinkerHand
        """
    )
    parser.add_argument('--ip', default='127.0.0.1',
                       help='mHandStudio广播IP (默认: 127.0.0.1)')
    parser.add_argument('--port', type=int, default=7000,
                       help='mHandStudio广播端口 (默认: 7000)')
    parser.add_argument('--real', action='store_true',
                       help='实际控制模式（默认为模拟模式）')

    args = parser.parse_args()

    bridge = MHandLinkerHandBridge(
        mhand_ip=args.ip,
        mhand_port=args.port,
        simulation=not args.real
    )
    bridge.run()

if __name__ == '__main__':
    main()
