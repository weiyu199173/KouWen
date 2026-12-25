# 单一官方工具与原本机 Scope 的实际软件接缝（2026-12-25）

独立候选，不合 main，不变更 CORE、56 小目标、P7 已真人单句、待真机的双句候选或正式 Desktop 插件。延续 [公开官方 CUA/Host 新帧边界](PREP-OFFICIAL-CUA-HOST-FRAME-BOUNDARY-20261225.md)，父公开 `549be99b727170c9589560d0b28ccc934483e909`，正式主线参考 73bd。无用户设备、麦、屏、键鼠、实际 API 或第二 Brain。本片**不是**正式同运行任务的 scope 授予路径。

## 实际发现的旧互斥门（不能直接把现 API 接到 CUA）

- `desktop/assistant/pet_preview.py::PetPreview.matches` 要求 `h._local_reply is None`。运行中的现官 Pair 文本/ASR→文字任务仍是原 Host LocalReply；因此当前原 `dsh_preview_prepare` / private Scope 不接受它，不能由官 tools 自动开。
- `desktop/assistant/delegation.py::allow_followup` 真实 SQLite 读在 `visual_progress.begin_linked` 成功领取后拒原文字 lane。直接在正在拿着旧文本授权的官 Session 里调用旧视觉 runner 会使其文字通道失效，旧 visual runner 还会构造独立视觉 model。这不是设备精度问题、也不能通过跳过现 gate 解决。
- 新测试直接用真实原 Host/挂起 Gateway 替身、真实原委托/SQLite：pending original text 时原 preview 拒，0抓帧/输入；该同任务文字完成才允许旧视觉请求，真实 linked claim 后 allow_followup=False。**原互斥不修改**。正式 Pair 下一环必须加入专属同 Session、task/revision/turn 的新明确一次观测/操作 scope 承载，保独立设备边界与原 owner，不把普通旧文字许可偷偷扩成操作，不将同根任务分叉或重发。

## 仅原 source 内部的一步接口

`desktop/dsh_visual/linked_step.py::one_linked_click` 没有 public route、模型、source factory 或工具注册。只在已有真实 grant、原 runner 自己持有 exact BoundScreen、真实 SQLite linked claim、当前 private presence、原已捕获帧时使用。小改 `pet_scope._LinkedSourceLifetime`：同一个源线程一次消费原真实 step-review 回调，精确 scope/app/task/screen/fence；原始回调也在源上解绑定/退出时清除。现普通视觉 runner 不调用这一新 helper。新原 caller-current 只额外 veto 现 review，不能当 consent、不能新授权；实际 `dsh_scope_step` 的原随机 proof 与用户验证语义不变。

原 `proposal` 校验且本片仅一 click，原 private review 独立本机批准，再使用 **原** BoundScreen.apply → 原 ForegroundScreen 的原始重抓、目标/像素/时钟/owner 检查 → 原 DispatchReceipt、Journal 与最终 owner ACK/stop。未知/已撤回/重复不再执行。操作后复用 `offer_unknown_review` 的原 capture_for_review、同 HOST_MONOTONIC 因果/新帧/原目标检查，本地独立消费者才得到真实合成 Frame；不向模型/通道发送截图、不记录原始媒体。仅返回原有本机状态 unverified / input_outcome_unknown / stopped / stale_review / pending_previous_input，不报告已完成。如果消费者收到合法更新帧，也不推导目标已实现；仍需独立真实核对，goal_verified 绝不由这一步置位。

## 实际联合软件证明与可复现前置

