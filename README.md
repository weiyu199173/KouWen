<div align="center">

<h1>虚空叩问 · KouWen</h1>

<strong>指给它看。随时改口。</strong><br>
<em>Talk to your desktop. Work with a companion that remembers.</em>

<img src="docs/media/event-horizon.svg" alt="虚空叩问：引力场与小黑洞" width="100%">

<a href="https://weiyu199173.github.io/KouWen/motion.html">视界 · 27 项桌宠动作演示</a>　<a href="https://weiyu199173.github.io/KouWen/docs/echo/index.html">引力场 · 视觉手册</a>　<a href="https://github.com/weiyu199173/KouWen/blob/main/docs/VIS.md">最终视觉规范</a>　<a href="https://weiyu199173.github.io/KouWen/media/motion-reel.webm">静音动作样片</a><br>

<code>ENGINEERING PREVIEW</code> · <code>MIT</code> · <code>LOCAL-FIRST</code> · <code>DSH</code>

<a href="https://weiyu199173.github.io/KouWen/"><strong>🌐 官网与交互演示</strong></a> ·
<a href="#快速开始">快速开始</a> ·
<a href="#产品愿景">产品愿景</a> ·
<a href="#开发状态">开发状态</a> ·
<a href="#参与开发">参与开发</a>

</div>

> [!IMPORTANT]
> **2026-12-31 · C3 真实阶段里程碑（最新）：** 负责人在 Linux 上确认长时间连续语音操作、屏幕五角星绘制与屏幕文字书写成功，已保存并合入 main。点击等坐标偏差仍待定位，真实 D、全面电脑任务、全平台与 R7 未验收。当前冻结已通过链路，等待下一步讨论。接手开发只从 [START-HERE](START-HERE.md) 与 [C3 真人里程碑](docs/C3-LIVE-MILESTONE-20261231.md) 进入；下方旧版本与阶段为历史依据，不是当前产品状态。仍是工程预览，默认权限未扩大。

> [!IMPORTANT]
> **2026-12-28 · 首次真实电脑操作里程碑：** Linux 独立开发候选已使用真实 DeepSeek，在隔离的真实应用中完成原生输入和鼠标点击（计算器实际收到左键事件并显示 9）；该次点击没有逐动作确认弹窗。随后交互式 Linux 实机测试首次确认操作成功。已冻结候选、源差异、依赖锁和回归证据；67/67 集成回归与 301/301 原生软件回归通过。仍有部分确认与跨平台、完整连续语音归一化验收待完成，不是正式发布或全功能验收。[R9 阶段验收与恢复记录](development/r9-20261228/CHANGELOG.md)。

> [!NOTE]
> **最新架构（2026-12-26）：** 虚空叩问是独立个人助理。它自己的身份、长期记忆、连续上下文和任务不会绑定某个执行平台。完整官方 DSH 是首选可替换执行平台，也可复用其已配置模型；Freefall/Cua 是叩问的电脑感知、操作与核验能力。保原小黑洞、正式 DSH 工作台及原工具生态。当前实现与缺口、过渡和回退见[独立架构交接](docs/INDEPENDENT-DOT-ARCHITECTURE-20261226.md)，CORE、7×8 和原验收不降。

> [!IMPORTANT]
> **接手开发**请从 [START-HERE](START-HERE.md) 进入。查看[统一交互优化计划](docs/UNIFIED-PLAN.md)与[Stage 9 可恢复范围](docs/STAGE9-RECOVERY.md)。下方旧工程入口的使用说明不代表新链路已交付。

