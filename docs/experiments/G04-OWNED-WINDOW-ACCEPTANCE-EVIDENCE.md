# G04 · 双同名自有窗的可复核只读结果

固定父 `8ad84560dc590803d937e4c2ca4ce3918a37d80e`；核对主线 `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。父树已有窗口/前台/控制台及可选本机语音；真实两窗运行默认只更新原生标签，故意不输出读取正文。它没有把 A、撤销和新 B 写入一份可复核记录。这里只为现有入口增加显式可选的有限报告，不另建 Host、Web 服务、语音或控制器。

## 专用 Windows 普通本地会话

预装 PySide6/Qt/WebEngine 6.8 的独占 Windows 10 1809+ / Windows 11 Home/Pro x64 客户端，普通账号、活跃本地输入桌面。不要用 Server、管理员、RDP 或无交互进程替代。先运行：

```powershell
py -3 -B -m desktop.smoke.qt_source --confirm-source-only --two-window-preview --preflight
py -3 -B -m desktop.smoke.qt_source --confirm-source-only --two-window-preview --evidence-json
```

有已获准且常驻本机的固定模型时，才可选择这对命令；不是下载入口：

```powershell
py -3 -B -m desktop.smoke.qt_source --confirm-source-only --two-window-preview --preflight --voice-model-dir "C:\固定本机模型目录"
py -3 -B -m desktop.smoke.qt_source --confirm-source-only --two-window-preview --evidence-json --voice-model-dir "C:\固定本机模型目录"
```

- 预检退出 0 只是客户端、普通令牌、本地会话、Qt（以及显式提供时本机驻留路径、固定文件哈希、ASR 包元数据）已确认。预检或正常启动返回 2 请停止。双窗正常运行仍在 Qt 前后复查本地控制台，在每窗已有采样时再次复查；不依据预检永久放行。
- 只读轮次：在 A 的自有合成网页内获得焦点，手动按「从此页面读取指定记录」，看到 `QA-ATLAS-01` 后仍在 A 上按「停止当前只读候选同步」。确认无候选，再切 B，重新明确读取 `QA-SEEDS-01`。应有新作用域和新版本，不复用任何旧凭据。结束关闭两窗。
- 可选语音轮次：只在当前 A 主动开麦（最长 20 秒），先单独说「你好虚空」，看到请说指令后读取 A，再说「选这条，算了」。在 A 作用域仍存在时，要给原生状态至少一次正常刷新以观察取消分类，再独立点停止候选。不把语音当作权限或全局 Stop。独立停止本窗麦克风或让窗口失焦；关闭未知不要重开。B 仍须明确读取、不会自动开麦。该报告不证明候选消失由某个音频帧造成，也不确认底层设备已经释放。

## 报告界限和反例

进程正常关闭时，stdout 仅输出一条应用 JSON：固定候选里程碑、已匹配的 Host 人工 Stop 回执、随后观察到旧作用域不在、新 B，以及选择语音时在人工 Stop 前仍属于 A 的 typed 取消线索；相对毫秒仅指本机观察时刻，不是语音起点或硬件时延。缺项返回 4，正常观察齐全返回 0，仍有 `nativeReleaseQualified:false` 和 `effectsEnabled:false`。不从两张不连续截图反推动作；仅失焦/过期、跳过中间状态、晚到或遗留的语音分类不能冒充成功。旧 A 在其已撤范围重现则失败。无正文、音频、画面、绝对时钟、原生句柄、模型路径、作用域、系统用户名或会话令牌。默认无报告路径、预检与原有单窗模式不变。

Linux 的显式读取路线是 `python3 -B -m desktop.host --timeline --profile <独立临时目录>`，在既有沙箱浏览器打开时间轴，手动选择自己的合成窗口。指针是观察预览里的页面事件，不是监听 Linux 桌面；窗口型视频轨未获确认就不开始。Wayland 依赖浏览器与门户确实提供窗口选择（[ScreenCast 接口](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html)）；不能用全屏代替。X11 另有独立试验，未合入这条生产读取链。Linux 不是这条 Win32 原生窗口 witness 的目标；`--native` 没有 Linux 入口。不要保存或分享普通 Host 的本机会话 URL：浏览器无法开启时原有命令可能将它打印到终端。

```sh
python3 -B -m unittest -v desktop.smoke.test_qt_owned_evidence desktop.smoke.test_qt_owned_console \
  desktop.smoke.test_qt_candidate_preview desktop.smoke.test_qt_voice_qa desktop.smoke.qt_source_test \
  desktop.native.workflow_qt_foreground_test desktop.native.test_owned_preview_preflight desktop.native.qa_preflight_test \
  desktop.grounding.test_order_pet_preview desktop.test_host
```

Python 126 项中 116 通过（其中新增报告契约 7 项全过）、10 项真实 Qt WebEngine opt-in 未运行；同一候选的 Node Host/生产脚本组合抽检 3/3。脚本未更换预检、语音、规划或执行权限。

父版明确不识别 `--evidence-json`。实际 Linux 复验仅跑阻断入口：预检和报告启动各退出 2，未开 GUI、未采麦，报告 stdout 为空。其他检查运行实际 Host、固定两 Win32 见证对象的夹具及确定性 typed 事件，不使用真实窗口、屏幕、麦克风或个人资料。此云测试台无 X11/Wayland 会话、无可运行 Chromium；真实交互与真人识别仍待目标机验收。
