# Rider-PI / RK3566 会话记忆（2026-05-20）

## 目的
这是给新会话快速接手用的工程记忆文件。当前工作重点不是再分析旧树莓派脚本，而是围绕 TSPI RK3566 Linux SDK 落地 Rider-PI 目标系统，并推进实机验证。

## 当前目录角色
当前目录：`/home/xie/Linux`

这是 TSPI RK3566 Linux SDK 根目录，包含：
- `buildroot/`：Buildroot 系统构建树
- `rockdev/`：固件输出目录，已有 `update.img`
- `app/`：SDK 自带应用
- `docs/`：SDK 说明文档
- `.repo/`：repo 管理元数据

当前目录下关键固件产物：
- `rockdev/update.img`

## 本次新增文档
本次会话已将 RK3566 目标系统 SRS 放到：
- `/home/xie/Linux/rk3566_rider_pi_srs.md`

这份 SRS 是当前最重要的需求基线，定位如下：
- 文档类型：内部开发用 SRS
- 平台：TSPI RK3566 定制板
- 基线：以 RK3566 新架构为准
- 范围：完整复刻 Rider-PI 主系统能力
- 不纳入本轮主体：课程 demo / Notebook
- 验收等级：工程样机级

## 本次确认过的架构结论
1. 主控平台：TSPI RK3566 Linux
2. 控制形态：RK3566 Linux 主控 + 实时控制侧（M0 或等效）
3. 服务通信：MQTT 总线
4. 模块边界：
   - Drivers
   - RobotCtrl
   - VisionEngine
   - Behavior / Mode Manager
   - WebAPI
   - LCDUI
   - AudioService
   - AIService
   - Common / Infra
5. 只有 RobotCtrl 可以直接向执行机构下发运动命令
6. 课程 demo 不作为首轮样机验收主体

## 从旧系统到新系统的定位
旧系统源码主要在 Windows 目录：
- `C:\project\结构桌面机器人\亚博-Rider-PI\2.源码\大程序\RaspberryPi-CM4-main-newnewV3.5\RaspberryPi-CM4-main\`

旧系统资料中最重要的整理文件有：
- `/home/xie/Linux/docs/rider-pi-reference/AGENTS.md`
- `/home/xie/Linux/docs/rider-pi-reference/engineering_plan.md`
- `/home/xie/Linux/docs/rider-pi-reference/hal_interfaces.py`
- `/home/xie/Linux/docs/rider-pi-reference/mqtt_topics.yaml`
- `/home/xie/Linux/docs/rider-pi-reference/config_schema.yaml`

这些文件来自 Windows 侧 `C:\project\结构桌面机器人\亚博-Rider-PI` 的关键文档副本，已复制到 WSL 侧便于新会话直接阅读。

如果新会话需要理解“旧功能有哪些、为什么迁移、之前做到了什么”，先读上面这些文件，再读本目录下的 SRS。

## 截至本次会话的工程状态
根据已整理资料，项目状态可概括为：
- 已完成：
  - 旧 Rider-PI 代码与功能梳理
  - RK3566 路线确认
  - SDK 目录识别
  - 目标系统 SRS 编写
  - Buildroot 集成思路与 update.img 产物确认
- 待确认 / 待推进：
  - RK3566 实机烧录验证
  - 开机后网络与服务实际拉起验证
  - M0 / 控制侧协议联调
  - 摄像头 / NPU / LCD / 按键 / 音频实机验证
  - Web / Vision / Behavior / RobotCtrl 主链路闭环验证

## 新会话建议阅读顺序
1. `/home/xie/Linux/rk3566_rider_pi_srs.md`
2. `/home/xie/Linux/docs/rider-pi-reference/AGENTS.md`
3. `/home/xie/Linux/docs/rider-pi-reference/engineering_plan.md`
4. `/home/xie/Linux/docs/rider-pi-reference/hal_interfaces.py`
5. `/home/xie/Linux/docs/rider-pi-reference/mqtt_topics.yaml`
6. `/home/xie/Linux/docs/rider-pi-reference/config_schema.yaml`
7. 如需理解旧功能来源，再看旧树莓派源码目录下 `app/` 与 `demos/`
8. 如需理解 SDK 落地，检查当前目录下 `buildroot/`、`rockdev/`、`app/`

## 下一步最合理的工作
优先级建议：
1. 以 `/home/xie/Linux/rk3566_rider_pi_srs.md` 为需求基线
2. 在新会话里继续产出 implementation plan
3. 明确 Linux SDK 中 Rider-PI 代码实际集成点（overlay / post-build / init 脚本 / rootfs 注入位置）
4. 验证 `rockdev/update.img` 是否包含 Rider-PI 运行所需代码与启动项
5. 推进实机烧录与 P0 验收链路

## 注意事项
- 当前 `/home/xie/Linux` 不是 Rider-PI 专用仓库，而是 TSPI Linux SDK 根目录
- 这里已经有 `rockdev/update.img`，说明存在过至少一次构建产物
- 当前没有在这个目录里直接看到 `rider-pi-rk3566` 工程名目录，后续需要确认代码实际注入位置
- 原 Windows 侧 `亚博-Rider-PI` 目录不是 git 仓库