> **当前是工程预览，不是可日用的正式旗舰版。** 第一阶段「安全底座与统一任务」已通过限定的隔离联合工程准入。已有原始桌宠、本机记忆、受邀语音确认、DSH 文字及独立视觉监督实验；07:31 已在 Linux 原生小黑球由本人明确开麦一次，取得3个真实本机完整语段的连续识别工程证据（仅本地有序音帧，不使用真实模型、屏幕或输入）；同一原 Host/锁SDK 已完成连续自然任务、同根改口、可选官方 Search／Team 及自主提出看屏或操作**范围核对请求**的受控本机回环，并验证原任务历史与共享气泡；是合成模型与声源的工程证据，不代表真实服务、真实本人授权、看屏或操作已开放。12-25 首次真人自由语音试验已实际唤醒一次、识别三段、发起真实官方模型及公开搜索请求，最终 Host 答复未完成（声源正常释放、原音/屏幕/输入0）。定向通信改口与未知 Stop 修复、原自然语音简报精简及双层显示隐私保护已通过本机软件联合回归。12-25 04:58 单次独立获准的普通云长句已实际完成真人原音→DeepSeek ASR→原DSH SDK→文字答复，本人确认答案正常（两次ASR、一轮模型、无Search/屏/输入）；这是旧原 SDK 限定真人语音文字里程碑，不是完整官桌面语音、连续视觉或真实操作验收。12-25 06:40 独立 Preview.4 在本人已配置的原正式官 DSH Desktop 中，以原小黑洞键盘入口实际完成一次新文字委托（本轮实际模型请求1、同官方会话/原 Host 完整答复1、无麦/屏/输入）；06:49 本人亲眼确认官新会话和对应工作区。此前两个独立失败不重发。此为限定的真实文字里程碑，不代表正式全部功能或UI验收。截至上述 12-25 历史记录，真人语音 → 真实模型 → 系统输入 → 独立核验 → 同一气泡的完整闭环仍未通过。12-28 的限定真实操作进展见页首。暂无正式签名安装包。

