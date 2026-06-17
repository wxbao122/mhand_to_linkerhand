"""
配置常量
"""
import os
from dataclasses import dataclass, field
from typing import List, Dict, Optional

# 路径配置
SCRIPT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROBOT_DIR = os.path.dirname(SCRIPT_DIR)

# SDK路径
MHAND_SDK_PATH = os.path.join(ROBOT_DIR, 'mhand', 'mHandStudio', 'mHandStudio',
                              'PluginsAndDocumentation', 'DataRead_Python_Windows_SDK',
                              'DataRead_Python_mHandPro_Demo')
LINKERHAND_SDK_PATH = os.path.join(ROBOT_DIR, 'linkerhand', 'linker_hand_python_sdk')

# URDF路径
URDF_DIR = os.path.join(ROBOT_DIR, 'linkerhand', 'urdf', 'linkerhand-urdf', 'linkerhand-urdf')
L25_RIGHT_URDF = os.path.join(URDF_DIR, 'l25', 'right', 'linkerhand_l25_right.urdf')
L25_LEFT_URDF = os.path.join(URDF_DIR, 'l25', 'left', 'linkerhand_l25_left.urdf')

# mHand默认配置
MHAND_DEFAULT_IP = '192.168.1.123'
MHAND_DEFAULT_PORT = 7000
MHAND_DEFAULT_HAND_TYPE = 'left'  # 使用左手手套

# LinkerHand默认配置
LINKERHAND_DEFAULT_CAN = 'can1'  # CANBridge接口名
LINKERHAND_DEFAULT_HAND_TYPE = 'right'
LINKERHAND_DEFAULT_HAND_JOINT = 'L25'

# L25关节配置
@dataclass
class L25JointConfig:
    joint_names: List[str] = field(default_factory=lambda: [
        "大拇指根部", "食指根部", "中指根部", "无名指根部", "小拇指根部",
        "大拇指侧摆", "食指侧摆", "中指侧摆", "无名指侧摆", "小拇指侧摆",
        "大拇指横滚", "预留", "预留", "预留", "预留",
        "大拇指中部", "食指中部", "中指中部", "无名指中部", "小拇指中部",
        "大拇指指尖", "食指指尖", "中指指尖", "无名指指尖", "小拇指指尖"
    ])
    joint_names_en: List[str] = field(default_factory=lambda: [
        "thumb_root", "index_root", "middle_root", "ring_root", "pinky_root",
        "thumb_spread", "index_spread", "middle_spread", "ring_spread", "pinky_spread",
        "thumb_roll", "reserved1", "reserved2", "reserved3", "reserved4",
        "thumb_mid", "index_mid", "middle_mid", "ring_mid", "pinky_mid",
        "thumb_tip", "index_tip", "middle_tip", "ring_tip", "pinky_tip"
    ])
    num_joints: int = 25
    init_pos: List[int] = field(default_factory=lambda: [255] * 25)

    # URDF关节名称映射 (position index -> URDF joint name)
    urdf_joint_map: Dict[int, str] = field(default_factory=lambda: {
        0: "thumb_cmc_pitch",      # 大拇指根部
        1: "index_mcp_pitch",      # 食指根部
        2: "middle_mcp_pitch",     # 中指根部
        3: "ring_mcp_pitch",       # 无名指根部
        4: "pinky_mcp_pitch",      # 小拇指根部
        5: "thumb_cmc_yaw",        # 大拇指侧摆
        6: "index_mcp_roll",       # 食指侧摆
        7: "middle_mcp_roll",      # 中指侧摆
        8: "ring_mcp_roll",        # 无名指侧摆
        9: "pinky_mcp_roll",       # 小拇指侧摆
        10: "thumb_cmc_roll",      # 大拇指横滚
        15: "thumb_mcp",           # 大拇指中部
        16: "index_pip",           # 食指中部
        17: "middle_pip",          # 中指中部
        18: "ring_pip",            # 无名指中部
        19: "pinky_pip",           # 小拇指中部
        20: "thumb_ip",            # 大拇指指尖
        21: "index_dip",           # 食指指尖
        22: "middle_dip",          # 中指指尖
        23: "ring_dip",            # 无名指指尖
        24: "pinky_dip",           # 小拇指指尖
    })

L25_CONFIG = L25JointConfig()

