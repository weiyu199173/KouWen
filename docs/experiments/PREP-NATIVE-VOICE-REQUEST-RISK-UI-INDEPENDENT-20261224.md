# 原连续语音提出范围核对 / Linux GTK 风险呈现：独立接缝验收（2026-12-24）

基线 d595067a41924051521291a7b3aec115b9e002f9。此前 exact 原模型自主 proposal-only 的独立 [5191d757](https://github.com/weiyu199173/KouWen/blob/5191d7571ff63ae00cd0a769229086a6965c7d7f/docs/experiments/PREP-NATIVE-VISUAL-REQUEST-PARENT-SEAM-INDEPENDENT-20261224.md) 记录，包含原实际 Host/锁 SDK 回环及原私页仅 metadata await 的边界、内部 NativeRiskFact 的 real SQLite 档案身份反例。当前用户本人首验3ffa不变，本机真服务、麦、屏、系统输入、物理本人手势均未启用。

## 原 continuous + proposal 的最小独立口径

旧源码 actual Session 的 natural_voice 会令原 PetPreview.disabled；原 private HTTP 此模式仅 voice_capture/attention/Stop。已有 proposal-only Gateway 原 Host 只接受 text，不会从普通麦、唤醒、ASR标记变成操控。后续独立接口须明确关闭真模式、只以实际同 Host 同根 task/revision/turn/完整真实工具终态产生展示用请求，禁止授予Scope、创建Attempt或复用私票。原自然普通mode/真实首验不因测试 flag 自动改动。

计划中的明确本机 fake-only access 以原两轮 exact owned receiver/scope/turn/worker退役门为基础，每轮≤2模型流，总4，旧回执/重放/伪票/不完整或异常终态拒。合成声帧使用既有 SequenceScope/OrderedSpeechMark 及本地可信 WakeDecision agreement，不冒充真实声音、ASR/KWS。独立优先检查一次旧真实 SDK tool 已送、最终文字仍在途时语音新onset即时撤回及同根改口，当前实际唯一文本结果/提议、第三句/Stop/旧根不产生额外 wire，source待命及关闭实际测试释放；普通听写/待命、裸唤醒无发送。原 PetPreview 不得新开；任何私页/Scope routes 仍拒。语音泡由真正原 Host 同一 dshTextTurn/taskId/revision/turn 记录，独立同当前提议 exact source + need enum + requested_not_authorized。不从模型正文、错误/旧revision/turn、额外授权字段推断scope。固定气泡仅“请求核对未授权”；旧fixed、X只关闭通知、详情严格归属、三条上限保持。使用原 split DOM 合成事件不代替物理窗口验收。A冻结代码后定向执行，当前未测。

## Linux native adapter 初轮静审及无窗口实证

精确代码 [2d29d90763543c1dfa03d06afd9e5ab5e7185589](https://github.com/weiyu199173/KouWen/tree/2d29d90763543c1dfa03d06afd9e5ab5e7185589) / tree642b53ff81c96a71545075970f9c2be3dc3d9ce4，`desktop/native/linux_parent_risk.py` blob05fa35c46bf172b984b644b67a668e4482ddd27a，原 test blob3340f2fe68670c7e3286f271363ffe5b98cc1ca2。基于原 ParentRiskConfirmation exact display owner/profile/offer/deadline；新 Linux adapter 没有 CLI/HTTP/JS调用或device/Scope入口，原launcher不构造。

静审：原生选择期限和确认没有普通 Gtk clicked/OK/默认同意路径，只有当前实际 Gdk 主按钮 press/release，send_event==0、actual button event window、master及source device同一、窗口坐标内，Gtk.get_current_event 当前事件副本的字段匹配。消费 press 一次、要求同选中按钮/同 exact 风险 offer、32-bit GDK时间及本地monotonic跨度0<≤5s，过期/owner改变/取消/失焦/原页导航否决。文案显式接收方、工作区、期限、额外风险确认并不授权实际设备。GTK native delivery 不证明用户物理身份，尤其 X11/XWayland XTEST 不能保证识别；未来须独立隔离风险窗口/自己的自动化输入并证明真实同意。目前不做真实父授权或许可消费。

从原public bed7a3a Git archive 加入上述两 exact blobs（不含任何个人数据），在云系统 Python / Gdk3 headless 环境、空 DISPLAY/Wayland、不开实际窗口、不注入，原四项 **4/4 PASS 0.146s**。包括 native 工作区几何、有限期限、纯 pointer identity/时间wrap、真正 Gdk.Event 对象无真实窗口必然拒绝。运行：`env -u DISPLAY -u WAYLAND_DISPLAY /usr/bin/python3 -B -m unittest desktop.native.test_linux_parent_risk -v`。不把 math/Gdk对象合成当真实GTK操作。

两个静审风险已交主线 C，等待精确候选修复：
1. 原 pet unmap/unrealize/destroy 有signal，WebView仅导航/fail/terminated；WebView本身单独unmap→remap而pet仍mapped、URI/对象保持、两次之间未读fact，原 generation 可能恢复。应监听实际view生命周期（而非依赖采样）。
2. 确认后先`self._fact=fact`再Gtk set_sensitive/remove_timer/destroy，未确认正常销毁；若任一GTK关闭故障，`read_fact`仍可读，而后续Cancel/FocusOut以fact非None忽略。应仅在真实 exact dialog退休后发布事实；故障/未知直接撤回。此为精确代码静审，不是实际GTK窗口或物理用户的实验失败。

### C 精确修订与定向独证

最终 [f6531bedc8f6304510d7642d01a837c4f0995c06](https://github.com/weiyu199173/KouWen/tree/f6531bedc8f6304510d7642d01a837c4f0995c06) / tree `c571a3e81792e783ff794f1b4c5905cc673c530f`，相应 code blob `3fd5b7967eb17add48c9a4f2d50136f2a0984352`、test blob `5b851acd6505e8355deb0e6323606219f255a6e5` 远端/实际云 checkout 三者一致。差异仅上述 lifecycle 门及新 pure test：
- 原 WebView 的 Gdk window identity 纳入 owner readback，原view独立 unmap/unrealize/destroy/hierarchy-changed 即撤回，不允许原生命周期变化后晚读取自动复活。已有 pet/monitor/navigation信号均保留。
- 真实型按钮确认的候选 fact 在同步 exact dialog.destroy 中未发布，只有匹配 exact widget 的 destroy signal 加字面 alive/mapped/realized=False、window=None、父槽仍 exact current 且未撤回才可发布。关闭中仅忽略自己正常focus-out/unmap；Cancel/response与原owner损失始终撤车。任何异常或未知关闭调用 close/withdraw，即使 GTK 自身清理异常，veto先置。未知整数0也不等许可。
- 原四项独立 4/4 在旧精确 blob（保留真实首轮证据，未重复）；新定向 `test_exact_known_intentional_dialog_retirement_only` 1/1 PASS，无设备/Gtk窗口/direct pointer delivery；C在最终树另验5/5。本轮两静审风险闭锁。真实GTK/WebKit显示可用性、实际物理用户与安全输入隔离、真实grant消费仍未知；没有实际用户机或新生产授权入口。
