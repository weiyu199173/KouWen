# 虚空叩问：桌面工程入口

> **现行方向与已有入口分开：** 最新旗舰体验为一次明确授权后本地待命、唤醒后多句持续操控，真实任务结束才回待命，顶部临时静音/停止与独立状态条详见 [CORE R2](../CORE.md#r2--实时感知和操作)、[交互契约](../docs/PET-INTERACTION-ALIGNMENT-20261224.md)。下述手动草稿和普通原生文字是现有/历史工程路径，不是最终语音操控。严格连续语音同 Host/DSH 已有受控回环，真人麦/真实 KWS/屏/输入未验；下一步只看 TASKS。

旗舰版依据[产品契约](../CORE.md)和[任务](../TASKS.md)推进。现有 [关联 DSH 实验](../docs/FREEFALL-FUSION.md#当前使用与限制)和 [Linux 视觉对照](control/README.md)分开验证。已移除 Host 默认计算器、编辑器和自有草稿窗执行绑定。下方专用试验记录仅作历史对照。

纯视觉对照见[真实模型看屏决策与读回](../docs/MODEL-FIRST.md)。Host 已移除附近事件专用录入、Mousepad 自动化和对应启动参数。现有监看账本和用户文件不变。隔离环境中的固定步骤只作回归，不能证明通用能力。

[主线实证状态](../docs/PROJECT-STATUS.md)列出实际入口、风险与缺口。先核对[TASKS](../TASKS.md) 当前断点、已冻结证据与剩余门禁，再贯通同一任务。Hermes 仅供迁移对照。

本目录是首版的**工程集成**，不是可发布的首版。历史验收参考见 [首版规格](../docs/BLACKHOLE-DESKTOP-REQUIREMENTS.md)。

[旗舰 Beta 屏幕观察试跑](SCREEN-WATCH.md)可在指定区域读取固定格式播报，按时段生成供桌宠查询的候选简报。

开发优先级见[当前计划](../TASKS.md)，文件与旧试验见[仓库索引](../docs/REPOSITORY-MAP.md)。启用 [--timeline](TIMELINE.md) 后可选择单窗口、整屏观察或[历史整屏监督对照](https://github.com/weiyu199173/KouWen/blob/54e2aece3c264460c35c49fd105273a4bf97a04c/docs/SUPERVISED-HERMES.md)。普通聊天、真实外部服务与系统操作分开验收。

## 当前原生浮球工程入口

原生 Linux 源码浮球与浏览器预览是不同入口。最新已确认交互是闲置仅原球、快捷/短输入/简报/任务详情/外观分离、最多三泡同轨，见[交互契约](../docs/PET-INTERACTION-ALIGNMENT-20261224.md)。Ubuntu GNOME 会话的 XWayland 普通窗已限定实测；该入口只开放本机界面与文字能力，不开真实麦克风、屏幕、模型、外发或系统输入。Windows 11/macOS 目标机原生许可仍需分别验收。

## 迁移前工程能力记录（历史对照）

- 同一只原创小黑洞呈现真实程序任务状态：文本入口、待授权、执行、停止请求和结果；提醒不覆盖执行态。
- SQLite 保存明确记忆、上一次已验证的实际结果以及提醒；当前到点提醒在运行中的小黑洞面板展示，用户确认关闭后才消除。Windows 驻留开发入口现可请求不含正文的系统托盘通知，尚未做目标 Windows 验收；macOS 仍只有应用内提醒。见 [后台提醒验收](native/REMINDER-ACCEPTANCE.md)。
- 桌宠计算指令仅作历史预览。语音和文字都不会触发系统计算器。
- 系统编辑器短草稿仅保留测试适配器，产品入口已关闭。
- 本地 llama.cpp/GGUF 是旧工程选项，**不要求随首版交付**。新版以用户启用的外部模型处理对话和语音，本机负责唤醒、授权、执行与停止。实际外部语音链路尚未验收。
- 提供浏览器联调入口和 Windows/macOS 原生浮窗开发入口，两者共用同一会话，绑定 127.0.0.1，每次生成会话凭证。默认不开麦、不采集窗口。可选本机语音为限时采集，普通语音先生成听写草稿。Hermes Agent 尚未通过真实服务验收。
- 原生浮窗后续通过统一的视觉控制接口接入。

## 启动与测试

在仓库根目录，用 Python 3.12+：

```sh
python3 -m desktop.host
# 原生工作需获准的图形会话和专用空档案
# Linux：使用可加载 GTK3 / WebKitGTK 4.1 / XShape 的系统 Python
/usr/bin/python3 -B -m desktop.host --native --profile /path/to/new-qa-profile
# Windows/macOS：按 native/README.md 准备并核对目标平台依赖
python3 -m unittest desktop.test_host desktop.execution.test_calculator
```

仅作独立工程模型对照，非当前 Linux 原生入口（Linux --native 明确拒绝模型参数）；已有可信资产且获准时才运行：

```sh
python3 -m desktop.host --managed-engine /path/to/llama-server --managed-model /path/to/model.gguf
```

Linux Chromium 界面联调（需要 Playwright 和实际 Chromium 可执行文件）：

```sh
CHROMIUM=/path/to/chromium python3 -m desktop.smoke.browser
```

角色原设计许可见[根 LICENSE](../LICENSE)和[第三方许可](../docs/THIRD-PARTY.md)。上游选型链接在需求文档，选择不等于已经集成。

## M0 / M1 工程入口

浏览器模式可用 `python3 -m desktop.host --timeline` 打开[本机观察时间轴](TIMELINE.md)。默认关闭。启动参数不授予麦克风或看屏权限。该页用于观察和核对事件，不会把画面交给模型，也不会发出桌面操作。
