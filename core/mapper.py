"""
mHand到LinkerHand L25的映射器

将mHand 20关节四元数数据映射为LinkerHand L25的25个位置值(0-255)
"""
import numpy as np
from scipy.spatial.transform import Rotation as R
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.constants import MHandFingerIdx, L25_CONFIG


def quat_to_euler(w, x, y, z):
    """四元数(wxyz)转欧拉角(度)"""
    rot = R.from_quat([x, y, z, w])
    return rot.as_euler('xyz', degrees=True)


def get_pitch(quat_wxyz):
    """从四元数获取俯仰角(绕x轴，度)"""
    r = R.from_quat([quat_wxyz[1], quat_wxyz[2], quat_wxyz[3], quat_wxyz[0]])
    return r.as_euler('xyz', degrees=True)[0]


def get_yaw(quat_wxyz):
    """从四元数获取偏航角(绕z轴，度)"""
    r = R.from_quat([quat_wxyz[1], quat_wxyz[2], quat_wxyz[3], quat_wxyz[0]])
    return r.as_euler('xyz', degrees=True)[2]


def calc_relative_bend(quats, parent_idx, child_idx):
    """计算子关节相对父关节的弯曲角度"""
    r1 = R.from_quat([quats[parent_idx][1], quats[parent_idx][2], quats[parent_idx][3], quats[parent_idx][0]])
    r2 = R.from_quat([quats[child_idx][1], quats[child_idx][2], quats[child_idx][3], quats[child_idx][0]])
    return (r1.inv() * r2).as_euler('xyz', degrees=True)


