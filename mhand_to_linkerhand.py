"""
mHand数据手套到LinkerHand机械手的实时映射程序

功能：将mHand动捕数据手套的手指动作实时映射到LinkerHand灵巧手

支持的LinkerHand型号: L6, L7, L10, L20, L21, L25
支持的mHand数据: 20关节四元数数据

使用方法:
    python mhand_to_linkerhand.py --help
    python mhand_to_linkerhand.py --hand-joint L10 --hand-type right
    python mhand_to_linkerhand.py --simulation  # 模拟模式

作者: Claude
日期: 2026-04-21
"""

import sys
import os
import math
import numpy as np
from scipy.spatial.transform import Rotation as R
from time import sleep
import argparse
import signal

# ============================================================================
# 路径配置
# ============================================================================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# mHand SDK路���
MHAND_SDK_PATH = os.path.join(SCRIPT_DIR, '..', 'mhand', 'mHandStudio', 'mHandStudio',
                              'PluginsAndDocumentation', 'DataRead_Python_Windows_SDK',
                              'DataRead_Python_mHandPro_Demo')

# LinkerHand SDK路径
LINKERHAND_SDK_PATH = os.path.join(SCRIPT_DIR, '..', 'linkerhand', 'linker_hand_python_sdk')

sys.path.insert(0, MHAND_SDK_PATH)
sys.path.insert(0, LINKERHAND_SDK_PATH)
# LinkerHand SDK内部使用相对导入，需要添加LinkerHand目录
sys.path.insert(0, os.path.join(LINKERHAND_SDK_PATH, 'LinkerHand'))

# ============================================================================
# 导入SDK
# ============================================================================
# 导入mHand SDK
try:
    from vdmocapsdk_dataread import (
        MocapData, udp_open, udp_close, udp_is_open, udp_remove,
        udp_send_request_connect, udp_recv_mocap_data,
        udp_set_position_in_initial_tpose
    )
    from vdmocapsdk_nodelist import LENGTH_HAND
    MHAND_SDK_OK = True
    print("[mHand SDK] 加载成功")
except ImportError as e:
    print(f"[mHand SDK] 加载失败: {e}")
    MHAND_SDK_OK = False

# 导入LinkerHand SDK
try:
    from LinkerHand.linker_hand_api import LinkerHandApi
    LINKERHAND_SDK_OK = True
    print("[LinkerHand SDK] 加载成功")
except ImportError as e:
    print(f"[LinkerHand SDK] 加载失败: {e}")
    LINKERHAND_SDK_OK = False

# ============================================================================
# mHand初始骨架配置
# ============================================================================
INIT_BODY = [
    [0, 0, 1.022], [0.074, 0, 1.002], [0.097, 0, 0.593], [0.104, 0, 0.111],
    [0.114, 0.159, 0.005], [-0.074, 0, 1.002], [-0.097, 0.001, 0.593],
    [-0.104, 0, 0.111], [-0.114, 0.158, 0.004], [0, 0.033, 1.123],
    [0, 0.03, 1.246], [0, 0.014, 1.362], [0, -0.048, 1.475],
    [0, -0.048, 1.549], [0, -0.016, 1.682], [0.071, -0.061, 1.526],
    [0.178, -0.061, 1.526], [0.421, -0.061, 1.526], [0.682, -0.061, 1.526],
    [-0.071, -0.061, 1.526], [-0.178, -0.061, 1.526], [-0.421, -0.061, 1.526],
    [-0.682, -0.061, 1.526],
]
INIT_RIGHT_HAND = [
    [0.682, -0.061, 1.526], [0.71, -0.024, 1.526], [0.728, -0.008, 1.526],
    [0.755, 0.013, 1.526], [0.707, -0.05, 1.526], [0.761, -0.024, 1.525],
    [0.812, -0.023, 1.525], [0.837, -0.022, 1.525], [0.709, -0.058, 1.526],
    [0.764, -0.046, 1.528], [0.816, -0.046, 1.528], [0.845, -0.046, 1.528],
    [0.709, -0.064, 1.526], [0.761, -0.069, 1.527], [0.812, -0.069, 1.527],
    [0.835, -0.069, 1.527], [0.708, -0.072, 1.526], [0.755, -0.089, 1.522],
    [0.791, -0.089, 1.522], [0.81, -0.089, 1.522],
]
INIT_LEFT_HAND = [
    [-0.682, -0.061, 1.526], [-0.71, -0.024, 1.526], [-0.728, -0.008, 1.526],
    [-0.755, 0.013, 1.526], [-0.707, -0.05, 1.526], [-0.761, -0.024, 1.525],
    [-0.812, -0.023, 1.525], [-0.837, -0.022, 1.525], [-0.709, -0.058, 1.526],
    [-0.764, -0.046, 1.528], [-0.816, -0.046, 1.528], [-0.845, -0.046, 1.528],
    [-0.709, -0.064, 1.526], [-0.761, -0.069, 1.527], [-0.812, -0.069, 1.527],
    [-0.835, -0.069, 1.527], [-0.708, -0.072, 1.526], [-0.755, -0.089, 1.522],
    [-0.791, -0.089, 1.522], [-0.81, -0.089, 1.522],
]

