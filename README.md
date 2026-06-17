# mHand数据手套到LinkerHand机械手映射程序

将mHand动捕数据手套的手指动作实时映射到LinkerHand灵心巧手机械手上。

## 项目结构

```
mhand_to_linkerhand/
├── dashboard.py                       # 可视化Dashboard入口
├── mhand_to_linkerhand.py            # 命令行版映射程序
├── gui/                               # GUI组件
│   ├── main_window.py                # 主窗口
│   ├── pybullet_widget.py            # PyBullet 3D渲染组件
│   ├── control_panel.py              # 控制面板（含手动滑块控制）
│   └── data_panel.py                 # 数据显示面板
├── core/                              # 核心模块
│   ├── mapper.py                     # mHand到L25映射器
│   ├── mhand_receiver.py             # mHand数据接收
│   └── data_recorder.py              # 数据录制回放
├── config/
│   └── constants.py                  # 配置常量
├── recordings/                        # 录制数据目录
├── environment.yml                    # Conda环境配置
├── requirements.txt                   # 依赖列表
└── README.md                          # 本文件
```

## 环境安装

### 方式1：使用安装脚本（推荐，Windows）

```bash
cd mhand_to_linkerhand
install.bat
```

### 方式2：手动创建Conda环境

```bash
# 1. 创建环境
conda create -n mhand_linkerhand python=3.10 -y

# 2. 激活环境
conda activate mhand_linkerhand

# 3. 安装conda包
conda install pyqt=5.15 numpy scipy pyyaml -y

# 4. 安装pip包
pip install python-can python-can-candle pyserial minimalmodbus pymodbus
```

### 方式3：使用environment.yml

```bash
conda env create -f environment.yml
conda activate mhand_linkerhand
```

### PyBullet安装（3D可视化）

PyBullet需要C++编译器，有两种安装方式：

**方式A：尝试预编译包**
```bash
pip install pybullet --prefer-binary
```

**方式B：安装Visual C++ Build Tools后编译**
1. 下载 [Visual C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/)
2. 安装时勾选 "C++ build tools" 和 "Windows 10/11 SDK"
3. 重新运行：`pip install pybullet`

**注意**：如果PyBullet安装失败，Dashboard仍可运行，会显示简化的2D手指示意图。

## 可视化Dashboard

全新的可视化界面，支持两种控制模式：

### 模式1：手套映射模式
- 连接mHand数据手套
- 实时将手套动作映射到机械手
- 3D模型实时显示手指运动
- 可调节增益和平滑参数

### 模式2：手动控制模式
- 通过滑块直接控制各关节位置
- 支持预设动作一键执行（张开、握拳、OK、点赞、壹贰叁肆）
- 无需连接手套即可测试机械手

### 启动Dashboard

```bash
conda activate mhand_linkerhand
python dashboard.py
```

### 使用步骤

1. **连接设备**
   - 配置mHand IP和端口
   - 配置LinkerHand CAN接口（Windows一般为"0"）
   - 可勾选"模拟模式"进行无硬件测试

2. **手套映射模式**
   - 点击mHand"连接"按钮
   - 点击"开始映射"按钮
   - 调节增益/平滑参数优化效果

3. **手动控制模式**
   - 停止映射后使用滑块控制
   - 或直接使用预设动作按钮

4. **录制/回放**
   - 映射运行时点击"开始录制"
   - 录制文件保存在recordings目录
   - 选择文件后点击"播放"回放

## 硬件要求

1. **mHand数据手套**
   - 已安装mHandStudio软件
   - 已开启数据广播功能

2. **LinkerHand灵心巧手机械手**
   - Python SDK: https://github.com/linker-bot/linker_hand_python_sdk
   - 正确连接CAN总线

## 使用方法

### 1. 配置mHandStudio广播

1. 打开mHandStudio软件
2. 进入设置，找到"数据广播"选项
3. 开启UDP广播，记录广播IP和端口（默认7000）

### 2. 运行映射程序

#### 模拟模式（测试用）

```bash
# 使用默认设置
python mhand_linkerhand_realtime.py

# 指定mHand广播地址
python mhand_linkerhand_realtime.py --ip 192.168.1.100 --port 7000
```

