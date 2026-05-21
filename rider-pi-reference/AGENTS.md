# AGENTS.md — 亚博（Yahboom）Rider-PI 桌面机器人

## Repo layout
- 根目录**没有代码文件**，只有 5 个一级目录。
- **实际运行源代码**：`2.源码/大程序/RaspberryPi-CM4-main-newnewV3.5/RaspberryPi-CM4-main/`
- **课程配套 Jupyter 源码**：`2.源码/课程源码/2.程序源码/2.程序源码/`
- `1.课程/` — 中文 PDF 教程 + 快速上手视频，按章节分类（树莓派基础→小车基础控制→运动控制→OpenCV→AI视觉识别→AI视觉交互→语音交互）
- `3.镜像/` — 树莓派系统镜像 `Rider-PI_20241129.zip`
- `4.附件/` — 3D模型 (`Rider-Pi.STEP`)、产品说明书 (`Rider-Pi.pdf`)、通讯接口表 (`Rider-Pi通讯接口表.xlsx`)、AI模型 (`需要的AI模型model.zip`, `midapipe用的模型文件.zip`)
- `APP/` — 两个 Android APK 控制端：`XGO_v3.2.1.apk` + `XGOBOTV1.2.4.apk`

---

## 硬件架构

| 组件 | 详情 |
|------|------|
| 主控 | Raspberry Pi CM4（Compute Module 4） |
| 屏幕 | 2 英寸 320×240 LCD（SPI 接口，xgoscreen.LCD_2inch） |
| 物理按键 | 4 个 GPIO 按钮：A(BCM24)、B(BCM23)、C(BCM17)、D(BCM22)，均为上拉输入 |
| 串口 | `/dev/ttyAMA0` 波特率 115200，与下位机（舵机驱动板）通信 |
| 外设 | 摄像头、麦克风、喇叭、RGB 灯、IMU |
| 机器人类型 | MINI（机器狗）、LITE（机器狗）、RIDER（小车/本项目默认） |

---

## 软件架构

### 启动流程
```
系统上电 → /etc/rc.local 调用 start1.sh → cd /home/pi/RaspberryPi-CM4-main/ && sudo python3 main.py
         → systemd 服务：yahboom_joystick.service / yahboom_oled.service / yahboom_jupyterlab.service
```

### 核心文件调用链

```
remix.py                      ← 语言判断启动器（读 language.ini → 决定用中文还是英文模式运行 main.py）
  └─ sudo python3 main.py     ← 主程序入口，显示 3 按钮 LCD 菜单
       ├─ [RC]  → app/app_TwoCar.py 或 app/app_dogzilla.py（Flask Web 服务，提供移动端控制）
       ├─ [PROGRAM] → edublock.py（积木式编程）
       └─ [TRYDEMO] → demoen.py（12 宫格演示菜单，30+ 个 demo 选项）
```

### uiutils.py —— 全局基础模块（被 main.py / demoen.py 等 import * 导入）
- **Button 类**（GPIO 按键，A=key1=24, B=key2=23, C=key3=17, D=key4=22）—— B 键按下会 `pkill mplayer`
- **语言加载**：`load_language()` 读 `language/language.ini` → 加载对应 `language/{cn,en}.la` JSON 文件
- **机器人类型检测**：`check_type()` 读串口固件版本 → 首字母 M=MINI, L=LITE, R=RIDER → 设置 `dog_type` 和 `version`
- **全局对象**：`display`（LCD）、`button`（按键）、`dog`（XGO 机器人实例）、`la`（语言字典）、`draw`（ImageDraw）、`splash`（画布）
- **字体**：`/home/pi/model/msyh.ttc`（微软雅黑，中文支持）
- **音频可视化**：`draw_wave()` 和 `draw_cir()` 画波形/跳动的圆

### key.py —— 独立按键模块（被 demoen.py 等单独导入使用）
- 与 uiutils.py 中的 Button 类功能相同，但地址是相对于调用方的 `os.getcwd()`

---

## 串口通信协议

下位机通过 `/dev/ttyAMA0` 115200 波特率通信：

