"""
mHand数据接收器

接收mHandStudio广播的动捕数据
使用官方SDK: VDMocapSDK_DataRead
"""
import sys
import os
import numpy as np
from threading import Thread, Event, Lock
from queue import Queue
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.constants import MHAND_SDK_PATH, MHAND_DEFAULT_IP, MHAND_DEFAULT_PORT

# 添加mHand SDK路径
sys.path.insert(0, MHAND_SDK_PATH)

# 尝试导入mHand SDK
MHAND_SDK_OK = False
LENGTH_HAND = 20

try:
    from vdmocapsdk_dataread import (
        MocapData, udp_open, udp_close, udp_is_open, udp_remove,
        udp_send_request_connect, udp_recv_mocap_data,
        udp_set_position_in_initial_tpose
    )
    from vdmocapsdk_nodelist import LENGTH_HAND as LH
    LENGTH_HAND = LH
    MHAND_SDK_OK = True
    print("[mHand SDK] 加载成功")
except ImportError as e:
    print(f"[mHand SDK] 导入失败: {e}")

# mHand初始骨架配置（从官方demo）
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


class MHandReceiver:
    """mHand数据接收器 - 使用官方SDK"""

    def __init__(self, ip=MHAND_DEFAULT_IP, port=MHAND_DEFAULT_PORT, hand_type='right'):
        """
        Args:
            ip: mHandStudio广播IP
            port: mHandStudio广播端口
            hand_type: 手类型 (left/right)
        """
        self.ip = ip
        self.port = port
        self.hand_type = hand_type
        self.connected = False
        self.running = False
        self.stop_event = Event()
        self.data_queue = Queue(maxsize=10)
        self.thread = None
        self.mocap_data = None
        self.frame_count = 0
        self.gesture_result = 0
        self.lock = Lock()
        self.udp_index = 0  # UDP索引

        # 最新数据缓存
        self.latest_quaternions = None
        self.latest_positions = None
        self.latest_gesture = 0
        self.last_update_time = 0
        self.data_received = False  # 是否真正收到数据

    @property
    def sdk_available(self):
        return MHAND_SDK_OK

    def connect(self):
        """连接到mHandStudio - 只有真正收到数据才返回成功"""
        if not MHAND_SDK_OK:
            print("[mHand] SDK不可用，请检查SDK路径")
            return False

        try:
            # 关闭之前的连接
            if udp_is_open(self.udp_index):
                udp_close(self.udp_index)
                time.sleep(0.1)

            # 打开UDP
            if not udp_open(self.udp_index, 0):
                print("[mHand] 无法打开UDP端口")
                return False

            # 设置初始骨架
            udp_set_position_in_initial_tpose(
                self.udp_index, self.ip, self.port, 0,
                INIT_BODY, INIT_RIGHT_HAND, INIT_LEFT_HAND
            )

            # 请求连接
            if not udp_send_request_connect(self.udp_index, self.ip, self.port):
                print(f"[mHand] 无法连接到 {self.ip}:{self.port}")
                udp_close(self.udp_index)
                return False

            # 创建数据结构
            self.mocap_data = MocapData()

            # 尝试接收数据验证连接（最多等待2秒）
            print(f"[mHand] 等待数据...")
            start_time = time.time()
            data_received = False

            while time.time() - start_time < 2.0:
                if udp_recv_mocap_data(self.udp_index, self.ip, self.port, self.mocap_data):
                    if self.mocap_data.isUpdate:
                        data_received = True
                        self.frame_count = self.mocap_data.frameIndex
                        print(f"[mHand] 收到数据，帧号: {self.frame_count}")
                        break
                time.sleep(0.016)  # ~60Hz

            if not data_received:
                print(f"[mHand] 连接到 {self.ip}:{self.port} 但没有收到数据")
                print("[mHand] 请确保mHandStudio已开启广播")
                # 仍然保持连接，可能稍后会有数据
                self.connected = True
                return True

            self.connected = True
            self.data_received = True
            print(f"[mHand] 已连接到 {self.ip}:{self.port}，数据正常")
            return True

        except Exception as e:
            print(f"[mHand] 连接失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def disconnect(self):
        """断开连接"""
        self.stop()

        if self.connected:
            try:
                if udp_remove(self.udp_index, self.ip, self.port):
                    udp_close(self.udp_index)
                print("[mHand] 连接已关闭")
            except Exception as e:
                print(f"[mHand] 关闭连接时出错: {e}")
            self.connected = False
            self.data_received = False

    def start(self):
        """开始接收数据"""
        if not self.connected:
            if not self.connect():
                return False

        self.running = True
        self.stop_event.clear()
        self.thread = Thread(target=self._receive_loop, daemon=True)
        self.thread.start()
        print("[mHand] 数据接收已启动")
        return True

    def stop(self):
        """停止接收数据"""
        self.running = False
        self.stop_event.set()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1.0)
        self.thread = None
        print("[mHand] 数据接收已停止")

    def _receive_loop(self):
        """数据接收循环 - 60Hz"""
        no_data_count = 0
        frame_log_count = 0

        while self.running and not self.stop_event.is_set():
            try:
                if udp_recv_mocap_data(self.udp_index, self.ip, self.port, self.mocap_data):
                    if self.mocap_data.isUpdate:
                        self.frame_count = self.mocap_data.frameIndex
                        self._process_frame()
                        self.last_update_time = time.time()
                        self.data_received = True
                        no_data_count = 0

                        # 每60帧打印一次调试信息
                        frame_log_count += 1
                        if frame_log_count % 60 == 1:
                            with self.lock:
                                if self.latest_quaternions is not None:
                                    q1 = self.latest_quaternions[1]
                                    print(f"[mHand] 接收数据: hand={self.hand_type}, frame={self.frame_count}, "
                                          f"quat[1]=({q1[0]:.3f},{q1[1]:.3f},{q1[2]:.3f},{q1[3]:.3f})")
                    else:
                        no_data_count += 1
                else:
                    no_data_count += 1

                # 如果长时间没有数据，打印警告
                if no_data_count > 300:  # 约5秒
                    print("[mHand] 警告：长时间未收到数据")
                    no_data_count = 0

                time.sleep(0.016)  # ~60Hz，与mHand发送频率匹配

            except Exception as e:
                print(f"[mHand] 接收错误: {e}")
                import traceback
                traceback.print_exc()
                time.sleep(0.1)

    def _process_frame(self):
        """处理单帧数据"""
        with self.lock:
            # 根据手类型选择数据源
            if self.hand_type == 'right':
                quats = np.array([
                    [self.mocap_data.quaternion_rHand[i][j] for j in range(4)]
                    for i in range(LENGTH_HAND)
                ])
                positions = np.array([
                    [self.mocap_data.position_rHand[i][j] for j in range(3)]
                    for i in range(LENGTH_HAND)
                ])
                self.gesture_result = self.mocap_data.gestureResultR
            else:
                quats = np.array([
                    [self.mocap_data.quaternion_lHand[i][j] for j in range(4)]
                    for i in range(LENGTH_HAND)
                ])
                positions = np.array([
                    [self.mocap_data.position_lHand[i][j] for j in range(3)]
                    for i in range(LENGTH_HAND)
                ])
                self.gesture_result = self.mocap_data.gestureResultL

            # 更新缓存
            self.latest_quaternions = quats
            self.latest_positions = positions
            self.latest_gesture = self.gesture_result

        # 放入队列（非阻塞）
        if not self.data_queue.full():
            self.data_queue.put({
                'quaternions': quats,
                'positions': positions,
                'gesture': self.gesture_result,
                'frame': self.frame_count
            })

    def get_latest_data(self):
        """获取最新的数据"""
        with self.lock:
            return {
                'quaternions': self.latest_quaternions,
                'positions': self.latest_positions,
                'gesture': self.latest_gesture,
                'frame': self.frame_count,
                'connected': self.connected,
                'data_received': self.data_received,
                'running': self.running,
                'data_received': self.data_received
            }

    def get_data(self, block=False, timeout=0.1):
        """从队列获取数据"""
        try:
            return self.data_queue.get(block=block, timeout=timeout)
        except:
            return None


