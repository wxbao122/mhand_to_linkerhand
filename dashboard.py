#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mHand to LinkerHand L25 Dashboard

功能完整的可视化控制界面，包括:
- mHand数据手套连接与数据接收
- LinkerHand L25机械手控制
- PyBullet 3D机械手模型实时显示
- 实时关节位置和角度数据显示
- 手势识别结果显示
- 映射参数调节（增益、平滑）
- 数据录制与回放

使用方法:
    python dashboard.py

依赖:
    pip install PyQt5 numpy scipy pybullet

作者: Claude
日期: 2026-04-22
"""
import sys
import os

# 确保当前目录在路径中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QFont
from gui.main_window import MainWindow


def main():
    """主函数"""
    # 创建应用
    app = QApplication(sys.argv)

    # 设置默认字体 - 更大更清晰
    font = QFont('Microsoft YaHei', 11)
    font.setWeight(QFont.Normal)
    app.setFont(font)

    # 设置应用信息
    app.setApplicationName("mHand to LinkerHand Dashboard")
    app.setOrganizationName("Robot Lab")

    # 设置应用样式
    app.setStyle('Fusion')

    # 创建并显示主窗口
    window = MainWindow()
    window.show()

    # 运行应用
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