```
帧格式：0x55 0x00 [LEN] [MODE] [ADDR] [DATA...] [CHECKSUM]
        CHECKSUM = 255 - ((LEN + MODE + ADDR + SUM(DATA)) % 256)
```

关键命令地址（`DOGZILLALib.py` 中 ORDER 字典定义）：
- `0x01` 电量、`0x07` 固件版本、`0x30-0x32` 速度控制(VX/VY/VYAW)、`0x36` 姿态
- `0x50` 舵机角度（16字节）、`0x3E` 动作、`0x20` 电机卸载/装载

数据映射：实际值 ⇄ 0~255 单字节（通过 `conver2u8` / `conver2float` 转换）

---

## app/ 目录 —— Flask 移动端控制服务

| 文件 | 说明 |
|------|------|
| `app_TwoCar.py` | Rider 小车 Flask 服务，Chinese 模式对应 `app_TwoCar_cn.py` |
| `app_dogzilla.py` | XGO 机器狗 Flask 服务（779行），Chinese 模式对应 `app_dogzilla_cn.py` |
| `DOGZILLALib.py` | 串口通信库，封装所有下位机指令（719行） |
| `joystick_dogzilla.py` | 手柄控制处理器 |
| `yolostream.py` | YOLO 实时检测 + 视频推流 |
| `templates/` | `index.html` + `init.html`（Flask 模板） |
| `my_service/` | systemd 服务文件（joystick/OLED/JupyterLab） |
| `start_app.sh` | 图形桌面环境下自动启动 Flask 服务 |
| `key.py` | 同上按键模块（本地版本） |

### DOGZILLALib 参数限制表
```
xgomini:  TRANSLATION_LIMIT=[35,18,[75,115]]  ATTITUDE_LIMIT=[20,15,11]
xgolite:  TRANSLATION_LIMIT=[25,18,[60,110]]  ATTITUDE_LIMIT=[20,10,12]
xgorider: 使用默认参数（PARAM 未单独定义 Rider 参数）
```

---

## demos/ 目录 —— 演示程序

分为两类：
- **通用 demo**（MINI/LITE/RIDER 共享）：`dog_show` 动作表演、`speech` 语音识别、`chatgpt`/`gpt_free` AI 对话、`face_decetion` 人脸追踪、`hands` 手势、`pose_dog` 姿态、`color` 颜色、`qrcode` 二维码、`wifi_set` 配网、`language`/`volume` 设置
- **Yahboom 定制 Rider demo**（标记 `#yahboom add!`）：`myyolofast` YOLO检测、`mycolor_detection` 颜色识别、`mycolor_follow` 颜色跟随、`mycamera_license` 车牌识别、`myobject_recognition` 物体识别、`mytarget_detection` 目标检测、`myFaceDetection` 人脸检测、`myFaceLandmarks` 人脸特效、`myFingerCtrl` 手指识别、`myqrcodesport` 二维码控制、`myGesture_follows` 手势跟随、`myObjectron` 3D物体检测

**关键约定**：`demoen.py` 中 MENU_ITEMS 的元组格式为 `(图标名, 分类目录, 脚本名, 显示文字)`，新添加 Rider 的 demo 写在 `dog_type == "R"` 分支中。

---

## 课程源码目录结构

```
2.源码/课程源码/2.程序源码/2.程序源码/
├── 2.Basic Control Ooperations/     ← 8个模块：LCD显示、录音、放音、录像、放视频、RGB灯、姿态角、电量
├── 3.Base Motion/                   ← 6个模块：前进后退、旋转、高度、姿态、自稳、蹲下摇摆
├── 4.Open Source CV/                ← 4个模块：OpenCV入门、几何变换、图像处理/文字、图像增强
├── 5.AI Visual Recognition Course/  ← 16个模块：相机驱动、YOLO、人脸检测/特效、3D物体、画笔、手指、手势、颜色、HSV、物体识别、二维码、口罩、车牌、姿态估计
└── 6.AI Visual Interaction Course/  ← 7个模块：颜色追踪、颜色跟随、二维码运动、人脸追踪、隔空控制、手势跟随、手势控车
```
每个模块目录内含 `.ipynb` Jupyter Notebook + 相关 `.py` 脚本。notebook 供用户交互式运行。

---