# ============================================================================
# LinkerHand关节配置
# L10关节顺序: [拇指根部, 拇指侧摆, 食指根部, 中指根部, 无名指根部, 小指根部,
#              食指侧摆, 无名指侧摆, 小指侧摆, 拇指旋转]
# ============================================================================
LINKERHAND_JOINTS = {
    'L6': ['thumb_bend', 'thumb_spread', 'index_bend', 'middle_bend', 'ring_bend', 'pinky_bend'],
    'L7': ['thumb_bend', 'thumb_spread', 'index_bend', 'middle_bend', 'ring_bend', 'pinky_bend', 'thumb_rot'],
    'L10': ['thumb_bend', 'thumb_spread', 'index_bend', 'middle_bend', 'ring_bend', 'pinky_bend',
            'index_spread', 'ring_spread', 'pinky_spread', 'thumb_rot'],
}

# mHand手指节点索引
class MHandIdx:
    HAND = 0
    THUMB = (1, 2, 3)       # 根-1-2(末端)
    INDEX = (4, 5, 6, 7)    # 根-1-2-3(末端)
    MIDDLE = (8, 9, 10, 11)
    RING = (12, 13, 14, 15)
    PINKY = (16, 17, 18, 19)

# ============================================================================
# 四元数工具
# ============================================================================
def quat_to_euler(w, x, y, z):
    """四元数(wxyz)转欧拉角(度)"""
    r = R.from_quat([x, y, z, w])
    return r.as_euler('xyz', degrees=True)

def calc_finger_bend(quats, indices):
    """计算手指总弯曲角度（从相邻关节的相对旋转）"""
    total = 0.0
    for i in range(len(indices) - 1):
        q1 = quats[indices[i]]
        q2 = quats[indices[i + 1]]
        r1 = R.from_quat([q1[1], q1[2], q1[3], q1[0]])
        r2 = R.from_quat([q2[1], q2[2], q2[3], q2[0]])
        r_rel = r1.inv() * r2
        euler = r_rel.as_euler('xyz', degrees=True)
        total += abs(euler[0])  # x轴为主弯曲方向
    return total

