<h1 align="center">虚空叩问</h1>

<p align="center"><strong>XUKONG KOUWEN</strong></p>

<p align="center">
  <strong>让桌面，听懂你的下一步。</strong><br>
  一只正在开发的小黑洞桌面智能体。<br>
  指着屏幕交代任务，做了一半可以改口，明天回来还能接着做。
</p>

<p align="center">
  <a href="#快速开始">快速开始</a> ·
  <a href="CORE.md">核心契约</a> ·
  <a href="#产品主线">产品主线</a> ·
  <a href="#安全边界">安全边界</a> ·
  <a href="#参与开发">参与开发</a> ·
  <a href="TASKS.md">技术路线图</a>
</p>

![大面积暖白透明玻璃桌面与项目原始黑金小黑洞角色](docs/media/event-horizon.svg)

<p align="center">
  <code>ENGINEERING PREVIEW</code> ·
  <code>Python 3.12+</code> ·
  <code>本地优先</code> ·
  <code>用户授权</code>
</p>

> [!NOTE]
> **这是工程预览，不是正式安装版。** 现在可以从源码体验小黑洞桌宠、本地记忆与提醒、任务授权和整屏监督会话。理解真实屏幕指代、自主规划和跨天续办仍在开发中；Windows 与 macOS 的签名安装包尚未发布。

