# 官方 DSH 单一记忆入口：明确命令与自然语言接缝

独立基线 `731e3c1aaf72a83386b02da84aac4be4e2a36b80` / tree
`8f93b8e5776b096270b6b8c84200e4e437ae22b4`。不变更 CORE/TASKS、原
P7 包/空工具权限、原官工作台或其他模式。当前正式 P7 Native 使用临时
Assistant 档；本片不迁移它、不设新档、也不把旧临时对话冒作持久记忆。
明确选择原已存在 `Assistant` 档 `state.sqlite3`（原正常
`desktop.host --profile` 已有权威库），以后独立官会话/应用重开访问
同一原库；无显式选定就不注册、不扫描默认 HOME。实际用户个人档案
未读取，选择已有持久路径、官实际安装与 owner peer 接入仍待联合验收。

## 现成官入口与实物软件证据

官 [alpha.1 source e018ed8](https://github.com/deepseek-ai/deepseek-harness/tree/e018ed8b99eca2bef24dcd5299146e4e9ab002c4)
(`d99b502107c5b37d00a5a13d5e9b4f49490a444e`) 的
[CommandRuntime](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/interaction/commands/src/index.ts)
与[官方说明](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/interaction/commands/README.zh.md) 是交互式
官方 UI 面向人的斜杠命令，`recordInput:false` 省略原始输入，运行及
结算为本机 `command/run` / `command/done` log-only，**不会形成模型
消息**。但 `command/done.text` 仍是官本机历史：仅明确「查找并显示」
且唯一命中、或明确指定编号时返回至多一条实际事实（最多400字）。
用户已经同意此方式在本机日志内明确显示；界面提醒：忘记本机记忆不等于
删除旧官会话显示；日后共享该会话按官方策略处理。原长期完全删除/导出/
锁定及派生历史仍待后续验收。普通查找只给数量/编号，写/更正/忘记只给
固定实际收据，不复制正文。不能称此为短暂 popup 或真实模型调用。

独立 [插件源码和用户指令](../../packages/dsh-memory-commands/README.md) 只
用一个明确 `/memory`，固定只启动原 Python helper，严格指定现存绝对
普通档/owner/文件身份、SQLite mode=rw 不创建、读只 mode=ro、所有写
调用原 `Assistant.handle`、原明确记录元数据/去重/清 recent/epoch 及
`_confirmed_memory_list` CAS。原编号 view 在同 exact Agent、Session
RAM 内短时一次消费，不跨会话/重启恢复旧票；未确认中止不自动重试。
没有其他数据表、模型、自动注入、临时 FTS 或副记忆库。新 helper
并不是对恶意同 UID 代码的 OS sandbox；真实 owner/profile/peer 核对
必须随实际插件配置验收。原 P7 上游双槽及 alpha.2 配对继续关闭。

- 11 个实际公开官小包准确固定 npm 版本、SRI 和入口 SHA256，见
  [fixture lock](../../packages/dsh-memory-commands/test/official-alpha1-lock.json)。
  初次并发 metadata URLError；一次较小并发恢复成功，所有实际 tar
  逐 registry SRI 校验、仅提取所需模块，无 package install/script。
  发行包主入口 dsh-commands SHA256 a2dac35e…，Cordis 4.2.2-alpha.3
  e1c06fb6…；真实初始化官方 CommandRuntime 服务成功。不是运行 AppImage。
- 原明确记忆/更正/来源/epoch/list-review 与新测试实际 32/32（0.281s）。
  新私有子进程+虚构原档测试 2/2（1.602s）。首 Node 1 红仅提示文字未写
  “历史”，补准确本机历史提示后无改断言。
- `official-command-fixture.mjs` 实际官 Context + CommandRuntime,
  10 次真实 `commands.execute`，三个合成 Session、两次独立插件/进程
  生命周期、同一虚构原档。明确保存→另一 Session 找到/明确显示→旧票
  不可跨 Session 或复用→更正→重开从同库查到新值→忘记→原 Assistant
  证明确切记录已无，未造模型消息；实际 log 检查只明确显示携带事实，
  输入不记、写和普通查询不携带正文。原库身份替换/新档不创建等拒例均通过。
  真实官 App/Client UI/Remote peer 未启，不冒充真实运行的官会话。 原五个候选文件仅做本地确定性 npm-style tar，7555 bytes、SHA256 9da6cc02a36fa83df3922f7c42ef0bee5b25491a2c35c3c5bd3e11e196886c16；没有安装/发布。

## 下一条：自然语言与真实官方模型 tool

真实官 [SessionController.prompt](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/api/session-controller/src/index.ts#L301-L325)
从实际 `ctx.invocation` 取 `principalOf`，给本人/受信内部调用或非
owner 分别记录 source（user/retry、rpcId、可选 principal）。缺省
principal 本身**不是**远程 owner 的完整证明（受信内部调用也是缺省），
旧历史 `user/message` 更不是当前许可。正式路径应先取得实际由本机
已授权官 owner Peer、exact profile/session/Agent 接收的原输入凭证，
与实际 `commands.prompt` 的入队确认/已接受唯一 rpcId + message id 关联；
拒 share 非 owner、常驻历史、重插或复制的旧 input、子 Agent、PTC 与外部
工具自动合成的内容。原 P7 单句现明示不含模型工具，不能直接放开。

官 [Agent pre-step](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/core/agent-loop/src/agent.ts#L291-L316)
实际先捕获 `ToolStep` 再发 `agent/pre-step`，该事件的 claimed messages/
turn/step/signal/model selection 是当前性观察点而非直接注册时机。
[ToolsService](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/core/tools/src/index.ts)、
[ToolStep](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/core/tools/src/step.ts)、
[ToolRunContext](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/core/tools/src/contracts.ts#L252-L376)
提供真 Agent、注册定义快照、父调用、signal 和 scope。应在已明确可用
的独立正式 Agent/preset 预注册单一 memory tool，当前本人明确输入
才生成一次性内存授权，tool 回调复核 exact Agent/declared ToolStep/
实际 turn-step lifecycle/无嵌套/当前 signal 与拥有者。先用真实官
工具/模型流软件 fixture 而非假模型参数证明拒旧、撤回、跨会话/篡改。
现有 helper 提供同一权威的结构化 `remember/find/show/correct/forget`；
未来工具只取用户本次明确请求的相关最少一条，检索/返回正文须原
本次明确模型接收范围（会写官 tool/result / 模型上下文本身），不自动
附带全部资料。模糊查找或更正对象不猜，不另造事实、持久数据库、
Agent、背景服务或默认授权。未来真实语音/文字 Host 只把其实际本人
接纳/撤回凭证传给这条统一工具，不重新发消息或模拟 Session。

如需官瞬态查看，真实 [CommandUi](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/client/ui-commands/src/client/contract.ts)
已有同 Session 的 popupSelect 装饰；需真实 owner-only Typert Remote
和生命周期权限证据，把当前显式查到的少量事实在原工作台 popup 短暂
展示而非 command/done 日志，不能凭手写 UI 替身冒接入。自然语言模型
与此瞬态查看仍不是本次正式已验功能。
