# KouWen · 仓库文件分区与文档索引

此索引解决“代码在哪里、哪些资料仍可作为开发依据”。它不定义新需求，也不复制开发计划。以 [START-HERE](../START-HERE.md) 开始；[CORE](../CORE.md) 决定产品要求，[PROJECT-STATUS](PROJECT-STATUS.md) 是主线实证状态，[TASKS](../TASKS.md) 是当前优先级和验收。文件路径为仓库相对路径。原 [xukong-kouwen](https://github.com/weiyu199173/xukong-kouwen) 为只读存档，禁止在其中进行新的开发。

## 1. 分清四类文件

| 类别 | 最常用文件 | 使用方法 |
|---|---|---|
| 规范与入口 | [START-HERE](../START-HERE.md)、[CORE](../CORE.md)、[AGENTS](../AGENTS.md)、[CONTRIBUTING](../CONTRIBUTING.md)、[ARCHITECTURE](../ARCHITECTURE.md)、[DSH](DSH.md)、[MODEL-FIRST](MODEL-FIRST.md) | 当前规则和目标设计；架构是目标，不是运行能力证明。`CLAUDE.md`、`GEMINI.md` 等工具适配入口只引导到 START-HERE，不另写计划。 |
| 当前证据与待做 | [PROJECT-STATUS](PROJECT-STATUS.md)、[TASKS](../TASKS.md)、[README](../README.md) | 查看锁定代码基线、目前实现、通过/失败/未测与下一项任务。README 面向使用者的展示不是另一份进度裁决。每次开发结束更新受影响项，不复制整页到其他文件。 |
| 主线增量与固定历史证据 | [KOUWEN-MIGRATION](KOUWEN-MIGRATION.md)、[FREEFALL-FUSION](FREEFALL-FUSION.md)、[FLAGSHIP-AUDIT](FLAGSHIP-AUDIT.md)、[DSH-CHECKPOINT](DSH-CHECKPOINT.md) | 依提交与命令复现。前三个融合接点、旧基线、历史反例都保留；历史“下一步”只记录当时判断，不凌驾最新 TASKS。 |
| 历史、试验、兼容与素材 | 下列目录/专题；[THIRD-PARTY](THIRD-PARTY.md)、[BINARY-NOTICES](BINARY-NOTICES.txt)、[LICENSE](../LICENSE) | 查来源、测试、构件、历史 UI 或许可证。不是首发要求。不可直接删除用户数据、已有测试、素材和旧证据；保留路径与 Git 链接，待证明所有依赖、迁移与授权后再决定实际退出运行入口。 |

## 2. 源码与测试的物理分区

复审代码基线 `72864982003bdaa9c146e884a8183ad494ad661d` 共 715 个受控文件（之后添加/修改文档不改变代码基线）。以下分区不是说每个文件都已接通；识别实现应从实际调用者、配置及测试反追。

| 目录 / 文件 | 责任、历史边界及入口 |
|---|---|
| [`packages/xk-agent/`](../packages/xk-agent/) | 旗舰 DSH 锁版 SDK/CLI 及本地桥：`agent.ts`、`pet.ts`、`cli.ts`、`desktop.patch.yml`、`install-check.ts`、npm 依赖锁与回环测试。新增通用 Agent 能力优先核对官方/实验模块、许可与真实加载清单。不引入第二 Brain。 |
| [`desktop/host.py`](../desktop/host.py)、[`desktop/assistant/`](../desktop/assistant/) | 本地桌宠宿主、语音/字入口、授权边界、委托/项目/进度、DSH stdio，以及显式 SQLite 笔记提醒和旧服务对照。有真实调用链和历史兼容路径。`delegation.py` / `dsh.py` / `visual_progress.py` / `dsh_project.py` 是阶段 1 关键接点。`hermes_gateway.py` 等只作迁移对照，不作为旗舰新能力。 |
| [`desktop/voice/`](../desktop/voice/)、[`desktop/timeline.py`](../desktop/timeline.py)、[`desktop/grounding/`](../desktop/grounding/) | 本地录音、唤醒、听写、候选和时间证据；通用时序/几何可以复用。内置订单、固定业务样例只用于合成测试，不构建产品业务路由。 |
| [`desktop/dsh_visual/`](../desktop/dsh_visual/)、[`desktop/control/`](../desktop/control/) | DSH 看屏模型建议、监督 CLI、通用原生 Win/mac/X11 驱动与读回、执行前校验；旧独立图文接口/X11 运行路径是对照，不代替统一 DSH 入口。不能从可选 `--allow-input` 推断已有后台控制，平台验收分别记账。 |
| [`desktop/pet/`](../desktop/pet/)、[`desktop/native/`](../desktop/native/) | 原角色、绘制/动画、样式、窗口外壳及交互投影；保持设计。真实状态从宿主事件映射，逻辑与原生视觉测试分开，旧 QA fixture 不代表目标系统实测。 |
| [`desktop/scheduler/`](../desktop/scheduler/)、[`desktop/execution/`](../desktop/execution/)、`desktop/screen_watch.py`/`observation_*.py` | 旧调度、只读监看、回执/权限/队列与专用执行器实验；复用一般机制并保留历史回归。计算器、业务固定流程与监看样例不能替代模型决策或多任务真正接线。 |
| [`desktop/qa/`](../desktop/qa/)、[`desktop/smoke/`](../desktop/smoke/)、`desktop/**/test_*` / `*_test.py`、[`eval/`](../eval/)、[`experiments/`](../experiments/) | 评分器、合成屏幕、独立验证、故障注入、历史样本/实验；测试答案留在评分器，不可接进规划提示、业务规则或生产驱动。注明模拟、真实服务与真机。 |
| [`integrations/hermes/`](../integrations/hermes/) | 早期 Hermes 专业插件/网关迁移参考，静态邪月分析不能宣称 DSH 内置完整能力；未来按 CORE 使用 DSH，不扩展独立旧运行时。 |
| 根目录 `*.go`、`go.mod`、[`web/`](../web/)、[`packaging/`](../packaging/)、[`scripts/`](../scripts/) | Go 旧 USB/离线预览、旧构建与工程工具；`scripts` 也有现行 QA/分支工具，按调用者鉴别。旧 Go/llama-server 可复现包不是 Python/Node/DSH 旗舰安装包。旧用户资料需安全迁移后才退役。 |
| [`.github/`](../.github/) | 基础 PR 检查、旧便携工程构建、旧私有发布门槛和贡献模板。不改变线上权限/发布配置等，GitHub Page 成功不能证明应用验收。 |
| [`site/`](../site/)、[`docs/media/`](media/) | 官网源码、静态概念演示、原角色图片/README 品牌素材和静态测试。站点 UI 不读取真实屏幕/语音或执行操作，`gh-pages` 是部署快照不是开发分支。只改事实说明与导航也不等于部署，部署需单独授权。 |

运行状态、密钥、录音录屏、SDK 临时目录、个人档案、npm 安装缓存、生成物与模型权重不进入源码提交。原有 `.gitignore` 及权限规则继续适用，不为移除历史目录清空档案或清理他人工作树。

## 3. 文档导航与历史目录

**优先读第 1 节现行索引。** 下列专题是保留的证据/使用参考，不要从文件名中的“当前/首发/路线/M/G”推断仍有效；如文档和现行规则冲突，以 CORE 与项目实际代码为准并记录差距。

| 文档组 | 路径与说明 |
|---|---|
| 历史目标、旧路线、旧首版规格 | [CORE-STATUS](CORE-STATUS.md)、[CORE-ROADMAP](CORE-ROADMAP.md)、[AUTONOMOUS-DESKTOP](AUTONOMOUS-DESKTOP.md)、[BLACKHOLE-DESKTOP-REQUIREMENTS](BLACKHOLE-DESKTOP-REQUIREMENTS.md)、[BLACKHOLE-ACCEPTANCE-DELIVERY](BLACKHOLE-ACCEPTANCE-DELIVERY.md)、[DESKTOP-REAL-WORK-ACCEPTANCE](DESKTOP-REAL-WORK-ACCEPTANCE.md)、[FLAGSHIP-SCENARIO](FLAGSHIP-SCENARIO.md) — 历史验证设计。按现行 R7/MODEL-FIRST 重新取证，旧专项流程不得成为新需求。 |
| 历史基线与合并核对 | [FLAGSHIP-AUDIT](FLAGSHIP-AUDIT.md)、[FLAGSHIP-REFS](FLAGSHIP-REFS.md)、[DSH-CHECKPOINT](DSH-CHECKPOINT.md)、[DESKTOP-ENGINEERING-PROOF](DESKTOP-ENGINEERING-PROOF.md)、`REVIEW-*.md`、[VISUAL-REVIEW](VISUAL-REVIEW.md)、[LINUX-CONTROL-REVIEW](LINUX-CONTROL-REVIEW.md) — 固定提交与分支证据；旧库远端分支清单不能视为当前待合入队列。 |
| 旧 Hermes/离线/原生试验 | [SUPERVISED-HERMES](SUPERVISED-HERMES.md)、[HERMES-ASSISTANT-VALIDATION](HERMES-ASSISTANT-VALIDATION.md)、[LINUX-FIRST](LINUX-FIRST.md)、[LINUX-FOREGROUND](LINUX-FOREGROUND.md)、[OFFLINE-PLAN](OFFLINE-PLAN.md)、[OFFLINE-REVIEW](OFFLINE-REVIEW.md)、[OFFLINE-SHIFT-TAB](OFFLINE-SHIFT-TAB.md)、[LEGACY-USB-PREVIEW](LEGACY-USB-PREVIEW.md)、[USB 说明](USB说明.md) — 旧操作参数或旧发布条件不能直接使用。 |
| 指代、语音、动作、记忆专项记录 | `G01-*` 到 `G10-*`、`POINTING-*`、`VOICE-*`、`OBSERVATION-*`、[LOCAL-TASK-REVIEW](LOCAL-TASK-REVIEW.md)、[READ-ONLY-RESULT-QUERIES](READ-ONLY-RESULT-QUERIES.md)、[`docs/experiments/`](experiments/) — 固定案例、反例、测量和复现；仅验证各自能力，不是“新任务清单”。 |
| 模块运行/QA 入口 | [desktop/README](../desktop/README.md)、[xk-agent/README](../packages/xk-agent/README.md)、[voice/README](../desktop/voice/README.md)、[TIMELINE](../desktop/TIMELINE.md)、[control/README](../desktop/control/README.md)、[native/README](../desktop/native/README.md)、[qa/README](../desktop/qa/README.md) — 运行前看实际代码、参数、范围和版本；带网络/屏幕/键鼠的步骤须另具本次许可。 |
| 素材与许可 | [OFFICIAL-HOME](OFFICIAL-HOME.md)、[`media/`](media/)、[THIRD-PARTY](THIRD-PARTY.md)、[BINARY-NOTICES](BINARY-NOTICES.txt)、[`licenses/`](licenses/)、[根 LICENSE](../LICENSE) — 原设计证据、MIT 授权和第三方边界。不得为清理而替换美术、删署名或许可证。 |

## 4. 文件整理维护原则

- 本次保留所有历史路径和内容，只对易误导入口做事实/导航校正和历史标签。不批量搬动 docs、文件夹、测试、构建/资产路径或改写 Git 历史。新文件按职责落地：现行状态 PROJECT-STATUS，开工优先级 TASKS，规则 CORE/START-HERE，新增具体证据记录到对应专题，并由 PROJECT-STATUS 链接版本。
- 后续若发现重复或过时文件，先在本索引注明其角色与版本，查所有引用/脚本/测试/页面/分发清单；只在有安全替代、链接迁移、数据恢复、验证与适当授权时实际移动、删除或停用。对历史“下一步”用当时的时间/提交标记，而不是反复改旧证据。
- 每轮开发之前重新锁 main，检查未提交成果和分支差异；开发后只更新受影响的事实及当前阻塞。不用文件数量、代码行、测试总数、子智能体数量换算里程碑完成度。
