# 旗舰版 · 七轮需求对照审计

> **历史/固定证据，不是当前状态或排期。** 本文原有结论与命令只在所述基线和配置下成立。新会话请先读[现行实证状态](PROJECT-STATUS.md)、[开发计划](../TASKS.md)及[仓库索引](REPOSITORY-MAP.md)；以 [CORE](../CORE.md) 为产品契约。

**锁定版本 [efd0f851c32d6f54c476ee3bdd0014336f018eb7](https://github.com/weiyu199173/xukong-kouwen/tree/efd0f851c32d6f54c476ee3bdd0014336f018eb7)**。范围为 git ls-files 的 698 个受控文件、提交与远端分支头。审计从基线代码出发，Git 记录依次可查 d4edd6a（单轮）、32aed9e（桌宠文字）、5e2aedb（视觉）、2e55e07 与 05ee967（项目）、19b3654（按编号停止）、82b0b60（迟到刷新）。按入口追踪主要路径，结合配置、注释和本地选择集复测。没有逐行审完全部历史分支、二进制素材或依赖源码。以下路径及行号相对该提交。需求以[产品契约](../CORE.md)为准。本次审计仅涉及文档。后续负责人已复核 1fb37b8 的[架构方向](../ARCHITECTURE.md)和[计划](../TASKS.md)，下方未定参数仍未确定。

**结论。八项首发条件均缺完整验收证据。** 最先要解决的是同一次委托的连续性。例如用户对着小黑洞说“把刚才那个移到左边，等等，换右边”，现有语音、文字 DSH、视觉实验分别有代码，但不能从入口追到同一个会被改口作废、能操作、读回、沉淀经验并由小黑洞汇报的任务。

## 入口追踪

1. **文字**。desktop/host.py:2232–2250、2317–2347 装配互斥的 --dsh 与 --hermes。DSH 需环境密钥与明确前缀。Host._ask_dsh_locked → desktop/assistant/dsh.py:DshGateway → packages/xk-agent/pet.ts:11–33 → agent.ts:47–92 → SDK。文字复用会话，结果到 desktop/pet/web/pet.js:363 的回复分支。不会因文字回复自动投递键鼠。
2. **视觉**。desktop/host.py:2233–2244 的 --visual --dsh 在常规 Host 装配前返回。desktop/dsh_visual/__main__.py:94 起独立解析参数，终端输入目标，单屏采集。__init__.py:preview、VisualModel 将缩略图、单调时间和历史交给独立进程，每帧新 SDK 会话。desktop/control/cli.py:239 supervised → loop.py:113 run，按步提议、复核、确认、输入、新帧。默认预览，--allow-input 仍有人工确认。wait 可本机轮询，done 有用户核实路径。没有确认自动完成质量。
3. **两者的连接**。desktop/assistant/visual_progress.py:55、96 和 host.py:1791 支持同档案进度与按编号停止。由视觉 CLI 主动传 --progress-profile 才共享。记录与撤销请求没有把桌宠指令变为视觉任务。文字工作进度 dsh_project.py:20–59 是另一份数据。
4. **另外两条旧路径**。desktop/__main__.py、control/{cli,model,x11}.py 为直接图文接口与 X11 回归。Host 的 --timeline、--voice-model-dir、--voice-partials 走桌宠语音和时间轴。desktop/timeline.py:1、57–120 是有界诊断事件，不存画面或 PCM。desktop/voice/controller.py:478 起处理本地识别、临时字幕和限时轮次。未见这些事件直接修订上面的 DSH 视觉请求。

## 八项逐项裁决

| 项目 | 可保留的依据 | 需修改、新增或退出的部分 |
|---|---|---|
| A · R2、R6 | desktop/voice/{mic,local_asr,local_kws,deliberate_stop}.py、timeline.py、control/loop.py:54、113、240–278。已具采集、解析、作废和提交后核对构件 | 新接实时音视频与普通图文双路径、视觉短期记忆、语音打断同一输入代次。现有 run 注释明确同步任务。流式计划、自然连续控制、复杂组合输入、动态目标均缺端到端证据 |
| B · R1、R3 | control/model.py:PROMPT、loop.py 的 wait/ask/done、重复和未知结果处理，视觉监督实验可复用 | 单轮单动作、步数上限及人工确认仍在。需目标拆解、工具与视觉切换、预算、自动核验与重规划。保留监督模式做对照，不把人逐步确认当作自主执行 |
| C · R3 | desktop/scheduler/__init__.py:12、265–275、326、420 已有 monitor/summary、时钟、期限和控制回执。desktop/assistant/visual_progress.py 有任务编号 | 当前只读调度和 scheduler/foreground.py 的 CalculatorReviewQueue 不能调度通用子智能体。保留回执与停止隔离，新增父子取消、优先级、交接、资源预算与气泡汇总 |
| D · R3、R4 | desktop/assistant/session.py:174–183 有 notes、recent、results、reminders。dsh_project.py 和 host.py:1408–1484 有单条手写进度、档案隔离和修订检查 | 缺跨模型人格、自动提炼、证据来源、固定与衰减、删除传播、技能适用性验证、整库导出恢复和重启询问。续办备注不能恢复操作授权 |
| E · R5 | desktop/pet/web/{pet,bridge,black-hole,layered-orb}.js、样式、素材与 desktop/native/{windows,macos}_overlay.py 保留。桌宠已区分本地与 DSH 回复 | 状态投影需贯通新任务、人机协作和后台简报。现有动效和逻辑测试不能证明人格成长、视线、物理互动和三平台表现完整 |
| F · R2、R5、R7 | desktop/dsh_visual/__main__.py:46 输入租约，native.py:ForegroundScreen 校验焦点和帧，windows.py:66–83 SendInput、macos.py:87–96 CGEventPost | 实际使用系统输入。缺人与助手同时工作时的冲突感知、协调、只指示不输入、工具避让和干扰测量。不得以双光标外观报通过 |
| G · R6 | packages/xk-agent/package.json、agent.ts:63–91、pet.ts、desktop.patch.yml 已锁 SDK 与 CLI，真实回环测试可跑 | sdk-minimal、固定 deepseek-flash、临时环境、工具关闭。没有通用任务与模型路由贯通。保留安全隔离和上游升级对照，先引入受控工具再退役旧网关 |
| K · R6、R7 | packages/xk-agent/install-check.ts、desktop/native/qa_preflight.py、scripts/check_qa_wheelhouse.py 可用于预检。scripts/prepare_bundle.py:43–55 打包旧应用与 llama-server | 缺旗舰安装与便携整包、内置依赖闭合、签名、更新、迁移和回滚实测。旧 Go 便携版及其发布流程不能充当 DSH 成品 |

## 其他资产与处置

- **保留并隔离**。main.go、chat.go、stream.go、inspect_offline.go、web/、packaging/、eval/ 为旧离线产品和评测资产。site/、docs/media/ 保持原设计。experiments/、desktop/qa/、desktop/smoke/ 只提供其对应实验的证据。
- **退出新产品路径**。desktop/screen_watch.py:56、77、91 仍有固定播报解析和指定监测场景。desktop/execution/{calculator,editor_draft,workflow*}.py、desktop/pet/web/order-demo.js、desktop/grounding/ 中专用案例只作历史回归。保留通用采样、时效检查、抢占和评分思路。先查入口、数据依赖与测试再决定归档，不能直接删整个目录或用户账本。
- **替换连接，保留数据**。desktop/assistant/hermes_gateway.py 与 integrations/hermes/ 仅供迁移对照。desktop/assistant/xieyue_source.py 的显式本地源码静态比较可保留，尚无内置 DSH 专业模块验收。先备份、只读比对、验证回滚，再退出旧入口。
- **不作推断**。未发现足以证明完整记忆管理、插件自主安装、跨平台密钥库、完全本地多模态、用户批准后自更新的端到端证据。不能从 DSH 包名、Go 本地聊天或 UI 素材推导这些功能已交付。

## 配置、依赖与实际冲突

| 位置（基线） | 发现与处理建议 |
|---|---|
| CORE.md 第 4 项职责、ARCHITECTURE.md:7–15、docs/FLAGSHIP-SCENARIO.md | 旧规则将全产品限于纯视觉。R1.5 允许工具协同，场景保留为纯视觉留出测试，混合成绩另记 |
| AGENTS.md:17–21、CONTRIBUTING.md:11、docs/DSH.md:24、31、README.md:42 | 旧规则禁止改上游、把邪月定为可选。R6 允许有依据的集中补丁，邪月为内置目标，完整专业能力不独立阻塞首发 |
| TASKS.md:24 以后、desktop/README.md:3–9、[docs/CORE-ROADMAP.md](https://github.com/weiyu199173/KouWen/blob/54e2aece3c264460c35c49fd105273a4bf97a04c/docs/CORE-ROADMAP.md)、[docs/BLACKHOLE-DESKTOP-REQUIREMENTS.md](https://github.com/weiyu199173/KouWen/blob/54e2aece3c264460c35c49fd105273a4bf97a04c/docs/BLACKHOLE-DESKTOP-REQUIREMENTS.md) | Linux 专项、旧两条主线、Hermes 续接和旧交付规格并存。改用 R7 的八项独立验收，历史编号只作检索 |
| desktop/control/model.py:14–16 与 desktop/dsh_visual/native.py:apply | 提示允许滚动，当前 Win/mac 前台适配仅接受点击与有限键。模型端和执行端需共享平台能力清单，未支持的动作在提议前过滤 |
| packages/xk-agent/package.json、package-lock.json、desktop.patch.yml | DSH 与 SDK 0.3.0-rc.4，Node ^24.22.3 或 >=26.13.1。锁内出现子智能体和语音模块不能证明已加载。补丁禁用文件、持久终端、MCP 资源等。不得直接解除全部限制。升级逐项验证接口、工具、网络、依赖声明和退出行为 |
| desktop/dsh_visual/requirements.txt、desktop/native/requirements.txt、desktop/execution/requirements-native.txt、desktop/voice/{requirements-asr,mic-requirements}.txt | Pillow、Xlib、PyObjC、PySide6、pywinauto、sherpa-onnx、sounddevice 等分平台分用途。范围版本与 QA 锁不能替代产品锁。检查各架构 wheel、模型资产、许可、签名和无开发环境安装 |
| packages/xk-agent/README.md、desktop/dsh_visual/__main__.py:94 起 | 整屏可能走 Files 并远端留存。本地删除不证明远端撤回。需分别披露处理范围、保留策略和适配器能力。禁止上传真实个人资料做 QA |
| .github/workflows/{agent-checks,portable,release-usb}.yml | 存在 PR、路径过滤和手动发布配置。仓库文件不能证明服务已启用。本次未更改工作流、发布设置或启动 Actions |

## 分支与验证

[493 个远端头快照](https://github.com/weiyu199173/KouWen/blob/54e2aece3c264460c35c49fd105273a4bf97a04c/docs/FLAGSHIP-REFS.md)含 main，201 个在基线祖先链，16 个有明确摘取来源，276 个需另查等效性。最近 DSH 批次 27 个头中 16 个有来源记录，11 个保留分支，见[逐组依据](DSH-CHECKPOINT.md)。1ad4abb 的 AGENT_FILES 缺 install-check.ts，检查签名前先对齐启动清单。其余旧分支不凭日期或标题判断可合并性。此次没有合入任何代码分支。

本轮 Linux 本地复测，Node 24.22.3。Python 选择集 524 项，518 通过，6 跳过。系统 Python 离屏补跑两个 Qt 模块 14 项通过，覆盖其中 5 个跳过项，不重复累计。旧 test_real_local 缺固定模型文件，仍未测。npm test 8 项通过，自检 failed 为空。桌宠与观察相关 JS 201 项通过。文档调整后另跑 source_check 39 项和 test_boundaries 2 项通过。未测真实 API、Win11、macOS、真实用户硬件并发、Go 旧版全套及安装升级。测试只能证明对应组件。以下需要先准备本机 Python 依赖、语音模型、Xvfb、Qt 与锁定 Node 依赖。

```sh
(cd packages/xk-agent && node cli.ts --check-install && npm test)
XK_TEST_VISUAL_X11=1 XK_PREVIEW_MODEL="$ASR_MODEL_DIR" python3 -m unittest -v $(find desktop/control desktop/dsh_visual desktop/assistant desktop/scheduler -name 'test*.py') desktop.test_visual_progress desktop.test_recent_dialogue_review desktop.native.launcher_startup_test desktop.voice.test_passive_empty_feedback desktop.voice.test_caption_expiry desktop.test_host desktop.test_timeline desktop.voice.test_partials scripts.test_agent_task desktop.smoke.native_test scripts.test_check_qa_wheelhouse
QT_QPA_PLATFORM=offscreen /usr/bin/python3 -m unittest desktop.control.test_short_text_widgets desktop.control.test_offline_chord_reference
node --test desktop/pet/tests/test*.cjs desktop/qa/check_qt_pet_observer.cjs desktop/qa/check_order_pet_preview.cjs
```

## 留待复核

- 未给出停止时延、可接受输入干扰、模型费用、最低硬件和首发成功率。先测分布和失败样本，再冻结标准。
- 原始画面、录音保存期限，跨设备同步，隐含意图主动执行的权限，非响应多久允许抢占，扩展来源信任规则，紧急停止的独立入口仍待定。
- 未核实目标服务实时流能力、服务端删除承诺或所有依赖再分发条件。按模型版本、平台、渠道分别验证。
- 涉及跨重启的默认策略按 R3，已有明确持续授权如何在升级后再验证仍需设计。专业插件和安装器的具体版本、最低系统沿用兼容性测试参考，不能推断为已验收。
