# 原官同会话私有记忆接缝（独立软件验收）

父 `90785ff4afc9f1954b1c37553c0b3e5c31ec5004`，原独立命令/真实
自然模型接缝已证。这次不改原 P7 源/一轮预算，以官方既有 Loader 根
moduleNamespace 的显式内部入口复用独立 preview.3 包。

## 真实核对
官方 alpha.1 Gateway 源 `packages/api/gateway/src/index.ts` L780–839
仅 receiving method 绑定 `receiverContext.extend({invocation})`；
CommandRuntime `packages/interaction/commands/src/index.ts` L361–424
处理器没有 Remote principal，command/run 固定 source:user。官方
`remoteAccess.registerPolicy` 每非 owner kind 一个业务策略、owner bypass；
不全局覆盖官 Remote、也不把 source:user 当 owner。

原已核私有配对带 actual prior Session/Agent owner citation；新的
`kouwen-memory-local-v1` HMAC 域包含新 nonce/截止/task/rev/request/
官 session/完整用户语句 hash/已选档案 dev:ino，旧 P7 1M 签名不等于
新记忆许可。确认同一真实官方 Agent 当前/idle，受信原 carrier 额外
验证 exact citation 与新请求，一次明确自然命令通过官 scope child
plugin 和 native CommandRuntime，实际 command/run/done 同 ID。只许可
一次真正新保存、一次查询该新事实；旧或多匹配在官 native 结果记录前
不显示；未知不可重试。原模型计数 M0，单独本机命令回执，不冒 P7
模型回复。用户已见/实际真实 App 状态不得由此推断。

## 实际软件
与前一档相同已锁官方 alpha.1 npm/Node，原 SessionController + 实际
AgentLoop，先给两个真实独立 Agent 合成各一个实际普通模型终态，
验证原 P7 signedGrant/goal，随后实际同 Agent native CommandRuntime
4 个本机回执/4 个原 SQLite 操作，记忆模型调用 0。真实同一已选档案：
首根实际新保存/找回这条新事实，第二根真实新保存后故意匹配同库
旧事实关键词，实际官 command/done 中没有旧正文且明确拒绝显示。
错 owner/citation/身份/篡改 Goal/旧 P7 签名/重放拒，ready HMAC、
一次非覆盖 publication 及 ready/goal/receipt 精确签名字段验证。
初次实际红：官方 Agent Context 无 commands inject，确切在注册前
失败且 SQLite 0；改用原 Agent scoped child Cordis plugin 明确
`inject:['commands']`，实际成功。原独立 Node2/2 回归通过。

复现采用前档锁的独立 runtime、原样 `controller-src`；把
`packages/dsh-memory-commands/test/official-local-memory-owner-fixture.mjs`
复制至该 runtime，运行
`node --experimental-transform-types /absolute/runtime/official-local-memory-owner-fixture.mjs /absolute/checkout`。
全程虚构；外部网络/非固定原本机 SQLite helper 的子进程拒绝；
合成传输验证真实协议形状而非物理 Unix。一次云 AF_UNIX 能力检查实际
在 socket() 前置拒 PermissionError/EPERM；不绕、不重复、未验真实 peer。

## 集成边界
已有原 joint carrier 先核真实 signed old completion 和 current
scope，再以同原 paired secret + selectedMemoryConfig() 创建
`createLocalMemoryOwnerConnector`。选定的 same user/profile 必须来自
protected launcher 三项参数及 exact 原 inode；没有显式配置不启用。
`currentOwner(citation,bound,phase)` 必须由原可信 carrier 证明 same
exact official Agent/Session、owner current、新请求一致、旧完成事实，
允许的后续事件仅当前已授权 native command 生命周期；不以路径、RPC
accepted 或旧 user 日志当身份证。Ready 私有原目录 0600 签名记录；
新 grant 只签 hash/身份，不含事实；Unix 由原 Python owned listener
物理 peer 核验，双向签名 ready/goal/receipt，不开公网接口。
`completed` 后 connector.status() 由 remember→find→spent；
`unknown/rejected` 不伪成功、不自动重试、不假装 M1。
独立包未装真实 App/配对，真实物理监听/发声/用户档案/API 为零。

原自然云端记忆工具的真实 provider 检索授权及后续历史仍待独立核实；
此首次真人准备的自然本机明确记住/找回可无需模型/无额外外发。

实际 receipt 与物理 peer 断开为不同事实；Node owned socket 的 close/error
贯通整个 native command 的取消信号，不只 JSONL read。真实软件
两项事件生命周期测试：close/error 即时撤当前授权，已完成旧 socket
退役不影响继任。这是 owned socket 事件替身，不冒真实 AF_UNIX；
仍保持未知不可重试。

自然语句映射另有真实旧反例：未经标注的“记住了吗？”旧映射为明确
保存命令；原 Assistant 本来会澄清不保存。保持原无冒号疑问/空内容
不授权写、明确标注的问句仍可保存；定向语法与原官软件回归通过。
