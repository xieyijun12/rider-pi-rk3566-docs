# 亚博 Rider-PI 软件工程详细方案

## 目录
1. [核心问题：无 RK3566 SDK 如何写工程代码？](#1-核心问题)
2. [HAL 硬件解耦设计](#2-hal-硬件解耦设计)
3. [各外设双平台差异对照](#3-各外设双平台差异对照)
4. [平台检测与工厂注入](#4-平台检测与工厂注入)
5. [Mock 先行开发策略](#5-mock-先行开发策略)
6. [开发阶段详细拆解](#6-开发阶段详细拆解)
7. [目录结构 & 依赖管理](#7-目录结构--依赖管理)
8. [服务间通信流程](#8-服务间通信流程)

---

## 1. 核心问题

### Q: 没有 RK3566 SDK 源码，能写工程代码吗？

**答：分三层来做，只有第三层需要实际硬件/SDK。**

```
┌──────────────────────────────────────────────────────────────┐
│  服务层 (src/robot/, src/vision/, src/ai/, ...)              │
│  → 完全独立于硬件，可立即编写                                  │
│  → 依赖：hl.MqttBus + hl.config + spec/hal_interfaces.py    │
├──────────────────────────────────────────────────────────────┤
│  HAL 接口层 (spec/hal_interfaces.py)                          │
│  → 已编写完成，纯 ABC，零硬件依赖                              │
├──────────────────────────────────────────────────────────────┤
│  HAL 实现层 (src/hal/{rpi,rk3566,mock}/)                      │
│  ├── mock/  ✅ 可立即编写，模拟所有外设                        │
│  ├── rpi/   ✅ 可立即编写，基于现有代码移植                    │
│  └── rk3566/ ⬜ 需要拿到 RK3566 SDK + 实机后按接口契约填充     │
└──────────────────────────────────────────────────────────────┘
```

**策略：**
1. 先写 **Mock HAL**（模拟 GPIO 按键用键盘空格模拟、LCD 用 PIL Image.show() 弹窗、摄像头用本地视频文件循环播放、音频用本地 WAV 文件替换麦克风输入）——在开发机上即可跑完整系统。
2. 再写 **RPI HAL**（移植现有 `DOGZILLALib`、`xgoscreen`、`PyAudio` 等到 ABC 接口）。实机验证。
3. 最后写 **RK3566 HAL**（拿到 SDK 后，只需将 gpiod/alsa/v4l2/rknn 等驱动代码填入接口模板）。

**整个过程，上层 6 个微服务代码一行不用改。**

---

## 2. HAL 硬件解耦设计

### 2.1 设计原则

```
服务层代码
    │
    │  from spec.hal_interfaces import IGPIOHAL, IDisplayHAL, ...
    │  gpio: IGPIOHAL = hal_plugin.create_gpio()
    │  gpio.read_pin(24)         # 服务代码只看到接口方法
    │
    │  完全不 import 任何具体平台模块
    │
────┼────────────────── 解耦边界 ──────────────────
    │
HAL 实现层
    │
    ├── src/hal/rpi/gpio.py       →  import RPi.GPIO as GPIO
    ├── src/hal/rk3566/gpio.py    →  import gpiod
    └── src/hal/mock/gpio.py      →  import os.path / keyboard
```

**核心机制：依赖倒置。** 服务依赖抽象（ABC），不依赖具体实现。平台实现通过工厂注入。

### 2.2 参考 sdbus 模式

借鉴 `systemd-bus` 的设计思想：

- **接口文件** (`spec/hal_interfaces.py`) = 契约，各 Agent 以此为唯一真相来源
- **platform.py** = 运行时检测，返回正确的工厂实例
- 每个平台实现一个 `IHALPlugin` 子类

### 2.3 生命周期

```
main.py (服务编排器)
  │
  ├─ 1. 加载配置: cfg = load_config("config/default.yaml", platform="rpi")
  │
  ├─ 2. 平台检测: platform_name = detect_platform()
  │      读 /proc/cpuinfo, /proc/device-tree/model, /etc/orangepi-release
  │      → 返回 "rpi_cm4" | "rk3566_opi3b" | "mock"
  │
  ├─ 3. 创建 HAL 工厂:
  │      if platform_name == "rpi_cm4":
  │          hal_plugin = RpiCM4Plugin(cfg.hal)       # 加载 RPI 实现
  │      elif platform_name == "rk3566_opi3b":
  │          hal_plugin = Rk3566OPi3bPlugin(cfg.hal)  # 加载 RK3566 实现
  │      else:
  │          hal_plugin = MockPlugin(cfg.hal)          # 加载模拟实现
  │
  ├─ 4. 分发给各服务（依赖注入）:
  │      robot_svc = RobotCtrlService(bus, cfg, hal_plugin.create_serial(), hal_plugin.create_imu())
  │      vision_svc = CVEngineService(bus, cfg, hal_plugin.create_camera())
  │      audio_svc = AudioService(bus, cfg, hal_plugin.create_audio())
  │      ui_svc = LCDUIService(bus, cfg, hal_plugin.create_display(), hal_plugin.create_gpio())
  │      web_svc = WebAPIService(bus, cfg)
  │      ai_svc = AICloudService(bus, cfg)
  │
  └─ 5. 启动所有服务（多线程/多进程）
```

---

## 3. 各外设双平台差异对照

### 3.1 GPIO / 按键

| 维度 | RPI CM4 | RK3566 (OPI 3B) |
|------|---------|------------------|
| **库** | `RPi.GPIO` 或 `lgpio` | `gpiod` (libgpiod Python binding) |
| **引脚编号** | BCM (Broadcom 编号) | chip + line (gpiochip0, line X) |
| **初始化** | `GPIO.setmode(GPIO.BCM)` | `chip = gpiod.Chip("gpiochip0")` |
| **读引脚** | `GPIO.input(pin)` | `line.get_value()` |
| **写引脚** | `GPIO.output(pin, val)` | `line.set_value(val)` |
| **边沿检测** | `GPIO.add_event_detect(pin, callback=cb)` | `line.event_wait(nsec=...)` 或 polling |
| **按键 A/B/C/D 物理映射** | BCM 24/23/17/22 | 待实测定（根据 40pin 排母设计） |

**RK3566 HAL 实现模板（gpio.py）:**
```python
import gpiod
from spec.hal_interfaces import IGPIOHAL, PinMode, PinPull

class Rk3566GPIOHAL(IGPIOHAL):
    def __init__(self, config):
        self.chip = gpiod.Chip(config.get("gpiochip", "gpiochip0"))
        self._lines = {}
        self._buttons = config["pins"]  # {button_a: line_number, ...}

    def read_pin(self, pin: int) -> bool:
        return self._lines[pin].get_value() == 1
    # ... 其余方法按接口实现
```

### 3.2 LCD 显示

| 维度 | RPI CM4 | RK3566 (OPI 3B) |
|------|---------|------------------|
| **硬件接口** | SPI0, CS1, DC=25, RST=27, BL=18 | SPI3 (`/dev/spidev3.0`), 或 MIPI DSI |
| **驱动方案** | `xgoscreen.LCD_2inch`（基于 spidev） | SPI: `fbtft` + `/dev/fb1`；MIPI DSI: DRM panel driver |
| **分辨率** | 320 × 240 | 取决于具体 LCD（可能是 320×240 或更高） |
| **绘图** | PIL → 像素数组 → SPI 传输 | PIL → 像素数组 → fb 写入 或 DRM buffer |

**解耦方式：**
- 接口只定义 `show_image(pil_image)`，接受 PIL Image
- RPI 实现：将 PIL Image 转为 RGB565 字节数组，通过 SPI 写入 LCD 控制器
- RK3566 实现：将 PIL Image 写入 `/dev/fb0` framebuffer 或通过 DRM atomic commit 渲染
- Mock 实现：`pil_image.show()` 弹出窗口

### 3.3 串口 (与下位机通信)

| 维度 | RPI CM4 | RK3566 (OPI 3B) |
|------|---------|------------------|
| **设备路径** | `/dev/ttyAMA0` (PL011 或 mini UART) | `/dev/ttyS3` 或 `/dev/ttyS7` (UART) |
| **引脚** | GPIO 14/15 (TXD/RXD) | UART3: pin 28/27 |
| **波特率** | 115200 | 115200 |
| **库** | `serial` (pyserial) | `serial` (pyserial) —— 完全相同 |

**关键差异只在于设备名**，pyserial API 完全一致。端口从配置中读取。

额外差异：RK3566 的 M0 MCU（替代 ESP32）可能使用不同的固件通信协议。如果协议不同，需要：
- 新增 `Protocol` 抽象（串口帧编解码器）
- RPI: `Esp32Protocol`，RK3566: `M0Protocol`
- 在 `robot/protocol.py` 中抽象

### 3.4 摄像头

| 维度 | RPI CM4 | RK3566 (OPI 3B) |
|------|---------|------------------|
| **硬件接口** | CSI 2-lane 或 USB | MIPI CSI 2-lane (RK3566 ISP) 或 USB |
| **驱动** | OpenCV `cv2.VideoCapture(0)` (V4L2) | OpenCV `cv2.VideoCapture(0)` (V4L2) —— 上层 API 一致 |
| **分辨率** | 640×480 典型 | 640×480 或更高 |
| **特殊处理** | 无 | MIPI CSI 需要 media-ctl 建立 pipeline：`media-ctl -d /dev/media0 --set-v4l2 '"ov5647 1-0036":0[fmt:UYVY8_2X8/640x480]'` 在初始化时执行 |
| **NPU 推理** | 无 NPU，用 ONNX/TFLite CPU 推理 | 用 RKNN API，将 ONNX 模型转为 `.rknn` 格式再推理 |

**关键：** OpenCV V4L2 接口完全兼容，`cv2.VideoCapture(0)` 在两平台行为一致。差异在于：
1. CSI 初始化时可能需要 media-ctl pipeline 配置（RK3566 特有）
2. 推理后端不同：ONNX/TFLite (RPI) vs RKNN (RK3566)

**CV 引擎抽象：**
```python
class IDetector(ABC):
    @abstractmethod
    def detect(self, frame: np.ndarray) -> list[Detection]: ...

class OnnxDetector(IDetector):    # RPI
class RknnDetector(IDetector):    # RK3566
class MockDetector(IDetector):    # Mock
```

### 3.5 音频

| 维度 | RPI CM4 | RK3566 (OPI 3B) |
|------|---------|------------------|
| **录音** | PyAudio (PortAudio → ALSA) | PyAudio (PortAudio → ALSA) 或直接 alsaaudio |
| **播放** | mplayer / aplay | mplayer / aplay —— 相同命令 |
| **ALSA 设备** | `plughw:0,0` 或 `default` | `plughw:0,0` 或 `rk809sound` / `default` |
| **麦克风** | USB 麦克风 或 I2S MEMS 麦克风 | 3.5mm 音频输入 或 USB 麦克风 |
| **硬件差异** | 可能无板载音频输入，依赖 USB | RK809 音频编解码器，板载音频输入 |
| **音量控制** | `amixer set PCM X%` | `amixer set Master X%` 或 `alsamixer` |

**核心洞察：** 如果使用 `"default"` ALSA 设备，PyAudio/mplayer 在两平台完全一致，不需要 HAL 差异代码。MP3/WAV 文件格式统一，播放不依赖平台。

差异在于：
1. ALSA 设备名（可通过配置文件覆盖）
2. 录音设备索引号（PyAudio `device_index`，配置文件指定）
3. 音量控制 mixer 名（`amixer` 命令不同）

### 3.6 IMU

| 维度 | RPI CM4 | RK3566 (OPI 3B) |
|------|---------|------------------|
| **数据来源** | 下位机（ESP32 内置 MPU6050/MPU9250），通过串口读取 | 下位机（M0 MCU），通过串口读取 —— 接口同 |
| **直接 I2C** | I2C-1 `/dev/i2c-1`, 地址 0x68 | I2C-2 `/dev/i2c-2`, 地址 0x68 |

**本质：** IMU 在两平台都通过串口（下位机）获取。接口 `IIMUHAL.read()` 内部封装串口命令 `0x62-0x64`，对外透明。如果将来需要直接从 I2C 读取 IMU，只需切换 `IMU_SOURCE = "i2c"` 配置。

---

## 4. 平台检测与工厂注入

### 4.1 src/hal/platform.py

```python
"""平台自动检测"""
import os
from typing import Literal

PlatformName = Literal["rpi_cm4", "rk3566_opi3b", "rk3566_other", "mock", "unknown"]


def detect_platform() -> PlatformName:
    """检测当前运行的硬件平台"""
    # 1. 检查手动覆盖环境变量
    env = os.environ.get("RIDER_PI_PLATFORM", "")
    if env in ("mock", "rpi_cm4", "rk3566_opi3b"):
        return env

    # 2. 读 device-tree model
    model_path = "/proc/device-tree/model"
    if os.path.exists(model_path):
        with open(model_path) as f:
            model = f.read().strip("\x00")
        if "Raspberry Pi CM4" in model:
            return "rpi_cm4"
        if "Orange Pi 3B" in model:
            return "rk3566_opi3b"
        if "RK3566" in model or "rk3566" in model:
            return "rk3566_other"

    # 3. 读 cpuinfo
    with open("/proc/cpuinfo") as f:
        cpuinfo = f.read()
    if "BCM2711" in cpuinfo:
        return "rpi_cm4"
    if "Cortex-A55" in cpuinfo and os.path.exists("/dev/galcore"):
        return "rk3566_other"

    # 4. 检查 orangepi 标记文件
    if os.path.exists("/etc/orangepi-release"):
        return "rk3566_opi3b"

    # 5. 降级到 mock
    return "mock"


def create_hal_plugin(
    platform: PlatformName,
    config: dict,
) -> "IHALPlugin":
    """根据平台创建对应的 HAL 工厂"""
    from src.hal.rpi.plugin import RpiCM4Plugin
    from src.hal.rk3566.plugin import Rk3566Plugin
    from src.hal.mock.plugin import MockPlugin

    if platform == "rpi_cm4":
        return RpiCM4Plugin(config)
    elif platform in ("rk3566_opi3b", "rk3566_other"):
        return Rk3566Plugin(config)
    else:
        return MockPlugin(config)
```

### 4.2 环境变量覆盖

这个机制允许在 PC 开发机上使用 Mock，在 RPI 上使用 RPI HAL：

```bash
# 本地开发
export RIDER_PI_PLATFORM=mock && python src/main.py

# 树莓派实机
python src/main.py  # 自动检测

# RK3566 实机
python src/main.py  # 自动检测
```

---

## 5. Mock 先行开发策略

### 5.1 Mock HAL 实现方案

Mock HAL 完全模拟外设行为，使整个系统可以在无硬件的 Linux PC/Mac 上运行和调试。

| HAL 模块 | Mock 实现方案 |
|---------|--------------|
| **GPIO** | 键盘映射：A=回车/B=ESC/C=左箭头/D=右箭头；RGB LED 输出到终端 ANSI 颜色方块 |
| **Display** | PIL `img.show()` 弹出窗口；或写入 PNG 文件序列；OLED 输出到终端 ANSI |
| **Serial** | 基于 TCP socket 模拟，连接到一个简单的下位机模拟器（回显电量和固件版本） |
| **Camera** | 循环播放预录视频文件，或读取 `tests/fixtures/test_image.jpg` |
| **Audio** | `play`: 输出 "[Audio] Playing: xxx.mp3"；`record`: 读取预录 WAV 文件；`wakeword`: 检测特定键盘按键 |
| **IMU** | 返回固定值 `roll=0, pitch=0, yaw=0`，或根据键盘方向键模拟旋转 |

### 5.2 Docker 开发环境

```yaml
# docker-compose.dev.yaml
services:
  mosquitto:
    image: eclipse-mosquitto:2
    ports:
      - "1883:1883"
    volumes:
      - ./config/mosquitto.conf:/mosquitto/config/mosquitto.conf

  mock-hal:
    build:
      context: .
      dockerfile: Dockerfile.dev
    environment:
      - RIDER_PI_PLATFORM=mock
    volumes:
      - ./:/app
    depends_on:
      - mosquitto
    command: python src/main.py
```

开发者只需 `docker compose -f docker-compose.dev.yaml up`，即可在本地启动完整系统。

### 5.3 开发流程

```
开发新功能
    │
    ├── 在 Mock 环境下开发服务代码
    │     │ 90% 的开发工作在这里完成
    │     └── 编写单元测试
    │
    ├── 切换到 RPI HAL 实机验证
    │     │ 验证 GPIO/SPI/串口 驱动正确
    │     └── 集成测试
    │
    └── 切换到 RK3566 HAL 实机验证
          │ 主要验证 MIPI CSI pipeline、NPU 推理
          └── 平台差异化测试
```

---

## 6. 开发阶段详细拆解

### Phase 1: 基础设施 (Week 1–2)

| 任务 | 输出 | 所需信息 |
|------|------|---------|
| `pyproject.toml` Poetry 配置 | 依赖声明文件 | ✅ 已知 |
| `src/common/config.py` 配置加载 | YAML 多层级配置系统 | ✅ config_schema.yaml |
| `src/common/bus.py` MQTT 封装 | MQTT 客户端（paho-mqtt），含重连/遗嘱 | ✅ mqtt_topics.yaml |
| `src/common/logging.py` | 统一日志（structlog 或标准 logging） | ✅ 通用 |
| `src/hal/mock/*` 全部 Mock 实现 | 6 个模拟 HAL 驱动 | ✅ ABC 接口已定义 |
| `src/hal/platform.py` | 平台检测 + 工厂 | ✅ 本文档 |
| `docker-compose.dev.yaml` | Docker 开发环境 | ✅ 通用 |
| `tests/` 框架 + 首个测试 | pytest + pytest-mock | ✅ 通用 |

### Phase 2: RPI HAL + 核心服务 (Week 3–5)

| 任务 | 输出 | 所需信息 |
|------|------|---------|
| `src/hal/rpi/gpio.py` | 移植现有 `key.py` Button 逻辑 | ✅ 现有代码 |
| `src/hal/rpi/display.py` | 移植 `xgoscreen.LCD_2inch` | ✅ 现有代码 |
| `src/hal/rpi/serial.py` | 移植 `DOGZILLALib` 串口部分 | ✅ 现有代码 |
| `src/robot/controller.py` | 运动控制服务（封装 DOGZILLA API） | ✅ 现有代码 |
| `src/robot/protocol.py` | 串口协议帧编解码 | ✅ DOGZILLALib |
| `src/robot/models.py` | MINI/LITE/RIDER 参数表 | ✅ DOGZILLALib PARAM |
| `src/ui/menu.py` | LCD 菜单系统（移植 demoen.py） | ✅ 现有代码 |
| `src/web/app.py` | Flask Web 服务 + TCP socket | ✅ 现有 app/ |
| 实机验证 | 树莓派上部署运行 | 需要 RPI 实机 |

### Phase 3: CV + AI + Audio (Week 6–7)

| 任务 | 输出 | 所需信息 |
|------|------|---------|
| `src/vision/detector.py` | YOLO ONNX 推理 | ✅ 现有代码 |
| `src/vision/mediapipe_mgr.py` | MediaPipe 管线（手势/人脸/姿态） | ✅ 现有代码 |
| `src/vision/color_track.py` | HSV 颜色追踪 | ✅ 现有代码 |
| `src/vision/qrcode.py` | 二维码识别 | ✅ 现有代码 |
| `src/vision/license_plate.py` | 车牌识别 | ✅ 现有代码 |
| `src/ai/spark_client.py` | 讯飞星火 LLM/TTS/STT | ✅ 现有代码 |
| `src/ai/openai_client.py` | OpenAI 兼容 API | ✅ 通用 |
| `src/audio_srv/player.py` | mplayer 播放器封装 | ✅ 现有代码 |
| `src/audio_srv/recorder.py` | PyAudio 录音封装 | ✅ 现有代码 |
| `src/audio_srv/wakeword.py` | Nyumaya 唤醒词 | ✅ 现有代码 |

### Phase 4: RK3566 HAL + 双平台 (Week 8–11)

| 任务 | 输出 | 所需信息 |
|------|------|---------|
| `src/hal/rk3566/gpio.py` | gpiod GPIO 驱动 | ⚠️ 需要 OPI 3B 实机确定引脚映射 |
| `src/hal/rk3566/display.py` | fbtft 或 DRM LCD 驱动 | ⚠️ 需要 LCD 型号 + DT overlay |
| `src/hal/rk3566/serial.py` | UART 串口驱动 | ⚠️ 需要确定 UART 编号 |
| `src/hal/rk3566/camera.py` | MIPI CSI + media-ctl pipeline | ⚠️ 需要 CSI 摄像头型号 |
| `src/hal/rk3566/audio.py` | ALSA 音频驱动 | ⚠️ 需要验证 ALSA card 名 |
| `src/vision/rknn/` | RKNN 模型转换 + 推理 | ⚠️ 需要 RKNN Toolkit 2 |
| `config/platform/rk3566.yaml` | 平台配置文件 | ⚠️ 需要实机路径 |
| M0 MCU 固件 | 替代 ESP32 的下位机固件 | ⚠️ 需要 M0 SDK (GCC + HAL 库) |
| 双平台全功能验证 | 完整测试矩阵 | 需要两台实机 |

### Phase 5: 测试 + CI + 课程 (Week 12–13)

| 任务 | 输出 |
|------|------|
| 单元测试覆盖 | pytest, 运行在 GitHub Actions |
| 集成测试 | 服务间 MQTT 通信正确性 |
| CI/CD | GitHub Actions 自动 lint + test |
| 课程迁移 | Jupyter Notebook 适配新 API |

---

## 7. 目录结构 & 依赖管理

```
rider-pi/
├── pyproject.toml                     # Poetry
│     [tool.poetry.dependencies]
│     python = "^3.10"
│     paho-mqtt = "^2.0"              # MQTT 总线
│     pyyaml = "^6.0"                 # 配置加载
│     opencv-python-headless = "^4.9"  # 视觉（无 GUI）
│     pillow = "^10.0"                 # 图像处理
│     numpy = "^1.26"                  # 数值计算
│     pyserial = "^3.5"               # 串口
│     flask = "^3.0"                  # Web API
│     structlog = "^24.0"             # 结构化日志
│
│     [tool.poetry.group.rpi.dependencies]
│     RPi.GPIO = "^0.7"              # 仅 RPI 平台
│     spidev = "^3.6"
│     pyaudio = "^0.2"
│
│     [tool.poetry.group.rk3566.dependencies]
│     gpiod = "^2.1"                 # 仅 RK3566 平台
│     rknn-toolkit-lite2 = "^2.0"    # NPU 推理运行时
│
│     [tool.poetry.group.dev.dependencies]
│     pytest = "^8.0"
│     pytest-mock = "^3.12"
│     pytest-asyncio = "^0.24"
│     ruff = "^0.4"                  # Lint
│     mypy = "^1.10"                 # Type check
│
├── config/
│   ├── default.yaml
│   ├── platform/
│   │   ├── rpi.yaml                  # 覆盖 GPIO pins 和 /dev/ 路径
│   │   └── rk3566.yaml              # 覆盖 GPIO pins 和 /dev/ 路径
│   └── mosquitto.conf
│
├── spec/                             # ✅ 已完成：共享契约
│   ├── hal_interfaces.py
│   ├── mqtt_topics.yaml
│   ├── config_schema.yaml
│   └── engineering_plan.md          # 本文档
│
├── src/
│   ├── hal/
│   │   ├── interface.py             # re-export spec/hal_interfaces.py
│   │   ├── platform.py              # 平台检测 + 工厂
│   │   ├── mock/
│   │   │   ├── plugin.py
│   │   │   ├── gpio.py
│   │   │   ├── display.py
│   │   │   ├── serial.py
│   │   │   ├── camera.py
│   │   │   ├── audio.py
│   │   │   └── imu.py
│   │   ├── rpi/
│   │   │   ├── plugin.py
│   │   │   ├── gpio.py              # 移植 key.py + RPi.GPIO
│   │   │   ├── display.py           # 移植 xgoscreen
│   │   │   ├── serial.py            # 移植 pyserial
│   │   │   ├── camera.py            # 移植 camera_dogzilla.py
│   │   │   ├── audio.py             # 移植 PyAudio + mplayer
│   │   │   └── imu.py               # 封装串口 IMU 命令
│   │   └── rk3566/
│   │       ├── plugin.py
│   │       ├── gpio.py              # 基于 gpiod
│   │       ├── display.py           # 基于 fbtft 或 DRM
│   │       ├── serial.py            # pyserial（同 RPI）
│   │       ├── camera.py            # OpenCV V4L2 + media-ctl init
│   │       ├── audio.py             # ALSA / PyAudio
│   │       └── imu.py
│   │
│   ├── robot/
│   │   ├── controller.py           # 运动控制逻辑
│   │   ├── protocol.py             # 串口协议帧
│   │   ├── action_map.py           # 动作 ID 映射
│   │   └── models.py               # PARAM 参数表
│   │
│   ├── vision/
│   │   ├── engine.py               # 视觉引擎主循环
│   │   ├── detector.py             # YOLO 检测（可插拔 ONNX/RKNN）
│   │   ├── mediapipe_mgr.py        # MediaPipe 管线
│   │   ├── color_track.py
│   │   ├── qrcode.py
│   │   ├── license_plate.py
│   │   └── rknn/                   # RK3566 专用（Phase 4）
│   │       └── detector.py         # RKNN 检测器
│   │
│   ├── ai/
│   │   ├── engine.py               # AI 服务主循环
│   │   ├── spark_client.py         # 讯飞星火
│   │   ├── openai_client.py        # OpenAI 兼容
│   │   └── auth.py                 # 鉴权辅助
│   │
│   ├── audio_srv/
│   │   ├── engine.py               # 音频服务主循环
│   │   ├── player.py               # 播放封装
│   │   ├── recorder.py             # 录音封装
│   │   └── wakeword.py             # 唤醒词
│   │
│   ├── web/
│   │   ├── app.py                  # Flask 应用
│   │   ├── routes.py              # API 路由
│   │   ├── tcp_server.py          # TCP socket（兼容旧 APP）
│   │   └── video_stream.py        # MJPEG 推流
│   │
│   ├── ui/
│   │   ├── engine.py               # UI 服务主循环
│   │   ├── menu.py                # 菜单系统
│   │   ├── renderer.py            # PIL 绘图渲染
│   │   └── screens/               # 各界面画面
│   │       ├── main_menu.py
│   │       ├── demo_menu.py
│   │       └── status.py
│   │
│   ├── common/
│   │   ├── bus.py                 # MQTT 客户端封装
│   │   ├── config.py              # 配置加载器
│   │   ├── logging.py             # 统一日志
│   │   └── i18n.py                # 国际化
│   │
│   └── main.py                    # 服务编排启动器
│
├── tests/
│   ├── conftest.py                 # pytest fixtures (Mock HAL + MQTT broker)
│   ├── fixtures/
│   │   ├── test_image.jpg
│   │   ├── test_audio.wav
│   │   └── serial_mock.py
│   ├── unit/
│   │   ├── test_bus.py
│   │   ├── test_config.py
│   │   ├── test_protocol.py
│   │   └── test_i18n.py
│   ├── integration/
│   │   ├── test_robot_ctrl.py
│   │   ├── test_cv_engine.py
│   │   └── test_service_orchestration.py
│   └── hal/
│       ├── test_mock_gpio.py
│       ├── test_mock_display.py
│       └── test_mock_serial.py
│
├── models/                          # AI 模型文件（git-lfs）
├── assets/
│   ├── fonts/                      # msyh.ttc 等字体
│   ├── pics/                       # UI 图标
│   └── sounds/                     # 音效
├── courses/                        # Jupyter Notebook 课程
│
├── docker-compose.dev.yaml
├── docker-compose.rpi.yaml
├── Dockerfile.dev
└── Dockerfile.rpi
```

---

## 8. 服务间通信流程

以"手机 APP 控制机器人前进"为例：

```
┌─────────────────────────────────────────────────────────────────┐
│                      MQTT Broker (Mosquitto)                     │
│                                                                   │
│  ┌─────────────┐     ┌─────────────┐     ┌─────────────┐        │
│  │  WebAPI     │     │  RobotCtrl  │     │  LCDUI      │        │
│  │             │     │             │     │             │        │
│  │ 1.APP TCP   │     │ 3.收到指令   │     │ 5.收到状态    │       │
│  │   "前进"    │     │   解帧 →     │     │   刷新电池    │       │
│  │             │     │   dog.move  │     │   图标        │       │
│  │ 2.发布      │     │   _x(15)    │     │             │        │
│  │   robot/cmd │     │             │     │             │        │
│  │   /move ────┼────→│ 4.发布      │     │             │        │
│  │             │     │   robot/    │     │             │        │
│  │             │     │   state/    ├────→│             │        │
│  │             │     │   battery   │     │             │        │
│  └─────────────┘     └─────────────┘     └─────────────┘        │
│                                                                   │
│  数据流：                                                          │
│  1. 手机 APP → TCP (port 6000) → WebAPI                           │
│  2. WebAPI 解析 TCP 帧 → 发布 MQTT robot/cmd/move                │
│  3. RobotCtrl 订阅到 move 指令 → 调用 HAL Serial → 发送串口帧     │
│  4. RobotCtrl 定时读取电池 → 发布 MQTT robot/state/battery       │
│  5. LCDUI 订阅到 battery 状态 → 刷新 LCD 显示                    │
│                                                                   │
│  解耦效果：                                                        │
│  - WebAPI 不知道机器人如何运动（串口协议）                           │
│  - RobotCtrl 不知道 APP 的通信方式（TCP/HTTP）                      │
│  - LCDUI 不知道电池数据从哪里来（串口 vs MQTT）                     │
│  - 三者通过 MQTT Topic 契约通信，各自独立开发、独立测试               │
└─────────────────────────────────────────────────────────────────┘
```

---

## 附录 A: 风险矩阵

| 风险 | 概率 | 影响 | 缓解措施 |
|------|------|------|---------|
| RK3566 SDK 文档不完整 | 中 | 高 | 提前在 OPI 3B 社区论坛调研，准备备选开发板 |
| M0 MCU 替代 ESP32 固件开发周期长 | 高 | 高 | 初期在 RK3566 上保留一个 ESP32 (通过串口连接)，降级到 M0 兼容 |
| 现有代码耦合度高，难以按模块迁移 | 中 | 中 | 采用"绞杀模式"：新服务逐步替代旧代码，不清除旧代码 |
| AI 模型格式转换精度损失 | 低 | 中 | RKNN Toolkit 2 支持 ONNX→RKNN，先做格式转换测试 |
| OPI 3B 供货不稳定 | 中 | 中 | 确认 Orange Pi 官方供货渠道，或准备 Rock 3A/Luckfox 等备选 |

## 附录 B: RK3566 SDK 获取前可并行推进的任务

| 可立即开始 | 不需要硬件 |
|-----------|-----------|
| `pyproject.toml` + Poetry 配置 | ✅ |
| `src/common/config.py` 配置系统 | ✅ |
| `src/common/bus.py` MQTT 封装 | ✅ |
| `src/common/logging.py` | ✅ |
| `src/common/i18n.py` 国际化 | ✅ |
| `src/hal/mock/*` 全部 Mock HAL | ✅ |
| `src/hal/platform.py` 平台检测 | ✅ |
| `src/robot/protocol.py` 协议帧 | ✅ |
| `src/robot/models.py` 参数表 | ✅ |
| `src/robot/controller.py` 运动控制逻辑 | ✅ |
| `src/vision/engine.py` 视觉引擎循环 | ✅ |
| `src/ai/engine.py` AI 引擎循环 | ✅ |
| `src/ai/spark_client.py` 讯飞星火 | ✅ |
| `src/audio_srv/*` 音频服务 | ✅ |
| `src/web/app.py` Flask + TCP | ✅ |
| `src/ui/*` LCD 界面 | ✅ |
| `tests/` 全部测试 | ✅ |
| `docker-compose.dev.yaml` | ✅ |

| 需要 RPI 实机 | 需要 RPI CM4 + 外设 |
|-------------|-------------------|
| `src/hal/rpi/gpio.py` GPIO 驱动测试 | RPI CM4 板子 |
| `src/hal/rpi/display.py` LCD 测试 | SPI LCD 屏幕 |
| `src/hal/rpi/serial.py` 串口通信测试 | 舵机驱动板 |

| 需要 RK3566/SDK | 需要什么 |
|----------------|---------|
| `src/hal/rk3566/gpio.py` | OPI 3B 实机 + 40pin 引脚映射表 |
| `src/hal/rk3566/display.py` | LCD 型号 + DT overlay 配置 |
| `src/hal/rk3566/camera.py` | MIPI CSI 摄像头 + media-ctl pipeline 脚本 |
| `src/hal/rk3566/audio.py` | 实机验证 ALSA card 名和 mixer |
| `src/vision/rknn/` RKNN 推理 | RKNN Toolkit 2 + 模型转换脚本 |
| `config/platform/rk3566.yaml` | 实机上的设备路径 |
| M0 MCU 固件 | M0 GCC 工具链 + 寄存器手册 + 通信协议定义 |
