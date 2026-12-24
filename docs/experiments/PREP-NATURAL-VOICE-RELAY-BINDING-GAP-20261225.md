# 2.2 真语音改口后的 relay 绑定间隙：实际缺陷修复

本轮基线 `ec91dfc270018bd4a5dd62139535b965222cce93`，只改原
NaturalDshAccess、PublicSearchRelay 和独立测试。用户首验历史 3ffa659
不回写、不重试、不因本实验扩充真实权限或费用。

## 现场事实与两个确定性软件反例

本人实际首验返回退出码 2；仅聚合可证 1 次声学唤醒、3 次完整语句、
3 个本机绑定，2 次 Messages 尝试 / 1 次验证，1 次 Search 尝试 / 1 次验证，
完整文字或已核对来源结果为 0，已确认本机语音和 worker 清退。本人反馈有改口、
最后未看到内容、简报过多。这是未完成，不是任务成功。现在无法仅从聚合计数
还原每一次原话、实际时序、未验证 Messages 原因或服务端已收件状态。

[独立旧版反例](https://github.com/weiyu199173/KouWen/blob/7b82007769748680e0121dff8e3d1bc76e7966aa/docs/experiments/PREP-3FFA-NATURAL-DSH-RELAY-GAP-INDEPENDENT-20261225.md)
在旧 3ffa 与当前旧源实际复现同根间隙；并在明确已选多根的隔离用例实际
复现新根间隙。A 新测试对修复前基线实跑 5 项，3 过 2 红，两红在原
`PublicSearchRelay._turn` 真实拒绝，非测试断言/网络错误：

- 同根 rev1 已经进入 relay 并实际走固定假 HTTPS 响应，
  rev2 原本机能力真实 bind/admit 后在首次 relay 注册前撤回；rev3 原本机
  能力合法当前，却因为 relay 看到的是 1→3 而非 +1 而被拒。
- 明确多根配置，A1 actual relay 回执完成、原能力 seal 后 B1 合法
  bind/admit，但 B1 未进入 relay 就撤回。B2 正常修订却因 relay 第一次
  观察 B 时要求 B1 而拒。此多根反例不是上述真人单根首验的根因。

这两个缺陷可导致“本人已经改口、有效新委托没有模型文字答复”，与现场相容，
但**不能确定就是本次现场唯一原因**。缺原逐轮、不含敏感内容的拒绝阶段观察。
已预约的请求次数、先前可能已发出的内容、已核验工具返回都不能说成任务成功；
不能自动补发。

## 最小修复边界

原唯一受信 NaturalDshAccess 在真实 bind 的同一锁事务中先核原顺序修订、
确切 successor 及定额，然后从已经被消费的绑定总序，提供
`bound_ordinal`（1…3）和 `root_first_ordinal`（该根第一个绑定的位置），保留
原 `root_epoch`、确切票、request id、原目标、current predicate 与 deadline。
每次合法绑定都消耗额度，即使没有进入 relay。整个批次 request id 不得重复，
包括从未到过 wire 的已绑定旧轮。这些位置不是 SDK/HTTP/UI 参数、模型输出、
外部 DSL 或新授权；无跨根选择与真实 successor 不会获得新根。

原 relay 校验完整精确位置、root epoch 与 revision 关系；同根仅接受由两个
内部确切位置证明的前进距离，跨根仅接受由原许可、未见 root 与实际新的
root 首次绑定位置证明的合法继任。旧无内部位置证据的回调仍要求原 strict
relay 连续关系，不允许半缺字段、真假混用、倒序或重复。相同 scope 的重读以及
最终公开来源回执还需相同绑定位置。旧 context 先取得而后到达，不得在较新
scope 已登记后重排 last；先登记后撤回会被原 `_wire_live` / `_reserve` 拒，
不产生网络尝试。不改现 TLS 目标、请求/响应净化、实际工具定义、2M1S /
整批最多 6M3S、输出 1024/off、超时、SDK 子组清退或未知不重投规则。
不放宽普通非自然 DSH、旧 Team/Scope 或真实授权状态。

## 精确实测与未验

本机受测 `087c0fc2c8bba6d1970684587589beb0a2aa4bab` /
tree `ede2e532a95f97202c33ed6b3719a2700230b0ef`；远端同树
`9bda7bcf12f348eff9c415f126018fa867da1c1a`，只以下三文件：
- `desktop/assistant/natural_dsh.py` 70692693cc3b413969c343efde824517eca5898e
- `desktop/assistant/public_search_wire.py` 68c614f06ac210b208c275ba9741870230710670
- `desktop/assistant/test_natural_relay_binding_gap.py` 85e72ef29079aa1d964855a4bd4b7eb984f4d3a2

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -q \
  desktop.assistant.test_natural_relay_binding_gap \
  desktop.qa.test_native_live_multi_root \
  desktop.assistant.test_public_search_wire
```

最终 38/38，1.702s，无跳过。8 新合同含两旧红转绿、初始无 wire、
已消耗旧 request 重复、内部位置错误、无证明 legacy 连续、旧 context 晚
登记、登记后撤回不预留，以及原真实 Host/VoiceSession/Gateway 连续同根
rev1 假 POST、rev2 已绑定未发送、rev3 假 POST 最终文字被原 Host 正常接受：
实际两个 mock transport Messages 尝试与验证，3 绑定、0 Search，2 个旧
Host 工作线程实际结束，迟答不遮 rev3；第四完整句不新增 wire。
另 13 原 real-mode 结构与 Host mock 合同、17 原实际 owned TLS/纯合同均过。
真实 SDK 本轮未重装/执行；模型目的端以强制 mock 或真实本机自有 TLS
接收器替代，源为受信合成信号，未碰真实用户档案/麦克风/屏幕/付款。
因此这不是用户再次亲试成功或真实 API 结论。

4.4 本批配置/尝试/验证计数只在任务详情的独立候选另冻
`999ceaea8293f6ae52eb7133216d4d450a9ce178`，不与通信修复混合，不在
简报、声学字幕或历史重放。原真实用户首验 3ffa 仍是不成功的历史版本。
后续先独立复核修复与合并精确源，再明确本人新的真实批次许可；
用户气泡简化以真实任务语义状态为依据，不用内部 SDK 技术阶段增加噪声，
不预设任务或专用话术，不在回环证据上作真实完成宣称。
