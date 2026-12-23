# 虚空叩问：原生桌面验收

> 原生目标交互更新见 [CORE R2](../../CORE.md#r2--实时感知和操作) 和 [交互契约](../../docs/PET-INTERACTION-ALIGNMENT-20261224.md)：实际操控持续高亮/顶部左临时静音恢复和右 Stop，结束回待命，小固定状态条与球位置独立。真实窗口层级、点击穿透、麦释放、任务继续/停止/撤权、系统安全界面优先逐平台实测；当前是目标，不称已接真实控制。

现行产品与平台验收只按 [CORE](../../CORE.md) 和 [TASKS](../../TASKS.md)；[旧首版规格](../../docs/BLACKHOLE-DESKTOP-REQUIREMENTS.md)仅历史对照。本页是原生窗口源码验证；现有 `desktop.host --native` 不接默认原生计算器或编辑器执行器。进程证据不能代替窗口实测，HTML 样张、模拟或交叉编译也不能代替真机。

- 源码启动入口：`python -m desktop.host --native`，使用同一个助手档案及网页版的拟人小黑洞素材。工程依赖见 [requirements.txt](requirements.txt)，Windows/macOS 工程依赖建议在普通用户的独立 Python 环境准备；Linux 使用已有系统 Python GTK3/WebKitGTK 4.1/XShape，见[当前入口](linux-overlay.md)。这不是签名安装包。
- 启动前先检查平台与原生依赖；失败不会打开档案、模型或本机服务，不会改用浏览器。Windows 候选使用原生 x64 Python、可接收输入的桌面及 Qt / WebEngine，最低为 Windows 10 1809；不是 Home/Pro 记事本验收权限检查。macOS 候选检查 14+ 与 Foundation、AppKit、WebKit；Linux 已在 Ubuntu GNOME Wayland 经 XWayland 限定验证本机 UI，不启真实模型／设备。依赖可加载不代表目标系统窗口、屏幕或辅助功能已经验收。
- 收起或隐藏对话不等于停止任务。Windows/macOS 候选原生菜单或托盘的「停止当前任务」接入同一任务控制器，不依赖 Web 视图是否有响应；当前 Linux 原生 UI 仅在存在相应真实任务时显示独立停止控件，不宣称已交付系统级急停。退出应用才会走宿主关闭流程并等待执行线程收尾；停止请求不等于确认停止，已经提交的动作不会被伪装成回滚。
- 实际点击目标坐标留在原生宿主。历史受限计算器适配器以任务、控件、阶段和操作系统坐标空间作为对照；它没有接回当前 Host 的默认执行入口。当前投影仍要求同任务的实际目标依据；未经确认的屏幕映射、窗口切换、停止中及执行结束时不显示定位。浏览器不会把原生物理像素误当网页坐标。
- 只有带原生显示框证据的读回才进入已核对结果。关闭和拒绝无权构造已执行回执。
- 无真实目标系统测证前，macOS 14、Win10 上的点击穿透、系统读回和跨屏表现均是首版未验收项。不要使用开发者权限或绕过系统权限验证。

## 当前基线

- Windows 原生候选依赖 Qt 6.8。其[官方支持配置](https://doc.qt.io/qt-6.8/windows.html)从 Windows 10 1809 x64 起；早于 1809 的 Windows 10 不在这个依赖的官方范围内。记录这个缺口，不把候选依赖的最低要求写成已经达成的产品兼容结论。
- macOS 采用 AppKit / WKWebView；坐标空间需要与 AX 运行时核对。每个必验版本/架构要单独记录，不能用 macOS 15 代替 14，也不能用 Windows Server 代替 Win10 客户端。
- Linux 源码浮球：见 [Linux 原生浮球](linux-overlay.md)。X11/XWayland 透明窗口与 Linux 看屏、输入和 R7 平台验收分别记录。

## 专用 QA 机器：先锁定正确的源码环境

从仓库根目录检出要验收的开发提交并记录 `git rev-parse HEAD`。这次要启动的是 **`desktop.host` 虚空叩问**，不是仓库顶层旧 Go／llama.cpp USB 浏览器包；不要用 `Start.cmd`、`Start.command` 或旧 portable Actions 产物。保持完整源码目录，包括 `desktop/pet/web/` 与 `desktop/smoke/workflow-fixtures/`；两个入口会从各自模块定位资源，不替换成旧版网页。

[requirements-qa.lock](requirements-qa.lock) 是独立、全量钉版本及 wheel SHA-256 的 **CPython 3.12 源码 QA 环境**。它不更改日常开发依赖范围，不分发任何 wheel，也不是签名安装包。仅在另行授权的普通用户图形 QA 桌面使用。需要新的虚拟环境；如同名目录已经使用，另取新目录，不复用已装包或实际助手档案，也不提交 `.qa-venv/` 或其中的测试档案。

### Windows 10 客户端 x64（PowerShell）

```powershell
py -3.12 -m venv .qa-venv
if ($LASTEXITCODE -ne 0) { exit 2 }
$Python = ".\.qa-venv\Scripts\python.exe"
& $Python -c "import sys; from desktop.native.qa_platform import platform_facts; f=platform_facts(); print(sys.version.split()[0], f); sys.exit(0 if sys.implementation.name=='cpython' and sys.version_info[:2]==(3,12) and f['cell'].startswith('windows10-') else 2)"
if ($LASTEXITCODE -ne 0) { exit 2 }
& $Python -m pip --isolated --require-virtualenv install --index-url https://pypi.org/simple -r desktop/native/requirements-qa.lock
if ($LASTEXITCODE -ne 0) { exit 2 }
& $Python -m pip check
```

先确认上面的平台命令返回 0，且为本轮预定的实际 Win10 构建号和版别；Windows Server、模拟 x64 或用更新版偷换目标不算。命令失败则停止，不改权限、不强装。

### macOS 14（Apple Silicon / Intel 分开记录）

```sh
python3.12 -m venv .qa-venv || exit 2
QA_PYTHON=.qa-venv/bin/python
"$QA_PYTHON" -c "import platform,sys; from desktop.native.qa_platform import platform_facts; f=platform_facts(); print(sys.version.split()[0], f); sys.exit(0 if sys.implementation.name=='cpython' and sys.version_info[:2]==(3,12) and f['cell'].startswith('macos14-') and platform.machine().lower()==f['architecture'] else 2)" || exit 2
"$QA_PYTHON" -m pip --isolated --require-virtualenv install --index-url https://pypi.org/simple -r desktop/native/requirements-qa.lock || exit 2
"$QA_PYTHON" -m pip check
```

先确认平台命令返回 0，且是原生 Python 架构。macOS 版虚空叩问使用 AppKit / WKWebView；锁中 macOS 的 Qt **仅供**下面的只读合成记录工具使用，不是 macOS 产品运行时要求。安装锁仅核对候选 wheel，不证明目标系统的窗口、辅助功能或系统编辑器可用。Qt 是固定验收基线，不能用来浏览外部网站；是否可发行仍需单独审计依赖安全更新和许可证。

### 可选语音依赖（仅源码 QA）

只有在获准的专用目标机上才按[语音 QA 锁与不录音核查](../voice/qa-lock.md)另外准备依赖。它不替换本节的原生宿主环境，不安装模型，不请求麦克风权限，也不证明设备可用。

### 选一个入口运行

下列 `python` 指上面虚拟环境内的解释器（Windows 用 `& $Python`，macOS 用 `"$QA_PYTHON"`）。不用 API 密钥、旧本地模型、账号或用户的已有助手档案。

```sh
# 虚空叩问原生源码入口：用专用新档案，不开启实验编辑器或语音选项。
python -m desktop.host --native --profile .qa-venv/xukong-qa-profile

# 单独运行：固定合成资料的只读验收，不执行应用操作。
python -m desktop.smoke.qt_source --confirm-source-only --dataset atlas --once

# 只输出可用性/缺项，不打开编辑器，不授予操作权限。
python -m desktop.smoke.qt_source --confirm-source-only --guarded-notepad --preflight
```

只读前置检查报出 “UIA 未预加载” 是缺项，不要靠管理员运行、绕过辅助功能权限或在观察线程自动生成类型库修补。需要核对启动依赖，用同一虚拟环境执行 `python -m desktop.smoke.native --preflight`；获准后可以再跑 [仅源码进程冒烟](qa-matrix.md#当前可运行的两项检查)。旧计算器执行资格脚本没有接到当前产品入口，不应以旧命令或样例数据充当凭证。签名发布、窗口焦点、权限和原生真实操作须分别验收。

平台实现和复核：[macOS 窗口](macos_overlay.md)、[Windows 窗口](windows-overlay.md)、[验收矩阵](qa-matrix.md)。

## 断网验收准备：核对已有 wheelhouse

在仓库根目录，用 Python 3.12 运行以下命令。它可以在 Linux 等准备机上核对另一目标平台的文件；先将所需 wheel 放在普通本地目录，不使用网络盘或云端占位文件。

```sh
python -X utf8 scripts/check_qa_wheelhouse.py --target windows-x64 --wheelhouse PATH_TO_LOCAL_WHEELS
```

macOS 14 分别选 `macos14-intel` 或 `macos14-arm64`；要一并核对可选语音 wheel，加 `--with-voice`。退出码 0 仅表示对应该份锁中列出的文件和 SHA-256 均匹配。退出码 1 时根据 JSON 的 `missing`、`hashMismatch` 和 `unreadable` 补齐；2 表示参数、锁或目录无法使用。错架构的轮子不能顶替，额外文件不计入通过数。

这不是安装或实机报告。脚本不安装、不导入 wheel、不加载模型、不启动窗口，也不判断当前机器与目标是否一致。把文件拿到获准的目标机后，仍须执行前面的平台核查及独立安装、`pip check` 和原生验收。在不匹配的系统上，pip 可能因 marker 跳过所有包后仍返回 0，不能把这记为安装成功。