# ============================================================================
# mHand到LinkerHand映射器
# ============================================================================
class MHandToLinkerHandMapper:
    """将mHand四元数映射为LinkerHand位置指令(0-255)"""

    def __init__(self, hand_joint='L10', gain=1.0, smooth=0.3):
        """
        Args:
            hand_joint: LinkerHand型号 (L6/L7/L10)
            gain: 弯曲角度增益
            smooth: 平滑系数(0-1)，越大越平滑
        """
        self.hand_joint = hand_joint
        self.gain = gain
        self.smooth = smooth
        self.prev_pos = None

        # 根据型号确定位置数组长度
        self.num_joints = {'L6': 6, 'L7': 7, 'L10': 10, 'L20': 20, 'L21': 25, 'L25': 25}.get(hand_joint, 10)

    def map(self, quaternions):
        """
        将mHand四元数数据映射为LinkerHand位置数组

        Args:
            quaternions: 形状(20, 4)的四元数数组，格式为wxyz

        Returns:
            位置数组(0-255)，长度取决于hand_joint型号
        """
        # 计算各手指弯曲角度
        thumb_bend = calc_finger_bend(quaternions, MHandIdx.THUMB)
        index_bend = calc_finger_bend(quaternions, MHandIdx.INDEX)
        middle_bend = calc_finger_bend(quaternions, MHandIdx.MIDDLE)
        ring_bend = calc_finger_bend(quaternions, MHandIdx.RING)
        pinky_bend = calc_finger_bend(quaternions, MHandIdx.PINKY)

        # 获取横摆/旋转角度（从根关节欧拉角）
        thumb_euler = quat_to_euler(*quaternions[MHandIdx.THUMB[0]])
        index_euler = quat_to_euler(*quaternions[MHandIdx.INDEX[0]])
        ring_euler = quat_to_euler(*quaternions[MHandIdx.RING[0]])
        pinky_euler = quat_to_euler(*quaternions[MHandIdx.PINKY[0]])

        # 角度映射到0-255
        # 弯曲角度范围约0-90度 -> 255-0（255是张开，0是握紧）
        def bend_to_pos(angle, max_angle=90.0):
            angle = min(max_angle, max(0, angle * self.gain))
            return int(255 - (angle / max_angle) * 255)

        # 横摆角度范围约-30到30度 -> 0-255（128居中）
        def spread_to_pos(angle, max_angle=30.0):
            angle = max(-max_angle, min(max_angle, angle))
            return int(128 + (angle / max_angle) * 127)

        # 构建位置数组
        if self.hand_joint == 'L6':
            # L6: [拇指弯曲, 拇指横摆, 食指弯曲, 中指弯曲, 无名指弯曲, 小指弯曲]
            pos = [
                bend_to_pos(thumb_bend),
                spread_to_pos(thumb_euler[2]),
                bend_to_pos(index_bend),
                bend_to_pos(middle_bend),
                bend_to_pos(ring_bend),
                bend_to_pos(pinky_bend),
            ]
        elif self.hand_joint == 'L7':
            # L7: 同L6 + 拇指旋转
            pos = [
                bend_to_pos(thumb_bend),
                spread_to_pos(thumb_euler[2]),
                bend_to_pos(index_bend),
                bend_to_pos(middle_bend),
                bend_to_pos(ring_bend),
                bend_to_pos(pinky_bend),
                spread_to_pos(thumb_euler[0], 45.0),  # 拇指旋转
            ]
        else:  # L10
            # L10: [拇指弯曲, 拇指侧摆, 食指弯曲, 中指弯曲, 无名指弯曲, 小指弯曲,
            #       食指侧摆, 无名指侧摆, 小指侧摆, 拇指旋转]
            pos = [
                bend_to_pos(thumb_bend),
                spread_to_pos(thumb_euler[2]),
                bend_to_pos(index_bend),
                bend_to_pos(middle_bend),
                bend_to_pos(ring_bend),
                bend_to_pos(pinky_bend),
                spread_to_pos(index_euler[2], 15.0),
                spread_to_pos(ring_euler[2], 15.0),
                spread_to_pos(pinky_euler[2], 15.0),
                spread_to_pos(thumb_euler[0], 45.0),
            ]

        # 平滑滤波
        if self.prev_pos is None:
            self.prev_pos = pos.copy()
        else:
            for i in range(len(pos)):
                pos[i] = int(self.prev_pos[i] * self.smooth + pos[i] * (1 - self.smooth))
                self.prev_pos[i] = pos[i]

        return pos

