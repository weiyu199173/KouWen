# 两条产品主线 · 当前能力与缺口

> **历史/固定证据，不是当前状态或排期。** 本文原有结论与命令只在所述基线和配置下成立。新会话请先读[现行实证状态](PROJECT-STATUS.md)、[开发计划](../TASKS.md)及[仓库索引](REPOSITORY-MAP.md)；以 [CORE](../CORE.md) 为产品契约。

> 旗舰版已转向 [DSH](DSH.md)，当前桌宠多轮、项目续办与看屏实验见[开发交接](DSH-CHECKPOINT.md)。下文为迁移前基线，不作为当前排期或新接线规范。

依据[产品契约](../CORE.md)，当前通用操作以 [Linux 视觉控制核心](../desktop/control/README.md) 为准。已移除 Host 默认计算器、编辑器和自有草稿窗执行绑定。下方专用试验记录仅作历史对照。

当前首项是[真实模型看屏决策与读回](MODEL-FIRST.md)。Host 已移除附近事件专用录入、Mousepad 自动化和对应启动参数。现有监看账本和用户文件不变。隔离环境中的固定步骤只作回归，不能证明通用能力。

上一轮监看控制基线为 [fdd7b13](https://github.com/weiyu199173/xukong-kouwen/commit/fdd7b13)。[Linux 验收](LINUX-FIRST.md)及[32 个分支的取舍与复验](LINUX-CONTROL-REVIEW.md)记录该轮增量。下一步按[两条主线](CORE-ROADMAP.md)并行验证。完整指代操作尚未跑通。[体验与复现](SUPERVISED-HERMES.md)列出启动步骤和上游版本。

## Linux 当前可复现的进度

- [无 API 第一轮复核](OFFLINE-REVIEW.md)覆盖全部 14 张任务卡。Linux 可选终端改口、跨窗本机重看和桌宠最新阶段查询已接入。文字备注由用户明确录入。网页时间轴的语音指向与持续采样尚未接入独立视觉控制循环。Qt 短文本与组合键、流式分片和会话委托仍需验证实际执行路径。

- [18 个视觉与桌宠分支已集成](VISUAL-REVIEW.md)。本机核对窗支持文字改口，模型等待有截止时间。隔离 X11 已实测决策期间切窗、提交后切窗和真实按键读回。模型和人工确认采用替身。尚未实现实时语音控制此循环、自动跨窗归因或无监督连续操作。
- `desktop.host --visual` 可显式选择 `--progress-profile`，同档案桌宠通过“查看看屏进度”读取最近一次主动记录的状态。无自动续做或 Hermes 记忆同步。

- [DeepSeek Flash 图文接口](../desktop/control/README.md)已接入。离线测试以假密钥和回环替身验证请求、坐标变化、真实隔离 X11 输入与新画面读回。官方服务尚未实测。首次有密钥时先运行三张合成图，随后用虚构桌面做只读核对。没有真实 API 证据前，不报告模型准确率、延迟或费用。

- 正式入口已能在同一私有档案中查询监看状态，并按任务发出停止请求。原进程可另行确认当前采样处理结束，定时简报继续。[启用与复核方法](../desktop/SCREEN-WATCH.md)。
- 隔离 X11 验收已覆盖键鼠录入、丢失保存提示后重启读回、焦点转移和遮挡阻断。正式 Host 尚未具备通用跨窗录入能力。
- 语音手势与监督期绑定。Hermes 撤回与服务端结果分开显示。语音测试使用合成输入，Hermes 使用本地测试服务，真实模型和设备仍待验收。

## 与持续工作目标的差距

[九项能力](AUTONOMOUS-DESKTOP.md)和[旗舰场景](FLAGSHIP-SCENARIO.md)是长期验收基准。当前未验证三程序纯视觉并行、后台窗口持续可见、单套键鼠抢占恢复、离席委托、全程免手操作和多小时结算。整屏共享不保证能看见被遮挡的内容。定时提醒也不能证明已具备持续监视与执行任务的能力。

## 01　实时多模态自主电脑操作系统

**进度：M0 有可用的任务回放，M1 正在做只读对齐。** 目前可以回看「当时发生了什么」，还不能让系统可靠选择「这条」。

| 环节 | main 上的证据 | 缺口及失败处理 |
| --- | --- | --- |
| 看窗口 | [观察页](../desktop/pet/web/timeline.js) 的 sample、remember | 授权后可选单窗口或整屏，目标约 5 帧/秒，变化压缩、短时缓存。源鼠标依赖实验接口。轨道编号无法证明窗口和控件身份。 |
| 听语音 | [采集](../desktop/voice/mic.py)、[分段与转写](../desktop/voice/controller.py) | 手动开麦、30 ms 帧能量检测、整句识别。普通 30 秒、监督 5 分钟，部分稿仅在指定模式显示。词级时间和直接音频模型未接入。 |
| 对齐 | [事件](../desktop/timeline.py) 和观察页 align、describeSpan | 按首尾有声帧检查画面及指针变化，尾帧失效时仅保留起点。任务事件可回放，缺少把语句、控件和已核实历史联合起来的推理。 |
| 找目标 | [candidates](../desktop/grounding/controls.py) | [内置订单区](../desktop/pet/web/order-demo.js)已通过[本机适配器](../desktop/grounding/order_demo.py)使用实际 DOM 矩形，支持手动及语音时序核对。重叠保留多个候选。现已接入强唤醒后下一句的本地规则分类。未接入完整修订流或外部窗口控件树。 |
| 决策和规划 | [Host._command](../desktop/host.py) | 现有固定命令分流。快速模型的意图、置信度和等待输出，以及规划模型的流式动作均待接入。聊天文字不能直接执行。 |
| 执行与核对 | [视觉循环](../desktop/control/loop.py) | 真实 X11 输入与过期画面阻断已用替身测过，真实模型、自动结果核验和语音接管待测。 |
| 接管和恢复 | [跨应用工程试验](../desktop/execution/workflow.py) 的 correct、stop、approve | 局部支持改口、停止和授权失效。正式入口还缺新画面驱动的复核、人工交还、有限重试和重规划。未知写入禁止重放。 |

## 02　具有长期记忆与自主工作能力的桌宠智能体

[桌宠](../desktop/pet/web/pet.js) 和 [Host](../desktop/host.py) 已显示麦克风、临时转写、草稿、授权、停止与结果。输入「你能做什么」可核对当前入口，时间轴和草稿开关不代表已经获得操作授权。观察仍在独立页面。可显式同步内置订单候选到桌宠，外部窗口来源接入仍待验。

[网关适配器](../desktop/assistant/hermes_gateway.py)在显式启用后支持带前缀的桌宠请求和会话续接。已验证上游 HTTP 路由与注册表，模型推理使用脚本。当前撤回只隐藏答复，不能证明服务端已停止。

### 项目记忆与续办

[SQLite 档案](../desktop/assistant/session.py) 已保存显式记忆、最近对话、上次核实结果和提醒。普通本地对话引用最近四条明确记忆与最多四条近期消息。切换档案可分开数据，单个档案内还没有项目作用域。可以按编号显式更正记忆，更正成功会清空近期对话。查询列表和上次结果只读已提交数据。[Hermes 文字替身](../desktop/assistant/hermes_text_fixture.py) 只能证明协议路径。真实服务端工具隔离、持久任务检查点、跨天续办和可撤销技能待验收。

### 可选工具 · 邪月

[独立命令行](../desktop/assistant/XIEYUE-SOURCE.md) 在支持安全目录读取的 POSIX 环境只读分析授权 Python 源码。可重复采样、比较文件与公开接口、识别重复声明的歧义。可另比对路径和文件字节。静态相同不能证明运行行为相同。Hermes 插件可加载比较器，运行证据和兼容性回归仍待建设。

## 复核方式

在仓库根目录运行以下检查。用临时目录与合成输入，无需向模型发送内容。

```sh
python3 -m unittest desktop.test_timeline desktop.grounding.test_controls desktop.test_host
python3 -m unittest desktop.assistant.test_session desktop.assistant.test_hermes_text_fixture desktop.assistant.test_xieyue_source
node --test desktop/pet/tests/*.cjs
```

浏览器回归及真实设备步骤见[时间轴复核](../desktop/TIMELINE.md)。使用[下一轮计划](CORE-ROADMAP.md#下一轮交付顺序)判断可并行工作。测试数量不能换算成功能完成百分比。

## 后续集成 · 内置订单试指

从 `d176809` 接入[试指场景](../desktop/TIMELINE.md#试指同名订单)。Linux 桌面测试 636 项中通过 619 项，17 项跳过。另用 Chromium 验证内置虚构订单和注入的语音时间，覆盖重名、重叠、遮蔽、单列与双列、缩放、滚动和迟到响应。未使用真实客户数据。

## 前一轮验证记录

Linux、CPython 3.12，桌面源码从 `ab0186f` 更新至 `b4c1e37`。按文件枚举 desktop 下的 test_*.py 与 *_test.py，启用本地转写模型、Qt 工程测试和软件渲染。最终一轮 633 项中 616 项通过、17 项跳过。指定沙箱 Chromium 后另跑其中 14 项 DOM 测试通过。余下 3 项缺少固定语料或模型。Node.js 测试 12 项通过，Chromium 的观察时间轴、隐私与临时转写三个场景通过。窗口和录音来自合成输入或测试音频。

首轮并行跑浏览器和 Python 时，真实转写模型测试曾在等待 wake 状态时超时。单独复测和后续整套测试通过，未调整超时阈值，原因待复现。此轮没有验证真实 Windows/macOS 安装包、真人联合指代或在线 Hermes 服务，也未重新验收旧 Go 便携包。
