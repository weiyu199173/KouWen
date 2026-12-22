# G01 × G04 · 两扇自有 Qt 窗可选用同一个本机语音控制器

第一核心。独立基线 `1f7318bd4dc16b8a0ed863bd4355d663b7922387`；本轮开始及交付时远程 main 仍为 `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。147 个源 blob 已核对，不改变主线、普通麦克风入口、公网页或系统执行。

原两窗 CLI 只做各自前台读取和候选投影，没有办法在同一个 Host 收到声音。新增**默认关闭**的短时 QA 选项。它不是产品发布功能：

```powershell
py -3 -B -m desktop.smoke.qt_source --confirm-source-only --two-window-preview --voice-model-dir "C:\本机固定模型目录"
```

仅在已有 Win10 1809+/Win11 专用机、可信带沙箱 Qt 和已取得两个固定本机模型文件时运行。沿用 `LocalASR` 的 Windows 本地盘/非链接规则、受支持引擎与模型固定文件校验；本入口不下载、联网、发出请求或启动浏览器服务器。没有模型选项时与原来的只读双窗模式相同；有选项也不打开设备，必须在已经加载的、当前激活的固定资料窗内手动点「开启本窗麦克风」。按键在 Qt 线程绑定或重新观察本窗既有 Win32 见证，前后复核窗口身份。只凭 Qt 自称激活不够；不确认顶层前台、输入桌面或同窗身份时，显示固定错误并且不打开麦克风，也不验证模型或启动计时。首次明确点击才允许这个诊断绑定；不会替代后续读取自身的前后两次见证，既不判断全部 WTS/原生桌面状态也不承诺系统级原子性。点击开始和停止是各自独立的原生按钮；失焦、关闭、隐藏或该源失效都会撤销这一所有者，换窗绝不自动开麦。任意一轮需要实际等待驱动关闭；不确定就阻止重开而不是宣称已关闭。

两扇 QA 窗共用 Host 的**同一** Timeline 和一个 `VoiceController`，复用现有 Capture、LocalASR 和可选部分转写。语音只影响结构化改口/撤销状态；不会合成鼠标键盘、点击任何原生控件、创建/授权任务、生成可保存的草稿或触发语音 Stop。不注册为普通 Host.voice 附件，QA Host 的执行器也明确禁用。UI 只显示手写阶段提示，不显示转录、用户内容、路径或驱动异常。PCM/临时文字仅存在于已有本机解码的短时、必需内存，不留音频文件或转录记录；Timeline 仅有进度、时间和有限分类，不证明系统级缓存完全不存在。

20 秒从点击开始计算：独立单调时钟计时器负责撤销，校验模型花的时间从 Capture 的剩余许可扣除；重复按键不续期。GUI 不等待设备或 ASR。手动停止先关结构化事件出口，再通知既有控制器停采。原生 witness 在 Qt 还没处理下一个时刻就失效时，结构化事件也立即失效；窗口事件或下一次 GUI 检查负责停止；这个检查只在现有开启的所有者身上采新见证，不自动绑窗或开始。老计时器和老窗口只能影响自己的会话；新 B 无法抢占仍没释放的设备。线程没按时结束时标记释放未知，**不会强杀或承诺能终止所有本地驱动与解码线程**。

## 复验记录

```sh
python3 -B -m unittest desktop.smoke.test_qt_voice_qa desktop.smoke.qt_source_test desktop.smoke.test_qt_candidate_preview desktop.native.workflow_qt_foreground_test desktop.voice.test_controller desktop.voice.test_partials desktop.grounding.test_order_pet_preview desktop.grounding.test_plan_preview_fixture desktop.test_timeline desktop.test_host
node --test desktop/qa/check_order_pet_preview.cjs
```

- 测试使用真实 Host、VoiceController/VAD、结构化 Timeline 和既有的 Qt witness 接口；驱动/原生窗口/解码与 PCM 为受控替身，窗口按钮接线是代码级核对，**未在真实 Windows Qt、物理麦克风或支持设备验收**。已有 Node 场景继续使用实际页面脚本与真实回环 Host，但不是当前无服务器 Qt 入口的实机验收。
- 合成 A→部分稿撤下 A→取消后旧读票据拒绝→失焦停 A→显式新读 B；B 的麦克风还要再次手动启动。迟到 A 事件及定时器不能停止 B，语音「停止任务」不触发任务/回执，未产生草稿。手动停止和焦点/关闭路径共用同一有所有者边界的控制。等待解码期间停止、以及早于 Qt 轮询的原生失效，均不留下迟到终稿。
- 指定在驱动打开前已按下人工停止，回来的迟到设备及里面排队的语音没有让状态回到监听；关闭仍不明确时不允许新开，明确退出后必须重新手动按 B 才能开启。定时到期也覆盖验证模型尚未完成与迟到驱动结果，故障收尾不误报已释放。模型验证占用 7 秒的夹具只允许 Capture 开 13 秒。
- 分离负对照：只把 `_VoiceEvents.record` 的 `and self._source_live()` 去掉，单跑 `test_native_witness_loss_suppresses_final_before_gui_poll`。在模拟 Win32 witness 已失效而 GUI 还没有叫停时，迟到终稿错误把候选语音 fence 从 4 推到 5；修复后保持 4。这是逻辑时序数据，不是硬件延迟。

- 预检负对照：Qt 条件均为真而原生见证拒绝，去掉显式按键的 Win32 检查会真正调用捕获替身；修复后为零次（也无模型检查、无计时器）。按键检查过程中窗身份变化同样零次；前台检查成功后，原生候选仍必须在独立读取前、后各查一次。


## 不开麦、不启动 Qt 的前置检查

```powershell
py -3 -B -m desktop.smoke.qt_source --confirm-source-only --two-window-preview --preflight
py -3 -B -m desktop.smoke.qt_source --confirm-source-only --two-window-preview --preflight --voice-model-dir "C:\本机固定模型目录"
```

从独立语音 QA 基线 `004f7ae074b7f36ba9f7e3a8d4ceea38d885e6e9` 接线。此前两窗命令拒绝 `--preflight`。新入口复用原有本机 Win32 识别和 Qt 安装检查，分列原生 x64 Win10 1809+/Win11 Home/Pro、普通账号、活跃本地控制台和 Qt 6.8/WebEngine。Server、仿真/ARM 架构、远程桌面、无交互、无法确认普通账号或不安全 Qt 设置不能报告就绪。对非符合的平台/账号/控制台，不加载 Qt 版本探针也不读取模型目录。原 `--guarded-notepad --preflight` 的 Win10 范围、UIA 条件和退出行为不变。

模型参数是可选的。不传时模型各项为 `null`，不探目录；提供时，在可确认本机普通控制台的前提下分列本机目录、两个固定文件的**真实大小和哈希**、已安装 ASR 包元数据。拒绝明确的离线、重解析或按需获取文件标志再读取字节，避免用云占位文件。[Windows 文件属性依据](https://learn.microsoft.com/zh-cn/windows/win32/fileio/file-attribute-constants)。只能使用自己控制且不会被更换的普通本地目录；元数据预查与后续打开文件并非原子，实际开麦路径仍重新验证。不会将路径或错误原文写入报告。

退出 0 只表示所请求部分的前置检查通过，退出 2 表示未确认，请停止。**不启动 Host/GUI/识别器，不读取或授权麦克风，不发出外网请求，不把这些前置条件当作真实窗口、设备、语音识别或任务通过。** 通过后仍需测试员在实际窗口明确点击，现有同窗前后见证及独立撤销不变。

本轮 Linux 固定源码复跑：

```sh
python3 -B -m unittest desktop.native.test_owned_preview_preflight desktop.native.qa_preflight_test desktop.smoke.test_qt_voice_qa desktop.smoke.test_qt_candidate_preview desktop.smoke.qt_source_test
```

56 项：46 通过、10 跳过（未安装并启用相应真实 PySide6 Qt WebEngine 渲染环境）。在 Linux 实际调用新命令返回受限 JSON/退出 2；Win10、Win11、本地和远程控制台为可重复的证据替身。哈希测试读的是合成固定样册，不涉及模型权重或用户文件。当前仍无 Windows 真机、物理麦克风或生产验收。