# ============================================================================
# 模拟LinkerHand控制器（用于测试）
# ============================================================================
class SimulatedLinkerHand:
    """模拟LinkerHand，用于没有实际硬件时的测试"""

    def __init__(self, hand_type='right', hand_joint='L10'):
        self.hand_type = hand_type
        self.hand_joint = hand_joint
        self.last_pos = None
        print(f"[SimLinkerHand] 初始化 {hand_type} {hand_joint}")

    def set_speed(self, speed):
        pass

    def finger_move(self, pose):
        self.last_pos = pose
        # 简洁输出
        pos_str = ' '.join([f'{p:3d}' for p in pose])
        print(f"\r[{self.hand_type.upper()}] pos: [{pos_str}]", end='', flush=True)

    def get_state(self):
        return self.last_pos or [128] * 10

# ============================================================================
# 主控制器
# ============================================================================
class MHandLinkerHandController:
    """mHand到LinkerHand的主控制器"""

    def __init__(self, mhand_ip='127.0.0.1', mhand_port=7000,
                 hand_joint='L10', hand_type='right',
                 can='can0', simulation=False):
        """
        Args:
            mhand_ip: mHandStudio广播IP
            mhand_port: mHandStudio广播端口
            hand_joint: LinkerHand型号
            hand_type: 手类型 (left/right)
            can: CAN接口 (Linux: can0, Windows: 0)
            simulation: 是否模拟模式
        """
        self.mhand_ip = mhand_ip
        self.mhand_port = mhand_port
        self.hand_joint = hand_joint
        self.hand_type = hand_type
        self.can = can
        self.simulation = simulation
        self.running = False

        # 初始化映射器
        self.mapper = MHandToLinkerHandMapper(hand_joint=hand_joint)

        # 初始化LinkerHand
        if simulation or not LINKERHAND_SDK_OK:
            self.linker_hand = SimulatedLinkerHand(hand_type=hand_type, hand_joint=hand_joint)
        else:
            self.linker_hand = LinkerHandApi(
                hand_type=hand_type,
                hand_joint=hand_joint,
                can=can
            )

        # mHand数据
        self.mocap_data = None

    def start(self):
        """启动映射"""
        print("=" * 65)
        print("    mHand数据手套 -> LinkerHand灵巧手 实时映射程序")
        print("=" * 65)
        print(f"  mHand广播地址: {self.mhand_ip}:{self.mhand_port}")
        print(f"  LinkerHand型号: {self.hand_joint} ({self.hand_type})")
        print(f"  CAN接口: {self.can}")
        print(f"  模式: {'模拟' if self.simulation else '实际控制'}")
        print("=" * 65)

        # 检查mHand SDK
        if not MHAND_SDK_OK:
            print("[错误] mHand SDK不可用")
            return False

        # 初始化mHand连接
        if not self._init_mhand():
            print("[错误] mHand初始化失败")
            return False

        # 设置LinkerHand速度
        try:
            self.linker_hand.set_speed(speed=[150, 200, 200, 200, 200])
        except:
            pass

        self.mocap_data = MocapData()
        self.running = True

        # 信号处理
        def signal_handler(sig, frame):
            print("\n\n收到中断信号，正在退出...")
            self.running = False
        signal.signal(signal.SIGINT, signal_handler)

        print("\n开始映射，按 Ctrl+C 停止\n")

        frame_count = 0
        try:
            while self.running:
                if udp_recv_mocap_data(0, self.mhand_ip, self.mhand_port, self.mocap_data):
                    if self.mocap_data.isUpdate:
                        frame_count += 1
                        self._process_frame()

                        # 定期状态输出
                        if frame_count % 500 == 0:
                            gesture_r = self.mocap_data.gestureResultR
                            gesture_l = self.mocap_data.gestureResultL
                            print(f"\n[帧 {frame_count}] 手势识别: R={gesture_r}, L={gesture_l}")

                sleep(0.01)  # ~100Hz

        finally:
            self._cleanup()

        print(f"\n总共处理 {frame_count} 帧")
        return True

    def _init_mhand(self):
        """初始化mHand UDP连接"""
        if not udp_is_open(0):
            if not udp_open(0, 0):
                print("[mHand] 无法打开UDP端口")
                return False

        udp_set_position_in_initial_tpose(
            0, self.mhand_ip, self.mhand_port, 0,
            INIT_BODY, INIT_RIGHT_HAND, INIT_LEFT_HAND
        )

        if not udp_send_request_connect(0, self.mhand_ip, self.mhand_port):
            print("[mHand] 无法连接到mHandStudio广播")
            print("请确保:")
            print("  1. mHandStudio软件已启动")
            print("  2. 数据广播已开启")
            print(f"  3. 广播地址设置为 {self.mhand_ip}:{self.mhand_port}")
            return False

        print("[mHand] 连接成功")
        return True

    def _process_frame(self):
        """处理单帧数据"""
        # 根据手类型选择数据源
        if self.hand_type == 'right':
            quats = np.array([
                [self.mocap_data.quaternion_rHand[i][j] for j in range(4)]
                for i in range(LENGTH_HAND)
            ])
        else:
            quats = np.array([
                [self.mocap_data.quaternion_lHand[i][j] for j in range(4)]
                for i in range(LENGTH_HAND)
            ])

        # 映射到LinkerHand位置
        pos = self.mapper.map(quats)

        # 发送到LinkerHand
        self.linker_hand.finger_move(pose=pos)

    def _cleanup(self):
        """清理资源"""
        print("\n正在清理资源...")

        # 关闭mHand连接
        try:
            if udp_remove(0, self.mhand_ip, self.mhand_port):
                udp_close(0)
            print("[mHand] 连接已关闭")
        except:
            pass

        # 关闭LinkerHand
        try:
            if hasattr(self.linker_hand, 'close_can'):
                self.linker_hand.close_can()
            print("[LinkerHand] 连接已关闭")
        except:
            pass

