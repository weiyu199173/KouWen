# 独立验收合同：同原 Host 的独立根 FIFO 登记与激活 CAS（先验，不是已通过）

基线 [78cced3](https://github.com/weiyu199173/KouWen/tree/78cced3378aaee23bce5e3a766210cbbfa7d09a4)，
读 CORE R2 02:28、R3/R7、TASKS、PROJECT-STATUS、A 原在途单根证据与
[锁版 DSH 调度/停止研究](PREP-NATURAL-INDEPENDENT-ROOTS-LOCKED-DSH-REUSE-20261225.md)。
本档冻结独立验收要求，**没有候选生产实现或实际测试结果**；后续逐候选标明真执行层次。
第一阶段仅获准虚构资料、同原 Host、两独立根 FIFO，真实 SDK 依赖若已在才可回环，
未准备则真实 Python/SQLite 与明确替身协议层，不能冒充 SDK 或真人语义。
原真实单根及另明示前根终态后继任候选、API预算、输入权限保持不变。

## 现有安全根基（真代码）

`desktop/assistant/delegation.py` blob 2b93e9b81375c1d8e9958d7ff936a09f9b57e9c0，
_db 与 _row 115–138，start 161–191，current_in 等原 gate，revise/revoke 289–355；
`desktop/assistant/host_life.py` blob 4fffc6d40e7ef93d55a4d2205b291b9c8ae8a14d，
Owner 创建、bind、valid：**dsh_delegation 和 dsh_host_life 都是 slot=1**。
Owner.bind 覆盖旧 nonce/lock/pulse；旧 start 按 foreground 语义 retire 旧 owner，
不是并发注册。B queued 不能触发它，不能生成可执行 foreground liveness
或一个附加 input claim。Host_life valid 只认可确切 taskId/file identity、
同真实锁和 pulse 的活 owner，持久记录自身不是权利。

`desktop/assistant/dsh_project.py` blob 02fb3bfbda888d9fa6a4d4440a5c9df118e6585b，
原 handoff stamp 是 project 独立实际 revision；project 名称相同并不证明仍为同
selection。profile 当前性须核实际 opened inode、路径和 owner generation；
见到替换/更换即退休，不因之后恢复旧inode/名字让旧票重生。

`desktop/host.py` blob 01b8c33967962e747192e61c38ce9263f2d35adc，
原 `_dsh_task/_local_reply/_native_text_brief` 等是单 lane；
continuous_voice.py blob 2ad957937fff2a0c0cb11af2920f67e2c23fdbb4，
单 `_task` 与实际源/待命当前性；natural_dsh.py
blob fdea8aa402b816c644684e1704a6a8db38fb8a03，原 consumed bound、
claim、old group/现可信 relay 序列。pending owner 不是执行 owner，
真实 accepted reservation ordinal 与 actual activation/relay ordinal 必须分别论证；
禁止用原连续 root_first+revision 算术为队中交错或跳号伪造权限。

## 后续独立实际查验（原生软件入口，不造替代实现）

**1. 两根独立登记，不覆盖 lane。** 用虚构临时 Assistant SQLite 和实际原 Host
（若此片尚未接 Host，明确仅真实事务层），合法创建/接纳 A rev1 并保持原活动
（如有原 DshGateway/receiver 接缝，用 barrier hold 真实本机回环，不以 sleep
假装在途）。可信的第二独立目标 B 产生不同 immutable root ID/rev1、
FIFO accepted position、same source/session/project generation 与真正待办状态。
独立另一 SQLite read 见原 A delegation 与实际 life row/nonce 原样、
A仍 current；B不成为原 foreground current，不得持原 life row、不允许
输入/视觉claim、model/receiver 仍只 A。登记本身不产生 wire，B非 A rev2/child，
不得从 history/气泡或外部指定 taskId 取得 pending/activation。
真实接受预算已耗 B 位；未激活可观察 pending，但不是已处理/运行/终态。

**2. 原 A 真实结束/释放后，B 同 ID 只激活一次。** 先用同事务内可核真终态/
明确 Stop 以及真实旧组清退证据前置条件，故意 hold A 或让组/Stop 结果未确认：
尝试激活 B 返回明确拒或未知、原 A/待办 B 不发生部分改写、零 B wire。
之后正常路径 A确切成功/明确已停且独立清退通过，activation CAS 一次
核当时原 A（旧空槽只接受真正已停的 receipt）、原 profile/opened identity、
project stamp/selection/session owner、FIFO 头 B及其不可复用 ticket、deadline
与全批 accepted reservation。只这一次建立真实 B execution Owner/slot，
仍是同一已登记 ID/rev1；不随 activation 再生成不同任务 ID、不建立第二
前台 scope/input owner。原 A 迟到、明示旧 Stop/旧票不再有 B current 权利。
若实际接 Host，用原 worker B 的真实（本机回环或明确替身）receipt 证明
真正接纳与完成；真实 A terminal 到 B pending/running 的间隙，活动集合
不为空，源仍同 generation 且**不得**回待命/结束整会话。B 已独立核实完成后
才可回待命。若候选尚未接 attention/worker/SDK，分别记录为未测，不能仅用
事务 assert 或 fabricated queue demo 改称实际多任务通过。

**3. 精确 owner、跨连接、旧票与代际。** 使用原 Assistant/真实临时 DB 的
独立连接、另 Host 实例或合法的原前台替换，验证另 owner 即使拿到同路径/同
root 可见标识/旧 reservation/假 activation proof 也不能激活；真实原 A 当前
slot被另一 Host 替换、新 generation 或项目 checkpoint 后，原待办不能越权。
同一 FIFO head/activation 重复（必要时真实两线程/连接 barrier，一次 CAS）
只一成功、不能产生重复 foreground Owner、重复 worker、第二次占位。旧 A
Stop／revise 不误伤已成功激活 B，不允许第二任务借前一 scope。
项目 A→B→A、profile inode 被替换或原选择 retire 后再恢复（实际临时文件/
project stamp 更替）至少一条独立反例；**已观察的 scope 损失不能通过恢复
旧路径/名字复活**。未观察到的瞬态不能假称全能监控。

**4. 事务竞争/未知/清退（最窄真实故障注入）。** 另一真实 SQLite 连接
BEGIN IMMEDIATE 持锁在 activation CAS 或登记的实际 writer 边界：
复验原 bounded failure，无半条队列或部分 owner 改写、无 B 模型准入、无
疑似成功回执；释放后只允许符合新当前性和明确后续操作的可核路径，
原 unknown Stop/unknown activation 不能因 finally、shutdown、超时、
重新 poll 自动重试或补成成功。未知共享 Stop/worker group 仍未知时 B
不得占 active lane；如果原 source/cap 必须撤销，保留真实未执行/未核信息
但不能声称 B 已开始、或为保持动画超期限收音。原本地安全 Stop/清退可达。

**5. 共享 budget 与序列。** 接受A、接受B（未激活时已消费位置）、取消一个
已接受但未 wire 的独立 root 不退款。activation 不二算、不凭空提供新 accepted
轮；按实际候选支持的2根/至多3已接受完整轮，明确查看 accepted reservation
与 actual activation 次数和每根 model/search counts，还须原全局6M/3S
与每轮2M/1S，不允许跨新根/旧票/另进程绕过。若此窄片只事务、不涉及实际 cap
wire，则明确标 budget 列为 local accepted/activation 合同，真实 model
budget 联动未验。额外完整目标/第四 position 在承诺范围外时零新票/跳号/wire。
取消/拒绝/错误实际结果不伪称已完成或退款；未知不盲重放。

**6. 未支持的交错、同根修订与旧单根路径。** A1接受→B1排队→A2交错
改口须与 B1独立根区分；当前第一阶段允许明确报告不支持然后 fail closed，
绝不是把 B 重解释成 A2、自动再活旧 A、或颠倒接受/激活顺序。
若当前仅支持明确新根 fixture，不冒称实际 DSH 语义决定；含糊自然语言、
未授权目标、旧/伪 renderer 请求必须拒或澄清，绝不获得执行票。
旧生产单根“改口→原 root rev+1”与明确 Stop、unknown Stop 撤源且不自动二撤、
旧一次真实批次上限/无默认设备入口按现定向合同仍绿。若实际 queue Stop/
修订未接，准确记录有限语义拒绝范围，而非无条件通过。原3泡（queued非 running、
旧根详情与X零执行）如果本片已接UI才算实际模拟DOM检查，真 GUI 仍未验。

所有观测来自原事务、当前性检查、实际 receipt/进程证据；不读取个人资料，
不安装SDK、不启动实际API/麦克风/屏幕/输入、不猜真实用户原因，无全局
session-control 或第二 Agent runtime。后续实测时记 exact SHA、命令、通过/
失败/跳过、源是否合成、SDK与Host/attention各自已测层，不把设计档作为通过。
独立分支仅本档，无生产修改。