**公开开发仓库：** [weiyu199173/KouWen](https://github.com/weiyu199173/KouWen)。原仓库只作为历史存档；新开发与问题反馈均在此进行。项目原创代码、文档、角色设计、渲染器、动画与素材采用 [MIT License](LICENSE)；第三方代码、依赖和模型遵守各自许可证，见[第三方声明](docs/THIRD-PARTY.md)。

## 不是另一个聊天窗口

你在浏览器里查看订单，指着一行说「把这条的编号和金额写到新草稿」。小黑洞先显示它选中的记录，等你确认。你移开鼠标，又说「等等，换下面那条」。

在这个[目标场景](docs/DESKTOP-REAL-WORK-ACCEPTANCE.md)里，助手要能分清**你说话时指的是哪一条**：改口后立即作废旧计划，重新核对目标，得到本次授权后才继续；写完还要从编辑器读回内容。你随时可以接管，第二天也能查到做了什么、还差哪一步。

这也是项目的验收方式：不靠一段看似聪明的回答，而靠目标、授权、动作和回执能否逐一核对。

## 产品主线

虚空叩问的目标是让你既能实时指挥电脑，也能明确委托它持续工作。小黑洞将把实时操控、自主工作、长期成长与桌面陪伴融为一体。旗舰版以 [DeepSeek Harness（DSH）](docs/DSH.md) 承载主 Agent，计划内置邪月。当前进度与缺口见[代码审计](docs/FLAGSHIP-AUDIT.md)。

[四项核心体验](CORE.md) · [旗舰场景：地震播报、定时简报与卡牌对局](docs/FLAGSHIP-SCENARIO.md) · [当前能做到什么](docs/FLAGSHIP-AUDIT.md)

多窗口持续监视、任务抢占和离席委托仍是研发目标。

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>01 · 看见你的所指</h3>
      <p><strong>实时多模态自主电脑操作系统</strong></p>
      <p>对齐说话时的画面、指针、控件与已核实历史，理解「这一条」。内置虚构订单页已能按真实 DOM 矩形提供候选，外部窗口控件树尚未接入。</p>
      <p><code>整屏观察与语音采集可试</code></p>
      <a href="desktop/TIMELINE.md">查看观察时间轴</a> · <a href="docs/FLAGSHIP-AUDIT.md">查看缺口</a>
    </td>
    <td width="50%" valign="top">
      <h3>02 · 桌宠与 DSH</h3>
      <p><strong>具有长期记忆与自主工作能力的桌宠智能体</strong></p>
      <p>桌宠能显示任务进度和结果，支持显式 DSH 文字对话。语音改口与看屏操作尚未贯通同一个任务。</p>
      <p><code>桌宠已可体验</code></p>
      <a href="desktop/pet/README.md">查看角色与宿主契约</a>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>智能体能力 · 长期记忆</h3>
      <p><strong>记得来时的路</strong></p>
      <p>本地保存明确交代的记忆、提醒和最近一次核实结果。旧版可选 Hermes 网关仅供迁移对照。DSH 可按项目保存手写进度，真实模型与跨天任务待联验。</p>
      <p><code>本地记忆已可体验</code></p>
      <a href="desktop/assistant/README.md">本地助手说明</a> · <a href="docs/HERMES-ASSISTANT-VALIDATION.md">Hermes 边界</a>
    </td>
    <td width="50%" valign="top">
      <h3>专业工具 · 邪月</h3>
      <p><strong>迁移前实验 · 授权源码版本对比</strong></p>
      <p>Hermes 插件与离线命令行复用同一比较器，只读分析获授权的本地 Python 源码，对比文件版本与公开接口，不运行样本。静态事实、运行观察和推断分别记录。</p>
      <p><code>上游插件加载已验证</code></p>
      <a href="desktop/assistant/XIEYUE-SOURCE.md">查看邪月源码分析</a>
    </td>
  </tr>
</table>

## 快速开始

**旗舰版迁移**　[DSH 主 Agent](packages/xk-agent/) 可选接入桌宠连续文字对话，另有[单屏监督实验](docs/DSH-CHECKPOINT.md)，默认仅预览。Windows 11、macOS 优先，Linux 同步支持。见[开放任务](TASKS.md)。

**Linux X11 通用看屏实验**　运行 `python3 -m desktop --help`。详见[模型配置、全屏发送范围、键鼠权限与验证边界](desktop/control/README.md)。已接入 DeepSeek Flash，支持先用合成图验证接口，再由模型看屏选择下一步。桌面模式默认只预览。尚未通过真实模型的陌生界面验收。

### 桌宠与记忆预览

在仓库根目录使用 **Python 3.12+** 启动浏览器预览。下面的体验无需下载模型，也无需开启麦克风或共享窗口。

**macOS / Linux**

```sh
python3 -m desktop.host --timeline
```

**Windows**

```powershell
py -3.12 -m desktop.host --timeline
```

打开小黑洞的对话框，按顺序试一遍。所有示例都应使用虚构信息。

| 步骤 | 操作 | 应该看到什么 |
| --- | --- | --- |
| 01 | 输入「你能做什么」 | 当前配置支持的功能，以及尚未开启的入口。 |
| 02 | 输入「记住：项目代号是星桥」，再输入「查看记忆」 | 带编号的本地记忆；重启同一档案后仍可查看。 |
| 03 | 输入「明早九点提醒我核对星图」，再输入「查看提醒」 | 带编号与本地时间的提醒，可按实际编号取消。 |
| 04 | 打开「时间轴」，回到对话框输入「算 8+9」，选择拒绝 | 时间轴记录待授权和取消，计算器不会启动。 |

### 不开麦，也能试指订单

在时间轴展开「试指同名订单」，把鼠标放到任一行，按 **P** 查看候选编号。调换前两行后重新指示，核对同名订单是否按新位置匹配。

这个功能只读取**内置虚构订单**的页面布局，不读取外部窗口，也不会创建执行任务。详细步骤见[时间轴复核](desktop/TIMELINE.md#试指同名订单)。

时间轴支持单窗口或整屏观察和语音联调。旧计算器与编辑器入口已停止系统执行。时间轴与独立视觉控制会话互不授权。详见[会话与 Hermes](docs/SUPERVISED-HERMES.md)。

<details>
<summary><strong>可选配置与本地数据</strong></summary>

- **浏览器入口**：省略 `--timeline` 可关闭时间轴；加上 `--no-browser` 可手动打开终端打印的本机地址。地址含会话凭证，请勿转发。
- **档案**：默认使用 `~/.xukong-blackhole/state.sqlite3`。测试时可用 `--profile` 指定仓库外的独立目录。SQLite 档案没有独立加密，请勿提交到仓库。
- **语音**：按[语音说明](desktop/voice/README.md)配置 `--voice-model-dir` 后，仍需主动开麦。单次采集最长 30 秒；加 `--voice-partials` 可在明确唤醒后的下一句查看临时转写。普通语音生成可编辑草稿，由用户核对后发送。
- **键鼠操作** 参阅[Linux X11 实验](desktop/control/README.md)。原生浮窗和旧演示不连接此控制会话。
- **提醒**：宿主运行时可在应用内查看到期提醒；退出后不保证弹出系统通知。管理与清理方法见[本地助手说明](desktop/assistant/README.md)。

</details>

## 一次改口，应该怎样发生

下面是目标体验，不代表完整链路已经接通。当前可先用合成数据和只读入口复核其中的局部行为。

| 阶段 | 你说 | 小黑洞应该做 |
| --- | --- | --- |
| 01 · 指向 | 「把这条写进草稿。」 | 结合说话时的指针和窗口，显示编号与金额；有多个候选就先询问。 |
| 02 · 改口 | 「等等，换下面那条。」 | 暂停后续动作，作废旧候选与旧授权，显示新记录；你接管时不再写入。 |
| 03 · 确认 | 「确认，继续。」 | 再次核实窗口，取得本次授权后才写入，并从目标应用读回实际内容。 |
| 04 · 异常 | 结果丢失或无法核实 | 明确说明结果未知，先核对，禁止盲目重复写入。 |

完整验收场景与通过条件见[核心路线图](TASKS.md#第一场演示)。

## 安全边界

<table>
  <tr>
    <td width="33.33%" valign="top">
      <h3>默认，不打扰</h3>
      <p>默认不开麦、不采集窗口。窗口观察与语音分别开启；观察页只在本机保留画面。独立视觉实验启用 --send-screen 后会向所选模型发送整屏。</p>
    </td>
    <td width="33.33%" valign="top">
      <h3>单步确认，随时拒绝</h3>
      <p>模型根据画面提出一步操作，宿主核对焦点与像素，用户确认后发送键鼠输入。聊天回复不能授权操作。</p>
    </td>
    <td width="33.33%" valign="top">
      <h3>结果，可读回</h3>
      <p>请求停止不等于已经停止，界面等待执行器确认。写入结果无法核实时会说明不确定性，避免重复写入。</p>
    </td>
  </tr>
</table>

## 参与开发

项目采用开放式并行研发：[当前阶段目标](TASKS.md)可以任选，也欢迎发现新问题、复现现有方案或提供反例。允许多个 Agent 同题独立实现，主控统一对照、验证与合并。

新会话先读[交接入口](START-HERE.md)、[开发约定](AGENTS.md)、[贡献流程](CONTRIBUTING.md)和[模块边界](ARCHITECTURE.md)。每项工作从最新 `origin/main` 建立独立分支，不直接修改 `main`，不自行合并或覆盖他人成果。

| 要查什么 | 从哪里开始 |
| --- | --- |
| 转写修订、否定和取消 | [语音控制器](desktop/voice/controller.py) · [旗舰版目标](TASKS.md) |
| 指针、窗口与语句时序 | [任务时间轴](desktop/timeline.py) · [观察页](desktop/pet/web/timeline.js) |
| 控件身份与候选 | [控件命中](desktop/grounding/controls.py) · [内置订单试验](desktop/pet/web/order-demo.js) |
| 文字输入、授权、停止与回执 | [桌面宿主](desktop/host.py) · [桌宠视图](desktop/pet/web/pet.js) |
| 看屏和键鼠控制 | [模型接口](desktop/control/model.py) · [执行循环](desktop/control/loop.py) · [X11 输入](desktop/control/x11.py) |
| 项目记忆与跨天续办 | [本地档案](desktop/assistant/session.py) · [Hermes 验证](docs/HERMES-ASSISTANT-VALIDATION.md) |
| 官网视觉与页面验收 | [介绍页源码](site/index.html) · [官网设计记录](docs/OFFICIAL-HOME.md) |

### 复核与测试

运行宿主与时间轴回归测试，无需真实麦克风：

```sh
python3 -m unittest desktop.test_host desktop.test_timeline
```

以下命令复核部分组件，旗舰版验收见[交付计划](TASKS.md)。

```sh
python3 -m unittest desktop.test_timeline desktop.grounding.test_controls desktop.test_host
python3 -m unittest desktop.assistant.test_session desktop.assistant.test_hermes_text_fixture desktop.assistant.test_xieyue_source
node --test desktop/pet/tests/*.cjs
```

官网静态结构回归：

```sh
python3 -m unittest discover -s site -p 'test_*.py'
```

<details>
<summary><strong>已有测试证据与适用范围</strong></summary>

- **时间轴**：Chromium 已用合成窗口和模拟语音时序验证画面变化、句中移开指针、缺失尾帧、窗口缩放及停止共享。实验性源窗口坐标仅用模拟事件验证；真人语音与真实选窗仍待联合验收。
- **跨应用**：Ubuntu 虚拟桌面曾用 Chromium 和 Mousepad 完成合成资料的读取、授权、写入和独立回读。[查看工作流记录](https://github.com/weiyu199173/xukong-kouwen/actions/runs/50431013142/job/155604210469)。
- **原生浮窗**：Ubuntu/X11 工程试验覆盖浮窗收起、玻璃面板和独立停止。[查看浮窗记录](https://github.com/weiyu199173/xukong-kouwen/actions/runs/50431535411/job/155605978893)。
- **平台**：Windows 11 与 macOS 同等优先，分别验收、分别发布。Linux 保持支持。既有最低版本要求仍需真机验证。

</details>

提交变更时请写明用户可见变化、复现步骤、失败路径、性能数据和未测平台，并区分合成数据、真实服务与真机实测。截图前请遮盖私密窗口、文件名和凭证，不提交真实录屏、个人数据、令牌或模型文件。

---

<p align="center">
  <a href="docs/FLAGSHIP-AUDIT.md">工程状态</a> ·
  <a href="TASKS.md">开发路线图</a> ·
  <a href="docs/THIRD-PARTY.md">第三方项目与许可</a> ·
  <a href="docs/LEGACY-USB-PREVIEW.md">旧版 Go / USB 归档</a>
</p>

<p align="center"><sub>虚空叩问 · 持续开发中。感谢每一次认真叩问。</sub></p>
