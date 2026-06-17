import platform
import os
from ctypes import *
from collections import namedtuple
from vdmocapsdk_nodelist import LENGTH_BODY, LENGTH_HAND, BROADCAST_MAX_NUM, UPDATEID_MAX_ID
from time import sleep

if platform.system() == "Windows":
    SDK_PATH = os.path.join(os.path.dirname(os.path.realpath(__file__)),
                            'VDMocapSDK_DataRead.dll')
else:
    # 该 Demo 的 .so 文件是 Ubuntu 22.04 x64 的，如使用 Ubuntu 20.04 或 arm64 需自行更换 .so 文件 
    SDK_PATH = os.path.join(os.path.dirname(os.path.realpath(__file__)),
                            'libVDMocapSDK_DataRead.so')
DATAREAD = CDLL(SDK_PATH)

SensorState = namedtuple('SensorState', [
    'SS_NONE',
    'SS_Well',
    'SS_NoData',
    'SS_UnReady',
    'SS_BadMag',
])._make(range(5))

WorldSpace = namedtuple('WorldSpace', [
    'WS_Geo',
    'WS_Unity',
    'WS_UE4',
])(0, 1, 2)


class MocapData(Structure):
    _fields_ = [("isUpdate", c_bool), ("frameIndex", c_uint),
                ("frequency", c_int), ("nsResult", c_int),
                ("sensorState_body", c_int * LENGTH_BODY),
                ("position_body", c_float * 3 * LENGTH_BODY),
                ("quaternion_body", c_float * 4 * LENGTH_BODY),
                ("gyr_body", c_float * 3 * LENGTH_BODY),
                ("acc_body", c_float * 3 * LENGTH_BODY),
                ("velocity_body", c_float * 3 * LENGTH_BODY),
                ("sensorState_rHand", c_int * LENGTH_HAND),
                ("position_rHand", c_float * 3 * LENGTH_HAND),
                ("quaternion_rHand", c_float * 4 * LENGTH_HAND),
                ("gyr_rHand", c_float * 3 * LENGTH_HAND),
                ("acc_rHand", c_float * 3 * LENGTH_HAND),
                ("velocity_rHand", c_float * 3 * LENGTH_HAND),
                ("sensorState_lHand", c_int * LENGTH_HAND),
                ("position_lHand", c_float * 3 * LENGTH_HAND),
                ("quaternion_lHand", c_float * 4 * LENGTH_HAND),
                ("gyr_lHand", c_float * 3 * LENGTH_HAND),
                ("acc_lHand", c_float * 3 * LENGTH_HAND),
                ("velocity_lHand", c_float * 3 * LENGTH_HAND),
                ("isUseFaceBlendShapesARKit", c_bool),
                ("isUseFaceBlendShapesAudio", c_bool),
                ("faceBlendShapesARKit", c_float * 52),
                ("faceBlendShapesAudio", c_float * 26),
                ("localQuat_RightEyeball", c_float * 4),
                ("localQuat_LeftEyeball", c_float * 4),
                ("gestureResultL", c_int),
                ("gestureResultR", c_int)]

class MocapDataPlus(Structure):
    _fields_ = [("isUpdate", c_bool), ("id", c_int),
                ("frameIndex", c_int), ("frequency", c_int),
                ("time", c_long), ("nsResult", c_int),
                ("haveBody", c_bool), ("haveRHand", c_bool),
                ("haveLHand", c_bool), ("haveFace", c_bool),
                ("sensorState_body", c_int * LENGTH_BODY),
                ("position_body", c_float * 3 * LENGTH_BODY),
                ("quaternion_body", c_float * 4 * LENGTH_BODY),
                ("gyr_body", c_float * 3 * LENGTH_BODY),
                ("acc_body", c_float * 3 * LENGTH_BODY),
                ("velocity_body", c_float * 3 * LENGTH_BODY),
                ("sensorState_rHand", c_int * LENGTH_HAND),
                ("position_rHand", c_float * 3 * LENGTH_HAND),
                ("quaternion_rHand", c_float * 4 * LENGTH_HAND),
                ("gyr_rHand", c_float * 3 * LENGTH_HAND),
                ("acc_rHand", c_float * 3 * LENGTH_HAND),
                ("velocity_rHand", c_float * 3 * LENGTH_HAND),
                ("sensorState_lHand", c_int * LENGTH_HAND),
                ("position_lHand", c_float * 3 * LENGTH_HAND),
                ("quaternion_lHand", c_float * 4 * LENGTH_HAND),
                ("gyr_lHand", c_float * 3 * LENGTH_HAND),
                ("acc_lHand", c_float * 3 * LENGTH_HAND),
                ("velocity_lHand", c_float * 3 * LENGTH_HAND),
                ("isUseFaceBlendShapesARKit", c_bool),
                ("isUseFaceBlendShapesAudio", c_bool),
                ("faceBlendShapesARKit", c_float * 52),
                ("faceBlendShapesAudio", c_float * 26),
                ("localQuat_RightEyeball", c_float * 4),
                ("localQuat_LeftEyeball", c_float * 4),
                ("gestureResultL", c_int),
                ("gestureResultR", c_int),
                ("haveTracker", c_int * LENGTH_BODY),
                ("position_Tracker", c_float * 3 * LENGTH_BODY), 
                ("quat_Tracker", c_float * 4 * LENGTH_BODY),
                ("haveVRglass", c_bool), 
                ("position_VRglass", c_float * 3),
                ("quat_VRglass", c_float * 4), 
                ("haveTrackerR", c_bool),
                ("position_TrackerR", c_float * 3), 
                ("quat_TrackerR", c_float * 4),
                ("haveTrackerL", c_bool),
                ("position_TrackerL", c_float * 3), 
                ("quat_TrackerL", c_float * 4)
                ]


