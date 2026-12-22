# macOS 受限文本编辑流程（工程验收）

本适配器仅供显式启用的桌面工程构建，并且必须由桌面核心在用户**单独批准本次内容**后调用。它只操作系统原装 TextEdit（固定 bundle ID 和应用路径）。流程通过系统辅助功能 `AXPress` 新建一张从未出现在窗口基线中的无标题文稿；确认前台进程、窗口身份、无文档路径、唯一有焦点的空文本区域；随即调用一次 `AXUIElementSetAttributeValue`。随后用新的辅助功能查询独立读回，未确认则不重试。不打开别的应用或文件，不读原窗口的正文，不触发保存、关闭、撤销或剪贴板，不发送全局按键。

## 不能把“未手动保存”写成“磁盘没有内容”

这里的“不主动保存”只指助手不触发 Save、不为用户选择路径，**不表示系统不会持久化草稿**。[Apple 的文档架构](https://developer.apple.com/library/archive/documentation/DataManagement/Conceptual/DocBasedAppProgrammingGuideForOSX/StandardBehaviors/StandardBehaviors.html)明确说明，无标题文档内容也可能被自动存储供恢复；[AppKit 文档](https://developer.apple.com/documentation/appkit/nsdocument/autosavesdrafts)还说明草稿自动存储默认可启用。并不保证 TextEdit 的各系统版本、个人设置和恢复策略如何写盘。对正文不能留痕的任务不要用这个流程。真实设备测试用普通合成文字。

提交前在保留的原窗口和编辑区再次确认新建无标题、无路径、前台焦点及字符数为零；以同一批 AX 元数据查询只核对焦点与长度，不读取执行期间新出现的用户正文。批次之后再检查原进程的身份、前台和停止请求，450 毫秒以上的证明不用；批次接口、长度或路径证明不支持则拒绝，不回退到读取 AXValue。写后仅从原控件独立取实际值。WK 只读来源没有连接到此入口。

最后一次空值检查与写入不是同一个原子 AppKit 操作。测试使用户中途键入的情况在检查时拒绝，但不能声称彻底排除手动编辑的并发间隙；审批应提示等待结果前不要在新文稿里键入。如果文本编辑的焦点、窗口或内容无法确认，程序停止而不是猜测目标。权限只能由用户通过系统设置授予，不请求自动放行。

## 证据与验收

在云端运行 `python3 -m unittest desktop.execution.test_native_textedit`，覆盖同一窗口/编辑区绑定、权限和身份拒绝、独立读回、已有内容拒绝、前台切换、多个新窗口、文件选择器仅新建按钮、取消和内容限制。测试使用假 AX 数据，不证明真实 TextEdit 的 AX 结构、SetValue 支持或存储行为。

需要 macOS 14+ 的非管理员实机，至少 Intel 与 Apple Silicon 的目标型别、中国区中文和英文，普通 `File > New` 与初始 `Open > New Document`；检查普通启动、权限拒绝、切换前台、多文稿、富文本与纯文本的回读，以及点击/退出后可能恢复草稿的提示。真实 AX 属性若不可辨认（尤其 `AXDocument` 不支持）则继续禁用该平台路径，不靠模拟按键绕过。

在真实主机测试前，可按 [独立的 Sonoma 只读元数据核查](../smoke/MACOS-TEXTEDIT-QA.md) 先验证人工新建文稿的空白和焦点证据。此核查不读正文、不写入，也不联结 WK。
