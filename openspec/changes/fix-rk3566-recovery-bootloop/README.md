# fix-rk3566-recovery-bootloop

修复 RK3566 (TSPI 板) 烧录后进入 recovery 死循环的问题。

- proposal.md — 改动动机与影响范围
- design.md — 关键决策与替代方案
- specs/boot/spec.md — boot capability 的增量需求
- tasks.md — 已完成步骤与新 SDK 上的重放指引
- patches/ — `git format-patch` 导出的两笔提交，可在同版本 SDK 上 `git am` 重放
