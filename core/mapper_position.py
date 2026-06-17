"""
基于position_rHand的映射器（替代方案）

当quaternion_rHand数据不可用时，使用position_rHand计算手指弯曲
"""
import numpy as np
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.constants import MHandFingerIdx


def calc_distance(p1, p2):
    """计算两点间距离"""
    return np.sqrt(np.sum((np.array(p1) - np.array(p2)) ** 2))


class MHandPositionToL25Mapper:
    """使用position_rHand映射到LinkerHand L25"""

    def __init__(self, gain=1.0, smooth=0.3):
        self.gain = gain
        self.smooth = smooth
        self.prev_pos = None
        self.initial_distances = None  # 初始状态的关节距离

    def set_gain(self, gain):
        self.gain = gain

    def set_smooth(self, smooth):
        self.smooth = smooth

    def reset(self):
        self.prev_pos = None
        self.initial_distances = None

    def _init_distances(self, positions):
        """记录初始状态的关节距离（张开手时）"""
        distances = {}
        # 大拇指：节点1-2-3
        distances['thumb'] = [
            calc_distance(positions[1], positions[2]),
            calc_distance(positions[2], positions[3])
        ]
        # 食指：节点4-5-6-7
        distances['index'] = [
            calc_distance(positions[4], positions[5]),
            calc_distance(positions[5], positions[6]),
            calc_distance(positions[6], positions[7])
        ]
        # 中指：节点8-9-10-11
        distances['middle'] = [
            calc_distance(positions[8], positions[9]),
            calc_distance(positions[9], positions[10]),
            calc_distance(positions[10], positions[11])
        ]
        # 无名指：节点12-13-14-15
        distances['ring'] = [
            calc_distance(positions[12], positions[13]),
            calc_distance(positions[13], positions[14]),
            calc_distance(positions[14], positions[15])
        ]
        # 小拇指：节点16-17-18-19
        distances['pinky'] = [
            calc_distance(positions[16], positions[17]),
            calc_distance(positions[17], positions[18]),
            calc_distance(positions[18], positions[19])
        ]
        return distances

    def _calc_finger_curl(self, positions, finger_indices, initial_dists):
        """
        计算手指弯曲程度
        通过比较当前关节距离与初始距离，推断弯曲角度
        """
        current_dists = []
        for i in range(len(finger_indices) - 1):
            d = calc_distance(positions[finger_indices[i]], positions[finger_indices[i + 1]])
            current_dists.append(d)

        # 计算距离变化率（弯曲时关节间距离会缩短）
        curl_ratios = []
        for curr, init in zip(current_dists, initial_dists):
            if init > 0:
                ratio = (init - curr) / init  # 0=张开, 1=完全弯曲
                curl_ratios.append(max(0, min(1, ratio)))
            else:
                curl_ratios.append(0)

        return curl_ratios

    def map(self, positions):
        """
        将position_rHand映射为LinkerHand L25位置数组

        Args:
            positions: 形状(20, 3)的位置数组

        Returns:
            位置数组(0-255)，长度25
        """
        if positions is None or len(positions) < 20:
            return [128] * 25

        # 首次调用时记录初始距离
        if self.initial_distances is None:
            self.initial_distances = self._init_distances(positions)

        # 计算各手指弯曲程度
        thumb_curl = self._calc_finger_curl(
            positions, list(MHandFingerIdx.THUMB), self.initial_distances['thumb']
        )
        index_curl = self._calc_finger_curl(
            positions, list(MHandFingerIdx.INDEX), self.initial_distances['index']
        )
        middle_curl = self._calc_finger_curl(
            positions, list(MHandFingerIdx.MIDDLE), self.initial_distances['middle']
        )
        ring_curl = self._calc_finger_curl(
            positions, list(MHandFingerIdx.RING), self.initial_distances['ring']
        )
        pinky_curl = self._calc_finger_curl(
            positions, list(MHandFingerIdx.PINKY), self.initial_distances['pinky']
        )

        # 构建L25位置数组
        pos = [128] * 25

        # 0-4: 根部弯曲（curl_ratios[0]代表根部关节）
        pos[0] = int(255 * (1 - thumb_curl[0] * self.gain))
        pos[1] = int(255 * (1 - index_curl[0] * self.gain))
        pos[2] = int(255 * (1 - middle_curl[0] * self.gain))
        pos[3] = int(255 * (1 - ring_curl[0] * self.gain))
        pos[4] = int(255 * (1 - pinky_curl[0] * self.gain))

        # 5-9: 侧摆（暂时保持居中）
        pos[5:10] = [128] * 5

        # 10: 大拇指横滚
        pos[10] = 128

        # 11-14: 预留
        pos[11:15] = [128] * 4

        # 15-19: 中部弯曲
        pos[15] = int(255 * (1 - thumb_curl[1] * self.gain)) if len(thumb_curl) > 1 else 128
        pos[16] = int(255 * (1 - index_curl[1] * self.gain)) if len(index_curl) > 1 else 128
        pos[17] = int(255 * (1 - middle_curl[1] * self.gain)) if len(middle_curl) > 1 else 128
        pos[18] = int(255 * (1 - ring_curl[1] * self.gain)) if len(ring_curl) > 1 else 128
        pos[19] = int(255 * (1 - pinky_curl[1] * self.gain)) if len(pinky_curl) > 1 else 128

        # 20-24: 指尖弯曲
        pos[20] = pos[15]  # 大拇指只有2段
        pos[21] = int(255 * (1 - index_curl[2] * self.gain)) if len(index_curl) > 2 else 128
        pos[22] = int(255 * (1 - middle_curl[2] * self.gain)) if len(middle_curl) > 2 else 128
        pos[23] = int(255 * (1 - ring_curl[2] * self.gain)) if len(ring_curl) > 2 else 128
        pos[24] = int(255 * (1 - pinky_curl[2] * self.gain)) if len(pinky_curl) > 2 else 128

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
