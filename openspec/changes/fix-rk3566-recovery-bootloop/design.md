# Design: fix-rk3566-recovery-bootloop

## Context

调试日志（详见 `docs/调试进展.md`）显示 RK3566 TSPI 板烧录后陷入 recovery
死循环：

```
U-Boot SPL ...
  boot mode: recovery (misc)
  ANDROID: reboot reason: "recovery"
  -> recovery ramdisk /init
     S40_recovery -> /usr/bin/recovery
     ... 短时间后 reboot(RB_AUTOBOOT)
重新回到 U-Boot SPL ...   # 死循环
```

关键观察：

1. 显示链路、kernel、rootfs 均能挂起来，`fb0` 已绑定，屏幕显示正常 →
   不是早期启动失败。
2. 重启发生在 Wi‑Fi 启动**之前**，因此排除此前怀疑的 `S36load_wifi_modules`。
3. 死循环根因是：**recovery 进入后无法清除 misc/BCB 的 boot 标志**，
   下一次 U-Boot 仍按 recovery 入口。
4. 为什么清不掉？`external/recovery` 当前实现里
   `set_bootloader_message_block` 直接 `fopen(MISC_PARTITION_NAME_BLOCK)`，
   但 recovery initramfs 内 `/dev/block/by-name/misc` 设备节点出现得比
   recovery 用户态启动慢，`fopen` 失败 → BCB 没被清掉 → 重启又回 recovery。
5. 进一步的 PARTLABEL 路径在 recovery rootfs 里时序也不稳定：
   `RK_EXTRA_PARTITIONS` 用于 normal rootfs，包含 PARTLABEL 形式的 fstab 项；
   recovery rootfs 阶段 udev 规则与 normal 不同，等不到这些 PARTLABEL 节点，
   会拖慢/阻塞 recovery 启动。

基线版本：

| 仓库 | 修复前 HEAD |
|------|-------------|
| `external/recovery` | `157ebeb Stop checking misc volume` |
| `device/rockchip`   | `b083402 tspi-v1.0` |

## Goals / Non-Goals

**Goals:**

- 让 recovery 完成职责后能可靠清除 misc/BCB 标志，下次 cold boot 走
  normal 路径。
- 让 recovery rootfs 自身有一组无 PARTLABEL 依赖的稳定挂载映射，避免
  recovery 阶段被 fstab 卡住。
- 修复以可重放的 patch 形式落档，新机器/新 SDK 解压后能 `git am` 复现。

**Non-Goals:**

- 不修改镜像分区表本身（partition layout 不动）。
- 不动 recovery 的核心逻辑（不改 `recovery.c` 主循环，不改
  `RB_AUTOBOOT` 调用）。
- 不解决 Wi‑Fi 自启相关问题（已在另一处临时屏蔽 `S36load_wifi_modules`，
  待 normal boot 稳定后再单独立 change）。
- 不改 kernel 与 u-boot。

## Decisions

### D1：在 `set_bootloader_message_block` 写前调用 `wait_for_device`

**选择**：在 `bootloader.c::set_bootloader_message_block` 内 `fopen` 前
调用 `wait_for_device(MISC_PARTITION_NAME_BLOCK)`。

**为什么**：

- 项目里已经存在 `wait_for_device` 工具函数（`get_bootloader_message_block`
  侧已使用），语义清楚、零额外依赖。
- 修复点 1 行，影响面最小。

**替代方案及取舍**：

- 改 udev 规则保证 `misc` 节点先出来 → 影响面大，需要在 buildroot 层动；
  与"最小修复"目标不符。
- 在 `recovery.c` 主流程里 retry → 入侵主逻辑，且其他调用链一样会受
  时序问题影响。

### D2：为 recovery rootfs 引入独立的 `RK_RECOVERY_PARTITIONS`

**选择**：

