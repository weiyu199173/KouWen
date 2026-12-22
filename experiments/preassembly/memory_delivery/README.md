# B5/B6 离线预拼接：从同一委托回执到可纠正的只读简报

**当前增量交接：** [第二次预拼：单库 SQLite 事务、结果失效与平台交付清点](ROUND-02.md)。分支保留原实验提交历史；最新对照主线 `6d421c2`，正式断点已是 1.7，不以本实验计算验收。

**以下为第一次预拼的冻结记录。** 基线 `59171e67ee520556d9580c814b2a7ec160fe3738`，独立实验分支。这里不是新程序、需求文件或第二份路线图。正式主线断点仍是 TASKS 1.6。本目录不接产品入口、不运行模型、不读用户档案、不安装或发布，不改变任何阶段的状态。

## 这块现在能做什么

同一个项目、任务、修订、轮次和步骤的一条**本机动作回执**，可以经过一条纯逻辑链，生成原小黑洞认识的只读状态。用户明确保存时只记出处，明确更正时另附一句用户原意。比如本机曾经提交了输入，用户补充“甲项目需复查”，气泡仍说明“提交不代表应用完成”，不会把补充改写成效果证据。用户忘掉后旧缓存不能放回来，操作的防重投记录也不会被解锁。只在合成档案完成了下列验证，不是用户现在已获得该功能。

| 拼好的接头 | 实际复用什么 | 交主线时仍需做什么 |
|---|---|---|
| 宿主回执 → 带范围的来源 | 直接复用 `desktop/assistant/visual_effects.py` 的 `receipts` 元组与 `describe` 文案，虚构 SQLite 也用原 `setup`。宿主提供已核实的档案/项目、当前委托与修订；按 run/serial/step 精确对上，拒绝歧义、错项目、旧修订及未知枚举。 | 从 `desktop/assistant/visual_progress.py` 的既有归属检查和事务取得连接与范围，绝不能信任插件报来的档案、项目或“已核实”。此接口仅覆盖显式关联的单条视觉回执，不证明完整委托、人格或任意工具效果。 |
| 来源 → 宿主唯一记忆行 | `review_token` 在同一来源上栅栏用户预览。保存只留下链接；用户更正不会改动原始回执。`commit_user_edit` 以宿主传入的事务端口 `memory_for / view_for / compare_and_swap` 申请一次修订；并发、过期或失败不能重试为授权。没有文件、网络、数据库连接或自带存储。 | 实现真实用户操作来源、锁与授权、同一档案事务及替换检测，复用 session.py 的私有档案。表结构、上限、处理事务冲突/回滚、受控迁移与跨重启还未接。传入 HostSlice 等类型值不是身份凭证。 |
| 忘记 → 缓存失效 | 篡改/过期版本不能覆盖；忘记允许用户删除已经失去原始回执或换掉活跃委托的自己那条记忆。保留最小退役标识（无正文），不修改 `visual_input_hold`。恢复或缓存**只可**与活跃权威记录完全一致；权威缺失时不导入。 | 旧上下文/派生索引撤销、全备份删除策略及新机可信删除水位仍需自研。不承诺擦除物理介质或第三方已收到的数据。退役标识也属于用户数据，不应发送给模型、暴露到 UI 或无期限留存。 |
| 记忆 → 原气泡 | `pet_query` 的 `replySource=visual_progress, taskId=null, receiptCurrent=false` 对应 `desktop/pet/web/pet.js::readOnlyQuery`。只有宿主选择空闲只读显示槽才返回。`phase=done` 只表示查询返回，不是任务成功；无读回就不显示私人补充或伪造指定任务的结果。 | `desktop/host.py` 和 `desktop/pet/web/bridge.js` 的既有协调层以后再接；不得覆盖前台授权/停止，重读事实和当前槽后才呈现。没有改角色、动效、界面、权限或人格。 |

**使用约束：** `plan_user_edit` 的输出仅是待提交值。`pet_query` / `cache_current` 的权威行须每次从宿主已授权的活动快照读取；不能拿旧对象充当权威。如果首次导入只有未经验证的老备份，本块宁可不给结果。演示中不会把显式记忆复制进 DSH 日志，也不会把日志重播当用户重新授权。

## B6：离线看清还少哪些交付材料