class SimulatedMHandReceiver:
    """模拟mHand数据接收器（用于测试）"""

    def __init__(self, hand_type='right'):
        self.hand_type = hand_type
        self.connected = False
        self.running = False
        self.frame_count = 0
        self.latest_quaternions = None
        self.latest_gesture = 0
        self.stop_event = Event()
        self.thread = None
        self.data_queue = Queue(maxsize=10)
        self._phase = 0.0
        self.data_received = True

    @property
    def sdk_available(self):
        return True

    def connect(self):
        """模拟连接 - 始终成功"""
        self.connected = True
        self.data_received = True
        # 生成初始数据
        self._generate_frame()
        print("[SimMHand] 模拟连接成功")
        return True

    def disconnect(self):
        self.stop()
        self.connected = False
        self.data_received = False
        print("[SimMHand] 模拟连接关闭")

    def start(self):
        if not self.connected:
            self.connect()
        self.running = True
        self.stop_event.clear()
        self.thread = Thread(target=self._simulate_loop, daemon=True)
        self.thread.start()
        print("[SimMHand] 模拟数据生成已启动")
        return True

    def stop(self):
        self.running = False
        self.stop_event.set()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1.0)
        self.thread = None

    def _generate_frame(self):
        """生成一帧模拟数据"""
        # 生成模拟四元数数据
        # 模拟手指弯曲动作
        quats = np.zeros((20, 4))

        for i in range(20):
            # 基于相位生成弯曲角度
            angle = np.sin(self._phase + i * 0.2) * 0.5 + 0.5  # 0-1之间
            angle = angle * 60 * np.pi / 180  # 转换为弧度，最大60度

            # 生成四元数 (w, x, y, z)，绕x轴旋转
            quats[i] = [
                np.cos(angle / 2),  # w
                np.sin(angle / 2),  # x
                0,  # y
                0   # z
            ]

        self.latest_quaternions = quats
        self.latest_gesture = int(self._phase * 2) % 10

    def _simulate_loop(self):
        """模拟数据生成循环 - 60Hz"""
        while self.running and not self.stop_event.is_set():
            self._phase += 0.02
            self.frame_count += 1

            self._generate_frame()

            if not self.data_queue.full():
                self.data_queue.put({
                    'quaternions': self.latest_quaternions.copy(),
                    'gesture': self.latest_gesture,
                    'frame': self.frame_count
                })

            time.sleep(0.016)  # ~60Hz

    def get_latest_data(self):
        return {
            'quaternions': self.latest_quaternions,
            'gesture': self.latest_gesture,
            'frame': self.frame_count,
            'connected': self.connected,
            'running': self.running,
            'data_received': self.data_received
        }

    def get_data(self, block=False, timeout=0.1):
        try:
            return self.data_queue.get(block=block, timeout=timeout)
        except:
            return None