## 国际化（i18n）
- `language/language.ini` — 当前语言选择（内容为 `cn` 或 `en`）
- `language/cn.la` / `language/en.la` — JSON 格式的多语言字典，按模块分组（MAIN/DEVICE/DEMOEN 等）
- `remix.py`：中文模式 `sudo python3 main.py`，英文模式 `sudo -E python3 main.py`
- **注意**：根目录和 `language/` 下各有一个 `language.ini`，容易混淆——根目录的写 `en`，`language/` 目录的写 `cn`

---

## 系统服务与自动启动

| 文件 | 说明 |
|------|------|
| `/etc/rc.local` | 添加 `su pi -c 'bash /home/pi/start1.sh'` |
| `/home/pi/start1.sh` | `cd /home/pi/RaspberryPi-CM4-main/ && sudo python3 main.py` |
| `yahboom_joystick.service` | 手柄控制服务 |
| `yahboom_oled.service` | OLED 显示服务 |
| `yahboom_jupyterlab.service` | JupyterLab 自动启动 |

---

## 更新机制
`update.sh` 从 GitHub 仓库 `Xgorobot/RaspberryPi-CM4` 拉取更新：
1. 若目录不存在 → `git clone`
2. 若存在但非 git 仓库 → 初始化本地 git 并关联远程
3. 若已是 git 仓库 → `git reset --hard` + `git pull`
4. 最后 `pip install --upgrade xgo-pythonlib` 升级核心库

---

## 注意事项与踩坑提示

1. **必须 `sudo` 运行** — GPIO、SPI(LCD)、串口都需要 root 权限
2. **串口权限** — 代码中多次用 `sudo chmod 777 /dev/ttyAMA0` 确保串口可读写
3. **字体文件路径** — 硬编码为 `/home/pi/model/msyh.ttc`，不存在会导致中文乱码
4. **图片路径** — 多数使用相对路径 `./pics/`，要求从主程序目录执行
5. **两个 key.py** — 根目录一个、`app/` 下一个、`demos/` 下一个，略有差异（地址处理方式不同）
6. **两个 language.ini** — 根目录与 `language/` 下各一个，`remix.py` 读 cwd 下的，`uiutils.py` 读 `__file__` 相对路径下的
7. **B 键副作用** — 按下 B 键会执行 `pkill mplayer`，然后退出当前 demo（`demoen.py` 中 break 退出循环）
8. **Python 版本** — 所有脚本使用 `python3` 命令
9. **DOGZILLALib 的 PARAM 定义** — 不同 XGO 版本参数不同，`changePara()` 根据 version 切换，但 Rider 没有单独的 PARAM 表
10. **坐标旋转** — 代码中有 `splash.rotate(180)` 的注释痕迹，说明屏幕方向可能因硬件版本不同需要旋转

---

## 开发注意事项

- **无构建系统、无包管理器** — 没有 `requirements.txt`，依赖关系靠手动 `pip install` 和系统预装
- **无 lint / 无 type check / 无 CI/CD**
- **中文注释** — 源码中大量中文注释，标注 `#yahboom add!` 的为亚博定制的 Rider 功能
- **异常处理粗糙** — 多数 `try/except` 只打印错误而不做恢复
- **全局变量模式** — `uiutils.py` 中大量全局对象（dog/display/button/la/draw/splash），被其他文件 `from uiutils import *` 后直接使用

---

# 重构计划（2026-04 启动）

## 已做出的架构决策

| 决策 | 结论 |
|------|------|
| 重构方案 | **架构升级** — MQTT 微服务总线，进程级解耦 |
| 首要目标 | **可移植性** — 双平台（树莓派 CM4 + 瑞芯微 RK3566） |
| 硬件路线 | RK3566 为主（NPU 1TOPS + 片内 M0 替代 ESP32），树莓派兼容 |
| 并行策略 | 多子 Agent 并行推进，Phase 1 可并行度最高 |
| 目标平台 | Raspberry Pi CM4、Rockchip RK3566（Orange Pi 3B 等） |

## 目标架构