`delivery_contract.py` 只读本仓库三个已跟踪的工程文件（xk-agent/package.json、package-lock.json、desktop/native/requirements.txt）。核对两个直接 DSH 依赖在声明、根锁条目与包条目的一致性，以及 SRI 的格式；按 Windows/macOS 分别列出原生外壳的工程版声明。**不访问注册表、网络、凭据或已安装软件，不读取打包文件，更不会签名。** 这里列出的是一致的声明，不是已安装/已验真的依赖。所有结果均保留 releaseApproved=false。

在该基线，两个 SDK/CLI 直接依赖均为 0.3.0-rc.4，锁文件各处一致；Windows PySide6、macOS pyobjc-framework-WebKit 是**范围**，不能当成分发用逐平台锁。之后先在独立 staging 清点 Python/Node/Qt 或 WebKit/helper/原资产/可选模型和许可，再做 Windows DLL/macOS 动态库检查、平台签名与离线目标验证、数据迁移断电/恢复、干净系统安装/便携启动，最后才按原 R7 逐平台实测。密钥留在系统凭据库，旧 Go+llama 工程便携包不是旗舰安装包。可选模型权重及投影文件需逐版本核许可，不是所有人须下载的运行条件。

## 上游来源与复用范围

本次实际引入的运行时代码只有**本仓库**已有视觉动作描述器；新合同、测试与清单检查均为本仓库原创、无新增依赖。下列为已锁定的设计/后续工具来源，**未复制、安装或接入其实现**。

- [DSH 社区的来源与歧义状态](https://github.com/AskTheWay/dsh-auto-memory/blob/5e2e39a891c513d8b9511438b6e854f805ec80b8/src/source-context.ts)（MIT），对照有来源/缺失/错范围/歧义；[退役账本](https://github.com/drscrewdriver/dsh-prime-memory/blob/85345f8ee53c17d9b4617fd52b806b73b1727783/src/store/retire-journal.ts)（MIT），对照重建后不要复活遗忘；不照搬持久原文日志或并列数据库。
- [DSH 宠物事件归一化](https://github.com/MerZlin/dsh-pet-indesktop/blob/34d810b1eadd98d00e7cb9b3b51428a45b5bf03e/pet/agent_event_normalizer.py)（代码 MIT），仅参照生命周期与工具事件应分开；本次不用外部 UI、角色、图片或安装器。
- [DSH 官方相邻版本迁移链](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/session/session-format/src/chain.ts)（MIT）只适用 DSH Session，不能代替叩问档案迁移。可用 [sqlite-utils 的离线迁移演练](https://github.com/simonw/sqlite-utils/blob/ede1f8ff4d8b0c3de3559bebe92ee57c2d2bc564/sqlite_utils/migrations.py)（Apache-2.0）作后续副本上的对照。
- [pypa/installer 的 wheel RECORD](https://github.com/pypa/installer/blob/d8b9c446604811a3e3e3b2eec6d0223f51cd867a/src/installer/records.py)（MIT）、[delvewheel 的 DLL 检查](https://github.com/adang1345/delvewheel/blob/04d8541f6e656a8dfbfe6f4dedf29fdce904ef60/delvewheel/_dll_utils.py)（MIT）、[delocate 的 macOS 依赖分析](https://github.com/matthew-brett/delocate/blob/9aeae5734ea038a0147c0f0d34b917db6fce2a53/delocate/libsana.py)（BSD-2-Clause），仅后续 staging 工具候选。清单不是签名，不自动修补、打包、重签或更新用户机器。

## 复现、限制与交接

在项目根、无需下载：
```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s experiments/preassembly/memory_delivery -v
PYTHONDONTWRITEBYTECODE=1 python3 experiments/preassembly/memory_delivery/delivery_contract.py
node --test --test-name-pattern='a saved or missing previous result|query presentation cannot replace' desktop/pet/tests/test_review_text_feedback.cjs
```

隔离 Linux、标准库 Python 3.12 / Node 24：17 个新合成用例通过，另 2 个**原有**伪 DOM 气泡合同用例通过。前者未登录任何模型；后者使用原 pet.js/bridge.js 和测试替身，未在真实窗口端到端联调新模块。未验证生产 SQLite 写入、真实并发/崩溃恢复、跨设备遗忘、数据导入、升级、签名、打包或真实桌宠；不增加任何 TASKS/R7 完成项。

**下一交接：** 主线完成 1.6–1.8 的准入后，可先独立审查同库事务端口与原生显示槽，使用合成档案做竞争复现和失效传播，再决定是否接入 5.2/5.4/5.5/5.7；发布分支可单独取 7.1 清单诊断。回滚只需撤回本实验提交，不涉及数据、主线或对外效果。
