"""
CANBridge API客户端

通过CANBridge的HTTP API发送CAN消息到LinkerHand
"""
import requests
import time
import base64
from typing import List, Optional


class CANBridgeClient:
    """CANBridge API客��端"""

    def __init__(self, host='127.0.0.1', port=5260, interface='can1', hand_id=0x27):
        self.base_url = f"http://{host}:{port}"
        self.interface = interface
        self.hand_id = hand_id  # 0x27=right, 0x28=left
        self.session = requests.Session()
        self.connected = False

    def connect(self) -> bool:
        """检查CANBridge是否可用"""
        try:
            resp = self.session.get(f"{self.base_url}/api/health", timeout=2)
            if resp.status_code == 200:
                self.connected = True
                print(f"[CANBridge] 已连接到 {self.base_url}")
                return True
        except requests.exceptions.RequestException as e:
            print(f"[CANBridge] 连接失败: {e}")
        return False

    def get_interfaces(self) -> List[str]:
        """获取可用的CAN接口列表"""
        try:
            resp = self.session.get(f"{self.base_url}/api/interfaces", timeout=2)
            if resp.status_code == 200:
                return resp.json()
        except:
            pass
        return []

    def send_can_message(self, can_id: int, data: List[int]) -> bool:
        """发送CAN消息

        Args:
            can_id: CAN消息ID (如0x27右手, 0x28左手)
            data: 数据字节列表 (会被Base64编码)
        """
        try:
            # 将数据转换为bytes然后Base64编码
            data_bytes = bytes(data)
            data_b64 = base64.b64encode(data_bytes).decode('ascii')

            payload = {
                "interface": self.interface,
                "id": can_id,
                "data": data_b64,
                "length": len(data)
            }
            resp = self.session.post(
                f"{self.base_url}/api/can",
                json=payload,
                timeout=1
            )
            if resp.status_code == 200:
                return True
            else:
                print(f"[CANBridge] 发送失败: {resp.status_code} {resp.text}")
                return False
        except requests.exceptions.RequestException as e:
            print(f"[CANBridge] 发送失败: {e}")
            return False

    def close(self):
        """关闭连接"""
        self.session.close()
        self.connected = False


class LinkerHandCANBridge:
    """通过CANBridge控制LinkerHand L25"""

    # L25帧属性定义
    ROOT1_POS = 0x03   # 根部1 [0,1,2,3,4]
    YAW_POS = 0x02     # 侧摆 [5,6,7,8,9]
    ROLL_POS = 0x01    # 横滚 [10,11,12,13,14] (只用10)
    ROOT2_POS = 0x04   # 根部2 [15,16,17,18,19]
    TIP_POS = 0x06     # 指尖 [20,21,22,23,24]

    ROOT1_SPEED = 0x0B
    YAW_SPEED = 0x0A
    ROOT2_SPEED = 0x0C
    TIP_SPEED = 0x0E

    def __init__(self, hand_type='right', host='127.0.0.1', port=5260, interface='can1'):
        self.hand_type = hand_type
        self.hand_id = 0x27 if hand_type == 'right' else 0x28
        self.client = CANBridgeClient(host, port, interface, self.hand_id)
        self.last_pos = None

    def connect(self) -> bool:
        """连接CANBridge"""
        return self.client.connect()

    def set_speed(self, speed: List[int]):
        """设置速度 [thumb, index, middle, ring, pinky]"""
        if len(speed) < 5:
            speed = speed + [200] * (5 - len(speed))

        # 发送速度命令
        self.client.send_can_message(self.hand_id, [self.ROOT1_SPEED] + speed[:5])
        time.sleep(0.002)
        self.client.send_can_message(self.hand_id, [self.YAW_SPEED] + speed[:5])
        time.sleep(0.002)
        self.client.send_can_message(self.hand_id, [self.ROOT2_SPEED] + speed[:5])
        time.sleep(0.002)
        self.client.send_can_message(self.hand_id, [self.TIP_SPEED] + speed[:5])

    def finger_move(self, pose: List[int]):
        """
        发送关节位置
        pose: 25个位置值 (0-255)
            [0-4]: 根部1 (thumb, index, middle, ring, pinky)
            [5-9]: 侧摆
            [10-14]: 横滚 (只用10)
            [15-19]: 根部2
            [20-24]: 指尖
        """
        if len(pose) < 25:
            pose = pose + [128] * (25 - len(pose))

        self.last_pos = pose

        # 发送各组关节位置
        # ROOT1: 位置 0-4
        self.client.send_can_message(self.hand_id,
            [self.ROOT1_POS, pose[0], pose[1], pose[2], pose[3], pose[4]])
        time.sleep(0.002)

        # YAW: 位置 5-9
        self.client.send_can_message(self.hand_id,
            [self.YAW_POS, pose[5], pose[6], pose[7], pose[8], pose[9]])
        time.sleep(0.002)

        # ROLL: 位置 10 (只有大拇指有横滚)
        self.client.send_can_message(self.hand_id,
            [self.ROLL_POS, pose[10], 0, 0, 0, 0])
        time.sleep(0.002)

        # ROOT2: 位置 15-19
        self.client.send_can_message(self.hand_id,
            [self.ROOT2_POS, pose[15], pose[16], pose[17], pose[18], pose[19]])
        time.sleep(0.002)

        # TIP: 位置 20-24
        self.client.send_can_message(self.hand_id,
            [self.TIP_POS, pose[20], pose[21], pose[22], pose[23], pose[24]])

    def get_state(self) -> Optional[List[int]]:
        """获取当前位置"""
        return self.last_pos

    def close_can(self):
        """关闭连接"""
        self.client.close()


def test_canbridge():
    """测试CANBridge连接"""
    print("测试CANBridge连接...")

    hand = LinkerHandCANBridge(hand_type='left', interface='can1')
    if hand.connect():
        print("连接成功!")

        # 获取接口列表
        interfaces = hand.client.get_interfaces()
        print(f"可用接口: {interfaces}")

        # 测试发送命令
        print("发送张开命令...")
        hand.finger_move([255] * 25)
        time.sleep(1)

        print("发送握拳命令...")
        hand.finger_move([0] * 25)
        time.sleep(1)

        hand.close_can()
    else:
        print("连接失败!")


if __name__ == '__main__':
    test_canbridge()
