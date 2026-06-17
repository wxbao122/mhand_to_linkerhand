"""
基于原始传感器数据的映射器

当quaternion_rHand不可用时，使用gyr_rHand和acc_rHand原始传感器数据
"""
import numpy as np
import sys
import os
from scipy.spatial.transform import Rotation

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.constants import MHandFingerIdx


class MHandSensorToL25Mapper:
    """使用原始传感器数据映射到LinkerHand L25"""

    def __init__(self, gain=1.0, smooth=0.3):
        self.gain = gain
        self.smooth = smooth
        self.prev_pos = None
        self.prev_angles = None

    def set_gain(self, gain):
        self.gain = gain

    def set_smooth(self, smooth):
        self.smooth = smooth

    def reset(self):
        self.prev_pos = None
        self.prev_angles = None

    def _acc_to_tilt_angle(self, acc):
        """
        从加速度计数据计算倾斜角度
        acc: [ax, ay, az] 加速度向量
        返回: 倾斜角度（弧度），范围0-π/2
        """
        acc = np.array(acc)
        norm = np.linalg.norm(acc)
        if norm < 0.01:  # 避免除零
            return 0.0

        # 归一化
        acc = acc / norm

        # 计算与重力方向(0,0,-1)的夹角
        # 假设静止时加速度计读数为重力加速度
        gravity = np.array([0, 0, -1])
        cos_angle = np.dot(acc, gravity)
        cos_angle = np.clip(cos_angle, -1.0, 1.0)
        angle = np.arccos(cos_angle)

        return angle

    def map(self, gyr_data, acc_data):
        """
        将原始传感器数据映射为LinkerHand L25位置数组

        Args:
            gyr_data: 形状(20, 3)的陀螺仪数据
            acc_data: 形状(20, 3)的加速度计数据

        Returns:
            位置数组(0-255)，长度25
        """
        if gyr_data is None or acc_data is None:
            return [128] * 25

        # 计算各手指关节的弯曲角度
        angles = []

        # 大拇指：节点1,2,3
        for idx in [1, 2, 3]:
            angle = self._acc_to_tilt_angle(acc_data[idx])
            angles.append(angle)

        # 食指：节点4,5,6,7
        for idx in [4, 5, 6, 7]:
            angle = self._acc_to_tilt_angle(acc_data[idx])
            angles.append(angle)

        # 中指：节点8,9,10,11
        for idx in [8, 9, 10, 11]:
            angle = self._acc_to_tilt_angle(acc_data[idx])
            angles.append(angle)

        # 无名指：节点12,13,14,15
        for idx in [12, 13, 14, 15]:
            angle = self._acc_to_tilt_angle(acc_data[idx])
            angles.append(angle)

        # 小拇指：节点16,17,18,19
        for idx in [16, 17, 18, 19]:
            angle = self._acc_to_tilt_angle(acc_data[idx])
            angles.append(angle)

        angles = np.array(angles)

        # 平滑滤波
        if self.prev_angles is None:
            self.prev_angles = angles.copy()
        else:
            angles = self.prev_angles * self.smooth + angles * (1 - self.smooth)
            self.prev_angles = angles.copy()

        # 构建L25位置数组
        pos = [128] * 25

        # 映射到L25格式
        # 0-4: 根部弯曲
        pos[0] = int(255 * (1 - angles[0] / np.pi * self.gain))  # 大拇指根
        pos[1] = int(255 * (1 - angles[3] / np.pi * self.gain))  # 食指根
        pos[2] = int(255 * (1 - angles[7] / np.pi * self.gain))  # 中指根
        pos[3] = int(255 * (1 - angles[11] / np.pi * self.gain))  # 无名指根
        pos[4] = int(255 * (1 - angles[15] / np.pi * self.gain))  # 小拇指根

        # 5-9: 侧摆（暂时保持居中）
        pos[5:10] = [128] * 5

        # 10: 大拇指横滚
        pos[10] = 128

        # 11-14: 预留
        pos[11:15] = [128] * 4

        # 15-19: 中部弯曲
        pos[15] = int(255 * (1 - angles[1] / np.pi * self.gain))  # 大拇指中
        pos[16] = int(255 * (1 - angles[4] / np.pi * self.gain))  # 食指中
        pos[17] = int(255 * (1 - angles[8] / np.pi * self.gain))  # 中指中
        pos[18] = int(255 * (1 - angles[12] / np.pi * self.gain))  # 无名指中
        pos[19] = int(255 * (1 - angles[16] / np.pi * self.gain))  # 小拇指中

        # 20-24: 指尖弯曲
        pos[20] = int(255 * (1 - angles[2] / np.pi * self.gain))  # 大拇指尖
        pos[21] = int(255 * (1 - angles[6] / np.pi * self.gain))  # 食指尖
        pos[22] = int(255 * (1 - angles[10] / np.pi * self.gain))  # 中指尖
        pos[23] = int(255 * (1 - angles[14] / np.pi * self.gain))  # 无名指尖
        pos[24] = int(255 * (1 - angles[18] / np.pi * self.gain))  # 小拇指尖

        # 限制范围
        pos = [max(0, min(255, p)) for p in pos]

        # 平滑滤波
        if self.prev_pos is None:
            self.prev_pos = pos.copy()
        else:
            for i in range(len(pos)):
                pos[i] = int(self.prev_pos[i] * self.smooth + pos[i] * (1 - self.smooth))
                self.prev_pos[i] = pos[i]

        return pos

    def get_raw_angles(self, gyr_data, acc_data):
        """获取原始角度数据（用于显示）"""
        if gyr_data is None or acc_data is None:
            return {}

        angles = {}
        finger_names = ['thumb', 'index', 'middle', 'ring', 'pinky']
        finger_indices = [
            [1, 2, 3],
            [4, 5, 6, 7],
            [8, 9, 10, 11],
            [12, 13, 14, 15],
            [16, 17, 18, 19]
        ]

        for name, indices in zip(finger_names, finger_indices):
            angles[name] = []
            for idx in indices:
                angle = self._acc_to_tilt_angle(acc_data[idx])
                angles[name].append(np.degrees(angle))

        return angles
