# 叩问记忆 · 官方 DSH 明确命令（独立候选）

普通模式的第一条官方入口，不是新 Agent、记忆库、工作台或模型工具。
仅面向 Linux 官方 Desktop alpha.1；由用户明确选择已存在的原叩问私有
`state.sqlite3` 和可信项目源码根，插件不扫描目录、不自动创建档案、
不导入官对话、不读取 Key、不存配置或开外部服务。原 P7 的临时档和默认
权限/模型工具注册不变。本候选未在实际官 App 安装或运行。

## 用户使用方式

在官方同一工作台的当前会话输入同一个原生命令：

| 明确操作 | 示例 |
| --- | --- |
| 保存 | `/memory 记住：项目代号是星桥` |
| 下次会话查找 | `/memory 查找：星桥` |
| 明确显示单条 | `/memory 查找并显示：星桥` 或 `/memory 显示第1条` |
| 更正已核对编号 | `/memory 把第1条记忆改成：项目代号是云桥` |
| 忘记已核对编号 | `/memory 忘记第1条` |

先查找核对编号，再明确更正或忘记；原列表 CAS 绑定同一当前 Agent、
Session、精确列表及短时有效性，不能消费其他会话/重新绑定的票。
重复事实、未知来源和 stale 使用原 Assistant 实际语义。查询默认只返回
匹配编号和数量，不返全部正文；明确显示、唯一匹配才返回最多一条原
事实（旧 preview.4 最多400字；preview.5 改为实际本机有界传输帧），多个命中先缩窄关键词或点明编号。

这些是官方人用指令，`recordInput: false`，不是模型消息。
**明确显示正文会留在官当前本机命令历史**；如果以后共享会话，历史
按官方权限策略可见。删除原记忆与最近相关本地对话不等于删除此前
官工作台的历史显示，历史清理由用户用官方应用办理，不自动清理。
保存/更正/忘记/不显示正文的查找，只返回固定收据、编号或数量。
无自动提取、自动记忆、无条件上下文注入；未承诺彻底删除所有独立对话历史。

## 可控准备及验收

真正使用之前，仍需明确批准并核对实际原官插件载入、同 owner/profile、
原本机存储身份、真实客户端命令和退出行为。只在已选原官 owner app 的
受信本地启动配置中明确提供 `DSH_KOUWEN_MEMORY_REPO`（可信完成审查的本项目
源码绝对根）与 `DSH_KOUWEN_MEMORY_PROFILE`（**已存在** 的原 `state.sqlite3`
绝对路径），及 `DSH_KOUWEN_MEMORY_IDENTITY`（用户选择时确认的十进制 dev:ino）。
当且仅当原可信 owner connector 提供同档案 current 准入及该次命令一次性
授权，才注册/受理命令；官原 CommandInvocation 不传 Remote principal，
不能把 source:user 或路径当作用户授权。无配置或 connector 不注册命令，不读取任何默认 HOME、官 session 或 Key；
不能于是默认把 P7 暂存记忆当长期档案，也没有自动迁移。
Python 本机私有 stdin/stdout 单次使用原 Assistant 的同 SQLite、原
清理/epoch/CAS，检测旧路径身份后拒，不按名称换档，不收模型给的文件路径；
实际产品持久路径、官方 owner peer / 共享策略验收仍待验证。未知结果
提示核对，不自动重试或改走其他数据库。

开发（仅虚构数据）：

```sh
python3 -B -m unittest desktop.assistant.test_official_memory
node --test packages/dsh-memory-commands/test/memory.test.mjs
node packages/dsh-memory-commands/test/official-command-fixture.mjs /absolute/verified/node_modules
```

第三条调用真实公开 alpha.1 Cordis 和 CommandRuntime。11 个小包的固定
版本、原 npm tar SRI/大小和主 JS 哈希见 `test/official-alpha1-lock.json`。
按其精确 npm tar 取源，验证 SRI/长度，拒绝绝对路径、逃逸、链接或非规律成员，
仅提取 package.json/lib JS 与 JSON 到独立 `node_modules`；不执行 install
脚本、不装真实官 App。fixture 再验每个模块身份/主 JS；使用 synthetic
Agent/Session、原真实 SQLite，不冒 native GUI 或实际 Remote owner 证据。

同原官方 Agent 的自然语言接缝 `natural-tool.mjs` 已以真实官方 alpha.1
AgentLoop、SessionController、工具执行器和虚构模型流验证。它不由命令
插件自动加载；原 Host/官方 owner 入口需明确提供同一个已选档案、
exact 当前 Agent/Session/完整请求、当次 provider/读取授权及原接收回执。
真实检索只取明确命中的单条事实；该事实会进入当前模型和官会话历史，
真实服务接入前必须核实这项范围及后续历史/模型切换策略。没有登记全局
模型工具，也没有修改 P7 空工具限制；正式真人自然语言接入仍未验。
精确复现和剩余接线见 `docs/experiments/PREP-OFFICIAL-NATURAL-MEMORY-20261226.md`。

首次同程序私有配对验收（独立 preview.3）另有 `owner-connector.mjs`/
`owner-memory-socket.mjs`：复用已验证的官方 Loader 根 moduleNamespace，
只在原已完成同官 Session/Agent、真实 owner citation、用户选定档案及新
domain-separated 签名明确记忆请求成立时，明确自然句映射为实际原官
`/memory` native command。一次真正新保存→一次只查该新事实，
其他旧记录/碰撞在官 command/done 记录前拒。此本机记忆回执 M0，
绝不当作原 P7 一次模型回答。实际软件已证，真实原配对 Unix/GUI 和
程序安装仍未验；已加载的插件不自动开启该入口。

### 正常使用候选 preview.4（官方 alpha.2 专用）
原测试 preview.3 保留回退。正常原本人配对入口可用
classifyNormalMemory(text) 判断明确记忆请求，在实际当前官 Agent/
Session 通过 createNormalMemoryOwnerConnector 的原签名验票/current
回调受理，无须等待前一次文字/语音回答或按固定顺序。比如“我喜欢暖铜，
记住”“你还记得我喜欢什么颜色吗？”“把关于暖铜的记忆改成：我喜欢暖金”
和“忘记我喜欢暖金”可直接同原官 native command 处理。匹配多条时
不显示其他正文、不变更，普通“查找：天气”不截走，单问“记住了吗？”
不写。原 CAS 和同一用户明确选定档案不变；同程序不限固定试验次数、
顺序或批次时间，实际请求仍由原 owner/current/AbortSignal 撤回。
直接本机命令回执 M0，不冒官模型回复；自然模型工具仅在另经明确当前
provider 检索授权时接入，不默认开启。原普通模型/推理/工具保持原配置。
正式 alpha.2 实物前置锁、复现实证与未验见独立专业档。

### 正常容量修订 preview.5（官方 alpha.2）

同一个原叩问 SQLite notes/来源/更正/forget/CAS，不再以 64 条或
400 字拒绝保存。原本机传输使用明确有界的 UTF-8 JSON 帧，超出帧容量
的请求明确拒绝，不截断存写。只查找实际匹配，多个匹配只返回最少的
编号/计数；明确选择一条后可读回完整正文（已存在的超大旧条目仅在
超过传输容量时明确显示预览）。来源页旧 400 字是原显式预览而非存储
上限。原本机列表支持「查看记忆第2页」等分页，不把全部记忆注入模型。
没有新增数据库、自动历史上传或权限。
