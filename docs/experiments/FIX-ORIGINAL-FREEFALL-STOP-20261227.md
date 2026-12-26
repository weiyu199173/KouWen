# 原 Freefall 任务停止与本机输入释放是独立事实

在 PREP-ORIGINAL-FREEFALL-NATIVE-BRAIN-20261227 的 42/42 软件证据上，仅更新实际原 Brain 即时 Stop 时序。原 v1 `computer.input.nack` 为原 Brain 的停止/取消请求，空 released 不证明物理输入已释放；原 Task/实际 native worker/Portal/SQLite 释放闭环继续独立核实。实际用户新任务或 Stop 不等原 Brain 回答或最后解绑才撤销其旧动作：当前原 NativeDesktopCapability 的本机 watch 观察真实 task_change，调用同原 FreefallSession.thread-safe request_stop，一次真实 v1 NACK；仅任务级事件不关已获系统许可。全控撤回先实际本机 Stop，再通知原 Brain；旧任务/未知动作均不重放，不伪造失败 ACK。原没有修改 planner、风险确认语义或 native action gate。

用实际 B 原 Hub/协议 Stop connector blob `4d9f56323a29c1e0fba3ac27d3acf3a42b6f43c0` 与 a85 官方锁依赖、原 NativeFreefallWorker 私有 pipe 的虚构 peer、原 SQLite：
- 实际原 Guide planner 离线持有时真实当前任务触发 Stop，原 NACK 请求发生在原 native unbind 前，已知 permission retained、0 input；
- 原 native unknown 无假失败/成功 ACK，旧 journal 仍 unknown；
- 原真实 instant 两个任务仍各一次原提交/新源虚构读回。
实际 3/3，9.134s，无真实设备、外部模型、用户机。A/B 原联验候选待整合；实际桌面高风险原确认窗口仍需真验预期用户 UI 活动与 Mutter idle takeover 的区分，保真实 target/focus/epoch 门，不额外逐普通动作向用户确认。