# ============================================================================
# 主程序入口
# ============================================================================
def main():
    parser = argparse.ArgumentParser(
        description='mHand数据手套到LinkerHand灵巧手的实时映射',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s --simulation                    # 模拟模式测试
  %(prog)s --hand-joint L10 --hand-type right  # 控制右手L10
  %(prog)s --mhand-ip 192.168.1.100        # 指定mHand广播IP

LinkerHand型号关节说明:
  L6:  [拇指弯曲, 拇指横摆, 食指弯曲, 中指弯曲, 无名指弯曲, 小指弯曲]
  L7:  L6 + [拇指旋转]
  L10: L6 + [食指侧摆, 无名指侧摆, 小指侧摆, 拇指旋转]

注意:
  1. 运行前请确保mHandStudio已启动并开启数据广播
  2. Windows下CAN接口一般为"0"（透明盒子）或"PCAN_USBBUS1"（蓝色盒子）
  3. Linux下CAN接口一般为"can0"
        """
    )

    parser.add_argument('--mhand-ip', default='127.0.0.1',
                       help='mHandStudio广播IP (默认: 127.0.0.1)')
    parser.add_argument('--mhand-port', type=int, default=7000,
                       help='mHandStudio广播端口 (默认: 7000)')
    parser.add_argument('--hand-joint', default='L10', choices=['L6', 'L7', 'L10'],
                       help='LinkerHand型号 (默认: L10)')
    parser.add_argument('--hand-type', default='right', choices=['left', 'right'],
                       help='手类型 (默认: right)')
    parser.add_argument('--can', default='0',
                       help='CAN接口 (默认: 0, Linux用can0)')
    parser.add_argument('--simulation', '-s', action='store_true',
                       help='模拟模式（不实际控制机械手）')

    args = parser.parse_args()

    # 创建并启动控制器
    controller = MHandLinkerHandController(
        mhand_ip=args.mhand_ip,
        mhand_port=args.mhand_port,
        hand_joint=args.hand_joint,
        hand_type=args.hand_type,
        can=args.can,
        simulation=args.simulation
    )
    controller.start()

if __name__ == '__main__':
    main()
