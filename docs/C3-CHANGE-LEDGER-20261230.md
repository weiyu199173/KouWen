# 叩问 C3：22:51 真人失败至最新指令代次的开发记录
独立分支 `agent/dot/device-c3-intent-separation-20261230`；旧一次授权检查点 `checkpoint/c3-one-review-20261230` 和 main 已验收阶段均保持不变。未宣称新版本真人验收通过。
设计依据：[一次授权契约](C3-ONE-REVIEW-CONTRACT-20261230.md)、[判定依据及最大影响范围](C3-FAILURE-ISOLATION-CONTRACT-20261230.md)、[22:51 真人失败证据](C3-REAL-REGRESSION-20261230-2251.md)、[最新指令完整架构](C3-LATEST-INTENT-LOOP-20261230.md)。

## 逐项记录
仅列此次分支关键小提交及对应 GitHub SHA。每项修改的代码与测试由链接独立复核。故障范围坚持最小影响，实际权限和设备证据保留。软件回归使用替代 provider/驱动，不等于真人 API 或桌面操作。
|序|GitHub 源码提交|问题和修复|判定依据、影响范围、专项证据|
|---|---|---|---|
|1|[1d7ec04](https://github.com/weiyu199173/KouWen/commit/1d7ec044c55ab8747624d11f3a8c37b0fc743cca)|落实12项职责的真实判据与最大故障范围|文档契约；未增加用户审批。|
|2|[5449fe2](https://github.com/weiyu199173/KouWen/commit/5449fe27e1f6c5c629773f41693a4862b32a37c5)|无新帧时不再吞掉文字意图；严格 text-only intent，保留模型目标，恢复后实际视觉规划|同一已审核模型接收方、真实 sealed final；text-only 不许可键鼠；已提交旧 POST 不重发。strict 5项、用户入口3项、原 owner fresh plan 2项。|
|3|[8d536b4](https://github.com/weiyu199173/KouWen/commit/8d536b40c8ca3159e0eae42dd1c78399feace21e)|真实 owner/pipe EOF 与麦克风/模型意图生命周期分离|真实持久 scope 仍有效时同一激活可继续听答；实际撤销仍结束；未知键鼠释放不新开输入。合成 EOF 2项，联合回归156项。|
|4|[b47d8da](https://github.com/weiyu199173/KouWen/commit/b47d8dabd1fc74159e3d7c914c0cc8fe6a7f76c7)|记录22:51 真人未通过：6/6 有效终稿进入模型，C接纳1/3，Host排队P95 26秒|匿名计数显示程序交接阻塞；不能确定每个动作语义效果。|
|5|[ba14429](https://github.com/weiyu199173/KouWen/commit/ba1442997cccd8b7c4f8d3f9c075c2e1080bab02)|原生未发输入时的确切接纳失败不再沉默；细分旧任务不匹配诊断|仅在未分配、未绑定且真实可证据时发 exact local retired；未知不伪造。2项实原 owner 替代驱动。|
|6|[81b0b15](https://github.com/weiyu199173/KouWen/commit/81b0b15712f2eb8b0d8aaf5daa0bcca3955e9b5f)|旧目标效果 unknown 但输入已机械释放时允许继续修订|真实 release/current frame，新 revision，不把旧 unknown 当完成。正负2项。|
|7|[6682480](https://github.com/weiyu199173/KouWen/commit/6682480ea5c58a5e7ce201d677bf8d99cc1d61c2)|模型决策不再等待旧原生 claim 完成；原生 reader 不阻塞其他接纳|旧 exact claim 仅独立状态、迟到不能覆盖新目标；实际原生接纳仍依据当前证据。独立 claim、A/new、mute/exit、native reader 专项；Host139、native77项。|
|8|[9ed1897](https://github.com/weiyu199173/KouWen/commit/9ed18971a5a30bb095cdd2e39c275bb79a74d7d5)|同一开麦内原生孤儿任务已确切释放时可以接纳 new|相同真实当前会话、old done/idle、机械正向 release；不抢仍 active task、不重放。4项。|
|9|[7c8e603](https://github.com/weiyu199173/KouWen/commit/7c8e603a54805cf5ca9cef31bd7c8bf6c9de6acc)、[3a3ddfd](https://github.com/weiyu199173/KouWen/commit/3a3ddfdf292c15230b909b58a4890e73dc588d10)|无图改口、关麦及原生 reader 专项|新意图替代、真实关麦逐范围撤回；原生 reader busy 时仍可回应其他请求。|
|10|[c212689](https://github.com/weiyu199173/KouWen/commit/c21268944ebc6d513d875c9c4dbc65752192d5e9)、[58b5fb6](https://github.com/weiyu199173/KouWen/commit/58b5fb604f384fc1bc77d2eb0094f27afe7db584)|更新旧 FIFO 回归口径，区分 mechanical observation 和语义效果|待 claim 时不再强行等旧 native ref；请求身份不变、每个 final 一次首决策。C3 independentEffect 为0不等于没有新画面。|
|11|[bdbe8d8](https://github.com/weiyu199173/KouWen/commit/bdbe8d85f217d18a242216bb89b8dc00d9f60c8b)|visible C exact retired 后保留实际已选模型目标，不把 no-post 当目标失败|自动用真实机械释放及新帧恢复，旧 lost ACK 不伪造；单次受控 release-all，真正无正证据时只暂缓物理。3项 native、2项 Host，并有保留目标当前性。|
|12|[1dd111e](https://github.com/weiyu199173/KouWen/commit/1dd111e99bb91238bce832f5fab941c586fecc5d)|真实 owner EOF 后自动接合新的物理 owner|正向释放后新原生 generation/真实 Gate/当前画面，同一麦与同一模型/逻辑目标；unknown 仍能答复和接受新意图。5项专项。|
|13|[9e451ae](https://github.com/weiyu199173/KouWen/commit/9e451ae9c9ffb6363205d73e5b9042b3b1d6a952)|用户23:15明确最新指令使旧计划立即失效，完整流程图|文档明确旧上下文仅历史，不能复活旧计划。|
|14|[be86d1f](https://github.com/weiyu199173/KouWen/commit/be86d1f437809e1223f313aaefade463382a89ab)|真正完整新终稿获得唯一计划代次；旧未终态模型请求也不能堵新输入|严格新 genuine final 才推进代次；旧响应不得派发，内部重观察不递增；A 不自动复活旧计划。结果 Host61项包含组合 reattach；新入口10项、wire/history7项。|
|15|[337f633](https://github.com/weiyu199173/KouWen/commit/337f633414ce82055773fdf16338820af7643766)、[ae1035b](https://github.com/weiyu199173/KouWen/commit/ae1035b61208c1e03b6c1b7ed9b4ed9de6d67ee1)|真实原生层也撤回旧代次继续规划/派发资格；拒绝同代次其他 utterance 冒用|旧 actual native claim 缺失仍依据真实 generation fence 退休；普通答复不复活，用户继续需要 fresh revision；新 final 无图也撤旧。从真实入口和原 owner mock 复现。|
|16|[2e7069a](https://github.com/weiyu199173/KouWen/commit/2e7069a0eccac8a74450fc9d0abbefd2d77629ee)|可达的 retained cooperative handoff 不重复原话首决策，修复 revise-only target 冗余 continuation_goal 造成的 not_admitted|必须是准确已验证模型目标，同 TaskID、utterance 绑定、实际 release/current frame，不接受 fresh 模型任意改变 goal/relation。5项专项，原 native59项。|
|17|[378d443](https://github.com/weiyu199173/KouWen/commit/378d4436eed19ca658405069c3704a03c796d712)、[54f87d5](https://github.com/weiyu199173/KouWen/commit/54f87d5720686dc996eeb85650623e66dcab4b62)、[00cae1a](https://github.com/weiyu199173/KouWen/commit/00cae1af0b438972d1cdf33c24472afcfb1da4cd)|组合回归揭示旧计划机械中断与真实模型 end/用户 Stop 混淆，修复明确结束的真实状态，不假造旧结束|实际 model end/用户 Stop 原本真实 stopped 不应被机械 fence 重写为 interrupted。原15项 activation gate 复测通过，真正 Stop fixture 独立通过。|

|18|[2282328](https://github.com/weiyu199173/KouWen/commit/2282328239402e17589c247d211b9edcd51f2167)|旧回归时序假设误把机械 pause 当模型请求已经返回|实际新终稿必须独立到达原模型，增加对该事件的等待断言。|
|19|[95e02a8](https://github.com/weiyu199173/KouWen/commit/95e02a8ead3ef95e6b1bff499c63528efa191db4)、[eeeb572](https://github.com/weiyu199173/KouWen/commit/eeeb572a5fb5e1f175eb8fb86d01e0f2bafe919a)|安装回归重复复现：已经选定的新目标因内部 fresh visual plan 返回无效且未接纳物理命令而丢失；恢复同一目标，等待后续真实新鲜画面并退避重规划|仅原最新 generation、真实持久 scope、未接纳任何实际物理命令时恢复。不得复活被替代旧代次、不得重发原始终稿。失败复现后12/12重复通过，确定性新专项1/1。|

## 最新整合候选证据
- 原生 X11 release 用 Rust 1.98.1 从固定原始上游重新构建；SHA256 `72d07b21f8328b0c97002ca0f8b9cd8320e48eb4271ded8f11babfd7741bf2d8`。实际包含最新 typed wire 的 protocol first_wire 24/24。
- 构建 Python wheel SHA256 `55141657d67f50d298598097711d91f5f5b6a6b4146408b8543e7a403d2d5416`。后续为 Host/test/doc 修复，wheel 运行时代码不变。最新安装候选源对应 eeeb572a5fb5e1f175eb8fb86d01e0f2bafe919a（本机源码 680eef05337410fa062869c0dd73d27ae9bd37d7）。
- 安装包实际隔离解释器 engine 386/386；最终 Host 245项中243通过、2跳过，0失败；安装 activation 15/15（重叠，不重复算总数）。此前244项的机械/语义结束失败、时序测试失败、以及新选定目标丢失的实际偶发失败均记录并重新验证，不能抹去失败历史。最终完整 Python 两组629通过、2跳过，另 Rust协议24/24。真实启动环境和显示器元数据检测通过（1块显示器，未打开麦克风、未获取实际桌面画面）。
- 未重新启动用户应用，不读取私人原始截图、录音、API 密钥、不使用真实 API。本轮仍需真人以非固定命令验证，特别是连续改口、暂停、新目标、实际电脑动作和画面/owner 断开恢复。D 路完整真实专业操作仍独立待实际验收。项目核心目标由云端模型决定，程序只确认真实输入与观察。
