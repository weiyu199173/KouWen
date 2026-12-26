# 桌面版基础源码检查

> **2026-12-26：** [当前恢复卡](../../docs/CURRENT-UPSTREAM-HANDOFF-20261226.md) 记录新上游锁与未验项。新版官 DSH **仅显式离线资产核验**：`python3 -B -m desktop.qa.native_official_companion_text --verify-local-assets --official-desktop-version 0.4.0-alpha.2 --appimage /absolute/verified/AppImage`。不传真实 profile，不启动模型、窗口或设备，alpha.2 真实 paired-launch 仍被明确拒；旧 alpha.1 默认不变。详情见 [官实物迁移](../../docs/experiments/PREP-OFFICIAL-DESKTOP-ALPHA2-MIGRATION-20261226.md) 与 [Freefall 编译说明](../../docs/experiments/PREP-FREEFALL-LINUX-LOCKED-COMPILE-20261226.md)。

> **2026-12-27：** 当前 rc.1 + 原 Freefall 普通联合入口的本人菜单启动、独立应用身份、启动失败提示和 Ubuntu 专属沙箱配置（仅实际拒绝时）见 [Linux 正式入口启动说明](LINUX-KOUWEN-LAUNCHER.md)。以下旧 P7/alpha.2 指引只保留各自历史边界。

> 交互式开发须把真实原生可见切片的通过/失败与这里的源码检查、合成 PCM、模型回环分开记录。按 [现在的目标与实际断点](../../TASKS.md) 及 [原宠实际反馈](../../docs/PROJECT-STATUS.md)，用户本人操作发现未能识别或者状态没显示则保留失败，不得以模拟成功覆盖。

