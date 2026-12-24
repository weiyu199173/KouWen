# 自然语音 Team 独立 fake capability 验收合同（2026-12-24）

状态：只冻结独立测试/说明，不代表新增生产能力或验收通过。基线 main `585753591ff295d88794d2964139eb8383a4ef30`；此前 producer/admission 28/28 及 A 的真实锁 SDK 两场本机替身证据另存，不重复计。本次只检查新进程内 fake-only capability 与原 DshGateway 隔离组接入；真实首验 3ffa、main、真实许可和现有 Team 均不改。

依据主线确认接口：`NaturalTeamFixtureAccess(receivers=(server1,server2), deadline=...)`，`bind(scope,request_id,turn,current)`、`launch_config()`、`admit(ticket)`、`attempt(receiver)`、`revoke()`、`finish(ticket)`、`close()`、`has_turn_budget()`、`report()`。原 gateway 通过 exact `natural_team_access` 显式注入，不从网页、CLI 或模型领取许可。

锁定独立测试 `desktop/assistant/test_natural_team_access_independent.py`（commit 6119721a3294a9fa2dc0e9760320d8910970db5c，blob 8f2a050f29c6f54edc4e9036e207cccefafb6fed）：

1. 两个实际自有 127.0.0.1 listening socket 对象，只 bind/listen，不启动 HTTP 服务/请求；无关/未绑定/重复对象与非精确 tuple/期限拒。
2. 初 rev1 的本线程 exact 配置仅其 port/10流；真 admit 一次，提前/伪 grant/错 receiver/第11次拒。
3. 旧 rev 未退休、错 request/turn/revision/跨 root 拒。第一轮实际消费5；同根rev2预留第二10，旧 receiver、旧 revoke/finish 不能影响新；第二轮最多10，整体保守预留20、实际15，未用旧5不转让；第三或跨root均拒。
4. 其他线程不能读取 launch；实际 current 失效拒、整批 close 永久。
5. 确定性 post-reservation current check 挂起，另线程明确撤回，观察 report 仍可读、撤回不被 callback 锁住、实际 attempt 返回 false，但已预留1计数不退款。
6. 自有 socket 关闭后不可继续 launch/attempt。
7. 原高层 DshGateway 仅假 key + explicit native text-only exact access，新 mode 与旧 Team、原真实同轮确认、普通自然 mode/fixture 互斥，不接真实服务。
8. 模拟原 group observer 已返回但未证整个旧组清退的 `_draining` 保留状态；真实原 gateway 逻辑必须明确拒绝继任，0 spawn/admit，第二预留10不退、第三仍禁。此是未清退 guard 反例，不声称真实进程退出。

```sh
python3 -B -m unittest desktop.assistant.test_natural_team_access_independent -v
```

验收只对精确完整候选执行。纯合同不使用锁 SDK/模型假收件，不代表所有实际网络 attempts，也不是系统级 sandbox；实际官方 SDK worker、group cleanup、收件统计与旧请求晚回执仍需同源独立运行证据。原模型内容/设备/用户电脑实际调用均0；真实 Team 费用及自然语音跨轮、UI、持久化/改口链另验。首次冻结时云环境出现 reconnecting，未在本阶段启动测试或重新安装大量依赖。
