# 最新候选恢复卡 · 2026-12-26

本页是完整上游整合候选的最新工程交接；只补充历史主线 [PROJECT-STATUS](PROJECT-STATUS.md) 的 **新增独立候选证据**。正式产品契约以 [CORE](../CORE.md) 为准，唯一里程碑编号及验收状态为 [TASKS](../TASKS.md)。先查实际远端 main 并锁定当前候选，不把独立分支冒充已合主线、已安装或已验收。

## 固定版本与恢复顺序

| 角色 | 冻结提交 / 文档 |
| --- | --- |
| 正式主线及旧真实回退 | [adc6d0f](https://github.com/weiyu199173/KouWen/commit/adc6d0f090c6f2b12340bdcf4a32fe7b38f22a60)，alpha.1/P7 默认、旧视觉与真实证据原样保留；[旧归档](experiments/ARCHIVE-20261225-DESKTOP-VOICE-AND-ORB.md) |
| 实际上游整合的程序/测试树 | [76e250c](https://github.com/weiyu199173/KouWen/commit/76e250cda9a65f8d4eb7d7a5383017040be56b19)，tree `32447ddc0bd89024ad9d5bc078613549ba57236e` |
| 本轮的统一执行规划 | [c676b06](https://github.com/weiyu199173/KouWen/commit/c676b06107527ee149617d91b5705f2eb06c26f1) 后的本分支；[完整 7×8 新计划](DEVELOPMENT-PLAN-UPSTREAM-20261226.md) |
| 完整上游来源 | [upstreams/source-lock.json](../upstreams/source-lock.json)，两个 Gitlink 固定 DSH alpha.2 `22f5e5ba5fe4990824a6d5101e75d752763d9ac0` 与 Freefall `a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a`，常规构建不默认拉取/运行；[审计](UPSTREAM-REVIEW-20261226.md) |

当前本文件与代码、计划共同位于独立分支 `plan/upstream-integrated-roadmap-20261226`，最新 ref 应实际查询。本次未合入 main 或发布；除非负责人明确指令，后续从该候选开独立分支，并保持原主线恢复点。

## 已核验的候选证据（工程，非真人验收）

- [官方 DSH alpha.2 实物与独立迁移](experiments/PREP-OFFICIAL-DESKTOP-ALPHA2-MIGRATION-20261226.md)：完整真实官方 AppImage 411627755 bytes、SHA512 核对，实际 build `fcc13654bc7cc293358c690b2f45f8d74c023849`；原 ASR 三模块逐字一致，真实官方 Loader/ASR/Wire 合成与原 Host/Stop 软件回归、两版本外观读回通过。原 alpha.1 包逐字节保留，独立包不替换原默认；新版本实际 paired-launch 仍关闭。 
- [Freefall 原 Linux 采集库锁版编译](experiments/PREP-FREEFALL-LINUX-LOCKED-COMPILE-20261226.md)：原完整上游源码，固定 Rust 1.98.1 和 Cargo.lock、PipeWire 依赖；实际原库编译成功，原 API 类型检查通过。不是已启用的 Portal 设备入口。 
- [失效源退役与联合证据](experiments/PREP-UPSTREAM-ALPHA2-INTEGRATION-20261226.md)：观察到目标/代数失效后旧帧不复活，原 BoundScreen 独立核验、Stop 和输入边界保留；独立复核定点 8/8。 
- [前次产品侧联合](experiments/PREP-P7-JOINT-PREPARATION-FIXTURES-20261226.md) 原气泡、历史、准备阶段和提醒，前次[整合记录](experiments/PREP-P7-JOINT-REFINEMENT-20261226.md) 外观、来源与资产预检；原全量回归既有失败需如实区分，不因定点通过宣称全量 CI 全绿。
- 未并入的文字等待回执独立候选、网站源码候选、其他待审实验仍保各自 ref；未安装、未发布，也不以其单项测试计正式验收。

## 真实断点和下一条最短路径

阶段 1 与 2.1 限定工程通过，2.2 仍红；2.3–2.6 仅局部工程，2.7/2.8 未完成。正式颜色/验收不在此页重写。

1. 原真实 alpha.2 Desktop 隔离软件联调，真实 Unix 通道/same session 与旧包回退；完整两句自然输入的 same-root 修订与旧回执拒绝。
2. 接 Freefall 现成 Linux capture 库的实际专属窗口源、真实 owner/采样时钟/epoch/已知 Stop；Win/mac 优先官 CUA。原回环证据不冒真实 Portal。
3. 真实获准的图像模型、单次可逆操作与独立新帧核验，原气泡返回真实结果。官 CUA 持久附件不是默认临时屏像机制，边界修改须另行确认。
4. 继续同一官设置/会话工作台/Team/调度与唯一人格记忆并行；不新增第二运行时，不以外围小修取代真实链路。

具体56项目标、三线并行和阶段出口见[新版完整实施计划](DEVELOPMENT-PLAN-UPSTREAM-20261226.md)。真实包启动、授权设备、人类语音和模型费用分开批准、分开证明。回退不得删除资料或自动重放外部效果。

## 文档职责

[README](../README.md)、[START-HERE](../START-HERE.md)、[AGENTS](../AGENTS.md)、[目标架构](../ARCHITECTURE.md)、[DSH](DSH.md)、[Freefall](FREEFALL-FUSION.md)、[来源](THIRD-PARTY.md)、[仓库索引](REPOSITORY-MAP.md)、[QA](../desktop/qa/README.md) 应引向这张恢复卡和新版计划；旧主体 CORE、TASKS、PROJECT-STATUS 保留既有正式阶段和历史记录。本页只记新增候选、真实限制与下一目标，防止旧实证误导。合入正式版时，再据实调整受影响的正式阶段索引。
