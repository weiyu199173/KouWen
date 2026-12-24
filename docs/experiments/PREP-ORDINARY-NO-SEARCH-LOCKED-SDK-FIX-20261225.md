# 真实普通云端长语段之后的 DSH 无工具准入红转绿（2026-12-25）

## 真人实际确认的事实

本次真实长档代码 `498174d9603a1eb7de273336dcd73fc8de19df0b`，同树
`2d482ce87427bd90835db35b084aeefd225e83dd`；本轮另明确许可下的真实源已完整
自动收尾：两个官方 ASR HTTP200/validated2、304帧/逐次计量11秒、raw POST2、
complete handed/Host accepted1，DSH 本地 bound1/claimed/admitted/finished；
Host failed1/replies0，DSH Messages0/validated0/Search0、wire null。
所有源/worker退出已知；原音/原话/Key不读取、不留档，屏幕和电脑输入为0。
实际用户反馈未取得答案。该事实保留为失败，修复候选不能事后改写它。

现有端到端假语音测试替换了 DshGateway._exchange。过去实际锁SDK的创作直答
测试虽然模型没选择工具，但其 SDK profile 声明了 web_search。因此之前没有
实际证明真实 no-search profile 的原 SDK 进入私有 HTTP relay。真实失败摘要
wire null 只意为没有注册 relay turn，最初不能推断是网络、ASR 或模型。

## 锁版原始失败实际复现与根因

主控在自己的已授权工作环境、原有 Node 24.22.3 与
`@deepseek-ai/dsh` / `@deepseek-ai/dsh-sdk-client` 0.3.0-rc.4 锁版依赖，
执行新只读内容无关的独立 `desktop/qa/probe_ordinary_locked_dsh.py`。
旧 probe 提交 `634efccb3ed3465e7af9ccaee17d0025e15fe9be`、
树 `4306800f1d16a63359b7b21f2e815c0ef850b083`，
脚本 blob `04e17cca361436e7cc99c5d9cb2a6b674099a4fd`；production 为
原长档 exact。脚本 synthetic 固定目标，分别一次 noSearch false 与旧
searchAllowed true（替身模型都直答、不实际调用 Search）。真实原 DshGateway/
原 pet.ts/agent.ts/实际锁SDK，不 mock _exchange。Python official HTTPS factory
在构造任何 capability 前强制改到自有数字127证书TLS；Python connect/DNS
拒非127，原 Node 私有 endpoint loopback guard 保持。不是 OS 沙箱保证。
临时目录仅观测自身原 admission 插件三固定计数及本地HTTP计数/原stage；
不碰任何用户日志、语音、实际密钥、旧任务、真实API或设备。

主控真实锁SDK旧结果：
- noSearch=false：reply=false/category=value_unconfirmed，2049ms，
  handoff/sdk_received/model_step，localAdmission streams0/tools0/denied1，
  local POST/request/context/turn/officialFactory/model 全0，wire null，bound1，
  原 SDK 已进模型步骤但准入拒绝，未到官方或本地模型接收者。
- searchAllowed=true：reply通过，2575ms，到text_formed；localAdmission
  streams1/tools0/denied0，local POST1/context1/turn1/model1/validated1，
  completed_text1/Search0。两组 group known、外站0。

主控实际只读锁包 `@deepseek-ai/dsh-agent-loop/src/agent.ts` 第651行
`...tools.length > 0 ? { tools } : {},`、721行
`...header.tools !== undefined ? { tools: header.tools } : {},`：
空工具集合确实有意省略 tools 字段。我们的原 global llm/stream hook
无条件要求 Array.isArray(req.tools)，因此准确拒掉本次合法无工具模型流。
不需改 ASR、Host、模型或放开工具权限。

## 仅一个生产文件的修复与实际验证

精确独立修提交 `e1b7db7821b5202cc15749e59001102338cffa11`，
树 `8c9f528c578e7a0eb12efe769897d97fb12116b2`，父为原 probe。
唯一生产 `packages/xk-agent/public-search-admission.mjs` blob
`16cd94ece10943fa58eb4c0fe68dd18e4aef57b0`；新独立纯Node测试
`public-search-admission.test.mjs` blob `89f3f9a2b93cc0d626c8ab0d700c72ae1f67ddc0`。

仅在明确 searchAllowed=false 的原 profile：允许真正不存在 tools 属性
且值为 undefined 或 own 空数组；own undefined、null、object、继承属性、
非空数组、web_search、未知工具均拒；仅允许文字块，任何 tool-call、
tool-addition、tool-removal、未知块/图像拒。原Search true的 Array/唯一
web_search条件完全等价；旧 required root/provider/model/1024/off/current/
payload/次数、pre-execute tool gate、Node和Python wire guard、目标/凭据、
费用和撤回均未放宽。原 Python _model_body 早已核 tools 缺失或[]，以固定
[] 重建无工具真实请求。没有改原SDK锁包。没有自动重试。

云纯 Node 30/30，323.982ms，实际原 hook 测空字段/显式空、继承、异常形状、
工具块/未知块、真实 pre-execute 拒、原 Search 模式、计数、root/model/
abort/额度和文本形状；云的原SDK资产不存在，未下载重装，只证 probe 锁资产
缺失时退出且0真实请求。

主控在同一实际已备锁SDK环境重新对精确最终修执行原 probe **2/2 exit0**：
- noSearch false：reply=true，1922ms，handoff/sdk_received/model_step/text_formed，
  localAdmission streams1/tools0/denied0，localPost1/ctxAccepted1/turn1，
  M1/validated1/completed_text1，Search0，worker group known。
- 旧 Search true：reply=true，2155ms，同样 M1/validated1/completed_text1，
  Search0、known group。两组 external0/blockedNonloopback0。

这些时长包含本机 SDK/模拟 TLS，不是公网真人速度。实际旧红→新绿证明 NO-search
真实锁SDK到受控替身模型及终态，不意味着新的真人完整语音已取得答复；
实际真ASR/模型/费用仍需本人明确批准下一次范围，禁止自动重试或恢复先前语句。
该片没有另建Agent、UI、实际GUI或新权限。保留真人原失败记录。

```sh
node --test packages/xk-agent/public-search-admission.test.mjs
env -u DEEPSEEK_API_KEY -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY \
 PYTHONDONTWRITEBYTECODE=1 python3 -B -m desktop.qa.probe_ordinary_locked_dsh \
 --node-root <已准备Node绝对根>
```

probe 只会使用固定合成数据、原锁资产与自有数字127模拟 TLS。缺原锁资产拒，
不下载安装；不适用于真实API或设备测试。
