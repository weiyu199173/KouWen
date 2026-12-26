# 上游完整源码锁（2026-12-26）

> 当前复核后的共同候选与实际编译证据见 [恢复卡](../docs/CURRENT-UPSTREAM-HANDOFF-20261226.md)、[上游审计](../docs/UPSTREAM-REVIEW-20261226.md)。官方完整 DSH alpha.2 产物已校验、独立 P7/外观软件兼容，真实配对另验；Freefall 库编译与 type seam 已验，真实 Portal/owner/新帧时钟/释放待证。[新版完整实施计划](../docs/DEVELOPMENT-PLAN-UPSTREAM-20261226.md)。

这里记录**完整上游源码树的 Git 引用**，不是重新打包的运行时、安装器、第二主控或已验收的产品功能。两条 `160000 commit` gitlink 固定不可变提交；常规克隆、构建、启动不初始化它们。具体角色仍遵守 [CORE](../CORE.md)、[TASKS](../TASKS.md) 和 [实证索引](../docs/PROJECT-STATUS.md)。本片不替换既有正式 P7 插件、alpha.1 启动/回退兼容门、权限、桌宠渲染和生产依赖锁。

| 源 / 角色 | 当前源码固定版本 | 许可 |
| --- | --- | --- |
| DSH 完整官方桌面和生态的下一代底座 | [0.4.0-alpha.2 / 22f5e5b](https://github.com/deepseek-ai/deepseek-harness/tree/22f5e5ba5fe4990824a6d5101e75d752763d9ac0) | [上游 MIT](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/LICENSE) |
| Freefall 完整源码储备、按需选择能力模块 | [a85dec96](https://github.com/walidboulanouar/freefall/tree/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a)，核对时的上游 HEAD；不是稳定 tag | [上游 MIT](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/LICENSE) |

精确 commit、tree、原 LICENSE blob 与旧证据见 [source-lock.json](source-lock.json)。保留 Freefall v0.3.1 稳定 tag 的提交及更早的提取锁，并记录 NOCA/Cua Driver 已评估精确参考；后两者没有引入运行时。XCap 未在本片建立新锁。上游文件中的独立第三方许可证和资产条件仍由上游原样保留；顶层 MIT 不替代它们。

## 只获取源码时

普通克隆保持未初始化。以下是开发者**主动选择**获取原始源码的命令，执行前需有网络与足够磁盘空间；不启动或安装任何东西，不获取个人配置。仅在干净的开发 checkout 执行，不在已配置的官方桌面目录执行。

```sh
git ls-tree HEAD -- upstreams/deepseek-harness upstreams/freefall
git submodule update --init --checkout --depth 1 -- upstreams/deepseek-harness upstreams/freefall
git -C upstreams/deepseek-harness rev-parse HEAD HEAD^{tree}
git -C upstreams/freefall rev-parse HEAD HEAD^{tree}
```

应该与清单里的 commit/tree 逐项一致。不要用 `--remote`、浮动 branch 或最新 tag 自动替换本锁。`.gitmodules` 的 `update = none` 使普通 update 不进入这两个储备；上面的显式 `--checkout` 才允许获取。某个上游网络或资产不可用时停止，不以其它版本替代、不影响既有 P7。

## 本次证据和仍未验事项

独立云端实际从两个公开上游执行 `git fetch --depth=1 --filter=blob:none origin <exact-sha>`，返回精确 commit object、树分别 26526、1051 个 tracked paths，顶层 LICENSE blob 与官方文件一致，无嵌套 gitlink。DSH 仅取 commit/tree 元数据，没有完整展开 26526 路径。Freefall 随后实际从同一个精确提交物化全部 1051 个 tracked paths，39 MiB、0 缺失、clean worktree、tree 相符，没有安装、执行或另引运行时。候选 Git 确认两项为精确 gitlink，禁止 HTTPS/file 传输时普通 `submodule update --init` 也实际跳过两项；没有默认下载。本片的源码/npm、Linux 预览 feed 证据不替代官方产物独立锁。完整构建、额外大资产/LFS、跨平台和 alpha.2 插件行为仍要独立核验；换入生产前还需同一桌面会话、权限、Stop、历史和回退检验。

后续逐模块择用时，完整 DSH 仍是唯一任务/会话权威；Freefall 提供能用的感知、音频、操作、验证等部件，不并行启动第二 Brain、代理、执行器、默认云服务或默认采集/输入。既有实际 Windows 单屏前台 SendInput 与 lossless 原图路径不照搬 alpha.2 PostMessage DPI 和 low-detail preset 的修正；Live 模式仍不本轮开启。
