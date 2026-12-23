# DSH 官方 Team：原 Host、原宠简报与任务详情的限定接线

日期：2026-12-24（UTC+08）。本页是 4.3 并行工程证据，不是第二路线图或平台验收。以 [CORE](../../CORE.md)、[TASKS](../../TASKS.md) 为准。2.2 仍红，4.3/4.4 尚未验收。

## 来源与恢复

- 本轮基线为负责人已批准合入的 `25ad5d1b8419ce8c64c2caf96f8c96b1a06c0b44`，原原生文字流式简报不回退。此前真实 DeepSeek 单项得到了原 Host 文字回执，本人反馈未见简报；后续文字进度六事件只经严格本机回环重新验证，不能当作真实云重测。
- [ce15349](https://github.com/weiyu199173/KouWen/tree/ce15349ea8ac546d8165e0cf17348459da2780dd) 验证官方原生 Team DAG、双子会话及父取消。[bd128f3](https://github.com/weiyu199173/KouWen/tree/bd128f334778cf4d1a6edb64f3485cf6736e4ebc) 冻结 producer + 可信 owner 的只读投影，真实接收端依赖解除、激活限额和旧 CAS 否决。其真实源记录与三场结果是本轮复用依据，不重造任务执行器。
- 独立分支 `feature/native-dsh-team-briefings`：`aad3c695` Python 观察验证，`aae13cbe` 原 UI / 共同流 / 详情，`ba57bef7` 连接原 Host 私管与精确回环 worker；最终代码 **[b453cdc76208a76ed8cf201076430f50eb677ce6](https://github.com/weiyu199173/KouWen/commit/b453cdc76208a76ed8cf201076430f50eb677ce6)**，tree `ba75169e7148dcb6652c2db2be3a2e317030bb87`。最后紧化生命周期与静态 rows 矛盾反例。普通入口维持原文字通道；不因本轮接线打开真实 Team 能力。

## 真正接线与边界

原 `Host.main --native --dsh` 在独立本机 QA 注入受信且仅接受一个固定虚构目标的原 DshGateway 子类；原任务/修订/文字轮及私管 request id 全绑定、一次 admission。正式 CLI 不接该 worker，页面命令不得创设 Team mode / 注入 snapshot。正常文字 worker 不改权限，Team 分支仅假密钥及本机受控接收器，原 SDK rc.4 官方内置五工具、两任务/两实际子会话、深度1/并行2，512/off，接收器最多20次虚构请求。JS localhost preload 限制不是 OS 沙箱。无需真实密钥、麦克风、屏幕、图像或系统输入。

官方持久事件先绑定队列 receipt，再观察同根/子和实际 Team task rev；root review 仍不算完成，只有实际 `session/wait`、根最终公开答复、两个 child 全正常结束且两个账本任务完成，才呈 `fixture-complete`。官方 board task completed 只是登记，不等于物理执行/独立效果核验。失败以未完整核实呈现；停止先让原 Host 作废本轮观察再关闭私有 worker，不承诺已送达内容可撤回或真实远程效果停止。普通阶段仍不得越过授权门。

私管原 deadline / 单次投递未扩；Host 确认当前本机 owner/project/轮、事件定序/有界、禁止改写历史并丢弃所有原文、provider/session 内部 ID、工具返回等，页面仅取固定语义及本机编号。最多48条 tree 观察，两个 child/两个 Team task，原文字管道阶段 accepted/handoff 与真 tree 观察事件一起进入现有共享流，不展示虚假百分比或思维链；每条普通进展临时、真实失败/登记完成/根终态固定，所有气泡可见合计≤3。现有任务列表只有父委托一条，原详情列实际子智能体及各 Team task 的独立修订、当前状态、owner、依赖。点击旧任务不读继任者；X只关闭简报不撤任务，停止仍原明确入口。未核实/结束后的非终态子记录不应当作当前仍活。

## 云端实际回归

精确代码候选 b453cdc 上，原 Host、真实 HTTP、原私管、锁版官方 SDK 本机合成 receiver；仅原生图形调用由云内测试驱动替代。实际三场，非浏览器注入 fake snapshot：

| 场景 | 本机虚构请求 | 真实 child | 官方整树等待 | 父汇总 | 结果 |
|---|---:|---:|---|---|---|
| 正常 | 14 | 2 | 是 | 是 | fixture-complete |
| 一子实际返回503 | 13 | 2 | 是 | 否 | incomplete；仅一任务登记完成 |
| 两子确在途，原 Host Stop | 8 | 2 | 否 | 否 | withdrawn-locally；两实际连接关闭，不出后续完成 |

`desktop.native.test_linux_dsh_team` 4/4（含普通 gateway、假 key、非法配置前置拒绝）；每场直接子 [0]、单用户轮、正常退出，无真实模型/媒体/输入。原锁文件不改，初次旧回归因依赖安装中断未能初始化，完整锁包后原选集37/37；此外一次只读沙箱禁止临时目录导致三真实场景未启动，改在允许自有临时目录及 localhost 的云端执行，最后三场复跑通过。不要加总重叠测试数。

独立官方源 normal 32 / failure 31 / stop 20 = 83份脱敏实际快照经累积与身份校验均过。早版 C 独审实证三个拒绝缺口：删子/任务生命周期仍留静态完成 rows、child taskIds 串归属、completed owner null；已加逐项真实事件/末态一致性、父阶段绑定及两层否决。Python专项4/4、受影响 JS 53/53；独立 C 复验真实83份和四种实证矛盾拒绝。fixture-complete 不再由静态末 rows 推断。

## 复现（仅专用虚构回环）

按现有 Node 安装说明准备项目固定 `packages/xk-agent/package-lock.json`，Node满足仓库既定范围；使用实际安装目录自身的本地锁依赖。不使用真实 key。

```sh
python3 -B -m unittest -v desktop.assistant.test_team_observation desktop.native.test_linux_dsh_team
node --test desktop/pet/tests/test_task_briefing.cjs desktop/pet/tests/test_pet_split.cjs
python3 -B -m desktop.qa.native_dsh_team_loopback --node-root /absolute/prepared-node --seconds 120 --scenario complete
```

Linux 原生窗口实际输入 **DSH 虚构两项文字校验，仅本机团队演练** 一次。只有专属虚构 fixture 接受，不替代正常真实文字配置；本机真窗演练不证明真实 Team 网络或电脑操作。查看原气泡、任务列表与详情，可手动X、停止、正常退出。失败及两在途 Stop 在云端真实原 Host 回环有界验证。

## 本机原生独立验收

独立审计在精确代码 **b453cdc / ba75169e** 上实际使用 Ubuntu GNOME/XWayland 原生小黑洞、实体鼠标键盘和既有短输入，唯一一次主动 Send。实际 14 次严格本机虚构 Messages、两真实 SDK child session、两实际 Team 任务、官方整树等待与父汇总都成立；一个用户委托，未增真实网络/设备。实际显示 19 个各自独立的真实观察气泡节点（两 Host 阶段 + 17 Team 事件），同一共享轨、全程≤3、有限间距、临时上升/淡出、最后两个账本任务登记完成和根汇总共3固定不自动移走。独立真实自身窗口透明/像素读回证实可见。实际任务入口保持一父行、点入双子及两独立 task/修订；点根固定泡达当前原详情，verified=false、非电脑操作回执。实际 X 只隐藏对应通知，保留其他两固定、不增加收件；Stop 可达。独立原生 UI 20项均真，正常 [0]，自有窗映射0、真实模型/媒体/输入执行0。未在实际窗口亲眼观察到中间依赖阻塞（该阶段已解除才查看详情），也未将终态详情当作对实时阻塞的实证；实际依赖变化来自 C 的官方 SDK 回环事件，不冒充实机所见。只做这一轮正例，停止/一子失败在云端同一 Host 真实 SDK 入口独立证实。仅该 Linux 环境和合成协作，非真人深度操作或实际云 Team。

## 未测与下一步

实际普通产品 Team capability、模型选择/实际费用/预算、真实密钥和网络端点、长期/跨重启任务账本与恢复、多项目及多个真实用户任务、原生屏/麦/物理执行、真实语音协作和 Win/mac 皆未验，不是 4.3/4.4、2.2 或 CORE R7 签核。现有严格本机合成目标与预算是预备，不是产品功能上限。producer 在未来未知的任务描述仅修订而无新观察事件时可能保守拒绝，正式接线前须以真实 SDK 合同再验。届时沿同一 Host 的显式能力门、固定作用域及官方 Team 运行时扩展，不添加平行 Agent，实际模型/工具/费用另获明确批准。若局部接线阻塞，按唯一 TASKS 的开发调度并行其他核心模块，不造额外路线或改变安全/视觉底线。回退为独立提交 revert，不改数据、原始库、官网或重写历史。