**现行首发以 CORE/TASKS 为准：Windows 11、macOS 同等优先，Linux 持续支持。** [历史 Linux 跨窗写入与重启读回验收](https://github.com/weiyu199173/KouWen/blob/54e2aece3c264460c35c49fd105273a4bf97a04c/docs/LINUX-FIRST.md)仅用作固定专项复现；Ubuntu GNOME/XWayland 原生浮球 UI 及虚构简报、指认的限定实测见 [Linux 原生入口与实证](../native/linux-overlay.md)；不扩大任何真实设备范围。实际新路径与验收参见[主线实证状态](../../docs/PROJECT-STATUS.md)及[当前任务](../../TASKS.md)。

从仓库根目录用 CPython 3.12 运行：

```text
python -I -B desktop/qa/source_check.py
```

无需安装 Qt、语音依赖或模型。检查源码是否能编译、Host 声明的资源是否齐全且非空、帮助入口能否打开，以及启动前检查、停止状态、托盘提醒和唤醒文本规则。不会连接真实麦克风和外部模型，也不会执行真实桌面操作。旧 Go/USB 工作流不覆盖这里。此入口不触发 GitHub Actions 或发布、不生成安装包。

通过这组检查不代表中文声学唤醒、连续指令、安装、桌面互动或跨应用读回通过。Windows 11、macOS 及历史 Windows 10 兼容对照仍按[原生验收表](../native/qa-matrix.md)另测。

## Linux：只读浏览器选择回归

在有 Python、Playwright 和可信的可沙盒 Chromium 的隔离测试环境中，可以用仓库自带的镜湖／星桥本地夹具校验选中记录：

```sh
XK_CHROMIUM=/absolute/path/to/chromium python -B -m desktop.qa.check_linux_atlas_selection
```

入口仅跑无头浏览器。它拒绝脚本合成的 DOM 点击，将可见选中内容绑定到本页当前轮次，并拒绝切换、改动或重新选回相同文字后的旧凭据。这里的测试点击不是人的批准；无桌面前台证明，不启动 Mousepad，不写应用或文件，不用麦克风。原生 Linux 浮窗、受限编辑器读回和实体音频须另在已授权的交互环境验收。

## 发布前分别记录三类证据

| 范围 | 可以认定 | 不认定 |
| --- | --- | --- |
| [冻结 Ubuntu 工程记录](https://github.com/weiyu199173/xukong-kouwen/actions/runs/50448601629/job/155661352057) | `06296f074493` 在虚拟桌面上的合成资料读回与虚拟音频测试；同一轮仍观察到 `queue_full` | 当前版本跨应用操作、连续语音、实体麦克风或发布验收 |
| 当前只读检查 | 基础检查只覆盖源码；Atlas 只覆盖无头 Chromium 的可见选中记录；Windows preflight 只报告 JSON 前置项 | 原生窗口与编辑器行为、真实声学、跨应用操作或安装 |
| 未来在授权 Linux X11 环境执行的空白预检 | 记录精确版本；核实已授权的私有 X11、当前来源和同一个新建空白编辑对象；两次字符数均为零、无正文读取或写入、收尾已确认后才算预检通过 | 原生前台授权、跨应用写入及独立读回或声音验收 |

`--preflight` 退出 0 只表示报告已生成，不能覆盖 JSON 中未满足的前置项。真实模型测试缺少资产时会跳过，退出 0 不能证明模型运行过。CI 日志只统计实际输出的完整证据行，不统计日志打印的检查命令。缺少环境或必要证据时记录为未验收，不以历史记录、替身或空结果填补。

## 正式官方 Desktop / P7：启动前本地资产核验

无需填写官配置目录或启用文字、语音：使用当前实际 P7 启动入口的
`--verify-local-assets --appimage /absolute/verified/AppImage`，原 WebP 默认；
明确选择 Three 时可另附 `--orb-renderer three --three-archive /absolute/three-0.180.0.tgz --orb-quality high`。
仅核本地锁定资产，不安装、不启动、不访问官配置/Key，不证明正式运行可用。
完整命令、已锁来源、错误边界和实际复现见[专项](../../docs/experiments/PREP-P7-OFFLINE-LOCAL-ASSET-CHECK-20261226.md)。

### P7 安装和启动准备（资产核验通过之后）

这是**已配置的正式 DSH Desktop + 叩问单条文字预览**的恢复指引，
不是可发布安装包。当前只锁 Linux x64、官方 Desktop 0.4.0-alpha.1；
Windows 11/macOS 同等优先，分别采用原 Qt/WebEngine 与 AppKit/WKWebView 候选，
按[目标机验收](../native/README.md)准备；不能用本 Linux AppImage 或原旧 USB 入口冒充通过。

1. 从上述核验通过的**同一完整源码**打包原 P7（只生成文件，不安装）。
   若原官方管理器已经确认同一 P7，不必重复安装：

   ```sh
   python3 -B packages/dsh-companion-bridge/pack_local.py /absolute/new/private/output
   sha256sum /absolute/new/private/output/kouwen-dsh-companion-bridge-0.1.0-preview.7.tgz
   ```

   正确包为 19779 字节，SHA256
   `b93630a94129ee617591aaf081201a339a6cdf598c404c0a31ad56de0377e7e6`。
   不符即停，不改锁或自动换包。需要安装时，须获本人同意、原官应用先正常退出，
   使用**已验同一官方版本**的随附 CLI（从原 AppImage 在新的私有临时目录执行
   `--appimage-extract` 后的 `squashfs-root/resources/runtime/cli/bin/dsh`；
   `--version` 核为 0.4.0-alpha.1）。在原注册启动项相同的
   `DSH_HOME` / XDG 配置环境中执行官方本地
   `<上述随附CLI的绝对路径> plugin --profile desktop add <绝对P7包路径> --offline --ignore-scripts`。
   只选同一已配置官方档案，不复制 Key、不改成空白或其它档案，
   不以安装 exit0 代替真实插件加载。原官方安装实证见
   [固定记录](../../docs/experiments/PREP-OFFICIAL-DESKTOP-COMPANION-INSTALL-20261225.md)。
2. 仍留在本人的正常 Linux 图形会话、沿用原注册启动项的同一 XDG 环境，
   确认原官应用和旧叩问浮球都已正常退出。只有本人明确批准本次实际文字
   配对后才运行，不与离线核验参数混用：

   ```sh
   /usr/bin/python3 -B -m desktop.qa.native_official_companion_text \
     --appimage /absolute/verified/deepseek-harness.AppImage \
     --official-dsh-home /absolute/existing/official-home \
     --existing-official-app-normally-exited \
     --confirmed-one-official-text-preview
   ```

   原 WebP 默认。若明确选择已核 Three 离线包，高档参数同上节；
   不需要额外编造账号、第二 DSH 或模型。正常入口**不带
   `--submit-once`**：本人点击键盘和发送提交一条实际文字，原官工作台
   查看真实会话，小球只给简报。一次限额结束/结果未知不自动重发；
   语音是独立明示模式及原音批准，不因启动文字而开麦；屏幕/输入亦未授权。
3. 若仍未启动，保留原数据并按提示核对：

   | 提示涉及 | 接下来 |
   | --- | --- |
   | 已配置官方目录 | 重新选择原来已经配置的绝对普通目录，不创建第二套。 |
   | XDG_RUNTIME_DIR / Wayland | 返回本人正常图形会话，以普通用户运行；不要代填显示地址、使用 root 或重新绑定别人的会话。 |
   | 专用空工作区 | 与同一注册官应用核对 `XDG_DATA_HOME/kouwen/desktop-text-workspace`（默认数据根为 `~/.local/share`），应为本人拥有且权限 0700 的空目录。原文件不自动删除或移走，非空先停并核对。 |
   | 私有配对目录 / 用户命名空间 | 核当前运行目录及普通用户沙箱支持；不可改用 `--no-sandbox`、强行提权或清理别人的目录。 |
   | 原生浮球依赖 | 核原 [Linux 原生入口](../native/linux-overlay.md) 的系统 Python、GTK3/WebKitGTK 4.1、X11/XShape 与合成器。依赖可加载不等于屏幕实际可见。 |

   正常关闭本次原球会进入原收尾流程；官方应用独立保留。实际任务停止与关窗
   不同，结果未知须核对原官会话、不要盲重试。高档视觉如出现负荷问题，
   下次明确采用原 WebP（移除 Three 三项参数），不改原资料、角色、官方
   安装或密钥。尚未取得本人新授权时，停在离线资产核验即可。
