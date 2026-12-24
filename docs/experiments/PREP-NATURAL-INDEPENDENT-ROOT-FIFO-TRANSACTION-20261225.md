# 2.3／4.3：独立新委托 FIFO 预登记与单前台激活事务（第①片，仅隔离准备，2026-12-25）

## 范围和来源

02:28 本人要求同一次唤醒 A 活动时可另下独立 B，实际全部活动委托结束/明确停止才待命；独立委托不是 A 的默认改口。依据 CORE R2/R3、TASKS、[527f44f 实际在途/原单槽缺口](PREP-NATURAL-ACTIVE-ATTENTION-INDEPENDENT-20261225.md) 与 [B 官锁 rc4 复用核对](PREP-NATURAL-INDEPENDENT-ROOTS-LOCKED-DSH-REUSE-20261225.md)。官方可有不同 session 但当前只证 exact 子树相关 wait、没有独立 session cancel/close RPC，仍只用一个原 Host/DSH/前台执行 lane，不冒称已实现并发。

精确基线 main `78cced3378aaee23bce5e3a766210cbbfa7d09a4` /tree `da6ae0db98f07267040610805d761f5f81e59400`；恢复仅一次 public clone，无 SDK／模型安装。受测试验本地 `8f9dea610a37b3b47a52382193b1b31ff2bcecd7` 与远端 `75a75822f5c384e3ffda93b4b1407b2c71c045f1` 同树 `aeb236e26b02d219aba05c5aee9d2a24fbe3475b`。仅两新增文件：
- `desktop/assistant/independent_roots.py` / Git blob `676a0c1b29fad3d9f9f3f7c3795303c06d52addd`
- `desktop/qa/test_independent_roots_transaction.py` / Git blob `f7aeb7036ffb53eb6bd042a348a06e0757b57ab0`

原 legacy delegation/start、宿主、声源、任务历史/气泡、cap/relay、真实原生测试候选、现真实多根候选完全没改；无任何新入口。此片只准备真实本机 SQLite 事务，不能称整个同次会话的独立任务/全预算或真人体验通过。

## 实际事务契约

新 `IndependentRootFIFO(host, session, active)` 必须由原 Host 持有原 RLock 内明确构造，精确同一原 Continuous chat/ordered owner、同一 DshGateway、实际 `NaturalDshAccess.real=False` 且精确自有 TLS fixture、allow_new_roots、无真实 Scope platform，首已接纳/绑定 A rev1 正在实际原 Host in-flight。真实模型配置拒，页面/模型/外部输入无任何调用途径。对象只属本次原 session，profile 文件实例、project stamp、selection、source、deadline、原 cap 身份及上限保真；离开再回来不复活。无需新调度器、另 Agent、任何 worker 启动。

- `register(goal)` 是受信完整独立意图的内部准备端，不是 ASR 真模型语义分类。host 本地生成 B/C 任务 identity，rev1，记实际 accepted ordinal 与 SQLite `dsh_independent_fifo` 元数据（batch、ordinal、task ID、state）；原 `dsh_delegation` 与 `dsh_host_life` 双 singleton A 原行保持，B/C 没有 active delegation/liveness/input 或 cap/relay binding。PendingRoot 的 goal 只存本次内存、不进入新 SQL 表。没有读取持久行重建 ticket 的功能。构造时首 A 已占一位；同批最多 3，未激活/取消不退额度，接受与真正 worker 激活序不同。明确未写入/SQLite busy 不算接受；可能已 commit 但不能确认的预留保守计位、整个 owner 闭锁，不试图恢复。
- `pending()` 返回同一 opaque ticket 有序 tuple；`None` 是失效/未知而非队空。`cancel(ticket)` 只取消确切未激活本机待办，不重开同票、不占原 execution slot、不退 accepted ordinal。普通新文本、错误/克隆 ticket、队列非 head、任意 scope/ID 均无权取替。
- `confirm_stop(A, confirmed)` 只接受原 Host 已真实确认 exact Stop 的本机返回且 A 身份、原 inactive/擦目标行、旧 owner nonce、实际 veto、旧 creator close 等一致，任意空槽/迟回执/未知 Stop 不能证明。真正已接纳文字 reply 也可作为原 A terminal，须同根原 Host 当前 `_dsh_completed`/真 `reply` brief、未 paused。仅这两类已核本机状态可激活。未解释的失败/未知、错误源或 revision 不自动继任。
- `activate(ticket, A)` 在原 Host 同一 RLock 下二次核原 DshGateway `natural_shutdown_confirmed(0)` 与实际 group scope/worker 均清退，原 A cap ticket 已 retired、bound ordinal 合规；当前 Host/local reply/项目选择/source 仍对应。一个 BEGIN IMMEDIATE 中重核原 A active row 或原已经确切 Stop row/旧单槽 owner/life，与同 batch 的 exact head。实际一次 CAS 将同一预生 B（原 ID、rev1）放进原 singleton，并原 `host_life.Owner.bind` 写唯一原 life；旧 A 只在新事务完成后退，不能调用 legacy start 重新生成 B 或覆盖仍活动 A。事务/释放/发布不确证，闭锁，绝不自动重试或撤回外部效果。新原 Host 当前指针**尚不发布**；下一步只复用原 _ask_dsh_locked 内同锁发布并核验当前 source，不能将该本机事务自动当作 worker/send/Scope许可。
- `close()` 本机永久 veto，只尽力将本 batch 未激活行退役，不操作原任务或设备。若磁盘被替换/未知不伪报清理成功，任何持久旧行均不可恢复执行。

