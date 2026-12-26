# 原 Freefall Brain + 原有 Linux 管道：正式 Root 的设备适配候选

## 原版证据

原 Freefall MIT [v0.3.1](https://github.com/walidboulanouar/freefall/releases/tag/v0.3.1) 固定 commit `88520b21c6afdb85ad616d3486ca6cf988a40eeb`。官方 Linux AppImage asset 930867663（77,683,192 B）本次一次下载，发布 SHA256 `9d714061fb3cb787a58a54334ef540fcc6ecc954c8d513412edadee6ec584aa7` 实测一致。仅从隔离环境运行原解包 AppRun 子命令 `client --help` 和 `client --mode drive --text fictional`；分别 exit 2，后者原文拒绝 “drive mode needs the app's consent flow, which this headless client does not have”。未运行裸 AppRun（会启动 Brain）、没有真实设备或模型调用。原未标版锁定 HEAD `a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a` tree `6769dd6b904392d29df7d05a279672c158c97f16` 同样拒绝 headless Drive。本项目保持完整原上游 gitlink，原 Brain 源与协议不重写，不另发一个 Freefall GUI。

可借鉴但未宣称可直接安装真实 GNOME 的 MIT 社区 PR：
- [#1706](https://github.com/walidboulanouar/freefall/pull/1706) `c1938aba52888dba0ea65991bedc95628e831cb0`，真实 app-core Bridge 调用原 Rust runner UI hooks，原 consent+owner，实际作者 Xvfb/XTest 验证，Wayland 明确未验。
- [#2506](https://github.com/walidboulanouar/freefall/pull/2506) `e074cbb352bc7949b8684134e092cda6e40ede10`，原 Linux Portal/PipeWire/RemoteInput Drive 入口；包含额外 --yes、evdev、wlroots direct 与任意 PATH opener 方案，不整体采用。
- [#2405](https://github.com/walidboulanouar/freefall/pull/2405) 明示 GTK GUI 的 Drive disabled；[#1762](https://github.com/walidboulanouar/freefall/pull/1762) X11-only；[#2741](https://github.com/walidboulanouar/freefall/pull/2741) Windows；[#2850](https://github.com/walidboulanouar/freefall/pull/2850) 作者 X11 已验、Wayland 明确未验；[#1916](https://github.com/walidboulanouar/freefall/pull/1916) KDE GUI、真实模型仅 dry-run、真实 Drive 未验。均非本轮实际 GNOME 操作交付。

## 接缝

原 Freefall a85 Python Hub/Session/instant/原模型协议为规划权威；通过实际原 owner HMAC 的本地 loopback v1 协议，接当前原有、此前真实编译的 a85 native Portal/PipeWire/RemoteDesktop worker。当前 Root/Task/permission/真实同一 OS lease、GNOME 原本机遮罩与目标局部核验、原 native Line/plan/receipt fence 均保留。未引入二号智能体、视觉模型或脚本。原 app Drive 明确许可映射真实 Shell/系统 Portal；已配置接收方的当前实际 session.created 先核后送图；不默转原 DSH 授权或复制密钥。原 Brain 的 confirm.request 交独立真实用户许可回调，无此回调拒绝，不为普通动作额外请求逐次人工确认。

本地原 source PTS 映射 v1 client clock，保护后的 JPEG 与实际 frame seq；只保有界内存保护后图，原 command id 绑定实际 native effect。原目标局部稳定才可引用稍旧的模型 frame；实际 native 再审/写入门完全保留。已提交仅 ACK 实际 dispatch，新帧带给原 Brain，记 observed 不冒独立目标核实。未知不发送假失败、停止该原连接、不重放。原任务结束但已提交仍 needs_user_verification，原历史审计/hold 不擦。原动作次数无新增限制；原 native worker 的真实不支持动作如跨命令持键、剪贴板/AX 仍显式待接，未称已具备完整 UI parity。

原 ink.draw / say / say.partial 事件原样可交可信本地 presentation sink，绝不新建绘图 grammar 或授输入。Guide 原模式无 Drive、零输入；现有全桌面 worker 软件验证仅复用原既有许可，独立新 ScreenCast-only 入口、真实标记显示与原 Live/二进制语音/后台等能力需分别完成原平台接线，不删除其原协议/源码。

## 实际离线证据

固定 a85 原 Brain + 其官方锁的 34 个 Linux base runtime 依赖，实际 loopback、原 Hub/instant/原协议、原既有 NativeFreefallWorker 私有 pipe（虚构屏幕和 OS peer）、原 SQLite Task/效果回执。外部网络、真人设备及 API 为零。
- 原即时 scroll down / scroll up 两条新 Task，原真实 Brain各判一次，原写回执各1 submitted，真实源虚构读回变化；同一原 worker 和确认各一次；原 Brain任务终态、目标尚需独立核实。未批准实际 provider recipient 零图零动作；2/2 4.964s。
- 原未知 native 回执无假 ACK/重放；原 Guide fictional model 经原实际 Hub 发出 ink.draw rect 原事件抵达本地接收器，零 native input / SQLite input receipt；原 click middle/right ×2/3 仍通过同实际点位保护并拒遮挡；3/3 4.668s。
- 新5组与原 native/full desktop/task-only interrupt: 实测 42/42，51.060s，无 skip。只软件验证，非实际屏幕显示或物理键鼠，也非真实收费 API 模型结论。

可用原官方 runtime 与本仓独立树运行：
```
PYTHONPATH="<已验证官方依赖>:<原a85 src>:<本仓>" python3 -B -S -m unittest -q \
  desktop.dsh_visual.test_full_desktop.NativeDesktopTest \
  desktop.dsh_visual.test_task_only_interrupt \
  desktop.dsh_visual.test_freefall_brain_client.OriginalNativeBrainTest
```
旧官方视觉模型路径无行为改动；本轮不改正式 launcher/主线，不开实机；合体需要实际原独立 Root 选择原 Brain adapter、真实 provider recipient 同意、原 UI/Stop/真实导航组合和后续真人联验。