- 使用本片 `desktop/dsh_visual/test_official_linked_step.py`、`packages/xk-agent/experiments/official-cua-boundary/actual-single-step.mjs`；已核公开官 alpha1 真实包图锁 SHA256 `4d0e6c73df9688cf3bf8e2216e75acf7ee6241064406822bedafe987dd5bae66`，Node v24.24.0，原真实官方 ToolsService/native registry/ScopedAgent 和内存 Session。**测试实际执行官工具流水线、caller AbortSignal，不是使用 mock ToolsService。** 由 Python 测试专有的固定 Node 子进程继承 stdio，exact fixture task/revision/session/nonce/callId 绑定。仅工程替身，不是已安装官方 AppImage 的生产私有 Unix pair/真实 runtime 会话。该子进程无真实模型或用户私有资料，拒绝 TCP/DNS/UDP/fetch/任何额外子进程；无屏和设备。正常官方 App 的实际同根通道仍未验。
- Python 原 Host 用仅一条合成 Gateway 初始文字任务（已完成的原有 lane），真实私有 Scope 选择/grant/presence/step、真实原 `run_linked`/source context/SQLite claim；仅在实际原 supervised/model factory 槽接替身，不调用模型，不另造原 runner。所有捕获/输入底层为合成 PIL 图像与内存假驱动。现原 owner liveness/本机原 journal 和真实读回不是替身。
- 前置只需现已核的公开官 npm 锁 fixture 目录（不下载或安装用户真实环境）。实际软件命令：

```sh
env -i PATH="$PATH" HOME=/nonexistent \
  KOUWEN_OFFICIAL_ALPHA_KIT="<已核 alpha1 依赖目录>" \
  python3 -B -m unittest -v desktop.dsh_visual.test_official_linked_step \
    desktop.dsh_visual.test_linked_source_lifetime \
    desktop.dsh_visual.test_scope_lifetime_veto \
    desktop.control.test_dispatch_readback desktop.control.test_readback_scope
```

最终 **33/33，14.455 秒，exit 0，0 skip**（先测新 5/5 2.347 秒；增加强末门取消后新6项及既有27项联合通过，不重复累加）：

| 实际软件测试 | 实际观察 |
|---|---|
| 自有官 Agent、原本机实际 step 批准 | 只1 fixture click；原 SQLite 同任务 rev1 `submitted,goal_verified=0`；原后验 frame 更新、同目标 scope、真实本机时钟新序；重复步骤拒；未调用模型。 |
| 原 step 等待中官 caller AbortSignal | 实际官 tool pipeline 发 cancel，原私有 step 清退，0 input、0 input receipt、0 readback，官结果 abort/error。 |
| 原 approve 后进入第二次 ready（已 reserve 原 durable receipt）时官 caller AbortSignal | 真实 caller cancel 到本机末门，0 input、仅原 `not_sent,goal_verified=0`，0 readback；不把已 reserve 当已执行。 |
| 假驱动已尝试但返回未知 | 只1 `unknown,goal_verified=0`，原后验新帧可以供本机核对但不宣布成功，不重试。 |
| 非该真实 scoped Agent | 官 guard 拒，私有 invoke 0、原 input/receipt 0；无第二 Agent loop，仅其他合成 scoped identity 用于反例。 |
| 真实原 Host pending 与 linked claim 的互斥 | 未运行时的原 gate 行为已由真 SQLite 证明，不能伪装正式同任务接线。 |

没有真实官方 Desktop 启动、真实同会话的用户操作、图像上传、系统鼠标键盘事件、实际 App 结果、真实模型请求/费用。原 Linux ScopeAccess 默认 deny，未修改平台/capture/provider/输入权限。没有添加官真实工具到生产插件，也没有建立另一工作台。测试后所有自有合成 child/原 scope 退出，原项目普通 code path 未提供新入口。

## 下一段而非再造旧 runner

先在独立 companion 插件 / 原 Host 的私有 pair 实际接缝加入一条明确只属于**仍当前的原 Session 任务**的观察/单步工具能力，审视原 text-only guard 与 visual linked claim 的互斥如何以同一专属任务身份合法共存。原 Home/WorkBench 无关 Session 的策略不变。原授权窗口/范围、唯一 task/turn/revision、pair 身份、nonce/期限、原本机 Stop 必须先闭合；官 tool 才把待核操作交给该 source 内的一步 helper。届时仍不改变独立新帧/未知/无盲重试原则。本次没有实现这个 carrier，不解除互斥；也没有安全的 Linux 实际 window owner/generation/同钟域 device 通道。此两缺口是之后的实质性工作，不再测试一堆新重复模型或脚本掩盖它们。实际真人授权/设备等主控依验收再行安排。
