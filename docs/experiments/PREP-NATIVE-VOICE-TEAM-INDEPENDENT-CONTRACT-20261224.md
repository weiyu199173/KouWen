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

## 第一次精确候选独审（保留失败）

2026-12-24：实际云 Node 24.24.0，生产来源 `24df2e1419cdf25d6743cbb290f14c255a065ea9`；本地只取公开精确 blob（projection `0e74e393784ef408f33e83c6c5447723760b4caf`、admission `30bfb4d11d33d095c5f46984c9be79e772f71e3a`）；原 reply/三个旧测试文件沿父版本。无 SDK 依赖安装或真实模型/设备调用。

- 首轮 22 项 21 过 1 失败。独立负例 helper 错把「无实际 step 的出文字」强要求 `accept=true`，而候选正确立即拒绝。仅更正这个测试输入 helper，保留最终必须 `finish=false` 的断言；同实际源码 22/22。
- 继续独立查真正新 seq/lifecycle，增加五条可重放反例（测试冻结 `3f44ca54a8332ba7663c04ea9574400be4b8949c`，测试 blob `eb928129f3bd4e92bd39c931316a82e6193a60ce`）。同源码联合 27 项 22 过 **5 个真正的失败**：direct ready 后新 interrupted root message；1/1 review 后新 interrupted root message；error turn/end 被随后另一个 completed 覆盖；已 settled 子在父 review 前发新 step；root 已 completed 后又发新文本和 end。五条实际 `finish=true`，应为 false。未签该候选。
- 修复要求只针对该新 source，已归属本轮的矛盾新生命周期永久 incomplete；保留旧序号、外来或非事实通知忽略规则。官方根等待子唤回时可能提前出现暂态 completed，不能把暂态视最终，也不能一概拒其后正常步骤；只有真正 direct/review 后 completed 才收口。新 source 终态不受晚来的不一致工作/错误重新定义。等待精确修后重新执行独立27项，不动原真实首验候选。

随后同一个精确 admission blob 定向实际调用 `settleChild({parentSessionId:root})`：缺失 child id/runId，记录仍返回 true，childStarts=0、childSettled=1、closed=false。这是原有 Map 缺键与 undefined 相等在新 source 中的复用问题，不是设备/真实子会话。新增第16条独立合同要求缺少已登记 exact child/run 不能形成完成计数且门关闭（测试冻结 edaee30a992e4666d7798b094cfb14b83eb72f0f，blob ac55cfe10d77c5759062bfa7605f6c6420c4ac77）。原负例全部保留；联合应为16独立+12旧，等待修订精确冻结后执行。

## 修订候选独立复验

最终候选 `ed89c77d6403e4fd948d6ecd2e364a30994c8e70`（tree `6a67e7104d4d0314ec801fb4908f5625ea882787`）。从公开精确 ref 取源码并逐字 Git blob 重算：
- projection `32c0072e666b9068dccdbec09ac5b764a0969bb3`
- admission `cb4b54b0b79fb5c4fa48be70ac0fa030a5f386bc`
- session `d5afac86c051377717dff46df283a647cbda1680`
- independent test `ac55cfe10d77c5759062bfa7605f6c6420c4ac77`

实际云端 Node 24.24.0 联合原3组测试与独立组运行 **28/28 通过，0 fail、0 skip**（独立16＋原12，182.3ms）。五种真正新终态矛盾及 missing child identity 六项原反例全部通过，不改变测试验收。此次独立执行仅纯 Node producer/admission/reply contract；将 session 文件一并核 blob，未在本次纯 Node 命令导入其 SDK 或打开网络。A 的独立实际锁 SDK 两场合成127回环（0子0任务1次模型 POST；1真实子/1真实内部账本任务7次模型 POST）是另一证据，不混算入本次28项。

在该最小 fake-only producer/admission 切片内未发现剩余独立阻塞。仍不能签正式 Team、跨轮总20预算、Host真实语音链、持久任务/UI、真人语音或实际模型/API/费用。此前未冻结恢复记录和真实首验 3ffa 均不改，实际 Team 服务仍需另行确认。