- `device/rockchip/common/post-build.sh::fixup_fstab` 检测当前
  `TARGET_DIR` 是否匹配 `*_recovery/target/` 目录；如果是且
  `RK_RECOVERY_PARTITIONS` 非空，则改用它替代 `RK_EXTRA_PARTITIONS`
  生成 fstab。
- `device/rockchip/rk356x/BoardConfig-rk3566-tspi-v10.mk` 为本板定义：
  `RK_RECOVERY_PARTITIONS="/dev/mmcblk0p7:/oem:${RK_OEM_FS_TYPE}@/dev/mmcblk0p8:/userdata:${RK_USERDATA_FS_TYPE}"`

**为什么**：

- recovery rootfs 走的是 initramfs/简化 udev，PARTLABEL 解析时序不稳；
  直接用 `/dev/mmcblkXpY` 块节点最稳定。
- 通过环境变量隔离 normal 与 recovery 两套 fstab，不影响主系统挂载。
- 命中条件用目录后缀匹配，避免误判（其他板不设置该变量就走原逻辑）。

**替代方案及取舍**：

- 在主 fstab 里硬编码 `/dev/mmcblkXpY` → 会让其他参与 normal boot 的
  板子失去 PARTLABEL 抽象，破坏跨板可移植性。
- 在 recovery 启动脚本里 `mount -t auto` → 写法分散、出错难定位；
  在 buildroot 阶段生成 fstab 更可控。

### D3：以 `git format-patch` 形式落档，patches 与 OpenSpec 文档同库

**选择**：

- 使用 `git format-patch -1 <commit>` 导出标准 mailbox 格式 patch。
- patch 放在 `changes/fix-rk3566-recovery-bootloop/patches/` 目录。
- patch 与 proposal/design/tasks/specs 同住 `docs` 仓库，整体推 GitHub。

**为什么**：

- patch 自带 commit message + 作者 + 父 commit hash，新环境可
  `git am` 完整还原，不需要原仓库历史。
- 文档+patch 一起走，等于把"修了什么 + 为什么"绑在一起。
- 避免为每个改动过的子仓库（recovery、device/rockchip）单独建
  GitHub 仓库（每个都要传上游历史，不划算）。

**替代方案及取舍**：

- 把每个子仓库都推到 GitHub → 成本高、协作分裂、价值低。
- 仅记录 commit hash → 失去可重放能力，新 SDK 上无法直接还原。

## Risks / Trade-offs

- [Risk] **新解压 SDK 与 patch 基线不一致** → 应对：在 tasks.md 与
  README 中显式记录基线 commit (`157ebeb`、`b083402`)；冲突时由人解决。
- [Risk] **`wait_for_device` 在某些极端 case 下仍超时** → 应对：超时
  日志会被打印；recovery 可被人工再次触发；需要再扩展 retry 才考虑
  立新 change。
- [Risk] **目录后缀匹配 `*_recovery/target/*$` 误判** → 应对：仅在
  `RK_RECOVERY_PARTITIONS` 非空时启用，主线路径不受影响。
- [Trade-off] recovery rootfs 的 fstab 与 normal rootfs 走两套配置，
  长期看会增加维护点；但当前为换取稳定性是合理代价。

## Migration Plan

1. 在新 SDK 上：
   ```
   cd external/recovery && git am .../patches/0001-*.patch
   cd device/rockchip   && git am .../patches/0002-*.patch
   ```
2. 重新执行 `./build.sh recovery && ./build.sh`，烧录验证。
3. 回滚：
   ```
   git -C external/recovery reset --hard HEAD~1
   git -C device/rockchip   reset --hard HEAD~1
   ```
   或对工作树用 `git apply -R` 反向应用 patch。

## Open Questions

- 后续是否需要把 recovery 进入条件本身收敛（比如 `S40_recovery` 自动
  拉起 `/usr/bin/recovery` 是否对样机演示是必要的）。当前 change 不
  覆盖此问题。