> **2026-12-25 最新交接：** 完整官方 DSH Desktop 已实际接通普通文字和单句语音，限定真实证据来自 [Preview.7](https://github.com/weiyu199173/KouWen/tree/76853d576ac4f821e927be5d6bf2e0e05c236dfe)；[同声文字正文与细快捷条](https://github.com/weiyu199173/KouWen/tree/046a4d9aab7704236167b69088def921720ba0e6) 已做软件修补。历史桌宠视觉证据已被最终 VIS 替代，不代表新版渲染器验收。真人连续改口、叠窗点击失灵、实际看屏/操作与独立核验仍待完成，普通模式先行、Live下版。 [今日归档与证据](docs/experiments/ARCHIVE-20261225-DESKTOP-VOICE-AND-ORB.md)。

> **2026-12-27 最终 VIS：** [最终视觉规范](docs/VIS.md) 是唯一现行视觉标准，之前的暖铜阶段选稿只属技术历史，不再是当前外观或回退。新版桌宠、27 项动作室与官网统一；长期负荷及真人拖拽和操作仍待实测。普通模式先行，Live 下版。

> **DSH rc.1 新安装语音说明：** [官方语音套件启用与回归检查](docs/DSH-RC1-VOICE-SETUP.md)。已定位缺失的官方套件，安装器修复与真人验收另行记录。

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
        <img src="site/assets/black-hole-listening.png" alt="最终 VIS 角色：聆听与只读定位" width="160"><br>
        <strong>01 · 聆听</strong><br>
        <sub>「把这条写进草稿。」</sub>
      </td>
      <td align="center" width="33%">
        <img src="site/assets/black-hole-confused.png" alt="最终 VIS 角色：改口后重新核对" width="160"><br>
        <strong>02 · 改口</strong><br>
        <sub>「等等，换下面那条。」</sub>
      </td>
      <td align="center" width="33%">
        <img src="site/assets/black-hole-focused.png" alt="最终 VIS 角色：专注待命" width="160"><br>
        <strong>03 · 核对与继续</strong><br>
        <sub>「对，继续。」</sub>
      </td>
    </tr>
  </table>
  <sub>最终 VIS 角色素材 · 概念演示 · 不开麦、不读取真实屏幕、不输入 · 不是运行实录</sub>
</div>

- **理解**：结合当时的画面、指针、语音及历史，识别你指的目标；歧义时先澄清。
- **改变**：改口会让旧提议失效，而不是仅仅换掉字幕或气泡。
- **执行**：在当前委托与授权内核对目标，执行有效动作，再观察新画面。
- **核实**：实际结果未核实就标为未知，不盲目重复；已提交的操作不会因停止自动撤销。
- **交接**：在同一个小黑洞中简报真实进度，默认重启后询问是否继续未完成的工作。

[在官网体验概念演示](https://weiyu199173.github.io/KouWen/#experience) · [现行验收场景](docs/MODEL-FIRST.md#首次纯视觉端到端验收)

## 开发状态

**官方 DSH 适配的历史实证（负责人05:38确认，06:40真实文字闭环）：** 原小黑洞与黑金简报保留，当时采用完整官方 DeepSeek Harness **桌面应用**为任务、会话及工作台主体；原官方功能、升级和插件生态不改。现行架构按2026-12-26独立叩问裁决，不设第二个人助理。Linux 官 develop/nightly AppImage 0.4.0-alpha.1 实物已核 SHA512、本人安装/正常使用，以及[Preview.4 实测代码 e62246ff](https://github.com/weiyu199173/KouWen/tree/e62246ff1b487f907fe9843bd2616395261877d0)同一本人已配置官 Desktop、配对受信插件、原小黑球真实文字任务完整成功（实际一轮 Messages、原 Host 同身份答复；不读实际费用、无设备）；本人06:49亲眼确认新会话和工作区。此前仅 owned127 的 Web/SDK 仍为历史合成或过渡证据。官方 CUA / Freefall 成熟感知执行部件继续优先复用。[真实安装与闭环实证](docs/experiments/PREP-OFFICIAL-DESKTOP-COMPANION-INSTALL-20261225.md)；以上为限定真实证据；当前合入与未验范围见[今日交接档](docs/experiments/ARCHIVE-20261225-DESKTOP-VOICE-AND-ORB.md)，不代表正式发布。

**最新本人界面方向（06:48–07:03，未全部交付）：** 原球仅简洁内容气泡（最多3、统一上升，完成/中断/待确认固定、小X仅关提示），不再自研任务列表/详细对话；由官方工作台统一查看同一任务。06:57明确原小球键盘/麦克风/工作台统一黑金28–32px图标、无底签，输入只有单行与小发送键；原Stop/权限保留。07:01同意将原小球设置迁至官方「设置→叩问」（计划在 Agent 预设下方 order21，官方扩展接口实物已确认，实际挂接/同步未完成，迁好前保原设置）。[视觉 8734950](https://github.com/weiyu199173/KouWen/tree/8734950a589e15035aa15dfa4468553f47f282bd)已软件120项及只读QA2项验证，07:03本人机经明确同意打开了只读原真实结果新球预览，原官App保持，待本人观感；本候选不是实际新版完整工具/设置导航，不能冒交付。[视觉与预览边界](docs/experiments/PREP-NATIVE-OFFICIAL-CONTENT-BUBBLES-20261225.md)。

**已确认的旗舰语音方向（尚未交付）：** 普通模式优先支持单 DeepSeek Key 的云端转写、视觉理解与 DSH 委托；Live 模式计划在下一版本加入独立可选的原生实时音视频服务，本版不开发该长连接模式。两者共享同一小黑洞、任务、记忆和权限，默认不发送音视频，不把分段语音识别称为原生实时流。实际上线、实时延迟和端到端操作仍待验证。

**当前断点：阶段 1 与 2.1 各自限定工程通过；2.2 授权的原生准入仍待验收；2.3 / 2.6 有部分无扩权接线。** 2.3 已通过[固定公开音源真实本机识别与原生草稿实测](docs/experiments/PREP-LINUX-NATIVE-LOCAL-VOICE-20261224.md)、[明确手动确认后的同DSH修订本机回环](docs/experiments/PREP-2.3-VOICE-DSH-SAME-TURN-20261224.md)。本机听写与DSH/Team独立配置、默认关麦；[一次开麦连续本地识别的本人实测](docs/experiments/PREP-NATIVE-LOCAL-RECOGNITION-DIRECT-DIAGNOSTICS-20261224.md) 机端3完整回执、1短段未完成、实际释放且外发/输入0，本人确认看到字幕，未给准确率评分；真正KWS与自动语音任务执行仍待验。普通语音气泡仅显示其实际转写，聚合统计留诊断回执。 本轮已确认的 Linux 原生浮球与轻量共同气泡流可见体验见 [实测记录](desktop/native/linux-overlay.md)，不等于真实模型、语音或操作闭环。之前的大面板/独立槽位仅历史证据。 进度始终以 [七阶段 × 八目标](TASKS.md) 为准；区分已有组件、隔离工程验收、真实整链验收和正式发布。阶段进度不是旗舰版完成百分比。

本轮新增的受限工程成果见[原语音→DSH 自主范围请求](docs/experiments/PREP-NATIVE-VOICE-DESKTOP-SCOPE-PROPOSAL-20261224.md)、[原 Team 历史与共享气泡](docs/experiments/PREP-NATIVE-VOICE-TEAM-HISTORY-UI-20261224.md)、[原风险确认界面只读演练](docs/experiments/PREP-NATIVE-RISK-CARD-READONLY-QA-20261224.md)和[Linux 单窗口来源研究](docs/experiments/PREP-LINUX-SINGLE-WINDOW-PORTAL-SOURCE-20261224.md)。真实 Linux 窗口归属、实际授权及键鼠执行仍待验，不把受控 SDK、无窗或 XRes/Portal 连接观测当旗舰交付。

| 模块 | 当前可以验证的进展 | 仍需完成 |
| --- | --- | --- |
| 小黑洞桌宠 | 原始角色、文字交互、本机状态、气泡与同修订的本机看屏预览发起 | 明确真实屏幕/接收方/输入许可，真实核实反馈与状态统一 |
| 语音与观察 | 本地语音草稿、一次明确开麦的原生连续本地识别单项、受邀语音起声暂停及确认修订、只读观察试验 | 连续全双工、外部目标与指代证据融合 |
| DSH 主 Agent | 独立 Preview.4 [本人原正式官 Desktop 同会话文字真实闭环](docs/experiments/PREP-OFFICIAL-DESKTOP-COMPANION-INSTALL-20261225.md)，本人确认官会话与工作区；显式多轮文字、项目续办、同委托修订关联视觉；原生[官方 Team 本机回环](docs/experiments/PREP-NATIVE-DSH-TEAM-HOST-20261224.md)与[单轮正式准入工程接缝](docs/experiments/PREP-NATIVE-TEAM-EXPLICIT-GATE-20261224.md)（默认关闭），[本机任务历史](docs/experiments/PREP-DSH-OBSERVED-TASK-HISTORY-20261224.md) 可记录脱敏实际委托进展与跨重启观察；[历史原面板只读分页（正式改官工作台）](docs/experiments/PREP-LOCAL-DSH-HISTORY-PAGINATION-20261224.md) 可逐页查已有本机观察（原SQLite/HTTP及模拟DOM回归，未验原生GUI，不恢复执行） | 真实视觉和设备授权、真实 Team 服务与费用/停止验收、模型路由与获准工具 |
| 视觉键鼠 | 现有监督入口归属与安全回归，[私有虚构窗](docs/experiments/PREP-OWNED-WINDOW-READBACK-20261224.md) 实测原Host、官方SDK本机回环、实际X11点击与新画面读回 | 真实陌生界面、平台实际输入与独立读回、实时接管及双鼠标 |
| 本地记忆 | 明确记忆、提醒、最近核实结果与项目进度 | 人格连续、来源、纠正删除、经验学习与恢复 |
| 软件交付 | 源码工程预览与独立平台构件 | 干净系统安装/便携、签名、更新迁移及回滚 |

Windows 11 与 macOS 是同等优先的正式目标，各自验收、可分别发布；Linux 持续支持且不阻塞双重点平台首发。八项首发条件仍待逐平台签核。[主线实证状态](docs/PROJECT-STATUS.md) · [当前任务及验收](TASKS.md) · [仓库索引](docs/REPOSITORY-MAP.md)

<details>
<summary><strong>已有验证的范围与未测项</strong></summary>

- 时间轴与指向试验使用合成窗口及模拟语音时序，不能证明真人语音贯通真实桌面。
- 旧 Ubuntu 虚拟桌面曾用 Chromium、Mousepad 完成合成内容的读取与独立读回，原生浮窗实验也覆盖 Ubuntu/X11 浮窗收起、玻璃面板和独立停止；历史记录位于只读存档，可查[公开的工程审计](docs/FLAGSHIP-AUDIT.md)，不能替代旗舰通用能力验收。
- 独立视觉入口、原生平台与 DSH 的真机/真实模型范围，见 [主线实证状态](docs/PROJECT-STATUS.md)和[历史 DSH 复现](docs/DSH-CHECKPOINT.md)。
- KouWen 公开库迁移、基线与回归结果见[迁移记录](docs/KOUWEN-MIGRATION.md)。测试通过不代表现实任务闭环已经通过。

</details>

## 快速开始

### 01 / 不安装，先认识它

打开 [**虚空叩问官网**](https://weiyu199173.github.io/KouWen/)；可以看到新版引力场小黑洞的动作反馈、语音指向和改口的概念演示。网页不使用真实录音或屏幕，不请求设备权限，也不会操作电脑。

### 02 / 从源码体验桌宠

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

</details>
<details>
<summary><strong>Windows PowerShell</strong></summary>

```powershell
git clone https://github.com/weiyu199173/KouWen.git
cd KouWen
py -3.12 -m desktop.host
```

</details>

启动后单击小黑洞展开快捷按钮，点键盘才出现短输入框；简报仅显示状态，点开详情查看对应内容。以下为普通本机虚构内容/隔离实验，未接入的真实能力不会自动启用。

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
- **Freefall**：研究其原生捕获、键鼠执行、实时媒体和安全测试。已接入通用请求去重、档案归属、投递后画面核对与原生滚轮组件；进一步统一文字、经确认语音和显式关联视觉的 DSH 委托代次。仍处于离线及回环验证，尚未通过真机。[来源与许可](docs/THIRD-PARTY.md)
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

各阶段八项目标；实际编号、开工顺序和状态只由 [TASKS](TASKS.md) 维护，证据由 [PROJECT-STATUS](docs/PROJECT-STATUS.md) 索引。融合线搜集的碎片和隔离预拼模块不计作通过。07:16 后续复用与优化见 [NOCA 固定源码评估](docs/NOCA-REUSE-ASSESSMENT-20261224.md) 和 [最新桌宠交互契约](docs/PET-INTERACTION-ALIGNMENT-20261224.md)：真实操作高亮与临时静音、独立状态条仍待接线与实机验收。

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
| [desktop/pet/](desktop/pet/) · [site/](site/) | 桌宠、官网与最终视觉资产 |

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
  <img src="docs/media/black-hole.png" alt="最终 VIS 小黑洞角色" width="96"><br>
  <strong>下一次叩问，由你发起。</strong><br>
  <a href="https://weiyu199173.github.io/KouWen/">官网</a> ·
  <a href="START-HERE.md">开发交接</a> ·
  <a href="TASKS.md">路线图</a> ·
  <a href="https://github.com/weiyu199173/KouWen/issues">反馈问题</a>
</div>

> **最终 VIS 发布状态：** 官网、视觉手册和 README 已切换。实际本机 Horizon 版本已安装；公开 main 的桌面运行时迁移仍待完整发布，暂保旧运行时文件以避免破坏可运行性。旧外观不再是设计依据。
