# Proposal: fix-rk3566-recovery-bootloop

## Why

烧录后 RK3566 (TSPI 板) 反复进入 recovery 并自动重启，无法进入正常系统。
现象在 `docs/调试进展.md` 里有详细日志：U-Boot 每一轮都打印
`boot mode: recovery (misc)` / `ANDROID: reboot reason: "recovery"`，进入
recovery ramdisk 后短时间内再次 `reboot(RB_AUTOBOOT)`，形成死循环。
这阻塞了 SRS 中 `AC-001` 上电自启 与 `NFR-STAB-001` 30 分钟连续运行
两个工程样机级最关键的验收项，必须先解决。

## What Changes

- 修复 recovery 写 BCB/misc 时块设备尚未 ready 导致写入失败 → recovery
  无法清除 boot flag → 下一次启动 U-Boot 仍按 recovery 入口 → 死循环。
  在 `external/recovery/bootloader.c::set_bootloader_message_block`
  写入前调用 `wait_for_device(MISC_PARTITION_NAME_BLOCK)`。
- 为 recovery 镜像 rootfs 提供专用分区映射，避免 recovery initramfs
  阶段 PARTLABEL 解析时序问题：
  - 在 `device/rockchip/common/post-build.sh` 增加 `RK_RECOVERY_PARTITIONS`
    支持，仅当 target rootfs 为 `*_recovery/target` 时使用 recovery
    专用映射；
  - 在 `device/rockchip/rk356x/BoardConfig-rk3566-tspi-v10.mk` 为本板
    定义 `RK_RECOVERY_PARTITIONS="/dev/mmcblk0p7:/oem:.../mmcblk0p8:/userdata:..."`。
- 修复以 patch 形式落档于 `changes/fix-rk3566-recovery-bootloop/patches/`，
  允许在新解压的同版本 SDK 上原样 `git am` 重放。

## Capabilities

### New Capabilities

- `boot`: RK3566 TSPI 板从上电到正常 rootfs 的启动行为约束，包括
  recovery 标志清除、recovery rootfs 分区映射、normal boot 进入条件。

### Modified Capabilities

（无：本仓库目前没有任何稳态 spec，此 change 创建 `boot` 作为首个
capability。）

## Impact

- 子仓库 `external/recovery`：新增 1 笔 commit (`f3a9621`)，仅修改
  `bootloader.c` 1 行。
- 子仓库 `device/rockchip`：新增 1 笔 commit (`0606b40`)，修改
  `common/post-build.sh` 与 `rk356x/BoardConfig-rk3566-tspi-v10.mk`。
- 不影响 kernel、u-boot、buildroot 仓库历史。
- 不引入新依赖，不改变镜像分区表本身（仅改变 recovery rootfs 内部
  fstab 生成逻辑）。
- 修复后预期 U-Boot 首次进入 recovery 完成动作 → BCB 被清 →
  下一次 cold boot 走 normal 路径 → 进入用户态 `/sbin/init`。
