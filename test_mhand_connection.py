#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mHand连接诊断脚本
"""
import sys
import os
sys.path.insert(0, 'd:/robot/mhand/mHandStudio/mHandStudio/PluginsAndDocumentation/DataRead_Python_Windows_SDK/DataRead_Python_mHandPro_Demo')

from vdmocapsdk_dataread import *
from vdmocapsdk_nodelist import *
from time import sleep, time

idx = 0
ip = '192.168.1.123'
port = 7000

print("=" * 60)
print("mHand连接诊断")
print("=" * 60)

# 1. 打开UDP
print("\n[1/4] 打开UDP端口...")
if udp_open(idx, 0):
    print("  [OK] UDP端口打开成功")
else:
    print("  [FAIL] UDP端口打开失败")
    sys.exit(1)

# 2. 发送连接请求
print("\n[2/4] 发送连接请求到 {}:{}...".format(ip, port))
if udp_send_request_connect(idx, ip, port):
    print("  [OK] 连接请求已发送")
else:
    print("  [FAIL] 连接请求发送失败")
    udp_close(idx)
    sys.exit(1)

# 3. 尝试接收数据
print("\n[3/4] 等待接收数据（最多5秒）...")
mocap = MocapData()
start = time()
received_count = 0
update_count = 0

while time() - start < 5.0:
    if udp_recv_mocap_data(idx, ip, port, mocap):
        received_count += 1
        if mocap.isUpdate:
            update_count += 1
            if update_count == 1:
                print(f"  [OK] 收到第一帧数据！")
                print(f"    - 帧号: {mocap.frameIndex}")
                print(f"    - 频率: {mocap.frequency} Hz")

                # 检查四元数数据
                q1 = mocap.quaternion_rHand[1]
                print(f"    - 右手关节[1]四元数: ({q1[0]:.3f}, {q1[1]:.3f}, {q1[2]:.3f}, {q1[3]:.3f})")

                if q1[0] == 1.0 and q1[1] == 0.0 and q1[2] == 0.0 and q1[3] == 0.0:
                    print("    [WARN] 警告：四元数是单位四元数，可能没有真实数据")
                else:
                    print("    [OK] 四元数有变化，数据正常")

            if update_count >= 10:
                break
    sleep(0.016)

print(f"\n  接收统计:")
print(f"    - 总接收次数: {received_count}")
print(f"    - 更新帧数: {update_count}")

# 4. 诊断结果
print("\n[4/4] 诊断结果:")
if update_count == 0:
    print("  [FAIL] 没有收到任何数据帧")
    print("\n  可能原因:")
    print("    1. mHandStudio的广播IP/端口设置不正确")
    print("    2. mHandStudio没有真正开始广播（需要点击'开始'按钮）")
    print("    3. 手套设备没有连接到mHandStudio")
    print("    4. 防火墙阻止了UDP通信")
    print("\n  解决方法:")
    print("    - 检查mHandStudio界面，确认:")
    print("      * 手套设备状态是否为绿色/已连接")
    print("      * 广播设置中IP是否为 192.168.1.119")
    print("      * 广播设置中端口是否为 7000")
    print("      * 是否点击了'开始广播'或'开始录制'按钮")
elif update_count < 10:
    print(f"  [WARN] 只收到 {update_count} 帧数据，数据流不稳定")
else:
    print(f"  [OK] 成功接收 {update_count} 帧数据，连接正常！")

# 清理
udp_remove(idx, ip, port)
udp_close(idx)

print("\n" + "=" * 60)