# 预设动作
PRESET_ACTIONS = {
    "张开": [255] * 25,
    "握拳": [0, 0, 0, 0, 0, 128, 128, 128, 128, 128, 128, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    "点赞": [255, 0, 0, 0, 0, 100, 128, 128, 128, 128, 128, 0, 0, 0, 0, 255, 0, 0, 0, 0, 255, 0, 0, 0, 0],
    "OK": [100, 100, 255, 255, 255, 150, 128, 128, 128, 128, 128, 0, 0, 0, 0, 100, 100, 255, 255, 255, 100, 100, 255, 255, 255],
    "壹": [0, 255, 0, 0, 0, 100, 128, 128, 128, 128, 128, 0, 0, 0, 0, 0, 255, 0, 0, 0, 0, 255, 0, 0, 0],
    "贰": [0, 255, 255, 0, 0, 100, 128, 128, 128, 128, 128, 0, 0, 0, 0, 0, 255, 255, 0, 0, 0, 255, 255, 0, 0],
    "叁": [0, 255, 255, 255, 0, 100, 128, 128, 128, 128, 128, 0, 0, 0, 0, 0, 255, 255, 255, 0, 0, 255, 255, 255, 0],
    "肆": [0, 255, 255, 255, 255, 100, 128, 128, 128, 128, 128, 0, 0, 0, 0, 0, 255, 255, 255, 255, 0, 255, 255, 255, 255],
}

# mHand手指节点索引
class MHandFingerIdx:
    HAND = 0
    THUMB = (1, 2, 3)       # 根-1-2(末端)
    INDEX = (4, 5, 6, 7)    # 根-1-2-3(末端)
    MIDDLE = (8, 9, 10, 11)
    RING = (12, 13, 14, 15)
    PINKY = (16, 17, 18, 19)

# GUI样式
GUI_STYLESHEET = """
QWidget {
    font-family: 'Microsoft YaHei', 'SimHei', sans-serif;
    font-size: 13px;
}
QMainWindow {
    background-color: #F5F5F5;
}
QGroupBox {
    border: 2px solid #E0E0E0;
    border-radius: 8px;
    margin-top: 12px;
    padding: 15px 10px 10px 10px;
    background-color: white;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 15px;
    padding: 0 8px;
    color: #1890FF;
    font-weight: bold;
    font-size: 14px;
}
QLabel {
    font-size: 13px;
    color: #333333;
}
QSlider::groove:horizontal {
    border: 1px solid #CCCCCC;
    height: 8px;
    border-radius: 4px;
    background: #E8E8E8;
}
QSlider::handle:horizontal {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1890FF, stop:1 #0E6FD9);
    border: 2px solid #40A9FF;
    width: 18px;
    margin: -6px 0;
    border-radius: 9px;
}
QSlider::sub-page:horizontal {
    background: #1890FF;
    border-radius: 4px;
}
QPushButton {
    background-color: #FAFAFA;
    border: 1px solid #D9D9D9;
    border-radius: 6px;
    padding: 8px 16px;
    min-width: 70px;
    font-size: 13px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #FFFFFF;
    border-color: #40A9FF;
    color: #1890FF;
}
QPushButton:pressed {
    background-color: #E6F7FF;
}
QPushButton#StartBtn {
    background-color: #52C41A;
    color: white;
    border-color: #389E0D;
    font-size: 14px;
    font-weight: bold;
}
QPushButton#StartBtn:hover {
    background-color: #73D13D;
}
QPushButton#StartBtn:disabled {
    background-color: #A0D911;
    color: #FFFFFF;
}
QPushButton#StopBtn {
    background-color: #FF4D4F;
    color: white;
    border-color: #CF1322;
    font-size: 14px;
    font-weight: bold;
}
QPushButton#StopBtn:hover {
    background-color: #FF7875;
}
QPushButton#StopBtn:disabled {
    background-color: #FFCCC7;
    color: #FFFFFF;
}
QPushButton#ConnectBtn {
    background-color: #1890FF;
    color: white;
    border-color: #096DD9;
    font-weight: bold;
}
QPushButton#ConnectBtn:hover {
    background-color: #40A9FF;
}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    border: 1px solid #D9D9D9;
    border-radius: 4px;
    padding: 6px 10px;
    background-color: white;
    font-size: 13px;
}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
    border-color: #40A9FF;
    outline: none;
}
QComboBox::drop-down {
    border: none;
    width: 25px;
}
QComboBox::down-arrow {
    width: 12px;
    height: 12px;
}
QCheckBox {
    font-size: 13px;
    spacing: 8px;
}
QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 2px solid #D9D9D9;
}
QCheckBox::indicator:checked {
    background-color: #1890FF;
    border-color: #1890FF;
}
QTextEdit {
    border: 1px solid #E0E0E0;
    border-radius: 6px;
    background-color: #FAFAFA;
    font-family: 'Consolas', 'Monaco', monospace;
    font-size: 12px;
    padding: 8px;
}
QLabel#StatusConnected {
    background-color: #F6FFED;
    color: #52C41A;
    padding: 8px 12px;
    border-radius: 6px;
    border: 1px solid #B7EB8F;
    font-weight: bold;
    font-size: 13px;
}
QLabel#StatusDisconnected {
    background-color: #FFF2F0;
    color: #FF4D4F;
    padding: 8px 12px;
    border-radius: 6px;
    border: 1px solid #FFCCC7;
    font-weight: bold;
    font-size: 13px;
}
QLabel#StatusWarning {
    background-color: #FFFBE6;
    color: #FAAD14;
    padding: 8px 12px;
    border-radius: 6px;
    border: 1px solid #FFE58F;
    font-weight: bold;
    font-size: 13px;
}
QSplitter::handle {
    background-color: #E0E0E0;
    width: 2px;
}
QSplitter::handle:hover {
    background-color: #1890FF;
}
"""