```
                   MQTT Broker (Mosquitto)
                          │
   ┌──────────┬───────────┼───────────┬──────────┬──────────┐
   │          │           │           │          │          │
RobotCtrl  CVEngine   AICloud    WebAPI(Flask) LCDUI   AudioSrv
   │          │           │           │          │          │
   └──────────┴───────────┴───────────┴──────────┴──────────┘
                          │
                   HAL Layer (平台抽象)
                   ├── rpi/       (树莓派 + ESP32)
                   ├── rk3566/    (瑞芯微, 片内 M0 替代 ESP32)
                   └── mock/      (本地开发模拟)
```

### MQTT Topic 设计

| 服务 | 订阅 | 发布 |
|------|------|------|
| RobotCtrl | `robot/cmd/move`, `robot/cmd/action` | `robot/state/battery`, `robot/state/imu` |
| CVEngine | `cv/cmd/detect`, `cv/cmd/track` | `cv/result/objects`, `cv/result/gesture` |
| AICloud | `ai/cmd/chat`, `ai/cmd/speech` | `ai/result/text`, `ai/result/tts` |
| WebAPI | `web/cmd/*` | 转发 MQTT ↔ HTTP |
| LCDUI | `ui/cmd/*` | (仅消费) |
| AudioSrv | `audio/cmd/play`, `audio/cmd/record` | `audio/event/done`, `audio/event/wakeword` |

## 目标目录结构

```
rider-pi/
├── pyproject.toml             # Poetry 依赖管理
├── config/
│   ├── default.yaml           # 默认配置
│   ├── platform/rpi.yaml      # 树莓派平台配置
│   └── platform/rk3566.yaml   # 瑞芯微平台配置
├── spec/                      # 共享契约文件（Agent 间对齐接口）
│   ├── hal_interfaces.py      # 6 个 HAL ABC 接口
│   ├── mqtt_topics.yaml       # Topic 定义和消息 Schema
│   └── config_schema.yaml     # 配置文件结构
├── src/
│   ├── hal/                   # 硬件抽象层
│   │   ├── interface.py       # ABC 抽象接口
│   │   ├── platform.py        # 平台检测
│   │   ├── rpi/               # 树莓派实现
│   │   ├── rk3566/            # 瑞芯微实现
│   │   └── mock/              # 开发模拟
│   ├── robot/                 # 机器人控制服务
│   │   ├── controller.py     # 运动控制
│   │   ├── protocol.py       # 串口协议
│   │   └── models.py         # MINI/LITE/RIDER 参数
│   ├── vision/               # CV 引擎服务
│   │   ├── detector.py       # YOLO/TFLite 推理
│   │   ├── mediapipe_mgr.py  # MediaPipe 管线
│   │   ├── qrcode.py
│   │   ├── license_plate.py
│   │   └── color_track.py
│   ├── ai/                   # AI 云服务
│   │   ├── spark_client.py
│   │   ├── openai_client.py
│   │   └── auth.py
│   ├── web/                  # Web API
│   │   ├── app.py
│   │   ├── routes.py
│   │   └── video_stream.py
│   ├── ui/                   # LCD 界面
│   │   ├── menu.py
│   │   └── renderer.py
│   ├── audio_srv/            # 音频服务
│   │   ├── player.py
│   │   ├── recorder.py
│   │   └── wakeword.py
│   ├── common/               # 公共模块
│   │   ├── bus.py            # MQTT 客户端
│   │   ├── config.py         # 配置加载
│   │   ├── logging.py        # 统一日志
│   │   └── i18n.py           # 国际化
│   └── main.py               # 服务编排启动器
├── tests/
├── models/                   # AI 模型文件
├── assets/                   # UI 图片、字体、音效
└── courses/                  # Jupyter Notebook 课程
```

## 开发阶段与周期