class MHandToL25Mapper:
    """将mHand四元数映射为LinkerHand L25位置指令(0-255)"""

    def __init__(self, gain=1.0, smooth=0.3):
        """
        Args:
            gain: 弯曲角度增益
            smooth: 平滑系数(0-1)，越大越平滑
        """
        self.gain = gain
        self.smooth = smooth
        self.prev_pos = None
        self.num_joints = 25

        # 标定数据：每个手指的[张开角度, 握紧角度]
        self.calibration = {
            'thumb': [17.0, 80.0],    # 默认值
            'index': [0.0, 80.0],
            'middle': [0.0, 80.0],
            'ring': [0.0, 80.0],
            'pinky': [0.0, 80.0]
        }
        self.is_calibrated = False

    def set_gain(self, gain):
        """设置增益"""
        self.gain = gain

    def set_smooth(self, smooth):
        """设置平滑系数"""
        self.smooth = smooth

    def reset(self):
        """重置状态"""
        self.prev_pos = None

    def calibrate_open(self, quaternions):
        """标定张开状态 - 采集手套完全张开时的角度"""
        if quaternions is None or len(quaternions) < 20:
            return False

        angles = self._extract_bend_angles(quaternions)

        self.calibration['thumb'][0] = angles['thumb']
        self.calibration['index'][0] = angles['index']
        self.calibration['middle'][0] = angles['middle']
        self.calibration['ring'][0] = angles['ring']
        self.calibration['pinky'][0] = angles['pinky']

        print(f"[标定] 张开状态已记录:")
        print(f"  拇指: {angles['thumb']:.1f}°, 食指: {angles['index']:.1f}°, 中指: {angles['middle']:.1f}°")
        print(f"  无名指: {angles['ring']:.1f}°, 小指: {angles['pinky']:.1f}°")
        return True

    def calibrate_closed(self, quaternions):
        """标定握紧状态 - 采集手套完全握拳时的角度"""
        if quaternions is None or len(quaternions) < 20:
            return False

        angles = self._extract_bend_angles(quaternions)

        self.calibration['thumb'][1] = angles['thumb']
        self.calibration['index'][1] = angles['index']
        self.calibration['middle'][1] = angles['middle']
        self.calibration['ring'][1] = angles['ring']
        self.calibration['pinky'][1] = angles['pinky']

        print(f"[标定] 握紧状态已记录:")
        print(f"  拇指: {angles['thumb']:.1f}°, 食指: {angles['index']:.1f}°, 中指: {angles['middle']:.1f}°")
        print(f"  无名指: {angles['ring']:.1f}°, 小指: {angles['pinky']:.1f}°")
        print(f"[标定] 映射范围:")

        # 验证标定数据
        valid = True
        for finger in ['thumb', 'index', 'middle', 'ring', 'pinky']:
            open_angle, closed_angle = self.calibration[finger]
            angle_range = abs(closed_angle - open_angle)
            print(f"  {finger}: {open_angle:.1f}° → {closed_angle:.1f}° (范围: {angle_range:.1f}°)")

            if angle_range < 10.0:
                print(f"  ⚠️ 警告: {finger} 角度变化太小 ({angle_range:.1f}°)，建议重新标定")
                valid = False

        if valid:
            self.is_calibrated = True
            print("[标定] 完成！")
        else:
            print("[标定] 数据异常，将使用默认参数")
            print("提示: 请确保张开时完全伸直，握紧时完全握拳")
            self.is_calibrated = False

        return valid

    def _extract_bend_angles(self, quaternions):
        """提取各手指根部的弯曲角度"""
        T = MHandFingerIdx.THUMB
        I = MHandFingerIdx.INDEX
        M = MHandFingerIdx.MIDDLE
        R_ = MHandFingerIdx.RING
        P = MHandFingerIdx.PINKY

        # 计算相对角度
        t_bend = calc_relative_bend(quaternions, 0, T[0])
        i_bend = calc_relative_bend(quaternions, 0, I[0])
        m_bend = calc_relative_bend(quaternions, 0, M[0])
        r_bend = calc_relative_bend(quaternions, 0, R_[0])
        p_bend = calc_relative_bend(quaternions, 0, P[0])

        # 调试输出
        print(f"[角度调试] 拇指: {t_bend}, 食指: {i_bend}")

        return {
            'thumb': abs(t_bend[0]),
            'index': abs(i_bend[0]),
            'middle': abs(m_bend[0]),
            'ring': abs(r_bend[0]),
            'pinky': abs(p_bend[0])
        }

    def _bend_to_pos(self, angle, max_angle=90.0, rest_angle=0.0):
        """弯曲角度映射到位置 (255=张开, 0=握紧)

        Args:
            angle: 当前弯曲角度
            max_angle: 最大弯曲角度（握紧）
            rest_angle: 自然张开时的静止角度（作为255点）
        """
        # 防止除以零
        angle_range = max_angle - rest_angle
        if abs(angle_range) < 1.0:
            return 128

        # 减去静止角度，使自然张开状态映射为255
        angle = (angle - rest_angle) * self.gain
        angle = min(angle_range, max(0, angle))
        # 反转：张开(0度)→255, 握紧(max_angle)→0
        return int(255 - (angle / angle_range) * 255)

    def _spread_to_pos(self, angle, max_angle=30.0):
        """横摆角度映射到位置 (128=居中)"""
        angle = max(-max_angle, min(max_angle, angle))
        return int(128 + (angle / max_angle) * 127)

    def map(self, quaternions):
        """
        将mHand四元数数据映射为LinkerHand L25位置数组

        mHand节点: 0=手掌, 1-3=拇指(根-1-末), 4-7=食指(根-1-2-末),
                   8-11=中指, 12-15=无名指, 16-19=小指
        L25位置: 0-4=根部弯曲, 5-9=侧摆, 10=拇指横滚,
                 11-14=预留, 15-19=中部弯曲, 20-24=指尖弯曲
        """
        if quaternions is None or len(quaternions) < 20:
            return [128] * 25

        T = MHandFingerIdx.THUMB    # (1,2,3)
        I = MHandFingerIdx.INDEX    # (4,5,6,7)
        M = MHandFingerIdx.MIDDLE   # (8,9,10,11)
        R_ = MHandFingerIdx.RING    # (12,13,14,15)
        P = MHandFingerIdx.PINKY    # (16,17,18,19)

        # 各手指根部相对手掌的弯曲和侧摆
        t_root = calc_relative_bend(quaternions, 0, T[0])
        i_root = calc_relative_bend(quaternions, 0, I[0])
        m_root = calc_relative_bend(quaternions, 0, M[0])
        r_root = calc_relative_bend(quaternions, 0, R_[0])
        p_root = calc_relative_bend(quaternions, 0, P[0])

        # 各手指中部关节弯曲（相对根部）
        t_mid = calc_relative_bend(quaternions, T[0], T[1])
        i_mid = calc_relative_bend(quaternions, I[0], I[1])
        m_mid = calc_relative_bend(quaternions, M[0], M[1])
        r_mid = calc_relative_bend(quaternions, R_[0], R_[1])
        p_mid = calc_relative_bend(quaternions, P[0], P[1])

        # 各手指指尖关节弯曲（相对中部）
        t_tip = calc_relative_bend(quaternions, T[1], T[2])
        i_tip = calc_relative_bend(quaternions, I[1], I[2])
        m_tip = calc_relative_bend(quaternions, M[1], M[2])
        r_tip = calc_relative_bend(quaternions, R_[1], R_[2])
        p_tip = calc_relative_bend(quaternions, P[1], P[2])

        pos = [128] * 25

        # 0-4: 根部弯曲 (0=张开, 255=握紧)
        # 使用标定数据或默认值
        pos[0] = self._bend_to_pos(abs(t_root[0]), self.calibration['thumb'][1], self.calibration['thumb'][0])
        pos[1] = self._bend_to_pos(abs(i_root[0]), self.calibration['index'][1], self.calibration['index'][0])
        pos[2] = self._bend_to_pos(abs(m_root[0]), self.calibration['middle'][1], self.calibration['middle'][0])
        pos[3] = self._bend_to_pos(abs(r_root[0]), self.calibration['ring'][1], self.calibration['ring'][0])
        pos[4] = self._bend_to_pos(abs(p_root[0]), self.calibration['pinky'][1], self.calibration['pinky'][0])

        # 5-9: 侧摆 (128=居中)
        pos[5] = self._spread_to_pos(t_root[2], 45.0)
        pos[6] = self._spread_to_pos(i_root[2], 20.0)
        pos[7] = self._spread_to_pos(m_root[2], 20.0)
        pos[8] = self._spread_to_pos(r_root[2], 20.0)
        pos[9] = self._spread_to_pos(p_root[2], 20.0)

        # 10: 拇指横滚
        pos[10] = self._spread_to_pos(t_root[1], 45.0)

        # 15-19: 中部弯曲
        pos[15] = self._bend_to_pos(abs(t_mid[0]), 80.0)
        pos[16] = self._bend_to_pos(abs(i_mid[0]), 80.0)
        pos[17] = self._bend_to_pos(abs(m_mid[0]), 80.0)
        pos[18] = self._bend_to_pos(abs(r_mid[0]), 80.0)
        pos[19] = self._bend_to_pos(abs(p_mid[0]), 80.0)

        # 20-24: 指尖弯曲
        pos[20] = self._bend_to_pos(abs(t_tip[0]), 80.0)
        pos[21] = self._bend_to_pos(abs(i_tip[0]), 80.0)
        pos[22] = self._bend_to_pos(abs(m_tip[0]), 80.0)
        pos[23] = self._bend_to_pos(abs(r_tip[0]), 80.0)
        pos[24] = self._bend_to_pos(abs(p_tip[0]), 80.0)

        # 平滑滤波
        if self.prev_pos is None:
            self.prev_pos = pos.copy()
        else:
            for i in range(len(pos)):
                pos[i] = int(self.prev_pos[i] * self.smooth + pos[i] * (1 - self.smooth))
                self.prev_pos[i] = pos[i]

        return pos

    def get_raw_angles(self, quaternions):
        """获取原始角度数据（用于调试显示）"""
        if quaternions is None or len(quaternions) < 20:
            return {}

        T = MHandFingerIdx.THUMB
        I = MHandFingerIdx.INDEX
        M = MHandFingerIdx.MIDDLE
        R_ = MHandFingerIdx.RING
        P = MHandFingerIdx.PINKY

        return {
            'thumb': {'bend': abs(calc_relative_bend(quaternions, 0, T[0])[0]),
                      'spread': calc_relative_bend(quaternions, 0, T[0])[2]},
            'index': {'bend': abs(calc_relative_bend(quaternions, 0, I[0])[0]),
                      'spread': calc_relative_bend(quaternions, 0, I[0])[2]},
            'middle': {'bend': abs(calc_relative_bend(quaternions, 0, M[0])[0]),
                       'spread': calc_relative_bend(quaternions, 0, M[0])[2]},
            'ring': {'bend': abs(calc_relative_bend(quaternions, 0, R_[0])[0]),
                     'spread': calc_relative_bend(quaternions, 0, R_[0])[2]},
            'pinky': {'bend': abs(calc_relative_bend(quaternions, 0, P[0])[0]),
                      'spread': calc_relative_bend(quaternions, 0, P[0])[2]},
        }
