# 官方原会话自然语言记忆：受控软件接缝（2026-12-26）

独立于默认 P7、同一原本机 SQLite 权威。父候选
`bd61d263a6a7fec916131d322790520e482851ae`（真实官人用命令），
保原 Assistant/SQLite、原明确保存/更正/忘记及 CAS，不建第二记忆库，
不自动提取/注入。命令包独立 preview.2，旧 P7 包与原工作台未改。

## 实际证据
- 真实官 alpha.1 的公开 npm 完整锁、Node 24.24.0；从原已冻
  `b0a268d9f48ef2747982526c9f756a3ce0138a71` 的
  `packages/dsh-companion-bridge/experiments/official-voice-revision/package-lock.json`
  (Git blob `5602847a87977fe849e313694046ecb8eef506cf`,
  SHA256 `4d0e6c73df9688cf3bf8e2216e75acf7ee6241064406822bedafe987dd5bae66`)。
  原锁 125 项含 24 可选，实际 `npm ci --ignore-scripts --omit=optional --no-audit --no-fund --fetch-retries=0` 装 101 项；
  不执行官方 Desktop 或任何真实服务。
- 实际官 AgentLoop testkit 创建 3 个真实 Agent（非 GUI，SessionStore fixture
  只在内存）；实际官方 SessionController.prompt、原 Agent-scoped
  工具注册、真实 ToolRunContext、实际持久事件与 deriveMessages；
  35 个虚构模型流、18 个实际 tool/result、11 次固定本机原 SQLite helper。
  “请记住…/你还记得…吗/请把第N条记忆改成…/请忘记第N条记忆”
  实际模型选择工具，下一真实官模型流取到原工具结果。两个独立官根
  同库查找、单条匹配、更正、忘记均证；无额外事实返回。模型仅为
  in-process 合成 adapter，无真实 API/设备/用户资料。模型请求不是外部网络。
- 真实官方非 owner source、无当前票、无本次读取范围、模型操作不符、
  同步重复、旧 RPC accepted 幂等回执、原 SQLite 跨会话/过期 CAS、撤回
  后真实工具执行均不得产生额外成功操作。普通第三 Agent 不见工具，
  关闭选定 Agent 只撤自己的注册。真实 owner transport 尚未证。
- 原命令插件采用 protected `DSH_KOUWEN_MEMORY_REPO`、
  `DSH_KOUWEN_MEMORY_PROFILE`、`DSH_KOUWEN_MEMORY_IDENTITY=dev:ino`；
  无旧变量回退、旧 inode 拒。原官方 CommandInvocation 不含 Remote
  principal；实际无 owner connector 时不注册，未授权真实官命令拒。
  原 10 明确命令/3 虚构 Session/2 生命周期仍实际通过，Node 2/2。
- 首次运行红：Node strip-only 不支持官 controller 源码 constructor
  参数属性；用原生 `--experimental-transform-types`。第二次真实
  tool/result 已实际保存，但断言误将官 role=tool 认为 content.type=tool-result，
  因此红；改断言读取该次官方实际 tool message，无修改官方实际执行器。

## 复现

在独立目录只取上述锁所在的 package.json 与 package-lock.json，
按精确锁执行 npm ci（忽略脚本、可选包）。把当前
`packages/dsh-memory-commands/test/official-natural-model-fixture.mjs`
复制到该目录；把实际所装
`node_modules/@deepseek-ai/dsh-api-session-controller/src`
原样复制到同目录的 `controller-src`。运行：

```sh
node --experimental-transform-types /absolute/fixture/official-natural-model-fixture.mjs /absolute/checkout
```

该脚本自建虚构临时 SQLite；网络、DNS、UDP、非固定本机 Python 子进程
由 fixture 守卫拒（不是额外 OS 隔离声明），结果只输出固定聚合。
原命令 fixture 按独立小包锁复现，实际官 CommandRuntime 不冒 Remote。

## 接入/尚未完成

新 `attachNaturalMemoryIngress` 已是实际软件 fixture 使用的同官
Controller 入口，而非模型授权替身。原权威 Host 的已接受完整文字/语音
可以在明示同档案、同原 owner、同官 Agent/Session、请求/文字、provider、
截止及读取范围，且原实时权限验证回调仍真的情况下调用；先真实
Controller.prompt，再核同一实际新 durable insertion 与接受回执，实际
step 与真 tool context 内仅一次本机操作。接受不等于执行或回复。命令
插件同一 access 可复用，额外提示/工作台/数据库不需要。以
`kouwenMemoryOwner` 内部受信服务作为命令启用门；该服务不是新的公开
RPC 或认证权威，正式 carrier 尚未接入。

已验是受控真实软件接口及受信 fixture owner；未验真实官 App
安装/同 owner Remote/pair、真实用户已有档案与权限、实际 provider
选择及最终请求 fence。原 P7 一次无工具/单模型的默认不得直接放宽；
独立记忆授权需要改用实际同官入口及明确可控的模型后续回合。
若真实检索被授权送该 provider，匹配事实及答案进入官模型和会话历史；
不能声称以后不会随历史再次进入模型。真实接入前应核对官方 owner 分享/
历史与换模型授权，删除原记忆不等于删除已显示的历史；没有自动读取
全库或另行授权。真实 App/USB/麦/画面/外部 API 未运行。