```
Phase 1 (2周): 基础设施
├── pyproject.toml + 配置系统 + logging
├── HAL 抽象接口定义 (ABC)
├── MQTT 总线封装 + Mock HAL
└── Docker Compose 开发环境

Phase 2 (3周): RPI HAL + 核心服务
├── RPI HAL (GPIO/Display/Serial/Camera)
├── RobotCtrl / WebAPI / LCDUI 服务
└── 树莓派实机验证

Phase 3 (2周): CV + AI + Audio
├── CVEngine (YOLO/MediaPipe/QR/License/Color)
├── AICloud (Spark/OpenAI)
└── AudioSrv (Record/Play/WakeWord)

Phase 4 (4周): RK3566 HAL + 双平台
├── RK3566 HAL (GPIO/Display/Camera/NPU/Serial)
├── M0 MCU 固件替代 ESP32
└── 双平台全功能验证

Phase 5 (2周): 测试 + CI + 课程迁移
├── 单元测试 + 集成测试
├── CI/CD (GitHub Actions)
└── Notebook 课程迁移 + 文档

总计: 13 周 ≈ 3 个月（并行推进）
```

## 当前进展

| 状态 | 任务 |
|:----:|------|
| ✅ | 现有代码全面梳理、技术栈分析 |
| ✅ | 硬件方案评估（RK3566 胜出） |
| ✅ | RK3566 Linux SDK 框架分析 (TSPI 定制版, Buildroot + Linux 4.19, 含 rknpu2/rknn-toolkit2/mpp 等 40+ 模块) |
| ✅ | `spec/` 共享契约文件 (hal_interfaces 657行 + mqtt_topics 1270行 + config_schema 1087行 + engineering_plan 683行) |
| ✅ | 双平台 rider-pi 代码框架 (Phase 1, 5 Agent 并行, 3,748 行) |
| ✅ | **架构重设计：砍掉 HAL，直驱 RK3566** — 单平台 `rider-pi-rk3566`，砍掉 HAL 830 行 → drivers 直驱 667 行 |
| ✅ | **rider-pi-rk3566 代码移植** — 5 Agent 并行, 47 Python + 13 C 文件, 2,485 行 Python + 373 行 C |
| ✅ | **Mock 模式全链路验证** — MiniMQTT broker 自写, 3 服务 (RobotCtrl/Web/UI) 全启动, `http://localhost:6500` 页面正常 |
| ✅ | **Buildroot 集成** — Python3 + Mosquitto + OpenCV 使能, rider-pi 注入 rootfs, `rockdev/update.img` 单固件产出 |
| ✅ | **WiFi 预配置** — wpa_supplicant.conf 写入 overlay, 烧录自动联网 |
| ⬜ | RK3566 实机烧录验证 — 刷 update.img → 开机 → SSH 登录确认 rider-pi 运行 |
| ⬜ | M0 固件实机适配 — RPMsg 通信联调, 电机/舵机控制 |
| ⬜ | 外设接入后 CV/NPU 实机测试 |

### 架构演进

```
旧架构 (2026-04-28):                 新架构 (2026-05-01):
                                    
RPI CM4 / RK3566 双平台             RK3566 单平台 (不兼容树莓派)
    │                                    │
    ├── HAL 接口层 (6 ABC)               ├── drivers/ 直驱 (无 ABC)
    ├── IHALPlugin 工厂                  ├── M0 片内协处理器 (替代 ESP32)
    ├── 3 套实现 (rpi/rk3566/mock)       ├── AI: Kimi/GPT 云端代理
    └── 830 行抽象代码                   └── 667 行直驱代码
```

### rider-pi-rk3566 工程详情

**位置:** `/home/xie/Linux/rider-pi-rk3566/` (已编译进 Buildroot rootfs)

