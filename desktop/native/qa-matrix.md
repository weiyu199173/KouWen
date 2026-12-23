# 虚空叩问原生桌面验收矩阵

> **新增现行交互复核点（按 CORE/TASKS 对应目标，不新增阶段）：** 真正开启后的持续唤醒和两句自然指令；实际任务操控高亮全程一致，左临时静音实际释放但任务仍持续、恢复新源、右 Stop 静音也可用、真实结束才回待命、彻底关闭撤权；小条独立固定且不抢焦。每平台分开证明真麦/声源、真模型、真实输入、新帧读回与真实用户可见状态。未通过的实际与模拟回归分栏，不由单测/美术演练代替。

本页的旧 Windows/macOS 目标机工具仍只开放原生加载前置检查和源码进程冒烟；另有[Linux 原生浮球/合成简报限定实证](linux-overlay.md)，不替这些目标机工具、真实设备准入或 R7。最新[产品契约](../../CORE.md)要求通用看屏操作；`desktop.host --native` 的默认 Host 没有接入原生计算器执行器。**批准被接收不代表执行：计算器预览批准后可返回 HTTP 200，最终回执是 `unavailable`、提交次数 0、没有结果。** 这不是目标机或依赖安装问题，不恢复旧专项执行路径。旧冒烟不替代[现行多应用验收](../../TASKS.md)。

| 验收目标 | 可以采用的证据 | 当前状态 |
|---|---|---|
| 云端 Linux x64 | 验收工具纯逻辑单测，旧工程浏览器闭环资料 | 不做也不计入任何 Win/Mac 验收 |
| 单台 Ubuntu GNOME / XWayland | 实际普通窗口的原球、拖动、透明穿透、焦点、短输入、只读合成指认和同轨气泡 | 当前限定候选 UI 实证，首帧和静态组合等未测见 linux-overlay；真实屏/麦/模型/系统输入及 R7 未验 |
| Windows 10 x64：1809/17763 与 22H2/19045，各测 Home、家庭中文版、家庭单语言版和 Pro | 真实客户端、普通权限、系统计算器包、原生浮窗 | 原生待测，Server 2022 不能替代 |
| Windows 10 x64：1809 之前 | 单独评估旧版原生 UI、启动器与观察器，不能用现有 Qt、现代客户端或转为网页来证明 | 尚无可验收的原生路径 |
| Windows 11 Home/Pro x64 | 客户端版本实测；分别核对权限、停止 | 原生待测，不替 Win10 |
| macOS 14 Apple Silicon | 真机或已批准的交互 Desktop VM；非 root；系统计算器 AX | 原生待测，macOS 15 即便成功也不能替代 |
| macOS 14 Intel | 实际 Intel 架构、非 Rosetta 的证据；单独验证 | 原生待测，不由 ARM 证据推断 |

