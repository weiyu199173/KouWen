# 自然语音 Team 独立最小契约（2026-12-24）

状态：测试契约先冻结，不是新 Team 实现或验收通过。父公开基线 6847e470c7e06ea5f0aa600d50c04a66e5f61ef4；依据 PREP-NATIVE-VOICE-TEAM-RECOVERY-20261224.md 与原锁版 0.3.0-rc.4 Team 接口。此前临时源树因云环境重置丢失，未冻结运行观察不重复算通过。此分支只新增独立测试及本文件，不修改任何生产权限、正式里程碑、真人候选或 main。

## 可离线复验的十组断言

测试文件 packages/xk-agent/team-voice-independent.test.mjs，只用原 producer/admission/mapper 与 Node 内建 test/assert，模拟明确受信任的官方通知序列，不调 SDK、网络、声学、设备或模型。旧公开基线预计拒绝新 source；须取主线精确冻结候选的原文件后再跑，不能跳过新源或用测试替身替换原实现。

```sh
node --test packages/xk-agent/team-voice-independent.test.mjs \
  packages/xk-agent/team-projection.test.mjs \
  packages/xk-agent/team-admission.test.mjs \
  packages/xk-agent/team-reply.test.mjs
```

- 明确新 fake-only source：dsh_voice_team_fixture，原默认 dsh_local_fixture 仍严格二子二任务；实际 deepseek_team 独立确认范围不被继承。
- 0子0账本必须是实际父级 step、未中断纯公开非空文字、之后 completed turn/end 与整树 wait/rootReply；没有从空集合推出 root_review，没有虚构协作或汇总，不可从文字+工具块或错误终止认定成功。
- 1子1账本须真正观察 created → working → settled 及 pending rev1 → in_progress rev2 → completed rev3；该 child 对应账本，父最终公开文字后才 review。超过数量、非法生命周期、review 之后再次启动/安排活动不能悄悄成功。
- mapper 需要独立 exact source + task/revision/turn，末行必须与事件证明相符；SDK 内部 id、原文不进入公共投影。未知事件不能制造事实，旧 owner 不能撤回当前，当前撤回后晚到通知不复活。
- 每轮 root 与实际子会话共享最多10流/1子/1任务/32内生工具调用，未知会话、工具、媒体、错误模型/额度、额外子会话、结束子重入或关闭后均否；消费不退。

独立 Node 通知测试不能证明实际官方 SDK 事件顺序、真实 worker group 清退、实际接收器计数或跨轮保留额度。完整复验另需：由原 Host 和原锁 SDK 向自有 loopback 模型替身实际提交任意自然合成目标，0子直答和实际内部 Team 工具自主选择（替身不等同真实模型判断），同根第二轮改口、旧 child 仍在途的 Stop/晚回复、两轮共享保守预留20且第三句零请求、原 SQLite 历史及旧 source 回归、原共享最多3气泡与真实任务详情对应。真实 3ffa 首验候选仍不启新 Team；本测试不是真人听写、实际桌面、安全沙箱或真实模型/API/费用验收。
