# 桌面版基础源码检查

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
