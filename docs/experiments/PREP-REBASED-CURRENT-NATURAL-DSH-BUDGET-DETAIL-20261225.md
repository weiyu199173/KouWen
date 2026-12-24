# 4.4 当前自然委托详情：基于已合统一接受账簿的只读计数

沿用[旧确切冻结候选](https://github.com/weiyu199173/KouWen/blob/bfa77debbd1b413f490b9c6949d64d48f08a070c/docs/experiments/PREP-CURRENT-NATURAL-DSH-BUDGET-DETAIL-20261225.md)
（33 Python + 73 JS 实际原软件通过；当时只有真多根显示接受计数）。
本次基 main `f4a1ade24553163aa3651011751a59f31f5071df`（6aa8 后仅
状态一行），现已合 prebind、本地未知 Stop 闭锁、真实源语义泡及整体隐私双防；
真实本人 3ffa、a55c3e8 冻结候选及失败历史不回写。此次不是多模型路由、实际
费用、真实自然语音或 4.4/R7 验收。

## 精确接线

当前唯一原 Host 的 natural DSH 都有可靠的同一完整已接受数，
无论单根/多根、真实配置/本机虚构替身。一条原 Host complete 任务已提交，
原能力可能已内存预绑定（未受理/未外发），也可能绑定失败。从旧详情候选
最窄收敛，不把接受/绑定/请求尝试/本机验证混成完成或金额：

- 真实原模型 wire 的已获准配置 `deepseek-flash`、每次最多 1024 输出 token、
  thinking off；固定原每轮 2 Messages / 1 可选 Search，整批上限最多 6/3。
  Search 未获准时显示未获准，不为零写“已用过”。本机回环明确不接真实
  模型或实际计费。配置并不证明已经启动或收到真实模型。
- 同批累计实际接受完整委托数、已绑定轮次（含预绑定未领用）、已进入 relay
  的真实本机 M/S 预留尝试、通过本机协议/内容核验的回执计数。已绑定而
  未领用时经同确切票核对，可以真实显示累计 0/0；只接受了本地目标但未
  得到原绑定证据、撤回、到期、失败等不能显示假零。后端原
  `report()`、现行传输准入、6M3S、权限判定、原终态计数及独立诊断均不改。
  只分立两个只读 `budget_observation`，直接读取原锁内累计计数。
  原 max_tokens 两处同一个 1024 常量，出站值不变；不读取新诊断计数。
- 原 Host 同 exact task、revision、text turn 与原 request id，仅在
  原当前有效 waiting 或已接受 reply 下可提取，不暴露原 request id/ticket。
  连续声源同一 Assistant/profile/project/selection/已接纳 task 与截止，
  current callback 在锁外核对，独立 capability 撤回/过期/关闭即不可观察，
  正常末轮完成可观察，非新授权。源在采样与 `continuousVoice` 发布之间
  关闭则丢弃刚采的 meter。无新命令、网络、设备或持久写入。
- 前端共用已合原 `naturalTextFact` 的实际 source/Receiver/turn 验证，
  再校已接受与原 voice 的 `naturalAcceptedTurns` 相等且
  0 < bound <= accepted <= max <= 3、每种计数真实限制；已验证数不超过尝试数，
  同当前已开详情且同卡时才出现。检查 fixture/real 标志、闭源、外部矛盾票、
  旧详情、关闭与历史变化；不能以原 goal 或模型内容套取仪表。
  “本批累计，非该任务单独耗费；尝试可能未送达，回执不代表任务完成、
  外部效果或实际费用”。明确 unknown 不等于 0。普通气泡、原本人字幕、
  语义工作简报、原正文、视觉、三槽、历史和 X 原行为不变。

第二轮真实 a55c 仅唤醒后 idle，没有完整任务或 API 尝试，不会在根本不存在
已接纳任务的情况下创造计数/结果泡；用户后续的真人交互与当前服务原因
仍待直接证据，本片不替代实际语音诊断。

## 精确软件验收

本机 `0920b36d71778c516e9aa152e68ec75559325809` /
tree `20c858149606c805e79a7ea1a3547e1fb8841a36`；
远端同树 `fba2fb6ddd3d28e0d11c57f8ad0a71900e9b02d3`，八路径：
- `desktop/assistant/continuous_voice.py` 2ad957937fff2a0c0cb11af2920f67e2c23fdbb4
- `desktop/assistant/natural_dsh.py` 3fafacb471a103ec3420e326282c1bca31b36bdb
- `desktop/assistant/public_search_wire.py` fac4b01aa39c289c92e127fbe942e07ced858a1d
- `desktop/host.py` 0cd56b2ca56a60170fa8e7d062ea7707b0f2cc31
- `desktop/pet/tests/test_pet_split.cjs` 95894a15aa381bbbf9812f4ee7a6fdf64d040ff1
- `desktop/pet/web/index.html` 2e4cab3513ae0feaa11758300cc2a54b621f28f6
- `desktop/pet/web/pet.js` d2af139e3ae639f3266253412544827d8fd6be7f
- `desktop/qa/test_native_budget_detail.py` db25abc65633a945712bd993e60c72681739ad6c

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -q \
  desktop.qa.test_native_budget_detail desktop.qa.test_native_live_multi_root \
  desktop.assistant.test_public_search_wire desktop.assistant.test_natural_relay_binding_gap \
  desktop.assistant.test_natural_host_prebind_gap_independent \
  desktop.assistant.test_natural_unknown_stop_independent \
  desktop.assistant.test_natural_unknown_stop_exit_independent
node --test desktop/pet/tests/test_pet_split.cjs \
  desktop/pet/tests/test_task_briefing.cjs \
  desktop/pet/tests/test_observed_history_page_independent.cjs \
  desktop/pet/tests/test_native_voice_team_history_briefs_independent.cjs \
  desktop/pet/tests/scope_request_source_contradictions.test.cjs
```

最终 **Python 60/60（4.972s），Node 91/91（1.863s），0 skip**。
新专项 Python 5/5、UI 四项，在原私有 HTTP/虚构 SQLite/原有受信合成声源、
原 Host/原 Gateway/原实际协议 relay 与 owned localhost TLS（SDK 私管替身）
实际软件链中：预绑定未领用的真实 1 接受/1 绑定/0 尝试、确切本地绑定失败
1 接受/0 绑定且仪表未知；一轮 actual owned TLS hold 时 M1/验证0，后1/1，
第二根累计 M3/3 S1/1（模型未引用真格式来源，结论未核实），第三根迟到
本机受控 403 / bound3 accepted3，关闭后无仪表。采样过程中关闭源清掉先前
meter；原真实配置仅用 synthetic key 且真实 transport 禁用的合同。
原实际语义泡/三槽、旧/错份计数和不同接纳数拒、历史/设置/非当前详情
不展示、0新界面指令；原通信纠偏与两未知 Stop 真红修复回归继续绿。

真实设备、用户资料、真实 API、实际 SDK、实际费用与原生 GUI 均未验。
与 B 内容无关终态诊断独立实现；合并时同文件仅逐方法组合，预算读取现原
attempt/validated，不借用诊断状态改变能力或回复。未合 main、未发布、未启动
真人下一次试验。后续仍以明确真实批准及实际同源验收为准。

## 组合已合B终态诊断的当前主线（最终候选）

前述独立预算 exact fba2fb6 保留其原受测树。主控合 B 诊断及 C/交互纯档后，
从精确 main `5f7c9c701a3ad9bf928ee45d41cfd2bcd1f58721` /
tree `9cc51ee704e3cf51482e7fd7331906fee666553b` 合入同一预算提交，
没有替换前已合的真实通信/unknown Stop/准入、已有安全语义泡或 C 另待合的
监听/待命视觉。本机真实受测 `fa4bf610d96879d4c3a89b4aae30e44fc76fd3de` /
tree `c10c7a2d8fe7b9dc9c6360e00b4dcf194d26876c`；远端同树
`f26c0f96ca46b8f2578e7dbcb2003ceb66b79d58`，精确为上围八文件，
五个 blob 与前版同，三个组合 blob：
- natural_dsh.py fdea8aa402b816c644684e1704a6a8db38fb8a03
- public_search_wire.py c2f187d0c21f368cc98f09e0dc02d897b7ddde5e
- host.py 01b8c33967962e747192e61c38ce9263f2d35adc

实际三处自动三方合并，无人工冲突。AST 结构等价逐核原 B cap/report/diagnostic/
准入/撤权 12 方法（report, termination_diagnostics, _note_host_accept,
_note_host_terminal, retire_batch, reserve_local, claim_worker, admit, complete,
observation_current, revoke, finish）；原 wire/诊断/回执 8 方法（report,
termination_observations, _request, _reserve, _upstream, _context_for, _turn, receipt）；
Host原提交/Stop/退出三方法（_ask_dsh_locked, _dsh_stop_locked, begin_shutdown）
完全一致，没有将预算读取变成新的终态/权限证据。B 的诊断脚本、QA入口和独审档
未修改。A 新插入仅既有受准事实展示，留原 report 二者独立。

实际重复上面 Python 60 项另加
`desktop.assistant.test_natural_termination_diagnostics` 7 项，**67/67（6.149s）**，
原五组 JS **91/91（1.604s）**，全部 0 skip。原 unknown 单根不续、multi 仅一次
revoke 保留 error，正常 Stop bound1/0wire；原 Host接受/预算异常/语义泡、历史及
B终态的未知/现同源真实回执合同仍绿。只做软件组合回归，既有真设备/真服务、
真人 DSH 模式、真实费用及原生 GUI 的验收限制不变；不改原 3ffa/a55c 冻结历史。
主控选择已验证组合后仍应由实际精确父合入，C 另待完成的原视觉实施可按局部方法
组合，不能据此提前签 4.4/R7。