class Version(Structure):
    _fields_ = [("Project_Name", c_ubyte * 26),
                ("Author_Organization", c_ubyte * 128),
                ("Author_Domain", c_ubyte * 26),
                ("Author_Maintainer", c_ubyte * 26),
                ("Version", c_ubyte * 26),
                ("Version_Major", c_ubyte),
                ("Version_Minor", c_ubyte),
                ("Version_Patch", c_ubyte)]


def get_version(ver):
    DATAREAD.GetVerisonInfo(byref(ver))


# 下面五个接口为单人和多人广播共用的接口
def udp_open(index, port):
    index = c_int(index)
    DATAREAD.UdpOpen.restype = c_bool
    res = DATAREAD.UdpOpen(index, port)
    sleep(0.1)
    return bool(res)


def udp_close(index):
    sleep(0.1)
    index = c_int(index)
    DATAREAD.UdpClose(index)


def udp_is_open(index):
    index = c_int(index)
    DATAREAD.UdpIsOpen.restype = c_bool
    res = DATAREAD.UdpIsOpen(index)
    return bool(res)


def udp_remove(index, ip, port):
    index = c_int(index)
    ip = create_string_buffer(ip.encode('gbk'), 30)
    port = c_ushort(port)
    DATAREAD.UdpRemove.restype = c_bool
    res = DATAREAD.UdpRemove(index, ip, port)
    return bool(res)


def udp_send_request_connect(index, ip, port):
    index = c_int(index)
    ip = create_string_buffer(ip.encode('gbk'), 30)
    port = c_ushort(port)
    DATAREAD.UdpSendRequestConnect.restype = c_bool
    res = DATAREAD.UdpSendRequestConnect(index, ip, port)
    sleep(0.1)
    return bool(res)


# 下面三个接口为单人广播专用接口
def udp_set_position_in_initial_tpose(index, ip, port, ws, body, r_hand, l_hand):
    index = c_int(index)
    ip = create_string_buffer(ip.encode('gbk'), 30)
    port = c_ushort(port)
    ws = c_int(ws)
    type_float_array_3 = c_float * 3
    type_float_array_3_23 = type_float_array_3 * 23
    type_float_array_3_20 = type_float_array_3 * 20
    c_body = type_float_array_3_23()
    c_lhand = type_float_array_3_20()
    c_rhand = type_float_array_3_20()

    for i in range(len(body)):
        for j in range(len(body[0])):
            c_body[i][j] = c_float(body[i][j])
    for i in range(len(r_hand)):
        for j in range(len(r_hand[0])):
            c_rhand[i][j] = c_float(r_hand[i][j])
            c_lhand[i][j] = c_float(l_hand[i][j])

    DATAREAD.UdpSetPositionInInitialTpose.restype = c_bool
    res = DATAREAD.UdpSetPositionInInitialTpose(index, ip, port, ws, c_body,
                                                c_rhand, c_lhand)
    return bool(res)


