"""
手套标定工具

引导用户完成张开和握紧状态的标定，生成个性化的映射参数
"""
import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                'DataRead_Python_Windows_SDK',
                                'DataRead_Python_mHandPro_Demo'))

from vdmocapsdk_dataread import *
from vdmocapsdk_nodelist import *
from core.mapper import MHandToL25Mapper
from config.constants import MHAND_DEFAULT_IP, MHAND_DEFAULT_PORT


def wait_for_stable_data(idx, ip, port, hand_type='left', duration=1.0):
    """等待并采集稳定的手套数据"""
    mocap_data = MocapData()
    samples = []
    start_time = time.time()

    print(f"  采集中", end='', flush=True)

    while time.time() - start_time < duration:
        if udp_recv_mocap_data(idx, ip, port, mocap_data):
            if mocap_data.isUpdate:
                quats = mocap_data.quaternion_lHand if hand_type == 'left' else mocap_data.quaternion_rHand
                if quats and len(quats) >= 20:
                    samples.append(quats)
        print(".", end='', flush=True)
        time.sleep(0.05)

    print(" 完成")
    return samples[-1] if samples else None


def main():
    print("=" * 60)
    print("mHand手套标定工具")
    print("=" * 60)
    print()

    # 连接参数
    ip = input(f"手套IP地址 (默认: {MHAND_DEFAULT_IP}): ").strip() or MHAND_DEFAULT_IP
    port_str = input(f"端口 (默认: {MHAND_DEFAULT_PORT}): ").strip()
    port = int(port_str) if port_str else MHAND_DEFAULT_PORT
    hand_type = input("手套类型 (left/right, 默认: left): ").strip() or 'left'

    print()
    print(f"连接到 {ip}:{port} ({hand_type} hand)...")

    # 初始化连接
    idx = 0
    body = [[0,0,1.022],[0.074,0,1.002],[0.097,0,0.593],[0.104,0,0.111],[0.114,0.159,0.005],
            [-0.074,0,1.002],[-0.097,0.001,0.593],[-0.104,0,0.111],[-0.114,0.158,0.004],
            [0,0.033,1.123],[0,0.03,1.246],[0,0.014,1.362],[0,-0.048,1.475],[0,-0.048,1.549],
            [0,-0.016,1.682],[0.071,-0.061,1.526],[0.178,-0.061,1.526],[0.421,-0.061,1.526],
            [0.682,-0.061,1.526],[-0.071,-0.061,1.526],[-0.178,-0.061,1.526],[-0.421,-0.061,1.526],
            [-0.682,-0.061,1.526]]
    rhand = [[0.682,-0.061,1.526],[0.71,-0.024,1.526],[0.728,-0.008,1.526],[0.755,0.013,1.526],
             [0.707,-0.05,1.526],[0.761,-0.024,1.525],[0.812,-0.023,1.525],[0.837,-0.022,1.525],
             [0.709,-0.058,1.526],[0.764,-0.046,1.528],[0.816,-0.046,1.528],[0.845,-0.046,1.528],
             [0.709,-0.064,1.526],[0.761,-0.069,1.527],[0.812,-0.069,1.527],[0.835,-0.069,1.527],
             [0.708,-0.072,1.526],[0.755,-0.089,1.522],[0.791,-0.089,1.522],[0.81,-0.089,1.522]]
    lhand = [[-0.682,-0.061,1.526],[-0.71,-0.024,1.526],[-0.728,-0.008,1.526],[-0.755,0.013,1.526],
             [-0.707,-0.05,1.526],[-0.761,-0.024,1.525],[-0.812,-0.023,1.525],[-0.837,-0.022,1.525],
             [-0.709,-0.058,1.526],[-0.764,-0.046,1.528],[-0.816,-0.046,1.528],[-0.845,-0.046,1.528],
             [-0.709,-0.064,1.526],[-0.761,-0.069,1.527],[-0.812,-0.069,1.527],[-0.835,-0.069,1.527],
             [-0.708,-0.072,1.526],[-0.755,-0.089,1.522],[-0.791,-0.089,1.522],[-0.81,-0.089,1.522]]

    udp_open(idx, 0)
    udp_set_position_in_initial_tpose(idx, ip, port, 0, body, rhand, lhand)
    udp_send_request_connect(idx, ip, port)

    time.sleep(1)

    # 创建映射器
    mapper = MHandToL25Mapper()

    print()
    print("=" * 60)
    print("步骤 1: 标定张开状态")
    print("=" * 60)
    print("请将手套完全张开，五指尽量伸直分开")
    input("准备好后按回车键开始采集...")

    open_data = wait_for_stable_data(idx, ip, port, hand_type, duration=1.5)
    if open_data:
        mapper.calibrate_open(open_data)
    else:
        print("错误: 未能采集到有效数据")
        udp_remove(idx, ip, port)
        udp_close(idx)
        return

    print()
    print("=" * 60)
    print("步骤 2: 标定握紧状态")
    print("=" * 60)
    print("请将手套完全握拳，五指尽量用力握紧")
    input("准备好后按回车键开始采集...")

    closed_data = wait_for_stable_data(idx, ip, port, hand_type, duration=1.5)
    if closed_data:
        mapper.calibrate_closed(closed_data)
    else:
        print("错误: 未能采集到有效数据")
        udp_remove(idx, ip, port)
        udp_close(idx)
        return

    print()
    print("=" * 60)
    print("标定完成！")
    print("=" * 60)
    print()
    print("测试映射效果...")
    print("请尝试张开和握紧手套，观察映射值变化")
    print("(按 Ctrl+C 退出)")
    print()

    try:
        mocap_data = MocapData()
        while True:
            if udp_recv_mocap_data(idx, ip, port, mocap_data):
                if mocap_data.isUpdate:
                    quats = mocap_data.quaternion_lHand if hand_type == 'left' else mocap_data.quaternion_rHand
                    pos = mapper.map(quats)

                    print(f"\r根部位置 (0=张开, 255=握紧): "
                          f"拇指:{pos[0]:3d} 食指:{pos[1]:3d} 中指:{pos[2]:3d} "
                          f"无名指:{pos[3]:3d} 小指:{pos[4]:3d}  ", end='', flush=True)

            time.sleep(0.016)

    except KeyboardInterrupt:
        print("\n\n退出标定工具")

    finally:
        udp_remove(idx, ip, port)
        udp_close(idx)


if __name__ == '__main__':
    main()
