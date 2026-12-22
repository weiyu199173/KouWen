# G04/G06 · 同标题自有窗口接入同一个只读候选

**第一核心 · 固定基线 `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。** 主线的 Qt 工程源原可返回「同窗原生前台已核对（只读）」；用模拟原生 witness 单独令这个诊断成功时，真实 Host 的候选和同步 scope 仍为空。公开候选原来仅支持内置订单。新方案不采用 title、PID 相似、任意坐标或窗口外框当证据。

## 选择与约束

- [PR #139](https://github.com/weiyu199173/xukong-kouwen/pull/139) 的 X11 EWMH 双窗实验审查了真实同名身份、重载、几何与堆叠，但未证明真实控件归属，不接 Host；不重复它，也不把 EWMH 升级为授权。[Win32 原始取证](../../experiments/g04_win32_owned/EVIDENCE.md) 的可见性明确未知，也不提升为候选。
- 已有 `desktop.smoke.qt_source` 的同 QWidget、WebEngine page/profile、不可变固定文档和 `_NativeDiagnostic` 原生前台前后核验均保留。仅 opt-in 两窗模式使用固定镜湖和海盐盒资料。手动读取先取得单次候选票据，异步 DOM 读取在同一窗口上再次验证后才提交，**页面不提供标题、ID、许可、执行命令**。Qt 的关闭、重载/异常导航、句柄换代或首次尝试绑定后的失焦路径使自己的对象失效；回调仅置旗，不取 Host 锁或访问设备。两窗尚未试图绑定的首次启动或手动换焦不消耗未来一次核验，且不能生成候选。其他 Qt/编辑器线路、隐藏、关闭、重载均不豁免。当前异步读取若遇同窗/文档信息/报文字段失败，既有 `finish_error → revoke` 同步撤掉桥，下一次 Host 读或入队释放 scope；不匹配的迟到票据在入口返回，不走撤权。
- Host 复用同一候选通道、版本、租期、独占、限时和作用域 Stop。Qt 来源与订单页面不能夺取彼此有效租约。旧票据在桥、同一 Host 槽位都要核对，旧来源失效只影响自己。普通 HTTP 只保留原有订单操作，不新增原生候选写入端点。输出四种固定合成 ID 中的一个及原因，**不含 HWND、标题、正文、截图、坐标、语音或任何执行权限**。
- 显式两窗 CLI 默认不启动 HTTP、桌宠或浏览器；两个 QWidget 显示同一 Host 里的短期候选，QLabel **仅是诊断视图**。现有桌宠 JS 已识别同一 Host 状态结构，单独的自动化才在真实本机回环上连它。请勿把这个入口理解为产品的原生桌面集成。

## 复跑

```sh
python3 -B -m unittest -v desktop.smoke.test_qt_candidate_preview desktop.smoke.qt_source_test desktop.native.workflow_qt_foreground_test desktop.grounding.test_order_pet_preview
node --test desktop/qa/check_order_pet_preview.cjs
```

Linux、CPython 3.12.16 / Node 24.24.0：Python 47 项中 37 过、10 跳过。10 项均为明确 opt-in 的真实 PySide6 Qt WebEngine 渲染用例（未启用 `XK_QT_SOURCE_REAL=1`：当前没有受支持 PySide6 renderer/可用原生桌面）；Linux 入口拒绝开启 Windows 两窗模式，退出 2。Python 其余测试包括真实 Host + 可信 Qt witness 的替身，不是原生窗口实测。Node 13/13，既有订单回归与新的原生证据路由均使用真实 loopback Host 和实际 `pet.js` / `bridge.js`；DOM、时钟调度以及原生来源信号为测试替身。

- 基线诊断成功后未自动产生 Host 候选；候选 A 正常展示，独立关闭/失焦式失效后为空，B 必须明确重新读且能展示。未绑定的 A/B 在启动及首次手动换焦都没有票据，仍能分别按顺序明确核验。**B 已展示之后**，迟到 A 旧票据读回与再次收到 A 的撤销同时注入，B 仍为当前。**桥 owner 换新之后**，将旧 A 的票据错投给新桥，旧回调拒绝且不将新桥永久锁死；按相同标题与同样的模拟系统代标签重开，仍需全新显式读取。候选生命周期的错误展示在上述回归为 0。
- 同轮实际桌宠投影仅 6 次现有 `/api/state` GET，任务、动作和写入回执均 0。新的测试耗时约 0.91s（含子进程与 HTTP 关停），不是 Qt 端到端时延。最初候选的错投测试曾错误地封锁新桥；加入精确票据匹配后回归通过。0.8s 票据和 1.2s 展示时间不改。

## 待 Windows 验收

仅在已授权的专用 Windows 10 1809+ / Windows 11 测试台，且真实 Qt WebEngine 沙箱和 Win32 原生 witness 都可用时：

```powershell
py -3 -B -m desktop.smoke.qt_source --confirm-source-only --two-window-preview
```

手动摆开两个同名窗口，按现有提示先点本窗虚构资料区，再点本窗读取；核对两个窗共享的候选范围，不要把失焦当作故障绕过。切换窗口会撤销旧来源，另窗必须重新读取；已失效的旧窗口需要重新启动专用测试，不继承本次批准。状态属于短时固定素材核对，不归纳全局窗口、遮挡像素、未观察原生事件或语音起音关联。旧窗口生产状态不会自动复活。如果沙箱、widget、前台或输入桌面证明不可用，请停止，不能把 Qt5 离屏、Linux 或真实 X11 的另一套工程结果当作 Win32 通过。未验证生产桌宠同原生窗口、真实麦克风、模型、系统执行及 OS 遮挡。