#### 实际控制模式

```bash
# 实际控制LinkerHand
python mhand_linkerhand_realtime.py --real
```

### 3. 命令行参数

```
--ip        mHandStudio广播IP地址 (默认: 127.0.0.1)
--port      mHandStudio广播端口 (默认: 7000)
--real      启用实际控制模式（默认为模拟模式）
```

## 数据映射原理

### mHand数据结构

mHand手套提供每只手20个关节的四元数数据：

| 索引 | 关节名称 | 说明 |
|------|----------|------|
| 0 | Hand | 手掌（手腕） |
| 1-3 | Thumb | 大拇指（根-1-2末端） |
| 4-7 | Index | 食指（根-1-2-3末端） |
| 8-11 | Middle | 中指 |
| 12-15 | Ring | 无名指 |
| 16-19 | Pinky | 小指 |

### LinkerHand关节

LinkerHand机械手的关节结构（HumanHandParam）：

| 关节 | 名称 | 范围 | 说明 |
|------|------|------|------|
| Joint1 | thumb_bend | 0-90° | 拇指弯曲 |
| Joint2 | thumb_spread | -30~30° | 拇指横摆 |
| Joint3 | index_bend | 0-90° | 食指弯曲 |
| Joint4 | middle_bend | 0-90° | 中指弯曲 |
| Joint5 | ring_bend | 0-90° | 无名指弯曲 |
| Joint6 | pinky_bend | 0-90° | 小指弯曲 |
| Joint7 | index_spread | -15~15° | 食指横摆 |
| Joint8 | ring_spread | -15~15° | 无名指横摆 |
| Joint9 | pinky_spread | -15~15° | 小指横摆 |
| Joint1_rot | thumb_rot | -45~45° | 拇指旋转 |

### 映射算法

1. **弯曲角度计算**
   - 从四元数计算相邻关节间的相对旋转
   - 累加各关节弯曲角度得到手指总弯曲

2. **横摆角度计算**
   - 从根关节四元数提取yaw分量
   - 缩放后映射到横摆关节

3. **平滑滤波**
   - 使用低通滤波减少抖动
   - 可调节smooth参数控制平滑程度

## 配置修改

### 修改mHand连接参数

编辑 `mhand_linkerhand_realtime.py`:

```python
# 在main()函数的argparse默认值中修改
parser.add_argument('--ip', default='你的IP地址', ...)
parser.add_argument('--port', type=int, default=你的端口, ...)
```

### 修改LinkerHand连接

编辑 `LinkerHandCtrl` 类:

```python
class LinkerHandCtrl:
    def __init__(self, can_interface='can0', hand_id=1, simulation=True):
        # 修改CAN接口和设备ID
        ...
```

### 调节映射参数

```python
# 创建映射器时调节
self.mapper = MHandMapper(
    gain=1.0,    # 角度增益，增大使动作更明显
    smooth=0.2   # 平滑系数，增大使动作更平滑但延迟增加
)
```

## 故障排除

### 无法连接mHandStudio

1. 确认mHandStudio已启动
2. 确认广播功能已开启
3. 检查防火墙是否阻止UDP通信
4. 确认IP地址和端口正确

### 机械手不响应

1. 检查CAN总线连接
2. 确认设备ID正确
3. 检查LinkerHand SDK是否正确安装

### 动作延迟或抖动

1. 增大smooth参数减少抖动
2. 减小UPDATE_RATE降低CPU负担
3. 检查网络延迟

## 扩展开发

### 集成实际LinkerHand SDK

1. 下载SDK:
   ```bash
   git clone https://github.com/linker-bot/linker_hand_python_sdk
   cd linker_hand_python_sdk
   pip install -e .
   ```

2. 修改 `LinkerHandCtrl.connect()` 和 `set_angles()` 方法
3. 将 `LINKERHAND_SDK_AVAILABLE` 设为 `True`

### 添加手势识别触发

mHand提供手势识别结果（gestureResultL/R），可用于触发特定动作：

```python
if self.mocap_data.gestureResultR == 16:  # 握拳
    # 执行特定动作
    pass
```

## 许可证

MIT License
