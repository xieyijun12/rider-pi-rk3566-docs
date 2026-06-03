# Tasks: fix-rk3566-recovery-bootloop

> 说明：该 change 描述的修复**已经在本地完成并 commit**。本 tasks 列表
> 既追溯已完成动作（带 `[x]`），又记录在新 SDK 上重放时应执行的步骤。

## 1. 调试与定位

- [x] 1.1 收集失败启动日志（`log.log` / `log1.log` / `log2.log`），确认
      死循环发生位置在 `boot mode: recovery (misc)` → recovery 用户态 →
      `reboot(RB_AUTOBOOT)`
- [x] 1.2 排除显示子系统、kernel、Wi‑Fi 自启脚本作为主因
- [x] 1.3 定位根因：recovery 写 misc/BCB 时块设备未就绪 + recovery
      rootfs 的 PARTLABEL 时序不稳

## 2. external/recovery 修复

- [x] 2.1 在 `bootloader.c::set_bootloader_message_block` 写入前调用
      `wait_for_device(MISC_PARTITION_NAME_BLOCK)`
- [x] 2.2 提交 commit `f3a9621 recovery: wait for misc before clearing
      the boot flag.`（基于 `157ebeb`）
- [x] 2.3 用 `git format-patch -1 f3a9621` 导出
      `patches/0001-recovery-wait-for-misc-before-clearing-the-boot-flag.patch`

## 3. device/rockchip 修复

- [x] 3.1 在 `common/post-build.sh::fixup_fstab` 增加
      `RK_RECOVERY_PARTITIONS` 分支，按 `TARGET_DIR` 是否匹配
      `*_recovery/target/*$` 切换分区映射
- [x] 3.2 在 `rk356x/BoardConfig-rk3566-tspi-v10.mk` 为本板定义
      `RK_RECOVERY_PARTITIONS="/dev/mmcblk0p7:/oem:...@/dev/mmcblk0p8:/userdata:..."`
- [x] 3.3 用 `sh -n` / `bash -n` 做语法检查通过
- [x] 3.4 修复 `post-build.sh` 可执行权限（曾被改成 644 导致 buildroot
      `Permission denied`）
- [x] 3.5 提交 commit `0606b40 rk3566: add recovery-specific partition
      mounts.`（基于 `b083402`）
- [x] 3.6 用 `git format-patch -1 0606b40` 导出
      `patches/0002-rk3566-add-recovery-specific-partition-mounts.patch`

## 4. 烧录验证

- [x] 4.1 全量重新构建：`./build.sh recovery && ./build.sh && ./mkfirmware.sh`
- [x] 4.2 烧录后冷启动：观察首次进入 recovery 后能否清掉 BCB
- [x] 4.3 第二次冷启动验证：U-Boot 不再读取到 `recovery` boot reason
- [x] 4.4 进入用户态 `/sbin/init` 后保持稳定（对应 spec
      `boot.AC: 烧录后系统必须在不发生死循环的前提下进入 normal boot`）

## 5. 在新 SDK 上重放 patch（迁移指引）

- [ ] 5.1 解压同版本 SDK：`tspi_linux_sdk_repo_20240131.tar.gz`
- [ ] 5.2 确认基线：
  - `external/recovery` HEAD == `157ebeb Stop checking misc volume`
  - `device/rockchip`   HEAD == `b083402 tspi-v1.0`
- [ ] 5.3 应用 patch：
  ```
  git -C external/recovery am .../patches/0001-*.patch
  git -C device/rockchip   am .../patches/0002-*.patch
  ```
- [ ] 5.4 全量构建并烧录验证（重复 4.1–4.4）

## 6. 文档归档

- [x] 6.1 在 `docs/调试进展.md` 中记录最终结论与下一步
- [ ] 6.2 本 change 经验证稳定运行 ≥ 30 分钟后执行
      `openspec archive fix-rk3566-recovery-bootloop`，将 boot capability
      并入主 specs
