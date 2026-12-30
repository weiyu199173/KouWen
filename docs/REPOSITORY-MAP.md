# KouWen · 仓库文件分区与文档索引

**2026-12-31 当前实证入口：** [C3 真人里程碑](C3-LIVE-MILESTONE-20261231.md)，[集成与软件验证](C3-LINUX-INTEGRATION-20261231.md)。从最新 main 开发；检查点分支为只读回退证据，旧 R9、C1/C2 及实验文件不作现行目标路径。

此索引解决“代码在哪里、哪些资料仍可作为开发依据”。它不定义新需求，也不复制开发计划。以 [START-HERE](../START-HERE.md) 开始；[CORE](../CORE.md) 决定产品要求，[PROJECT-STATUS](PROJECT-STATUS.md) 是主线实证状态，[TASKS](../TASKS.md) 是七阶段 × 八小目标唯一编号、当前优先级和验收。文件路径为仓库相对路径。原 [xukong-kouwen](https://github.com/weiyu199173/xukong-kouwen) 为只读存档，禁止在其中进行新的开发。

**07:24 全库文档交叉复核：** 以 b72473e（102 份已跟踪 Markdown 含中文旧兼容页）为基线，复查启动/贡献/模型优先/许可、桌面/声源/原生/任务与 QA 当前入口、历史阶段计划和固定实验。现行入口统一跳转 CORE/TASKS/PROJECT-STATUS、交互与 NOCA 评估；历史实验/USB兼容/官网快照不重写其证据。未来每个小步按用户要求在真实可见入口验证后更新受影响说明。

**2026-12-29 最终视觉权威：** [VIS](VIS.md) 与 [旧视觉清退记录](VIS-CANONICAL-CLEANUP-20261229.md)。Horizon 唯一光场、四款最终配色及深浅实色界面；重复的开发快照、旧 renderer/贴图与专属旧实验仅存固定 Git 历史，禁止再引用为现行设计。

**2026-12-30 全界面唯一正式来源：** [VIS](VIS.md)、[统一材质](VIS-INTERFACE-SYSTEM-20261229.md)、[唯一启动向导](NATIVE-STARTUP-GUIDE-20261229.md)。当前代码仅保留六步向导 `desktop/qa/native_startup_guide.py`、共享 `desktop/native/vis_theme.py`、唯一 `docs/echo/tokens.json`、生成的 Web CSS；旧单页和过渡视觉只留固定 Git 提交，禁止复制或恢复。

## 1. 分清四类文件

| 类别 | 最常用文件 | 使用方法 |
|---|---|---|
| 规范与入口 | [START-HERE](../START-HERE.md)、[CORE](../CORE.md)、[AGENTS](../AGENTS.md)、[CONTRIBUTING](../CONTRIBUTING.md)、[ARCHITECTURE](../ARCHITECTURE.md)、[DSH](DSH.md)、[MODEL-FIRST](MODEL-FIRST.md)、[桌宠交互对齐](PET-INTERACTION-ALIGNMENT-20261224.md) | 当前规则和目标设计；架构是目标，不是运行能力证明。`CLAUDE.md`、`GEMINI.md` 等工具适配入口只引导到 START-HERE，不另写计划。 |
| 当前证据与待做 | [PROJECT-STATUS](PROJECT-STATUS.md)、[TASKS](../TASKS.md)、[README](../README.md) | 查看锁定代码基线、目前实现、通过/失败/未测与七阶段 × 八目标的当前编号。README 面向使用者的展示不是另一份进度裁决。每次开发结束更新受影响项，不复制整页到其他文件。 |
| 主线增量与固定历史证据 | [KOUWEN-MIGRATION](KOUWEN-MIGRATION.md)、[FREEFALL-FUSION](FREEFALL-FUSION.md)、[NOCA-REUSE-ASSESSMENT](NOCA-REUSE-ASSESSMENT-20261224.md)、[FLAGSHIP-AUDIT](FLAGSHIP-AUDIT.md)、[DSH-CHECKPOINT](DSH-CHECKPOINT.md) | 依提交与命令复现。前三个融合接点、旧基线、历史反例都保留；历史“下一步”只记录当时判断，不凌驾最新 TASKS。 |
| 历史、试验、兼容与素材 | 下列目录/专题；[THIRD-PARTY](THIRD-PARTY.md)、[BINARY-NOTICES](BINARY-NOTICES.txt)、[LICENSE](../LICENSE) | 查来源、测试、构件、历史 UI 或许可证。不是首发要求。不可直接删除用户数据、已有测试、素材和旧证据；保留路径与 Git 链接，待证明所有依赖、迁移与授权后再决定实际退出运行入口。 |

## 2. 源码与测试的物理分区

合入前分支冻结、快照校验与未合实验分区见 [当前实证恢复卡](PROJECT-STATUS.md#合入前仓库快照与分支清点2026-12-24)；不以分支名称或日期推断已合。官网 gh-pages 是部署快照，不参与生产代码合并；独立语音接管视觉 preview 只作候选说明。

历史复审代码基线 `72864982003bdaa9c146e884a8183ad494ad661d` 当时共 715 个受控文件；A 组清理当时为 606 个受控文件（冻结文档基线 717 − 112 + 1 清理记录）。这些是历史清理计数，不是当前分支文件数；实际删除是历史材料，未退运行时。以下分区不是说每个文件都已接通；识别实现应从实际调用者、配置及测试反追。

| 目录 / 文件 | 责任、历史边界及入口 |
|---|---|
| [`packages/xk-agent/`](../packages/xk-agent/) | 旗舰 DSH 锁版 SDK/CLI 及本地桥：`agent.ts`、`pet.ts`、`cli.ts`、`desktop.patch.yml`、`install-check.ts`、npm 依赖锁与回环测试。新增通用 Agent 能力优先核对官方/实验模块、许可与真实加载清单。不引入第二 Brain。 |
| [`desktop/host.py`](../desktop/host.py)、[`desktop/assistant/`](../desktop/assistant/) | 本地桌宠宿主、语音/字入口、授权边界、委托/项目/进度、DSH stdio，以及显式 SQLite 笔记提醒和旧服务对照。有真实调用链和历史兼容路径。`delegation.py` / `dsh.py` / `visual_progress.py` / `dsh_project.py` 是阶段 1 关键接点。`hermes_gateway.py` 等只作迁移对照，不作为旗舰新能力。 |
| [`desktop/voice/`](../desktop/voice/)、[`desktop/timeline.py`](../desktop/timeline.py)、[`desktop/grounding/`](../desktop/grounding/) | 本地录音、唤醒、听写、候选和时间证据；通用时序/几何可以复用。内置订单、固定业务样例只用于合成测试，不构建产品业务路由。 |
| [`desktop/dsh_visual/`](../desktop/dsh_visual/)、[`desktop/control/`](../desktop/control/) | DSH 看屏模型建议、监督 CLI、通用原生 Win/mac/X11 驱动与读回、执行前校验；旧独立图文接口/X11 运行路径是对照，不代替统一 DSH 入口。不能从可选 `--allow-input` 推断已有后台控制，平台验收分别记账。 |
| [`desktop/pet/`](../desktop/pet/)、[`desktop/native/`](../desktop/native/) | 原角色、绘制/动画、样式、窗口外壳及交互投影；保持原角色及已确认交互。现行快捷/同轨简报投影见 `pet-interaction.css`、`task-briefing.js`、[Linux 入口](../desktop/native/linux-overlay.md)，明确隔离的 `desktop/qa/pet_brief_native_fixture.py` 只读虚构事件。真实状态从宿主事件映射，逻辑与原生视觉测试分开；夹具不代表真实多任务、设备/模型或其它平台验收。 |
| [`desktop/scheduler/`](../desktop/scheduler/)、[`desktop/execution/`](../desktop/execution/)、`desktop/screen_watch.py`/`observation_*.py` | 旧调度、只读监看、回执/权限/队列与专用执行器实验；复用一般机制并保留历史回归。计算器、业务固定流程与监看样例不能替代模型决策或多任务真正接线。 |
| [`desktop/qa/`](../desktop/qa/)、[`desktop/smoke/`](../desktop/smoke/)、`desktop/**/test_*` / `*_test.py`、[`eval/`](../eval/)、[`experiments/`](../experiments/) | 评分器、合成屏幕、独立验证、故障注入、历史样本/实验；测试答案留在评分器，不可接进规划提示、业务规则或生产驱动。注明模拟、真实服务与真机。 |
| [`integrations/hermes/`](../integrations/hermes/) | 早期 Hermes 专业插件/网关迁移参考，静态邪月分析不能宣称 DSH 内置完整能力；未来按 CORE 使用 DSH，不扩展独立旧运行时。 |
| 根目录 `*.go`、`go.mod`、[`web/`](../web/)、[`packaging/`](../packaging/)、[`scripts/`](../scripts/) | Go 旧 USB/离线预览、旧构建与工程工具；`scripts` 也有现行 QA/分支工具，按调用者鉴别。旧 Go/llama-server 可复现包不是 Python/Node/DSH 旗舰安装包。旧用户资料需安全迁移后才退役。 |
| [`.github/`](../.github/) | 基础 PR 检查、旧便携工程构建、旧私有发布门槛和贡献模板。不改变线上权限/发布配置等，GitHub Page 成功不能证明应用验收。 |
| [`site/`](../site/)、[`docs/media/`](media/) | 官网源码、静态概念演示、原角色图片/README 品牌素材和静态测试。站点 UI 不读取真实屏幕/语音或执行操作，`gh-pages` 是部署快照不是开发分支。只改事实说明与导航也不等于部署，部署需单独授权。 |

运行状态、密钥、录音录屏、SDK 临时目录、个人档案、npm 安装缓存、生成物与模型权重不进入源码提交。原有 `.gitignore` 及权限规则继续适用，不为移除历史目录清空档案或清理他人工作树。

## 3. 文档导航与历史目录

**现行入口见第 1 节。** A 组获准将 112 份历史材料移出当前工作树，原文保留于[公开冻结源码树 54e2aec](https://github.com/weiyu199173/KouWen/tree/54e2aece3c264460c35c49fd105273a4bf97a04c)。逐文件原路径、原 blob、分类和恢复方法集中在 [清理记录](CLEANUP-20261222.md)；历史引用指向冻结提交，而不是假称历史路线仍在当前开发树。旧 URL 保留必要的六个导航文件，不提供另一份计划。

| 文档组 | 现行位置 / 查阅方式 |
|---|---|
| 现行实证、任务、架构 | [PROJECT-STATUS](PROJECT-STATUS.md)、[TASKS](../TASKS.md)、[CORE](../CORE.md)、[START-HERE](../START-HERE.md)、[ARCHITECTURE](../ARCHITECTURE.md) 与第 1 节规则 |
| 负责人开发细节与外部候选 | [DEVELOPMENT-ALIGNMENT-20261222](DEVELOPMENT-ALIGNMENT-20261222.md)：13 题与三组补问、候选固定源码、许可与边界。不是新 CORE、TASKS 或完成证据；每轮先按 START-HERE 检查最新主线。 |
| 双线融合、隔离预拼与历史六岗分工 | [固定四批候选索引](https://github.com/weiyu199173/KouWen/tree/91d1be2b058455ec1786399fc3b1403c6b259822/experiments/puzzle-assembly)、[感知预拼](https://github.com/weiyu199173/KouWen/commit/bd566c1c212126fefdc9e13253b529a15ca61c04)、[记忆与交付预拼](https://github.com/weiyu199173/KouWen/commit/754b91462010c48a3bd12996b3d99443eb48c79b)、[阶段 2 已确认分工](STAGE2-TEAM-PROPOSAL-20261223.md)。独立分支的候选/合成契约不是已接主线；六岗是当时确认的历史安排，当前三名原生子智能体及优先级以 TASKS 为准。 |
| 固定证据与迁移 | [FLAGSHIP-AUDIT](FLAGSHIP-AUDIT.md)、[DSH-CHECKPOINT](DSH-CHECKPOINT.md)、[KOUWEN-MIGRATION](KOUWEN-MIGRATION.md)、[FREEFALL-FUSION](FREEFALL-FUSION.md)：保留实际来源、当前 probe 及失败反例。早期报告以冻结原文索引 |
| 保留的旧入口 | [CORE-STATUS](CORE-STATUS.md)、[CORE-ROADMAP](CORE-ROADMAP.md)、[BLACKHOLE-ACCEPTANCE-DELIVERY](BLACKHOLE-ACCEPTANCE-DELIVERY.md)、[BLACKHOLE-DESKTOP-REQUIREMENTS](BLACKHOLE-DESKTOP-REQUIREMENTS.md)、[HERMES-ASSISTANT-VALIDATION](HERMES-ASSISTANT-VALIDATION.md)、[LEGACY-USB-PREVIEW](LEGACY-USB-PREVIEW.md) 已缩为历史导航，原文不丢。 |
| 旧路线、G/M 号报告与评测结果 | [逐文件清单](CLEANUP-20261222.md) 或冻结的 [docs 历史树](https://github.com/weiyu199173/KouWen/tree/54e2aece3c264460c35c49fd105273a4bf97a04c/docs)、[历史评测输出](https://github.com/weiyu199173/KouWen/tree/54e2aece3c264460c35c49fd105273a4bf97a04c/eval/results)。这些不是新任务或当前入口。 |
| 仍由 QA/打包实际使用的资料 | [FLAGSHIP-SCENARIO](FLAGSHIP-SCENARIO.md)、[POINTING-CASES](POINTING-CASES.json)、[POINTING-HELD-OUT](POINTING-HELD-OUT.json)、[嵌套复现](experiments/g01-terminal-feedback/REPRODUCE.md)、[USB 说明](USB说明.md)、[使用说明](使用说明.md)。不能因清理旧报告同时删除实际输入。 |
| 模块运行/QA 入口 | [desktop/README](../desktop/README.md)、[xk-agent/README](../packages/xk-agent/README.md)、[voice/README](../desktop/voice/README.md)、[TIMELINE](../desktop/TIMELINE.md)、[control/README](../desktop/control/README.md)、[native/README](../desktop/native/README.md)、[qa/README](../desktop/qa/README.md)：运行前核对实际代码、参数、范围与权限。 |
| 素材与许可 | [OFFICIAL-HOME](OFFICIAL-HOME.md)、[`media/`](media/)、[THIRD-PARTY](THIRD-PARTY.md)、[BINARY-NOTICES](BINARY-NOTICES.txt)、[`licenses/`](licenses/)、[根 LICENSE](../LICENSE)：设计证据及原许可。 |

## 4. 文件整理维护原则

- A 组仅按负责人确认的精确历史白名单清理，保留冻结原文、必要旧链接、实际测试/输入、构建/资产路径和 Git 历史。B/C 运行时退役没有授权，不能借此清理。新文件按职责落地：现行状态 PROJECT-STATUS，开工优先级 TASKS，规则 CORE/START-HERE，新增具体证据记录到对应专题，并由 PROJECT-STATUS 链接版本。
- 后续若发现重复或过时文件，先在本索引注明其角色与版本，查所有引用/脚本/测试/页面/分发清单；只在有安全替代、链接迁移、数据恢复、验证与适当授权时实际移动、删除或停用。对历史“下一步”用当时的时间/提交标记，而不是反复改旧证据。
- 每轮开发之前重新锁 main，检查未提交成果和分支差异；开发后只更新受影响的事实及当前阻塞。不用文件数量、代码行、测试总数、子智能体数量换算里程碑完成度。
