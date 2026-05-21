"""
HAL 抽象接口定义
=================
本文件定义了 Rider-PI 项目中所有硬件抽象层的接口契约。
每个接口均为 ABC（Abstract Base Class），具体实现由各平台提供：
  - src/hal/rpi/    — 树莓派 CM4 实现
  - src/hal/rk3566/ — 瑞芯微 RK3566 实现
  - src/hal/mock/   — 开发模拟实现

所有实现者必须严格遵循接口签名和方法语义。
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import IntEnum, auto
from typing import Optional, Protocol, Callable, Any

# --- 常量 ------------------------------------------------------------------

class PinMode(IntEnum):
    """GPIO 引脚模式"""
    IN = auto()
    OUT = auto()

class PinPull(IntEnum):
    """GPIO 上拉/下拉"""
    UP = auto()
    DOWN = auto()
    NONE = auto()

class PinEdge(IntEnum):
    """GPIO 边沿检测"""
    RISING = auto()
    FALLING = auto()
    BOTH = auto()

class DisplayRotation(IntEnum):
    """LCD 显示旋转角度"""
    ROTATE_0 = 0
    ROTATE_90 = 90
    ROTATE_180 = 180
    ROTATE_270 = 270

class AudioFormat(IntEnum):
    """音频采样格式"""
    INT16 = auto()
    INT32 = auto()
    FLOAT32 = auto()

# --- 数据类型 --------------------------------------------------------------

@dataclass
class ImuData:
    """IMU 传感器数据"""
    roll: float = 0.0
    pitch: float = 0.0
    yaw: float = 0.0
    accel_x: float = 0.0
    accel_y: float = 0.0
    accel_z: float = 0.0
    gyro_x: float = 0.0
    gyro_y: float = 0.0
    gyro_z: float = 0.0
    temperature: float = 0.0

@dataclass
class CameraConfig:
    """摄像头配置"""
    device_id: int = 0
    width: int = 640
    height: int = 480
    fps: int = 30
    fourcc: str = "MJPG"
    auto_exposure: bool = True
    exposure_value: int = 0

@dataclass
class AudioConfig:
    """音频输入配置"""
    sample_rate: int = 16000
    channels: int = 1
    chunk_size: int = 1024
    format: AudioFormat = AudioFormat.INT16
    device_index: Optional[int] = None

@dataclass
class SerialFrame:
    """串口协议帧"""
    header: bytes = b"\x55\x00"
    length: int = 0
    mode: int = 0x01  # 0x01=write, 0x02=read
    addr: int = 0x00
    data: bytes = b""
    checksum: int = 0

@dataclass
class DisplayConfig:
    """显示配置"""
    width: int = 320
    height: int = 240
    rotation: DisplayRotation = DisplayRotation.ROTATE_0
    font_path: str = "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"
    font_size: int = 16

# ============================================================================
# 接口 1: IGPIOHAL — GPIO 控制
# ============================================================================

class IGPIOHAL(ABC):
    """
    GPIO 硬件抽象。

    负责：
    - 物理按键输入（A/B/C/D 四个按钮，BCM 24/23/17/22）
    - RGB LED 控制
    - 通用 IO 读写
    """

    @abstractmethod
    def setup_pin(self, pin: int, mode: PinMode,
                   pull: PinPull = PinPull.NONE) -> None:
        """配置引脚模式（输入/输出）及上下拉"""
        ...

    @abstractmethod
    def read_pin(self, pin: int) -> bool:
        """读取引脚电平，返回 True=高电平, False=低电平"""
        ...

    @abstractmethod
    def write_pin(self, pin: int, value: bool) -> None:
        """设置输出引脚电平"""
        ...

    @abstractmethod
    def add_event_detect(self, pin: int, edge: PinEdge,
                          callback: Callable[[int], None],
                          bounce_time_ms: int = 20) -> None:
        """注册引脚边沿中断回调"""
        ...

    @abstractmethod
    def remove_event_detect(self, pin: int) -> None:
        """移除引脚边沿检测"""
        ...

    @abstractmethod
    def wait_for_edge(self, pin: int, edge: PinEdge,
                       timeout_ms: int = 0) -> bool:
        """阻塞等待引脚边沿，返回 True=触发, False=超时"""
        ...

    @abstractmethod
    def cleanup(self) -> None:
        """释放所有 GPIO 资源"""
        ...

    # --- RGB LED (WS2812 或 GPIO PWM) ---

    @abstractmethod
    def set_rgb(self, red: int, green: int, blue: int) -> None:
        """设置 RGB LED 颜色 (0-255)"""
        ...

    @abstractmethod
    def set_rgb_off(self) -> None:
        """关闭 RGB LED"""
        ...

    # --- 便捷方法：物理按键 ---
    # 以下为接口层提供的便捷封装，实现层应提供具体逻辑

    @abstractmethod
    def button_is_pressed(self, button_id: int) -> bool:
        """
        检测指定按键是否被按下。
        button_id: 1=A(BCM24), 2=B(BCM23), 3=C(BCM17), 4=D(BCM22)
        返回 True=按下（低电平，因为上拉输入）
        """
        ...

    @abstractmethod
    def button_wait_release(self, button_id: int,
                             timeout_ms: int = 5000) -> bool:
        """等待按钮释放，返回 True=释放, False=超时"""
        ...

# ============================================================================
# 接口 2: IDisplayHAL — 显示
# ============================================================================

class IDisplayHAL(ABC):
    """
    显示硬件抽象。

    负责：
    - 主 LCD (SPI, 320x240 RGB)
    - 副 OLED (I2C, 128x32 单色)
    - 像素绘制（基于 PIL）
    """

    # --- 主 LCD ---

    @abstractmethod
    def init(self, config: Optional[DisplayConfig] = None) -> None:
        """初始化 LCD 显示"""
        ...

    @abstractmethod
    def clear(self) -> None:
        """清屏（黑色）"""
        ...

    @abstractmethod
    def show_image(self, image: Any) -> None:
        """
        显示 PIL Image 到 LCD。
        image: PIL.Image.Image, 必须是 320x240 RGB 格式
        """
        ...

    @abstractmethod
    def set_backlight(self, on: bool) -> None:
        """背光控制"""
        ...

    @property
    @abstractmethod
    def width(self) -> int:
        """LCD 宽度"""
        ...

    @property
    @abstractmethod
    def height(self) -> int:
        """LCD 高度"""
        ...

    # --- 副 OLED ---

    @abstractmethod
    def oled_init(self) -> None:
        """初始化 OLED 副屏"""
        ...

    @abstractmethod
    def oled_clear(self) -> None:
        """清空 OLED"""
        ...

    @abstractmethod
    def oled_add_text(self, x: int, y: int, text: str,
                       size: int = 10) -> None:
        """OLED 添加文本（缓存，需 oled_refresh 后刷新）"""
        ...

    @abstractmethod
    def oled_refresh(self) -> None:
        """刷新 OLED 显示"""
        ...

    # --- 绘图辅助 ---

    @abstractmethod
    def create_canvas(self) -> Any:
        """创建与 LCD 等大的 PIL Image 画布"""
        ...

    @abstractmethod
    def load_font(self, size: int) -> Any:
        """加载指定大小的字体"""
        ...

# ============================================================================
# 接口 3: ISerialHAL — 串口通信
# ============================================================================

class ISerialHAL(ABC):
    """
    串口通信硬件抽象。

    负责：
    - 与下位机（舵机驱动板/ESP32/M0 MCU）通信
    - 协议帧封装/解封装
    - 波特率等串口参数管理

    协议帧格式：
      0x55 0x00 [LEN] [MODE] [ADDR] [DATA...] [CHECKSUM] 0x00 0xAA
      MODE = 0x01 (写), 0x02 (读)
      CHECKSUM = 255 - ((LEN + MODE + ADDR + SUM(DATA)) % 256)
    """

    # --- 帧常量 ---
    FRAME_HEADER: bytes = b"\x55\x00"
    FRAME_FOOTER: bytes = b"\x00\xAA"
    MODE_WRITE: int = 0x01
    MODE_READ: int = 0x02
    BAUD_RATE: int = 115200

    @abstractmethod
    def open(self, port: str, baud_rate: int = 115200,
              timeout: float = 0.5) -> None:
        """打开串口连接"""
        ...

    @abstractmethod
    def close(self) -> None:
        """关闭串口连接"""
        ...

    @abstractmethod
    def is_open(self) -> bool:
        """检查串口是否已打开"""
        ...

    @abstractmethod
    def write(self, data: bytes) -> int:
        """写入原始字节，返回写入字节数"""
        ...

    @abstractmethod
    def read(self, size: int) -> bytes:
        """读取指定字节数"""
        ...

    @abstractmethod
    def read_line(self) -> bytes:
        """读取一行（以 \\n 结尾）"""
        ...

    @abstractmethod
    def flush(self) -> None:
        """清空缓冲区"""
        ...

    # --- 协议帧操作 ---

    @abstractmethod
    def send_frame(self, addr: int, data: bytes,
                    mode: int = 1) -> None:
        """
        发送协议帧。
        addr: 命令地址 (0x00-0xFF)
        data: 数据字节
        mode: 0x01=写, 0x02=读
        """
        ...

    @abstractmethod
    def read_response(self, expected_len: int) -> bytes:
        """
        读取下位机应答。
        expected_len: 预期的有效数据长度
        返回原始数据字节（去除帧头帧尾和校验）
        """
        ...

    @staticmethod
    def calc_checksum(length: int, mode: int, addr: int,
                       data: bytes) -> int:
        """计算校验和"""
        return (255 - (length + mode + addr + sum(data)) % 256) % 256

    @staticmethod
    def conver2u8(value: float, limit: float | list) -> int:
        """
        将实际值映射为 0-255 单字节。
        limit 为单值（对称范围）: int(128 + 128 * value / limit)
        limit 为 [min, max]（非对称）: int(255/(max-min) * (value-min))
        """
        if isinstance(limit, (int, float)):
            return max(0, min(255, int(128 + 128 * value / limit)))
        lo, hi = limit
        return max(0, min(255, int(255 / (hi - lo) * (value - lo))))

    @staticmethod
    def conver2float(data: int, limit: float | list) -> float:
        """将 0-255 单字节映射回实际值（conver2u8 的逆运算）"""
        if isinstance(limit, (int, float)):
            return (data - 128) * limit / 128.0
        lo, hi = limit
        return lo + data * (hi - lo) / 255.0

# ============================================================================
# 接口 4: ICameraHAL — 摄像头
# ============================================================================

class ICameraHAL(ABC):
    """
    摄像头硬件抽象。

    负责：
    - USB/CSI/MIPI 摄像头捕获
    - 帧读取（BGR numpy array 或 JPEG 字节流）
    - 摄像头参数控制
    """

    @abstractmethod
    def open(self, config: Optional[CameraConfig] = None) -> bool:
        """打开摄像头，返回 True=成功"""
        ...

    @abstractmethod
    def close(self) -> None:
        """关闭摄像头"""
        ...

    @abstractmethod
    def is_opened(self) -> bool:
        """检查摄像头是否已打开"""
        ...

    @abstractmethod
    def read_frame(self) -> tuple[bool, Any]:
        """
        读取一帧。
        返回 (success, frame)，frame 为 BGR numpy array (HWC)
        """
        ...

    @abstractmethod
    def read_frame_jpeg(self, quality: int = 80) -> tuple[bool, bytes]:
        """
        读取一帧并编码为 JPEG 字节（用于视频推流）。
        返回 (success, jpeg_bytes)
        """
        ...

    @abstractmethod
    def get_property(self, prop_id: int) -> float:
        """读取摄像头属性（如 CAP_PROP_FRAME_WIDTH 等）"""
        ...

    @abstractmethod
    def set_property(self, prop_id: int, value: float) -> bool:
        """设置摄像头属性，返回 True=成功"""
        ...

    @abstractmethod
    def set_resolution(self, width: int, height: int) -> None:
        """设置分辨率"""
        ...

    @abstractmethod
    def reconnect(self) -> bool:
        """摄像头断开后重连"""
        ...

# ============================================================================
# 接口 5: IAudioHAL — 音频
# ============================================================================

class IAudioHAL(ABC):
    """
    音频硬件抽象。

    负责：
    - 麦克风录音（PyAudio / ALSA）
    - 喇叭播放（mplayer / aplay / PulseAudio / ALSA）
    - TTS 语音合成（云端 STT 也可放在 AI 服务，这里保留本地 TTS 接口）
    - 唤醒词检测
    """

    # --- 播放 ---

    @abstractmethod
    def play(self, file_path: str, loop: bool = False,
              blocking: bool = False) -> Any:
        """
        播放音频文件。
        file_path: wav/mp3 文件路径
        loop: 是否循环播放
        blocking: True=阻塞直到播放结束, False=后台播放
        返回进程句柄或 None
        """
        ...

    @abstractmethod
    def stop_playback(self) -> None:
        """停止当前播放"""
        ...

    @abstractmethod
    def is_playing(self) -> bool:
        """检查是否正在播放"""
        ...

    # --- 录音 ---

    @abstractmethod
    def start_recording(self, config: Optional[AudioConfig] = None,
                         output_path: Optional[str] = None) -> None:
        """
        开始录音（后台运行）。
        output_path: WAV 输出路径，默认临时文件
        """
        ...

    @abstractmethod
    def stop_recording(self) -> str:
        """
        停止录音。
        返回录音文件路径
        """
        ...

    @abstractmethod
    def read_audio_chunk(self, config: Optional[AudioConfig] = None) -> bytes:
        """
        读取一帧音频数据（用于流式处理）。
        返回原始 PCM 字节
        """
        ...

    # --- 设备管理 ---

    @abstractmethod
    def set_volume(self, volume: int) -> None:
        """设置系统音量 (0-100)"""
        ...

    @abstractmethod
    def get_volume(self) -> int:
        """获取当前音量 (0-100)"""
        ...

    # --- 唤醒词 ---

    @abstractmethod
    def wakeword_load_model(self, model_path: str,
                             library_path: str) -> None:
        """加载唤醒词检测模型"""
        ...

    @abstractmethod
    def wakeword_detect(self, audio_data: bytes,
                         gain: float = 1.0) -> bool:
        """
        检测音频数据中是否包含唤醒词。
        返回 True=检测到唤醒词
        """
        ...

    # --- TTS (本地合成) ---

    @abstractmethod
    def tts_synthesize(self, text: str, lang: str = "zh",
                        output_path: Optional[str] = None) -> str:
        """
        文本转语音（本地引擎，如 espeak/piper）。
        返回生成的音频文件路径。
        注意：云端 TTS 由 AICloud 服务负责，不在 HAL 层。
        """
        ...

# ============================================================================
# 接口 6: IIMUHAL — 惯性测量单元
# ============================================================================

class IIMUHAL(ABC):
    """
    IMU（惯性测量单元）硬件抽象。

    负责：
    - 加速度计 / 陀螺仪原始数据读取
    - 姿态角（roll/pitch/yaw）读取

    注意：部分平台的 IMU 通过串口（下位机）获取，此时本接口的实现
    应封装串口读取逻辑，对上层透明。
    """

    @abstractmethod
    def init(self, bus: int = 1, address: int = 0x68) -> None:
        """
        初始化 IMU 传感器。
        bus: I2C 总线编号
        address: I2C 地址
        """
        ...

    @abstractmethod
    def read(self) -> ImuData:
        """读取完整的 IMU 数据"""
        ...

    @abstractmethod
    def read_attitude(self) -> tuple[float, float, float]:
        """读取姿态角，返回 (roll, pitch, yaw) 单位：度"""
        ...

    @abstractmethod
    def read_accel(self) -> tuple[float, float, float]:
        """读取加速度，返回 (ax, ay, az) 单位：m/s²"""
        ...

    @abstractmethod
    def read_gyro(self) -> tuple[float, float, float]:
        """读取角速度，返回 (gx, gy, gz) 单位：deg/s"""
        ...

    @abstractmethod
    def calibrate(self) -> bool:
        """启动 IMU 校准，返回 True=校准成功"""
        ...

    @abstractmethod
    def is_calibrated(self) -> bool:
        """检查 IMU 是否已校准"""
        ...

# ============================================================================
# 聚合接口：IHALPlugin
# ============================================================================

class IHALPlugin(ABC):
    """
    HAL 工厂 / 插件入口。

    每个平台实现一个 IHALPlugin 子类，负责创建各 HAL 模块实例。
    平台检测逻辑在 src/hal/platform.py 中，根据硬件信息自动选择
    对应的 IHALPlugin 实现。
    """

    @property
    @abstractmethod
    def platform_name(self) -> str:
        """平台名称，如 'rpi_cm4' / 'rk3566_opi3b' / 'mock'"""
        ...

    @abstractmethod
    def create_gpio(self) -> IGPIOHAL:
        ...

    @abstractmethod
    def create_display(self) -> IDisplayHAL:
        ...

    @abstractmethod
    def create_serial(self) -> ISerialHAL:
        ...

    @abstractmethod
    def create_camera(self) -> ICameraHAL:
        ...

    @abstractmethod
    def create_audio(self) -> IAudioHAL:
        ...

    @abstractmethod
    def create_imu(self) -> IIMUHAL:
        ...

    @abstractmethod
    def cleanup_all(self) -> None:
        """释放所有 HAL 资源"""
        ...