def udp_get_recv_initial_tpose_position(index, ip, port, ws, body, r_hand, l_hand):
    index = c_int(index)
    ip = create_string_buffer(ip.encode('gbk'), 30)
    port = c_ushort(port)
    ws = c_int(ws)

    type_float_array_3_23 = c_float * 3 * 23
    type_float_array_3_20 = c_float * 3 * 20
    c_body = type_float_array_3_23()
    c_rhand = type_float_array_3_20()
    c_lhand = type_float_array_3_20()

    for i in range(23):
        for j in range(len(body[0])):
            c_body[i][j] = c_float(body[i][j])
    for i in range(20):
        for j in range(len(r_hand[0])):
            c_rhand[i][j] = c_float(r_hand[i][j])
            c_lhand[i][j] = c_float(l_hand[i][j])
    DATAREAD.UdpGetRecvInitialTposePosition.restype = c_bool
    res = DATAREAD.UdpGetRecvInitialTposePosition(index, ip, port, ws, c_body,
                                                  c_rhand, c_lhand)
    sleep(0.1)
    for i in range(len(body)):
        for j in range(len(body[0])):
            body[i][j] = float(body[i][j])
    for i in range(len(r_hand)):
        for j in range(len(r_hand[0])):
            r_hand[i][j] = float(c_rhand[i][j])
            l_hand[i][j] = float(c_lhand[i][j])
    return bool(res)


def udp_recv_mocap_data(index, ip, port, mocap_data):
    index = c_int(index)
    ip = create_string_buffer(ip.encode('gbk'), 30)
    port = c_ushort(port)
    DATAREAD.UdpRecvMocapData.restype = c_bool
    res = DATAREAD.UdpRecvMocapData(index, ip, port, pointer(mocap_data))
    return bool(res)


# 下面三个接口为多人广播专用接口
def udp_set_position_in_initial_tpose_plus(index, dst_ip, dst_port, model_id,
                                            world_space, initial_position_body,
                                            initial_position_r_hand,
                                            initial_position_l_hand):
    c_index = c_int(index)
    c_dst_ip = create_string_buffer(dst_ip.encode('gbk'), 30)
    c_dst_port = c_ushort(dst_port)
    c_model_id = c_int(model_id)
    c_world_space = c_int(world_space)
    type_float_array_3 = c_float * 3
    type_float_array_3_23 = type_float_array_3 * 23
    type_float_array_3_20 = type_float_array_3 * 20
    c_initial_position_body = type_float_array_3_23()
    c_initial_position_r_hand = type_float_array_3_20()
    c_initial_position_l_hand = type_float_array_3_20()

    for i in range(LENGTH_BODY):
        for j in range(3):
            c_initial_position_body[i][j] = c_float(initial_position_body[i][j])
    for i in range(LENGTH_HAND):
        for j in range(3):
            c_initial_position_r_hand[i][j] = c_float(initial_position_r_hand[i][j])
            c_initial_position_l_hand[i][j] = c_float(initial_position_l_hand[i][j])

    DATAREAD.UdpSetPositionInInitialTposePlus.restype = c_bool
    c_res = DATAREAD.UdpSetPositionInInitialTposePlus(c_index, c_dst_ip, c_dst_port,
                                                  c_model_id, c_world_space,
                                                  c_initial_position_body,
                                                  c_initial_position_r_hand,
                                                  c_initial_position_l_hand)
    return bool(c_res)


def get_broadcast_model_id(index, dst_ip, dst_port, model_id_count, model_id,
                            update_id_num, update_id):
    c_index = c_int(index)
    c_dst_ip = create_string_buffer(dst_ip.encode('gbk'), 30)
    c_dst_port = c_ushort(dst_port)

    type_int_array_10 = c_int * 10
    type_int_array_20 = c_int * 20
    c_model_id_count = c_int()
    c_model_id = type_int_array_20()
    c_update_id_num = c_int()
    c_update_id = type_int_array_10()

    DATAREAD.GetBroadcastModelId.restype = c_bool
    DATAREAD.GetBroadcastModelId.argtypes = [
        c_int, c_char_p, c_ushort, POINTER(c_int), POINTER(c_int), POINTER(c_int), POINTER(c_int)
    ]
    c_res = DATAREAD.GetBroadcastModelId(c_index, c_dst_ip, c_dst_port, byref(c_model_id_count),
                                          c_model_id, byref(c_update_id_num), c_update_id)
    model_id_count[0] = c_model_id_count.value 
    for i in range(BROADCAST_MAX_NUM):
        model_id[i] = int(c_model_id[i])
    update_id_num[0] = c_update_id_num.value
    for i in range(UPDATEID_MAX_ID):
        update_id[i] = int(c_update_id[i])

    return bool(c_res)


def udp_recv_mocap_data_plus(index, dst_ip, dst_port, model_id, mocap_data_plus):
    c_index = c_int(index)
    c_dst_ip = create_string_buffer(dst_ip.encode('gbk'), 30)
    c_dst_port = c_ushort(dst_port)
    c_model_id = c_int(model_id)
    c_mocap_data_plus = pointer(mocap_data_plus)

    DATAREAD.UdpRecvMocapDataPlus.restype = c_bool
    c_res = DATAREAD.UdpRecvMocapDataPlus(c_index, c_dst_ip, c_dst_port, c_model_id,
                                          c_mocap_data_plus)

    return bool(c_res)

