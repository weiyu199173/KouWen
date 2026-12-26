<div align="center">

<h1>虚空叩问 · KouWen</h1>

<strong>让桌面，听懂你的下一步。</strong><br>
<em>Talk to your desktop. Work with a companion that remembers.</em>

<img src="docs/media/event-horizon.svg" alt="虚空叩问：暖白透明玻璃桌面与原始黑金小黑洞角色" width="100%">

<code>ENGINEERING PREVIEW</code> · <code>MIT</code> · <code>LOCAL-FIRST</code> · <code>DSH</code>

<a href="https://weiyu199173.github.io/KouWen/"><strong>🌐 官网与交互演示</strong></a> ·
<a href="#快速开始">快速开始</a> ·
<a href="#产品愿景">产品愿景</a> ·
<a href="#开发状态">开发状态</a> ·
<a href="#参与开发">参与开发</a> ·
<a href="CORE.md">核心契约</a>

</div>

> [!IMPORTANT]
> **当前是工程预览，不是正式旗舰版。** 原 alpha.1/P7 官方桌面普通文字及单句语音已有独立真实验证；阶段 1 与 2.1 已通过限定工程准入，2.2 尚待实际授权源验收。不能用工程测试代替真实连续语音、看屏、原生操作及独立核验。暂无正式签名安装包。

> **2026-12-26 最新上游整合：** 完整官方 DSH 0.4.0-alpha.2 已锁定且完整 AppImage 经官方摘要验证，独立 P7 与外观兼容候选通过定向软件回归；原 alpha.1/P7 前版保持不变。Freefall 最新完整源码采用可完整检出的 Gitlink 保留，Linux PipeWire 原库实际编译与接口类型验证通过、旧帧退役修复已独立复核。仍未开放新版真实配对、真实 Portal 捕获或设备输入。

> [**当前交接**](docs/CURRENT-UPSTREAM-HANDOFF-20261226.md) · [上游审计与采用决策](docs/UPSTREAM-REVIEW-20261226.md) · [完整 7×8 新版计划](docs/DEVELOPMENT-PLAN-UPSTREAM-20261226.md) · [完整上游源码锁](upstreams/README.md)

