# Windows 原生小黑洞 · 工程接入

> 最新真实操控状态、顶部临时静音/停止与固定小状态条见 [交互契约](../../docs/PET-INTERACTION-ALIGNMENT-20261224.md)。当前平台未验证对应真实操控/窗口层级、麦克风释放、恢复和结束回待命，不能沿用 Linux 合成/预览认定交付；按 [当前任务](../../TASKS.md) 与 NOCA 平台适配对照窄片复用。

宿主启动现有本机 HTTP 服务后，在主线程调用 `desktop.native.windows_overlay.run(server)`。配置依赖见 `desktop/native/requirements.txt`；Windows 计算器的 UIA 依赖另见 `desktop/execution/requirements-native.txt`。用户打开的是现有同一套对话、确认、提醒界面，不是另一个会话或外部浏览器。关闭对话窗口只收起，不退出；右键小黑洞或系统托盘菜单可直接叫停/退出。托盘是独立于 WebEngine 和模型的停止入口，仍要等执行器确认；不会把“发出了停止”当成“已停止”。

共享的[轻量桌宠界面](../../docs/PET-INTERACTION-ALIGNMENT-20261224.md)已由源码接线，但 Windows 本轮未复测真实窗口/焦点/权限；旧计算器是历史专用对照，非当前 Host 默认能力。Linux 原生证据不能代替本平台。

- 浮球复用网页同一份 SVG，默认不抢焦点。Windows 原生叠层支持像素 alpha 命中；透明像素不挡底下应用。若无法验证叠层和不激活样式，隐藏浮球，保留托盘入口并提示。
- 原生指针不移动用户真实鼠标，指针窗必须全域透传。仅在实际任务状态、任务 ID、阶段、序号、PMv2 物理屏幕坐标和显示器均核对后展示；坐标无法核对、超时或停止时不猜画。不同缩放或多屏无需把物理像素当网页坐标，位置由 Win32 原生窗口接口读写。
- 对话装在 WebEngine 的内存临时配置，只允许当前 127.0.0.1 服务的接口和静态资源，不开启 DevTools、下载、弹窗、网页麦克风权限或本地文件访问。应用的本地语音另接操作系统许可，不由这个浮窗自动上传录音。Windows 适配不声称 Freefall 或手机远程已接入。

Qt 6.8 的 [上游官方支持表](https://doc.qt.io/qt-6.8/windows.html) 包含 Win10 1809+ x64；这是依赖的下限，不是本产品已经过真机验证，也不代表所有 Windows 10 发行版、系统版本或 CPU 架构都支持。Qt Windows 窗口标志与实际鼠标透传需要按 [Microsoft 分层窗口文档](https://learn.microsoft.com/windows/desktop/winmsg/window-features#layered-windows) 现场验收。依赖打包需做 Qt 商业许可或开源分发义务审计；锁版本、哈希、安全更新、签名安装包均未在此接入中完成。

从仓库根目录运行 `python -m unittest desktop.native.test_windows_overlay -v`。不装 Qt 可测本机地址、真实坐标门闩、状态时效、共用美术资源；装 Qt 可测 SVG 实际 RGBA 渲染。Linux 离屏通过不证明原生窗口命中规则。真机重复检查：点击浮球透明槽位时底下两个不同应用收得到；计算器活动时浮球和光标不抢系统焦点；100%/150% 混合缩放、多屏负坐标、拔屏、任务叫停均不留残留指针；Qt 面板断开时托盘仍能停止任务。
