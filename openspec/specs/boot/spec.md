# boot Specification

## Purpose

定义 RK3566 (TSPI 板) 从上电到正常 rootfs 的启动行为约束，包括 recovery
boot flag 的清除时序、recovery rootfs 的分区映射策略，以及 normal boot
的进入与稳定性要求。

## Requirements
### Requirement: Recovery 必须在写 BCB/misc 前等待块设备就绪

系统 SHALL 在 recovery 用户态写入 misc/BCB（bootloader message）前
确认目标块设备节点已经就绪，避免 recovery 因写失败而无法清除自身的
boot flag。

实现入口：`external/recovery/bootloader.c::set_bootloader_message_block`，
在 `fopen(MISC_PARTITION_NAME_BLOCK, "wb")` 前调用
`wait_for_device(MISC_PARTITION_NAME_BLOCK)`。

#### Scenario: recovery 完成后清除 BCB 成功

- **WHEN** 系统从 U-Boot 进入 recovery 并执行 `/usr/bin/recovery`
- **THEN** recovery 写 misc/BCB 不再因块设备未就绪而失败
- **AND** 下一次 cold boot 时 U-Boot 不再读取到 `recovery` boot reason

#### Scenario: misc 块设备短暂未就绪

- **WHEN** recovery 进入 `set_bootloader_message_block` 时
  `MISC_PARTITION_NAME_BLOCK` 节点尚未出现
- **THEN** `wait_for_device` 会阻塞直至节点出现或超时
- **AND** 出现后才执行 `fopen` 写入

### Requirement: Recovery rootfs 必须使用与 normal rootfs 相互隔离的分区映射

系统 SHALL 允许 board 级配置在生成 recovery rootfs 的 fstab 时使用
独立的分区映射变量 `RK_RECOVERY_PARTITIONS`，以避免 recovery initramfs
阶段 PARTLABEL 节点解析时序不稳定导致挂载阻塞。

实现入口：

- `device/rockchip/common/post-build.sh::fixup_fstab` 在判断当前
  `TARGET_DIR` 匹配 `*_recovery/target/*$` 且 `RK_RECOVERY_PARTITIONS`
  非空时，使用 `RK_RECOVERY_PARTITIONS` 替代 `RK_EXTRA_PARTITIONS` 生成
  fstab 项；
- `device/rockchip/rk356x/BoardConfig-rk3566-tspi-v10.mk` 为 RK3566
  TSPI 板提供 `RK_RECOVERY_PARTITIONS` 默认值。

#### Scenario: 生成 recovery rootfs 的 fstab

- **WHEN** buildroot 执行 `post-build.sh` 且 `TARGET_DIR` 为
  `<board>_recovery/target/`
- **AND** `RK_RECOVERY_PARTITIONS` 非空
- **THEN** fstab 中的 oem/userdata 挂载使用 `/dev/mmcblk0p7`、
  `/dev/mmcblk0p8` 等显式块路径，而非 PARTLABEL

#### Scenario: 生成 normal rootfs 的 fstab

- **WHEN** buildroot 执行 `post-build.sh` 且 `TARGET_DIR` 不匹配
  recovery 目录
- **THEN** 仍按既有 `RK_EXTRA_PARTITIONS` 行为生成 fstab

#### Scenario: 未配置 RK_RECOVERY_PARTITIONS 的板子

- **WHEN** 当前 board 未声明 `RK_RECOVERY_PARTITIONS`
- **THEN** recovery rootfs 仍按 `RK_EXTRA_PARTITIONS` 行为生成
- **AND** 不影响其他 board 的现有行为

### Requirement: 烧录后系统必须在不发生死循环的前提下进入 normal boot

系统 SHALL 在烧录完成后的首次启动序列里，至多经过一次 recovery
入口即返回到 normal boot 路径，并稳定进入用户态 `/sbin/init`。

#### Scenario: 烧录后第一次上电

- **WHEN** 完成镜像烧录并冷启动
- **THEN** U-Boot 即便初次以 `recovery (misc)` 入口进入，recovery
  也能成功清除 BCB
- **AND** 紧随的下一次启动进入 normal rootfs，不再回到 recovery

#### Scenario: 进入 normal boot 后保持稳定

- **WHEN** 系统已进入 normal rootfs 并启动主服务
- **THEN** 不应在 30 分钟内因 recovery 死循环复发而重启

### Requirement: 修复必须以可重放 patch 的形式落档

系统 SHALL 将 recovery 死循环修复以 `git format-patch` 标准 mailbox
patch 的形式保存于 `openspec/changes/<change>/patches/`，并在 change
文档中记录基线 commit，以便在新解压的同版本 SDK 上原样重放。

#### Scenario: 在新 SDK 上重放修复

- **WHEN** 新解压的 SDK 中 `external/recovery` HEAD 为
  `157ebeb` 且 `device/rockchip` HEAD 为 `b083402`
- **AND** 操作者执行 `git am` 应用 change 目录下两份 patch
- **THEN** 两个仓库分别新增一笔与原 commit 等价的提交
- **AND** 重新构建出的镜像具备本 change 的完整修复行为