```
rider-pi-rk3566/
├── pyproject.toml             Poetry 依赖
├── Makefile                   dev/test/flash
├── config/default.yaml        单平台配置
├── src/
│   ├── main.py                线程服务编排 (robot/web/ui)
│   ├── common/                400行 (MQTT/Config/Lifecycle/Log/i18n)
│   ├── drivers/               RK3566 直驱
│   │   ├── gpio.py           libgpiod GPIO/按键/RGB
│   │   ├── display.py        DRM/KMS LCD + PIL
│   │   ├── camera.py         V4L2 + rkaiq
│   │   ├── audio.py          ALSA 录音/播放
│   │   ├── npu.py            rknn-toolkit2 NPU 推理
│   │   ├── m0.py             RPMsg → M0 协处理器
│   │   └── mock/             PC 开发模拟
│   ├── vision/               627行 CV 引擎
│   │   ├── engine.py         管线调度 (MQTT + 多模型)
│   │   ├── yolo.py           YOLO on NPU
│   │   ├── face.py           SSD 人脸检测
│   │   ├── gesture.py        MediaPipe 手势
│   │   ├── color.py          HSV 颜色跟踪
│   │   └── qrcode.py         二维码解码
│   ├── ai/                   394行 云端代理
│   │   ├── kimi.py           Kimi 多模态 (文字+图片)
│   │   ├── openai.py         GPT-4V 备选
│   │   ├── stt.py            讯飞语音识别
│   │   ├── tts.py            TTS (云端+本地espeak)
│   │   └── vision_chat.py    截帧→云端语义理解
│   ├── robot/                176行 机器人控制
│   │   ├── controller.py     MQTT→M0 指令桥接
│   │   ├── protocol.py       RPMsg 协议 + 命令常量
│   │   └── models.py         RIDER 参数
│   ├── web/                  171行 Flask Web
│   │   ├── routes.py         12 API → MQTT 桥接
│   │   ├── video_stream.py   MJPEG 推流
│   │   └── templates/        移动端控制页 + 连接页
│   └── ui/                   710行 LCD 界面
│       ├── renderer.py       PIL 渲染引擎
│       ├── menu.py           主菜单状态机
│       └── demoen.py         21 项 Demo 网格
├── m0_firmware/              373行 C (M0 协处理器)
│   ├── protocol.h            A55↔M0 共享协议
│   ├── main.c                FreeRTOS 入口
│   ├── servo.c/motor.c       PWM 舵机/电机
│   └── imu.c/battery.c       I2C IMU/ADC 电池
├── overlay/                  Buildroot rootfs overlay
│   └── etc/
│       ├── init.d/S99rider-pi        开机自启 (pip离线安装+启动)
│       ├── init.d/S50network-info    显示IP
│       └── wpa_supplicant/wpa_supplicant.conf  WiFi预配置
├── docker/minimqtt.py        160行 纯Python MQTT Broker
└── tools/
    ├── post_build.sh         Buildroot编译后注入rider-pi+wheels
    └── buildroot/            Buildroot defconfig 追加配置
```

### Buildroot 编译流程

```
SDK /home/xie/Linux/
    │
    ├── buildroot/configs/rockchip_rk3566_defconfig  ← 追加 Python3/Mosquitto/OpenCV/Overlay
    ├── rider-pi-rk3566/overlay/                     ← S99rider-pi + wpa_supplicant
    ├── rider-pi-rk3566/tools/post_build.sh           ← 编译后注入 rider-pi 代码
    │
    ▼ make -j20
    ├── Python3 + pip (交叉编译 aarch64)
    ├── Mosquitto MQTT Broker
    ├── OpenCV4 + Python bindings
    ├── ALSA lib + utils
    └── rider-pi → /opt/rider-pi/ (post_build.sh)
    │
    ▼ ./mkfirmware.sh
    └── rockdev/update.img  ← 单固件, 烧录即用
```

### Mock 模式验证 (2026-05-01 通过)

| 验证项 | 结果 |
|--------|------|
| 47 Python 语法检查 | ✅ |
| Config 加载 | ✅ platform=mock |
| 10 模块导入链 | ✅ |
| MiniMQTT Broker (自写 160行) | ✅ localhost:1883 |
| Mock GPIO/Display/Camera/M0 | ✅ |
| RobotCtrl 启动 | ✅ MQTT 待命 |
| Flask Web 启动 | ✅ http://localhost:6500 |
| API 响应 | ✅ `{"battery":85,"connected":true}` |
| HTML 页面渲染 | ✅ 移动端控制页正常 |
| lifecycle 信号修复 | ✅ 子线程兼容 |
| paho v2 适配 | ✅ |
| 0 HAL 残留引用 | ✅ |

## 下一步

1. **RK3566 烧录验证** — 刷 update.img → 路由器查IP → SSH 登录 → 确认 rider-pi 服务运行
2. **M0 固件适配** — RPMsg 实机联调, 电机/舵机 PWM 控制
3. **接入外设后测试** — 摄像头 CV/NPU, LCD, 按键
4. **Kimi API 对接** — 配置 key 后测试视觉对话