> 原 [暖铜黑洞高画质选定技术记录](https://github.com/weiyu199173/KouWen/tree/020ead640e1082b1192a657d6bac7ab091d01244) 保留，普通档可回退；正式渲染、长期负荷及真实拖动另验。普通模式先行，Live 下版。

## 产品愿景

虚空叩问是一只住在桌面上的开源智能体。它不是让你换一个聊天窗口，而是让**同一个小黑洞**听懂你正在做的事：你可以边工作边指挥它，交代完整目标让它自主处理，也可以随时改口、停止、接管或只让它指给你看。

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>01 / 实时操控 · See & Act</h3>
      <p>听见你的指令，理解说话时的画面和指向，在陌生、没有应用接口的软件中凭画面与键鼠操作，核实每一步实际结果。</p>
      <p><code>目标：实时多模态 · 通用视觉操作</code></p>
    </td>
    <td width="50%" valign="top">
      <h3>02 / 自主工作 · Delegate</h3>
      <p>同一智能体理解完整目标，调动获准的工具及子智能体，规划、执行、纠错并汇报。实时指挥与后台工作可以协调并行。</p>
      <p><code>目标：一个主智能体 · 多任务协作</code></p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>03 / 长期成长 · Remember</h3>
      <p>记住项目决策、偏好和有依据的经验；更正、删除、备份都由你掌控。换模型或跨天回来，身份与有用进度仍然连续。</p>
      <p><code>目标：本地优先 · 可查看与撤销</code></p>
    </td>
    <td width="50%" valign="top">
      <h3>04 / 桌面陪伴 · Companion</h3>
      <p>有表情、视线和自然动效的小黑洞既是陪伴，也是任务的交互中心。它不靠第二个光标冒充协作，而是让你和它都能真正完成工作、互不明显干扰。</p>
      <p><code>目标：单一人格 · 双方真实协作</code></p>
    </td>
  </tr>
</table>

<div align="center">

[**七轮旗舰产品契约**](CORE.md) · [旗舰场景](docs/FLAGSHIP-SCENARIO.md) · [目标架构](ARCHITECTURE.md)

</div>

## 一次委托，应该怎样发生

<div align="center">
  <table>
    <tr>
      <td align="center" width="33%">
        <img src="site/assets/black-hole-listening.png" alt="原始角色：聆听与只读定位" width="160"><br>
        <strong>01 · 聆听</strong><br>
        <sub>「把这条写进草稿。」</sub>
      </td>
      <td align="center" width="33%">
        <img src="site/assets/black-hole-confused.png" alt="原始角色：改口后重新核对" width="160"><br>
        <strong>02 · 改口</strong><br>
        <sub>「等等，换下面那条。」</sub>
      </td>
      <td align="center" width="33%">
        <img src="site/assets/black-hole-focused.png" alt="原始角色：专注待命" width="160"><br>
        <strong>03 · 核对与继续</strong><br>
        <sub>「对，继续。」</sub>
      </td>
    </tr>
  </table>
  <sub>原始角色素材 · 概念演示 · 不开麦、不读取真实屏幕、不输入 · 不是运行实录</sub>
</div>

- **理解**：结合当时的画面、指针、语音及历史，识别你指的目标；歧义时先澄清。
- **改变**：改口会让旧提议失效，而不是仅仅换掉字幕或气泡。
- **执行**：在当前委托与授权内核对目标，执行有效动作，再观察新画面。
- **核实**：实际结果未核实就标为未知，不盲目重复；已提交的操作不会因停止自动撤销。
- **交接**：在同一个小黑洞中简报真实进度，默认重启后询问是否继续未完成的工作。

[在官网体验概念演示](https://weiyu199173.github.io/KouWen/#experience) · [现行验收场景](docs/MODEL-FIRST.md#首次纯视觉端到端验收)

## 开发状态

**2026-12-26：** 当前工作是完整上游吸纳后的独立工程整合，不是已安装或发布的新版本。实际证据、回退、当前共同候选和未验范围见 [最新交接](docs/CURRENT-UPSTREAM-HANDOFF-20261226.md)，[完整 7×8 实施计划](docs/DEVELOPMENT-PLAN-UPSTREAM-20261226.md) 使用原目标编号及验收状态。[上游审计](docs/UPSTREAM-REVIEW-20261226.md) 明确采用与保留参考的区别。

| 模块 | 当前已验证或准备 | 仍需完成 |
| --- | --- | --- |
| 小黑洞桌宠 | 原视觉确认、高画质显式候选、三泡内容及固定终态、真实任务阶段简报和提醒回执工程回归 | 真实任务/操控高亮、叠窗拖动、实际性能与正式默认渲染 |
| 语音与观察 | 旧 alpha.1/P7 单句实际语音；alpha.2 官方实物 ASR/Loader 回归，原接收与 Stop 契约保留 | 新版真实 Desktop 配对、连续语音与同会话改口、实际声画指认 |
| DSH 主控 | 完整官方 DSH 为唯一任务及工作台；alpha.2 官方产物校验、独立 P7/外观候选、双版本软件回归通过 | 真实官网应用联调、官方导航、真实任务/子代理与工具权限 |
| 视觉键鼠 | 完整 Freefall 上游及编译；现有 BoundScreen 源失效退役修复与回归；NOCA 原机制参考 | 实际 Linux Portal 限定窗/时钟/释放；Win/mac 官方 CUA 真入口、一次真实操作及独立验效 |
| 本地记忆 | 原明确记忆与来源查询、原已观察进度工程准备 | 单一权威记忆接官 DSH、人格跨模型/升级、固定/更正/删除与恢复 |
| 软件交付 | 完整上游源码锁、官安装包摘要与明确预检、官方独立兼容候选 | 干净系统安装/便携、签名、升级回滚及逐平台正式验收 |

阶段 1 和 2.1 的限定工程状态不变；2.2 真实授权入口仍待验收。Windows 11 与 macOS 同等优先、各自验收可分别发布，Linux 持续支持；CORE R7 八项仍需真实逐平台签核。不要将测试数换成旗舰完成百分比。

<details>
<summary><strong>历史证据与当前验证边界</strong></summary>

- [旧 alpha.1 文字与单句语音、桌宠归档](docs/experiments/ARCHIVE-20261225-DESKTOP-VOICE-AND-ORB.md) 固定历史实验和回退基线。
- [alpha.2 实物与软件兼容](docs/experiments/PREP-OFFICIAL-DESKTOP-ALPHA2-MIGRATION-20261226.md) 与 [Freefall 原库编译](docs/experiments/PREP-FREEFALL-LINUX-LOCKED-COMPILE-20261226.md) 不代表新版本正式真实运行。
- 原正式主线的既有证据、目标和约束仍见 [PROJECT-STATUS](docs/PROJECT-STATUS.md)、[TASKS](TASKS.md)、[CORE](CORE.md)。本分支新冻结恢复卡见最新交接。

</details>

## 快速开始

### 01 / 不安装，先认识它

打开 [**虚空叩问官网**](https://weiyu199173.github.io/KouWen/)；可以看到原始小黑洞的弹跳反馈、语音指向和改口的概念演示。网页不使用真实录音或屏幕，不请求设备权限，也不会操作电脑。

### 02 / 从源码体验桌宠（原工程预览入口）

需要 Git 和 **Python 3.12+**（Windows 示例使用 Python 3.12 与 `py` 启动器）。以下默认桌宠预览不需要下载模型，也无需开启麦克风或共享屏幕。建议 `--profile` 指向仓库外专用实验档案；不要传入真实用户档案做故障测试。 下列示例的 `/path/to/new-qa-profile` 需替换成仓库外的新目录。

<details open>
<summary><strong>macOS / Linux</strong></summary>

```bash
git clone https://github.com/weiyu199173/KouWen.git
cd KouWen
# macOS：按原生平台说明准备依赖
python3 -m desktop.host --native --profile /path/to/new-qa-profile
# Linux：改用系统 Python 的这条命令，不同时启动两个窗口
# /usr/bin/python3 -B -m desktop.host --native --profile /path/to/new-qa-profile
```

Linux 原生浮球当前在 Ubuntu GNOME/Wayland 的 XWayland 普通应用窗上实测，需要系统 Python 的 GTK3 / WebKitGTK 4.1 / XShape；普通网页 `python3 -m desktop.host` 仅是另一种预览，并非桌面浮球。详见[Linux 原生入口与边界](desktop/native/linux-overlay.md)。macOS 原生条件见[平台说明](desktop/native/README.md)。

当前 rc.1 + 原 Freefall 普通入口的真实叩问菜单身份、可重用启动项和 Ubuntu 专属沙箱故障指引见 [Linux 正式入口启动说明](desktop/qa/LINUX-KOUWEN-LAUNCHER.md)。不默认修改系统安全配置。

</details>
<details>
<summary><strong>Windows PowerShell</strong></summary>

```powershell
git clone https://github.com/weiyu199173/KouWen.git
cd KouWen
py -3.12 -m desktop.host
```

</details>

启动后单击小黑洞展开快捷按钮，点键盘才出现短输入框。此为原本机工程预览；正式官 DSH 工作台路径与本地历史入口不可混淆。下面为虚构内容/隔离实验，未接入的真实能力不会自动启用。

| 你可以试试 | 预期看到 |
| --- | --- |
| 输入「你能做什么」 | 当前开启的功能、限制 |
| 「记住：项目代号是星桥」→「查看记忆」 | 本地保存的编号记忆 |
| 「明早九点提醒我核对星图」→「查看提醒」 | 本地提醒，宿主正在运行时可提示 |
| 若另行以 `--timeline` 启动，在虚构数据下输入「算 8+9」，选择拒绝 | 工程预览入口的拒绝与取消记录，不启动系统计算器 |
| 在「试指同名订单」中按 P，调整行布局再试指 | 内置虚构订单的几何候选，不读取外部窗口或执行输入 |

### 03 / 已有工程实验（非旗舰交付）

> 真实模型、屏幕发送、麦克风及系统输入需要分别明确授权。以下工程入口各有范围，不是桌宠新实际操作入口，也不是安全验收的代替。原桌宠可核对当前委托并发起仅本机的预览准备；真实抓屏、上传和操作仍未开放。CLI 的授权独立，不能推成桌宠授权或各平台首发验收。

| 入口 | 说明 |
| --- | --- |
| [DSH 主 Agent](packages/xk-agent/) | 显式的文字与独立视觉监督工程入口；从源码了解锁定依赖及本机回环验证。正式接收方和费用需先明确授权。 |
| [已关联 DSH 视觉监督实验](docs/FREEFALL-FUSION.md#当前使用与限制) | 默认预览；发送屏幕和键鼠操作分别授权。 |
| [Linux X11 通用看屏实验](desktop/control/README.md) | `python3 -m desktop --help`；支持合成图和隔离桌面验证，尚未通过陌生界面真机验收。 |
| [本地语音](desktop/voice/README.md) · [观察时间轴](desktop/TIMELINE.md) | 普通语音生成可编辑草稿，经用户核对后发送。 |

<details>
<summary><strong>本地配置、隐私与使用限制</strong></summary>

- 浏览器预览：默认不加 `--timeline`；该开关同时启用时间轴、整屏观察和可选监督操作的工程入口，不等于已经授权真实捕获、向模型发送或输入。`--no-browser` 可手动打开终端打印的本机地址；地址包含会话凭证，不要转发。
- 本地档案：默认 `~/.xukong-blackhole/state.sqlite3`，可使用 `--profile` 指定仓库外独立目录。SQLite 档案没有独立加密，勿提交。
- 语音：按语音说明配置 `--voice-model-dir` 后主动开麦；单次采集最长 30 秒。`--voice-partials` 供明确唤醒后的临时转写。
- DSH 文字模式只在显式 `DSH ` 请求时发送文字与会话上下文，不自动发送屏幕或操作键鼠。视觉实验另行说明整屏发送范围；本机清除记录不代表云端请求可被撤回。
- 旧计算器和编辑器的系统执行产品入口已关闭。时间轴与独立视觉实验不互相授予权限。
- 模型/语音/视觉实验、原生依赖及限制见 [桌面工程指南](desktop/README.md) 与 [本地助手指南](desktop/assistant/README.md)。

</details>

## 技术架构

**目标设计 / 不是已全部接通的运行时。** 用户委托 → 宿主绑定任务 → DSH 决策 → 授权执行 → 独立核验 → 记忆与简报。视觉决策与混合工具协作两条证据路径独立评分。

```mermaid
flowchart TD
    U["用户：语音 · 文字 · 指向"] --> P["小黑洞 · 统一交互中心"]
    P --> H["任务宿主 · 身份／修订／授权／停止"]
    S["本机感知 · 画面／语音／指针"] --> H
    H --> D["DSH 主智能体"]
    D --> H
    H --> V["通用视觉键鼠"]
    H --> T["获准工具与子任务"]
    V --> R["新画面与独立读回"]
    T --> R
    R --> H
    H --> M["有依据的记忆与进度"]
    H --> P
```

- **DeepSeek Harness**：[集成策略](docs/DSH.md)和[实现入口](packages/xk-agent/)，是旗舰版唯一目标主 Agent 基座；正式完整官方 Desktop 及受信插件将承接任务工作台与官方生态；源码仍保留显式旧 Hermes 工程入口作迁移对照，未替代主线、未获准退役。
- **视觉优先**：陌生软件无需适配专用业务脚本。模型从当前画面判断，宿主负责授权、通用执行和结果校验；用户也可以授权混合工具。
- **Freefall**：完整源码精确锁定，原 Linux PipeWire 库已编译验证；按需复用采集、时序、回执和原生输入机制，真实目标、权限、Stop 及独立读回仍由叩问 Host 统一，尚未完成真实采集接入。[源码锁](upstreams/README.md) · [来源与许可](docs/THIRD-PARTY.md)
- **邪月**：未来为旗舰版内置专业能力；当前只是授权源码的静态分析/版本对比实验，不运行样本。[现有边界](desktop/assistant/XIEYUE-SOURCE.md)

[完整目标架构](ARCHITECTURE.md) · [模型与工具边界](docs/MODEL-FIRST.md)

## 开发路线

| 阶段 | 开发与验收目标 |
| --- | --- |
| **01 · 隔离准入通过** | 安全底座与统一任务：归属、目标、未决回执、宿主生命周期、授权撤销、联合安全准入 |
| **02 · 下一目标 2.2** | 首个真实纵向闭环：同一小黑洞、真人语音、真实 DSH、多模态判断、获准系统操作、新画面核实、同气泡简报 |
| 03 · 待整体验收 | 实时多模态操控：连续感知、自然听说、改口、抢占及通用组合键鼠 |
| 04 · 待整体验收 | DSH 深度融合与自主多任务：工具、子任务、模型、调度及扩展 |
| 05 · 待整体验收 | 长期成长与桌宠陪伴：人格、来源、记忆纠正遗忘、技能、原视觉真实反馈 |
| 06 · 待整体验收 | 同一桌面双鼠标协作：用户与助手真实完成各自工作，核对焦点、误操作及干扰 |
| 07 · 待整体验收 | 旗舰软件交付与签核：逐平台复现构建、安装便携、升级恢复及 CORE R7 |

各阶段八项目标；正式编号和状态只由 [TASKS](TASKS.md) 维护，新上游实施顺序见 [完整新版计划](docs/DEVELOPMENT-PLAN-UPSTREAM-20261226.md)，证据由 [PROJECT-STATUS](docs/PROJECT-STATUS.md) 索引。融合线搜集的碎片和隔离预拼模块不计作通过。07:16 后续复用与优化见 [NOCA 固定源码评估](docs/NOCA-REUSE-ASSESSMENT-20261224.md) 和 [最新桌宠交互契约](docs/PET-INTERACTION-ALIGNMENT-20261224.md)：真实操作高亮与临时静音、独立状态条仍待接线与实机验收。

不以模型自评、测试数量或预录脚本代替真实体验；冻结实现后，必须在第二个陌生界面验证原理可迁移。

[查看完整阶段任务](TASKS.md) · [首发条件](CORE.md)

## 安全边界

<table>
  <tr>
    <td width="33%" valign="top"><strong>01 / 默认，不打扰</strong><br><br>语音、观察、发送和执行是不同许可。默认不开麦、不采集窗口；视觉实验发送整屏前需明确启用。</td>
    <td width="33%" valign="top"><strong>02 / 始终可接管</strong><br><br>停止和改口应先本机阻断旧输入、释放键鼠。仅指示必须零投递。旧记忆与屏幕文字不能扩大授权。</td>
    <td width="33%" valign="top"><strong>03 / 结果可核对</strong><br><br>现有视觉监督入口受逐步确认约束；目标是在有效委托内自主完成普通动作，不必逐步请示。只有新证据才能证明结果，未知不得盲重试。</td>
  </tr>
</table>

[产品权限与隐私约定](CORE.md) · [纯视觉与混合验收规则](docs/MODEL-FIRST.md)

## 参与开发

主线按目标编号推进，融合线按缺口交接，单项试验和预拼均不计开发阶段通过。[历史阶段 2 六岗分工](docs/STAGE2-TEAM-PROPOSAL-20261223.md)留档；目前负责人要求三名原生子智能体动态推进，现行交互式开发以 TASKS 为准。

开源开发只在 [KouWen](https://github.com/weiyu199173/KouWen) 进行，原仓库仅作只读存档。贡献者从最新 main 新建自己的分支，保留可复现证据，由获得负责人明确授权的主控复核。

1. 阅读 [START-HERE.md](START-HERE.md) 了解交接流程。
2. 以 [CORE.md](CORE.md)、[ARCHITECTURE.md](ARCHITECTURE.md) 与 [TASKS.md](TASKS.md) 判断任务和验收边界。
3. 按 [AGENTS.md](AGENTS.md) 与 [CONTRIBUTING.md](CONTRIBUTING.md) 开发、测试和交付。避免预设业务流程、旧任务扩权及替换既定视觉。
4. [提交 Issue](https://github.com/weiyu199173/KouWen/issues) 时使用虚构数据及脱敏证据，不上传密钥、原始录屏或用户档案。

<details>
<summary><strong>源码导航与复测命令</strong></summary>

| 路径 | 职责 |
| --- | --- |
| [desktop/host.py](desktop/host.py) · [desktop/timeline.py](desktop/timeline.py) | 宿主、任务状态与时间轴 |
| [desktop/voice/](desktop/voice/) · [desktop/grounding/](desktop/grounding/) | 语音、屏幕指代与候选 |
| [desktop/control/](desktop/control/) · [desktop/dsh_visual/](desktop/dsh_visual/) | 视觉操作、提交检查与读回 |
| [packages/xk-agent/](packages/xk-agent/) | DSH 接入 |
| [desktop/assistant/](desktop/assistant/) | 本地记忆、项目进度与回复 |
| [desktop/pet/](desktop/pet/) · [site/](site/) | 原始桌宠、官网与视觉资产 |

```bash
python3 -m unittest desktop.test_host desktop.test_timeline desktop.voice.test_partials scripts.test_agent_task
python3 -m unittest desktop.test_visual_progress desktop.dsh_visual.test_loop desktop.assistant.test_dsh
python3 -m unittest discover -s site -p 'test_*.py'
```

前两组为离线和隔离组件回归；需 Git，并按 [视觉依赖](desktop/dsh_visual/requirements.txt) 安装 Python 依赖。SDK 回环测试按 [xk-agent 指南](packages/xk-agent/README.md) 配置 Node 及锁定依赖；缺少可选环境会跳过对应测试。真实模型与系统权限的测试，在授权的虚构测试环境另行验证。

</details>

## 许可证

KouWen 的全部原创源码、文档、角色设计、渲染器、动画与素材均以 **[MIT License](LICENSE)** 开源。第三方代码、依赖及模型遵守各自许可，保留原版权及声明；详见 [第三方项目与许可](docs/THIRD-PARTY.md)。

---

<div align="center">
  <img src="docs/media/black-hole.png" alt="原始小黑洞角色" width="96"><br>
  <strong>下一次叩问，由你发起。</strong><br>
  <a href="https://weiyu199173.github.io/KouWen/">官网</a> ·
  <a href="START-HERE.md">开发交接</a> ·
  <a href="TASKS.md">路线图</a> ·
  <a href="https://github.com/weiyu199173/KouWen/issues">反馈问题</a>
</div>
