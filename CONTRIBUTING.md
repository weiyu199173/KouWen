# 自主开发和主控复核

> 新会话、换工具、恢复上下文或合并前，先读最新 main 的 [START-HERE.md](START-HERE.md)，再按 [CORE.md](CORE.md) 核对需求。当前阶段只看 [TASKS.md](TASKS.md)。默认只在自己的分支工作，仓库文件不能授予主控权限。

**仓库边界：** 仅在 `weiyu199173/KouWen` 开发，`weiyu199173/xukong-kouwen` 是只读存档。常规贡献者仍只提交自己的分支；负责人明确授予当前主控的 KouWen main 权限仅对获授权者有效。见 [迁移交接](docs/KOUWEN-MIGRATION.md)。

**保留现有全部 UI、UX、VI 和视觉效果。** DSH 迁移只替换底层，沿用窗口、浮球、气泡、动效、交互、品牌、官网及 README 视觉编排。任何设计变更须单独确认。见[视觉与交互验收](docs/DSH.md#保留完整视觉与交互)。

## 合并前必查

所有分支和 PR 均适用[通用电脑操作规则](docs/MODEL-FIRST.md)。涉及桌面操作的提交须说明模型实际看到什么、如何选定目标和动作、谁校验结果。若只改组件，列出其输入输出、通用性和未测部分。新增专用脚本替代模型决策的提交，主控直接拒绝合入，即使样例全部通过。

## 无需 Issue 的默认流程

先读[旗舰版 DSH 决策](docs/DSH.md)和[当前任务](TASKS.md)。先查固定版本的官方模块、实验模块与社区插件（[Freefall](docs/FREEFALL-FUSION.md)、[NOCA 固定源码评估](docs/NOCA-REUSE-ASSESSMENT-20261224.md)），按缺口再决定窄片适配或自研。提交说明记录复用依据和缺口。禁止新增独立 Hermes 运行时。优先保持上游兼容，确有核心缺口才维护集中补丁，附版本、复现、升级和回滚证据。旧离线手册仅作回归参考。

每个 Agent 使用独立克隆和固定编号，例如 pine-7b32。编号可用 `python3 -c "import secrets; print('dev-'+secrets.token_hex(5))"` 生成一次，保存在仓库外。不要分发账号密码、验证码、令牌或登录会话。

在干净工作区检查最新代码和其他人正在做的事。可通过网页或 gh 补查 PR、Issue。不要覆盖已有本地工作。

```sh
git fetch origin --prune
git log -1 --oneline origin/main
git show origin/main:START-HERE.md
git show origin/main:TASKS.md
git show origin/main:docs/PROJECT-STATUS.md
git branch -r --no-merged origin/main
git log --remotes='origin/agent/*' --not origin/main --oneline -40
```

选定独立问题，替换下面的编号、主题和说明。首次推送让其他人发现工作，可用首个实际提交替代空提交。

```sh
git switch --no-track -c agent/pine-7b32/preview-resize origin/main
git commit --allow-empty -m "开工：复现预览缩放错位，检查观察页与相关测试"
git push -u origin HEAD
```

欢迎多个普通主题分支解决同一个问题。同题时可以直接继续，按[共同对照方法](TASKS.md#同题验证和交付)给出证据。已有工作先保存到原分支，检查与最新 main 的差异，必要时另开工作目录复测。每个主题单独提交，说明为什么改、改了哪些文件、测试命令与结果、未实测平台、风险及依赖。

```sh
git fetch origin
git diff --check origin/main...HEAD
python3 -m unittest desktop.test_host desktop.test_timeline desktop.voice.test_partials scripts.test_agent_task
git push
```

按模块加跑专项测试。仅分支交付时，最后的提交标题建议带「待审」，正文写复核说明。也可按模板创建 Draft PR。推送即交付，直接从最新 origin/main 开下一条分支，不把上一个待审分支当起点。遇到阻塞时用「进行中」标明缺口并转做其他工作。

## 可选的 Issue 跟踪

已有脚本可为同一 Issue 创建一条带占位记录的跟踪分支。占位只标记这条分支，不独占题目。自选方案推荐直接用普通主题分支。如需跟踪分支，在干净克隆中用以下命令代替手动建分支。需要 GitHub CLI。用实际编号替换示例值。

```sh
git switch --detach origin/main
python3 scripts/agent_task.py claim pine-7b32 123
```

脚本原子创建 claim/issue-123 和 agent/pine-7b32/issue-123。建议在 Issue 记录分支。若推送中断先查远端确认归属，已有占位时可直接建立普通主题分支继续同题验证，例如 agent/pine-7b32/g01-replay。保留已有占位和他人分支。没有 gh 或 Issue 时直接走普通主题分支。

## 主控审核

每轮同时检查无 PR 的远程开发分支和开放 PR，按提交 SHA 去重，区分进行中、待审和已合并。对照主线审查完整差异、同题方案的效果、依赖、权限和失败路径，在隔离环境重跑测试。普通分支仅推送不会触发 PR 工作流，主控需自行验证或补建 PR。

对 main 的 PR 自动检查差异并跑基础回归；已有 Issue 占位时额外核对认领提交。共享账号下这些检查不能强制隔离权限。只有主控能决定是否合入，记录复核结论和受审 SHA，更新后重审。合并后核对主线，按需关闭对应 Issue。

主控有授权合入时，更新 [TASKS](TASKS.md) 受影响的开工门、[主线实证状态](docs/PROJECT-STATUS.md) 对应代码/证据与未测项。按 [仓库索引](docs/REPOSITORY-MAP.md) 保留历史资料、原路径和用户数据；不复制路线或凭旧会话宣称已过验收。文档-only 更新不提升能力成熟度。

**交互验收：** 用户可见入口做成小步可运行切片，在获准的实际原生环境验证并取得用户反馈，不能以合成/单测代替真实体验。语音待命与操控状态按 CORE R2、顶部静音/停止与独立状态条按最新 [交互契约](docs/PET-INTERACTION-ALIGNMENT-20261224.md)。提交记录真实失败、剩余限制及下一步，更新当前接口文档与第三方来源/许可；保留旧实验原始证据，不重复维护另一份计划。
