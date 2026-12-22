# 2.2 接收方与 SDK 边界：只在本机做证

生产基线 [77c21c8](https://github.com/weiyu199173/KouWen/tree/77c21c849519d64735704d759c0f4db7c1095c62)。此分支仅用于协作评审、恢复和限定测试，**不注册生产入口，不签 2.2**。重用 [1.8 两收件器证据](https://github.com/weiyu199173/KouWen/blob/ea3624a04e3bc6f38b53d0793a2170e6c30340be/experiments/p0_joint_gate/ADMISSION-1.8.md)。没有用户设备、真实账号/密钥、线上模型或费用。锁版 SDK 0.3.0-rc.4；下文“官方路径”是源码与拦截到的意图，不是对官方服务器的 HTTP 测试。

### 先告诉用户实际会发生什么

- **本地采集、发送给外部服务、逐步输入是三件事。** 明确本次哪一个委托/修订、原目标与当前修订的区别、整屏而非仅某窗/区域、会发送的目标/本轮历史、何时失效、只预览还是逐步监督、收件方和可能保留/费用。拒一种不能视为同意另一种。
- 固定 [上游 rc.4](https://github.com/deepseek-ai/deepseek-harness/tree/22a53e17f6b4c38096bfa655da76c46f2f9887b3) 的 API-key 模型 provider、默认目录及 base：SDK 可能先带凭据 **GET https://api.deepseek.com/models**（目录，无图/正文），然后 **POST https://api.deepseek.com/anthropic/v1/files**（实际图），**POST https://api.deepseek.com/anthropic/v1/messages**（目标/历史与文件引用，或者内联图片）；[配置优先级](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/llm/llm-deepseek/src/config.ts#L324-L345)、[模型目录条件](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/llm/llm-deepseek-api-key/src/config.ts#L51-L60)。Files 表单请求自创建起 604800 秒（7天）过期；这**不是服务端保留的保证/最高期限**，更不是本地按钮的授权有效期。
- KouWen Python gateway 通常只保留系统运行需要的环境，Node 建临时空 HOME/cwd，不传用户 shell 的 DEEPSEEK_BASE_URL；SDK client 使用 options.env **或** process.env 而非两套叠加。既有明确测试端口只接受 offline-fixture；不要把这个限制放宽到任何真实凭据。普通 127 回环不符合官方目录资格，不能证明官方域之上的所有请求。用户自填 URL、截图文字、某项目标题或曾同意过，都不是接收方契约。
- 当前固定适配器不是“只 Files”或“只 Messages”传图：两种都不明确批准，**不要发起 SDK 或上传一张后才报告另一条不支持**。本实验只支持双许可；不支持的组合拒绝，不换模型/收件地。关闭只阻止余下的、尚未过发送门的投递，不能撤回已收件或承诺不收费。

### 两种证据，不相混用

1. [official_routes.mjs](official_routes.mjs) 启动完整锁版 SDK + sdk-minimal + 真实桌面补丁，用空 HOME、虚构 key、1×1 合成 PNG；**唯一实验性子环境差异是注入内存传输探针**。不配置 base。预载替换 fetch，禁止 TCP 连接与 DNS lookup，所有响应都在子进程内造；不是可部署的网络沙箱。实际构造 GET /models、POST /anthropic/v1/files、POST /anthropic/v1/messages，各1；均有 fake x-api-key，且 redirect:error。还观察到普通 user/session 标识头、模型请求中额外的图片说明（含临时附件绝对路径）。三项可选插件禁载并不会自动删除这些协议元数据。没有任何真实服务收件或泄露证据。
2. [test_visual_relay.py](test_visual_relay.py) 通过[真实 SDK 客户端](relay_client.mjs)、一次性本地凭证、单轮双环回接收方与 [参考闸](visual_relay.py)。SDK 仅连接 127 上动态端口；下游接收方也只能是受信代码提供的 127 端口并只接受项目内写死的假上游凭据。实验不通过生产 pet.ts 或真实 UI；没有把 Node 接收的一次性凭据用在真实账户。**10/10，0 跳，7.544 秒。** 合成图先在独立无网络证据中锁定 44 字节的发送表示（不是相信待发送图自称的摘要）。

| 许可/情况 | 实际假收件结果 |
|---|---|
| 双许可、批准图、正常 Files | 原端 Files×1，Messages×1，恰好引用原端所给 file_id。重开同一轮请求无新增。 |
| 原端 Files 明确 404 | 原端 Files×1（已经收图），Messages×1，同一图内联，与先前已收到的44字节完全相等。备用端0。 |
| 缺一项、空许可、过期、选错接收方/当前委托被撤回 | 开始即拒；两接收器均0。 |
| 已运行但图不是所绑定的发送表示；或正文写入前的新鲜许可失败 | 0份 HTTP 请求上游收到。 |
| Files 读完时撤销；或 Files 307 指向别处 | 原端 Files×1，Messages×0，备用端0；不按默认 SDK 的广义失败自动转发/内联。 |
| 正确图已上传，SDK 随后意外构造旧文字 | 原端 Files×1、Messages×0，旧文字未传。Files 无法预知下一封正文；必须也在宿主交图/文字给 SDK 之前验同一轮，不能谎报文件撤回。 |
| 目录、其他路由/方法、错本地凭据 | 除实际允许带凭据的两条 POST 外不转发，也不转发目录。 |

**一组虚构样本的字节数**（正文/HTTP 头行，头含 CRLF 不含请求行，非 token/成本或 SLA）：引用路径 SDK→闸 Files 461/476，Messages 776/583；闸→假收件器 Files 465/264，Messages 414/238。内联路径 SDK→闸 Files 461/476，Messages 849/545；闸→假收件器 Files 465/264，Messages 487/200。临时端口长度、系统元数据及编码会影响数值。不会把 trace 中的原始工作目录、个人数据或凭据写到仓库。

### 可吸收的接缝与不可冒充的实现

`with VisualRelay(destination, real_key, admit) as relay` 返回 `relay.port, relay.secret`。Destination 是可信代码构造的一轮不可变描述符；含确切假端口、两条路、原始与独立验证过的传输图摘要、准确发送的目标文本、单调截止时刻以及本地修订/帧/运行身份。admit(stage, evidence) 必须严格返回 True；start（两路）、reserve、connect、最后 write、reply 都核对同一能力；回调需由宿主在锁外核对原 owner、许可与帧时效，不是网页布尔值。超出本轮预算/未知/旧票不重放；在最后检查与套接字交付之间仍有竞态，不声称原子化。

实验在准确内容检查后**重建**固定系统、目标与单图，以及最小协议头。拒绝未知顶层字段/工具、错误文件引用和不同内联字节。不会把 SDK 附加的图片说明（含本地路径）、原文件名、原系统文本、可变选项、user/session 标识或本地 secret 再转发。实验下调固定返回预算，不是透明代理，不应直接作为完整产品适配。只支持本轮允许的两种成功格式，Files 只有明确 404 才容许同端内联，重定向和不明失败一律结束；不代理 GET、DELETE、环境代理或新目的地。实验返回的 SSE 仅作为模型建议，不能开启输入权限。

**未解决/下一步：** 主线需从真实已获准的帧、确定性传输表示/完整像素核对获取绑定；仅拿图像自报摘要或从将要转出的未知图学摘要不算授权。保守校验若遇缩放、有损编码、灰阶/Alpha处理不同而拒绝，不能借小样本扩大范围。现 seed 与预计算的转换字节是这一个假样本，非通用图像证明。2.2 实际原气泡授权、目标范围/撤销、正常拒绝、输入/独立读回由主线和独审分别核实；正式云模型、端点发现/备案、DNS/TLS、资费、真实设备、服务端保留、4.x 高影响工具均未准入。

### 复现与回退

从这个准备分支的固定证据提交检出（生产文件仍为 77c21c8），Python/Pillow、Node 24.24。网络只在安装锁定依赖时需要，运行实验本身不用外网：
```sh
(cd packages/xk-agent && npm ci --ignore-scripts --no-audit --no-fund)
node experiments/permission_receivers/official_routes.mjs
KW_FIXTURE_COUNTS=1 python3 -B -m experiments.permission_receivers.test_visual_relay
```
丢弃本实验目录不影响 main 或用户数据。仅供后续候选吸收/独审；同一用户授权不跨任务或重启复用。