Windows 仅列候选 Qt 6.8 的 [1809+ x64 支持范围](https://doc.qt.io/qt-6.8/windows.html)；观察器的 [IsWow64Process2](https://learn.microsoft.com/en-us/windows/win32/api/wow64apiset/nf-wow64apiset-iswow64process2) 自 1709 可用。低于 1809、ARM/模拟层和不同版别都不能由此推导兼容性。报告显示实际构建号，22H2 的合格证据不替代 1809。初始边界取 1507/10240、1607/14393、1709/16299、1803/17134、1809/17763、22H2/19045；全覆盖承诺前补验中间构建、家庭版细分、32 位与 ARM。保留当前候选路径，独立评估早期构建是否需同功能 Win32 主界面，不以降级功能掩盖版本缺口。[微软 SKU 说明](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-getproductinfo)。

历史 [Actions run 50016584716](https://github.com/weiyu199173/xukong-kouwen/actions/runs/50016584716) 的 macOS 15 Intel/arm 、Windows Server 2022、Linux 24.04 构建的是旧版模型包，不测试这里的浮窗或系统计算器。不能引用为本版本最低客户端验收。仓库未配置这次合格认定的目标机任务。

## 当前可运行的两项检查

从已锁定提交的仓库根目录，用对应目标机的 QA 虚拟环境解释器运行。只在获准的专用普通用户图形会话中启动。不要开启模型、语音、外部服务或使用日用档案。

```sh
# 不开应用、不建档案、不监听端口、不写报告；固定 JSON 输出到终端。
python -m desktop.smoke.native --preflight

# 获准后，在原生入口开全新的临时档案；证据文件不得已存在。
python -m desktop.smoke.native --shell-only --confirm-interactive --output evidence-new.json
```

- `--preflight` 先查系统、架构、客户端和普通用户图形会话，再调用正式入口的原生依赖加载检查，不运行返回的窗口启动函数。0 只表示前置检查通过；1 是原生加载准备失败；2 是目标平台或参数不符合。依赖能加载不等于窗口可见。
- `--shell-only` 只观察实际子进程的鉴权回环空闲状态和应用正常退出；只有这两步都得到证据，才报告 `shell-process-pass`。框、浮球或浏览器是否出现，须由操作员另行核对，机器报告不作判断。它不观测辅助功能、设备输入、应用操作、独立读回、设备释放或安装包。失败时正常关闭测试浮窗；验收器不会强杀来伪造停止。
- Linux 会拒绝这两个 Win/mac 目标机检查，不创建证据文件；Linux 自身的原生浮球入口和证据见 [linux-overlay](linux-overlay.md)。Linux 开发可运行 `python -m unittest desktop.native.launcher_startup_test desktop.smoke.native_test -v`；纯模拟及 Linux 的拒绝测试均不是 Windows/macOS 实机结果。

## 历史计算器验收：当前代码未接通

原有 `--confirm-interactive --output`（不另选模式）现在明确退出，不会自动改成进程检查或写“通过”。保留既有读回和停止判定作为历史回归对照；没有当前可运行的计算器资格路径。旧要求包括审批前取消、保护已打开的计算器、独立读回 888 并引用到提醒、部分操作后停止且不污染已核实结果。审批取消、零输入和停机退出均不能替代部分操作后的真实停止。未来的当前产品验收应从通用看屏入口按 [模型规则](../../docs/MODEL-FIRST.md) 和[现行多应用验收](../../TASKS.md)执行（[历史验收对照](https://github.com/weiyu199173/KouWen/blob/54e2aece3c264460c35c49fd105273a4bf97a04c/docs/DESKTOP-REAL-WORK-ACCEPTANCE.md)），不把固定脚本接回产品。

正式首版另需在目标机覆盖安装包和正常升级卸载、签名与系统权限、休眠、缩放/多屏、语音、外部模型和断线、独立停止以及跨重启提醒。进程冒烟不证明这些能力。

## 1809 之前：候选路线，不是支持声明

| Windows 10 消费版构建 | 同一桌宠完整体验的证据 |
|---|---|
| 1507 / 10240、1607 / 14393 | 当前 Qt 路线不覆盖，微软 WebView2 矩阵也没有这些消费版。Enterprise LTSB/LTSC 例外不适用于 Home、家庭中文版、家庭单语言版或 Pro。未找到可声明支持的完整路径。 |
| 1709 / 16299、1803 / 17134 | 当前 Qt 路线不覆盖；可评估 Win32 浮球＋内嵌 WebView2，但仓库未实现，未跑实机。 |
| 1809+ / 原生 x64 | 保留当前 Qt 候选，仍以实际客户端验收为准；不能从 22H2 推断 1809，也不能从 x64 推断 32 位或 ARM64。 |

依据：[Qt 6.8 Windows](https://doc.qt.io/qt-6.8/windows.html)、[WebView2 支持范围](https://learn.microsoft.com/en-us/microsoft-edge/webview2/#supported-windows-versions)、[Windows 客户端生命周期](https://learn.microsoft.com/en-us/lifecycle/products/windows-10-home-and-pro)。微软对 [22H2 的 Edge 和 WebView2 更新承诺](https://learn.microsoft.com/en-us/deployedge/microsoft-edge-supported-operating-systems)至少到 2028 年 10 月，不等于 Windows 系统仍受支持，也不延伸到 1709/1803。旧版本若能运行，仍要单独判断是否适合部署。

**第一个验证点：** 等获准的 1709 x64 家庭中文版普通账号桌面可用，再做仅替换 Windows 窗口和渲染的试验。透明浮球、输入穿透指针及独立托盘停止由 Win32 管；明确打开面板后，在自有窗口内嵌 WebView2，复用原桌宠资源和同一个 Host 会话。不退到外部浏览器，不使用冻结的旧引擎掩盖兼容问题。安装或初始化失败如实记录，不自动改用其他浏览器。使用与宿主架构匹配的 Loader 和官方 Evergreen Runtime，记录构建号、真实 SKU、进程架构及 Runtime/宿主版本；[Runtime 部署](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/distribution)和 [SKU 定义](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-getproductinfo)仅供准备，不是通过凭证。

成功必须实际显示原面板，并在人机操作下验证透明区穿透、可见区响应、焦点、中文输入、混合 DPI，以及渲染失效时托盘仍能停止同一个 Host 任务。不读取其他应用来证明浮球功能。1709 成功后另验 1803 和不同 SKU；该试验也不能代替语音、多应用或发布包验收。没有可用目标机前，不开新入口、不改现有最低要求、不缩减首版功能。
