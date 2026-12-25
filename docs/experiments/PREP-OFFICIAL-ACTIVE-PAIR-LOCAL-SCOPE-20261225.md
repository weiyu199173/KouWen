# 官同一活动 Pair 的原本机 Scope 单步载体，仅隔离软件试验
2026-12-25。以已见的正式官方单句 Preview7 / 统一 UI 候选 `046a4d9aab7704236167b69088def921720ba0e6` 为父，精确摘取前 [原source/工具step](https://github.com/weiyu199173/KouWen/blob/12a0eebec4a7a22a05a8922c9e758f543956e4ac/docs/experiments/PREP-OFFICIAL-TOOL-ORIGINAL-SCOPE-STEP-20261225.md) 的 Scope 原私审/一步效果实现两处。未合正式 main（73bd），不覆盖真人单句或独立双句、视觉候选；只有未来另行验收后才能启正式功能。不改变 CORE、原验收 56 项、已有 permission/Stop/unknown 与 P0/P2 保护目标。

## 保留已有边界，明确新模式
- P7 一般 `OfficialDesktopLink` / native `dsh_text_only` **仍拒 ScopeAccess 与任何真实电脑操作**。旧普通 text followup 的 `delegation.allow_followup` 遇真实 visual claim 仍拒；旧 `PetPreview.matches` 不接受运行中普通 LocalReply；新代码不删除这些 gate。精确核当前 `Host.owner_current`，allow_followup 仅旧 followup，P7 fresh turn 本来不需放宽此 gate。先前调查将活动 fresh 与旧 followup 概括过宽，这里纠正。
- 新明确独立 **仅 Linux 软件 fixture**：同一个 `OfficialDesktopLink(fixture=True,visual_fixture=True,voice_preview=False)`、原 `CompanionHost` `dsh_paired_visual_fixture=True`、原 `dsh_text_only=True`（保留其它通道关闭的限制）及 exact ScopeAccess(input, 原 LoopbackReceiver)。普通调用不提供这组条件就拒。未给任何正式启动 flag、真实设备或外部模型 cap，原默认 Linux Platform.open 仍 deny，Win/mac 此实验不启。测试仅 trusted in-process 注入合成设备。
- 现官真实原版普通用户配置/Key/工作台/无关任务完全不动。官 P7 request/wire zero-tools 原样保留；本片没有改官正式打包插件或安装包。只新增独立软件载体和未验的官工具测试 peer，不增加模型预算/第二 Brain/任务或远程截图。
- 原 Host **实际新鲜本机委托已 commit、LocalReply 对象与当前 selection** 时才绑定视觉 parent；原 signed arm/peer、同 session、task/revision/requestId/epoch 及原 input accepted/model step 回执后才形成精确活动票。现真实 `ask` 继续 Unix socket + 原 SO_PEERCRED/PGID/UID/SID + HMAC ready/admit，不改默认鉴权。分出原 post-connect loop 仅为本机已认证之后的实际协议共享，软件测试显式以自有内存 transport 代替 OS 身份，不冒称验证了 socket。
- 新 ticket 物件同唯一 Host/原 task/LocalReply/selection/官方 session/已用 identity、单次期限、有界旧连接。**票本身不是 Scope 授予**。只有原私有本机页面/用户的 prepare→start→prepare input scope→原 grant/presence，且同一个现已用 scope、原 claim、真实原 source thread/capture，才公布一个独立单次不透明工具 proof。模型/peer 无法从 ID 创建 scope，不回传原 scope token、截图、private step proof。错 epoch/session/request/revision 或过期/撤回/旧票、未授予、重复 action 直接拒并退旧pair。
- 原 source `run_pair_step` 仅该明确 fixture 使用，复用实际原 begin_linked、原 BoundScreen、原 `one_linked_click`、原 step 本机实际批准、原 DispatchReceipt/末 owner 及独立原 `capture_for_review`。不构造原旧独立 VisualModel。只回固定本机状态/独立新帧是否可用/真实软件 source context 是否正常清退，goalVerified 永为 false；未有语义独立核验，不能把模型 answer 变成已完成。Native unknown/回执 intent 均不重试，不动原 ledger。
- Stop/断开即时 latch source/pair；未知共享撤回只保原 exact task 标记，shutdown 不再自动调用。实际第一轮断连实验发现自身文字失败投影与原效果回执提交竞争（详见下），修为 **ask worker** 在自己 reset 已生效后、Host 锁外仅等 exact source worker 最多 2.5 秒；原 Stop/reset 不等待、不告知物理释放、不重试不确定写入。超时/其它写争用仍保未知。

## 真实软件证据 / 真正剩余项
实际云换实例，旧临时官方依赖图消失。已重新取精确公开 046a / 12a0，以及 B 官 alpha1 lock `b0a268d9f48ef2747982526c9f756a3ce0138a71`，lock SHA256 `4d0e6c73df9688cf3bf8e2216e75acf7ee6241064406822bedafe987dd5bae66`，125 tar 带 SRI、固定官方公共 npm registry。只在云私有目录尝试一次 `npm ci --ignore-scripts --no-audit --no-fund`，DNS EAI_AGAIN、exit1；未取得现官方 ToolsService graph，不重复或绕限制。当前云 AF_UNIX creation 明确 EPERM；未启动真的 Unix peer/官App。原 12a0 已有独立实际官 Tool + 原软件 source 6/6/33（不同候选），不能把其结果冒成当前活动 pair 的真实完整官 runtime。

```sh
env -i PATH="$PATH" HOME=/nonexistent python3 -B -m unittest -v \
  desktop.dsh_visual.test_official_active_pair \
  desktop.qa.test_native_official_companion_text \
  desktop.dsh_visual.test_linked_source_lifetime \
  desktop.dsh_visual.test_scope_lifetime_veto
```
最终 **30/30，16.093s，exit0、0 skip**，新10项及旧20项。真实原 Host/SQLite/Scope 与原 post-connect authenticated protocol loop；已明确 memory peer 的真 OS 身份/传输为替身，非已安装官方应用。

- same active LocalReply：用户私有 scope 尚未 grant 时查询 proof 空；真正 grant/原 claim/当前 frame 才有；工具提议后原 proof 单步另批准，合成 click1，原 SQLite `submitted,goal_verified=0`，真实原时钟/同目标新帧本机可用，软件 source 正常关闭；同 task/revision/session，没有新 task/模型。重复 request0、新 scope 不借旧权。
- 缺 Scope、错 epoch/requestId/session、布尔值伪 revision 均拒，未获 input/receipt；实际 caller cancel 在独立 step 待批时 0 input/0 receipt；未知模拟 delivery 仅1且 `unknown,goal_verified=0` 未重试。
- 断开在原第二 ready、已 reservation 后发生，最终测试 0 input、原 durable `not_sent,goal_verified=0`、原 source context 已知关闭。首轮旧候选7项6过1红、另定向5次3过2红，实际红均 input0、原 `intent,goal_verified=0`、source unknown，原保守不再发仍正确。补上述本机仅 ask worker 有界清退后本轮绿。没有将首红抹掉。
- 实际原 Stop 共享 revoke unknown，原 exact marker 持久至当前 Host 内；再 shutdown 只退本机旧源/peer、不第二次共享 revoke；不自动重复执行。

**预备独立复验命令**（不是真正 DSH App 安装/登录，依赖已核官 npm kit；用户机不由本线程执行）：

```sh
env -i PATH="$PATH" HOME=/nonexistent \
  KOUWEN_OFFICIAL_ALPHA_KIT="<已独立核真实公开锁依赖目录>" \
  python3 -B -m unittest -v desktop.dsh_visual.test_official_active_pair_tool.OfficialToolOnActivePair
```

新 `desktop/qa/official_visual_tool_fixture.mjs` / `test_official_active_pair_tool.py` 为独立合成实际 scoped ToolsService/AbortSignal 与现 carrier 的 memory + actual Unix 两个入口。Node 源 syntax 通过；由于上列资产/AF_UNIX实际限制，四项明确 **skip**（2 缺已锁官 runtime，2 缺 AF_UNIX）；尚未真正运行此工具脚本/生产官 Agent 或官包。不得用此候选替代真实验收。它们默认不加载、不打包、不启网络或设备，只有固定 fake secret 与虚构窗口。下一步先在明确批准的隔离软件环境实测这四项及独立复核，再考虑**正式同一官方会话的专属工具权限/实际 provider 与设备**（P7 当前零工具/真实原始数据范围不自动升级）。Linux 真实目标/时钟/输入仍未验，未达看→操作→核验或 R7。