## 实际检查

测试使用原 `NextRoot` 合成受信 source events、原 Host/自然请求资格、真实临时 SQLite、真实私有自有 HTTPS 上游；SDK pipe 的合成回执/释放使用明确 substitute，没有用户音频、实际 ASR/KWS、实际锁 SDK、设备、签名真人模型或互联网 API。M/S 只计实际本机替身而非真实费用。

- 第一轮真实新增 **7/7 2.246s**。A 模型假服务首次实际本机 M 1/1 validated 后故意保持 wait，B/C 登记保留 A 双 singleton，B/C 都不具备 `delegation.current`，不能提前激活。A 真 Host accepted reply 之后，测试**目的创建**原独有进程组父/子，在原 reset_task/drain 中观察 parent exit、child exited/zombie 且 natural_shutdown_confirmed 真，才 activate B exact 原预生 ID/rev1。原 A current/旧 Stop、旧 token 拒，B 仍原单 lane，本阶段不调用任何 B 请求。确认 A Stop 与 B cancel 后 C 同 ID 激活，3 已接受不退；unknown Stop 不重复共享 revoke，unknown group 拒且日后清退也不复活；SQLite writer busy/第三方真实 Host owner 替换及 A→B→A project选择闭锁。
- 扩增原 profile inode 替换与还原（已观察换档后旧 batch 永久失效）、原 legacy 语音修订交错（旧修订仍只走旧原路径，新 FIFO 拒）、真实模式配置用合成 key 且所有 socket/HTTPS 硬拦，拒构造。扩增首轮断言 **18/18**，但交错测试在旧 TLS 替身清理时打印 BrokenPipe（夹具没等第二个旧 revision 末响应），保留此观察；修正夹具等待真实原旧路径末回复与第二实际本机 M validated，非生产降门。**最终精确冻结 18/18，3.025s，0 skip（10 新＋8 原 delegation）**。
- 普通独立 FIFO 两场只有原 A 的 1M/1validated、S0，B/C 未激活从未取得 cap/worker/wire。已确认 Stop 后 A 可能已送达，不以组退出冒称远端撤回。旧修订交错反例明确观察**普通旧路径**原来仍可发第二本机 M并结束；FIFO 另闭锁，未称已接整个会话预算/仲裁。实际真实模式配置拒例 0 wire。
- 全部是软件及自有替身证据，无真人话题、真实模型、原生桌面、屏幕、麦、鼠标输入。不存在第二执行 runtime，不安装 SDK。

复现：

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u XK_POINT_ASR_MODEL PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest -q desktop.qa.test_independent_roots_transaction desktop.assistant.test_delegation
```

## 下一步与回滚边界

第①片无调用点。独立 B 验收后才接②：明确 fake-only 原 Continuous/Host 可信独立完整意图门，仍不能假称真实模型已区分独立/改口；同原 source 在途 A 继续，B 真待办、全会话活动集合不 idle，A exact reply/确认 Stop 后真正原组清退，原 _ask 同锁发布预登记 B、已接受额度与激活序独立且 B 不重复接受/不绕现 cap 的 6M3S。须先将这个登记计入同次原 _natural_accepted；拒交错改口，不允许普通旧入口旁路消耗新预算。真实会话没有②这些调用点，故此次未证明全会话 awake 延续、Host/UI 真实 B 详情投影、B 的模型请求/终态、独立 root 并发或模型语义。队列只读元数据并不 grant；未知/过期/关闭隔离状态如实、无自动恢复。已获准真实控制仍只有一个原前台 Scope；不能用排队/文本假高亮。当前用户优先实际语音/视觉速度、Freefall/流式接收，主控决定先仅冻结①，②与任何真服务另行安排。

回滚只需撤新模块与 test/文档，无旧 schema 迁移或默认调用；已运行的测试专用临时档由原临时目录销毁。未将真实用户文件/音视频/密钥或结果写入仓库。
