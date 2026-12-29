# 叩问 · 官方 DSH 连接（Linux，0.4.0-rc.1 稳定通道）

当前候选锁定官方稳定通道 rc.1 AppImage（见 [RC.1 适配记录](../../docs/DSH-RC1-COMPAT-20261229.md)）。旧 alpha.1 真机基线保留在独立分支；下文早期预览与 peer 说明为历史，不声明新版本实机已通过。

rc.1 工作区采用 default Environment 的 resources；当前叩问授权仅绑定一个明确目录，校验同一工作区、环境代次与唯一目录，附加目录拒绝、不得缩成第一目录假装原授权。真实 DSH 原生专业能力、独立任务归属及 Stop 边界不变。
独立 MIT 官方插件预览。原版 DSH 工作台、账号凭据、会话、原官方功能及更新不变；不创建第二 Agent runtime，也不使用任何 owner Cookie。已安装 bridge 无配对即返回，不装 hook、定时器或 socket，旁路 preset 未授权不发模型。仅本人明确同意、原官方 App 已正常完全退出、使用同一已配置官方 profile 的可信原生小球启动器，才启用本次一次性连接。

## D-only 原生专业执行候选（preview.9，源码阶段）

此模式只提供原官方 DSH 的专业任务与 Session 生命周期，不负责叩问首脑、麦克风或 A/C 路。独立原生 Host 的供给方与 ASR 凭据不进入官应用。只有已明确选择的官方进程私有配对 `DSH_KOUWEN_NATIVE_D_ONLY=1` 才开启；拒绝同时存在旧 voice/listening/native-first 标志、旧语音或测试 origin。无配对的原版 DSH 不改变，D-only 不安装旧文字/first wire-fence 或 LLM/tool hooks，不加载官方语音服务、不发布语音就绪文件；只有已签名的私有 owner-v3 socket grant 会访问实际专业服务。

- **元数据选择**：未提供 `DSH_KOUWEN_D_SCOPE_SHA256` 时，只接收 `status`、`describe-d`；拒绝 `first`、任何 D 任务/观察/Stop 在 ready/payload 前。此阶段不创建 Session、不派发目标。
- **实际专业执行**：后续 Host 在明确审核该真实 descriptor 后，另一个受控 D-only 配对绑定 `DSH_KOUWEN_D_SCOPE_SHA256`（64 字符小写 SHA256，非凭据）。摘要为 UTF-8 的 `JSON.stringify(["kouwen-d-only-reviewed-v1", workspaceId, workspacePath, agentPreset, provider, model, reasoningEffort, endpoint, configuration])`；只有实际已认证的官方接收端、单一环境目录、preset 等完全匹配才允许该配对的 D 专业提交、观察、精确 Stop。拒绝误配、扩大工作区、重放、旧/未消费授权，不降级至旧入口。官方调用仍采用真正完整 preset、原 SessionController、原 Agent inbox 与事件日志，不经过旧单次文字 preset；服务实际权限和工具审批仍由原版官方应用管理。
- **显式 mode 证明**：D-only ready 的 `protocol="kouwen-native-owner-d-only-v1"`、`scopeSha256`（元数据模式为 null）以及 HMAC `["kouwen-d-only-ready-v1", nonce, requestId, op, payloadHash, scopeSha256]` 必须由未来 Host 在发送 payload 前验证。原 grant/admit/reply HMAC、一次 nonce 与精确任务 Session、真实插入回执保持。旧 paired ready 字节行为不变。
- **验证级别**：纯本地 Unix socket 与实际版本锁定的 RC1 SDK 模块 + 合成 Session/Agent 驱动通过软件验证；这不是实际用户配置、专业工具执行、真实 Key/云端 POST、应用启动或真人验收。后续仍需实现独立叩问 Host 的惰性 D-only transport、真实的已审阅 descriptor 存储与实际配对/安装，且明确验证 A/C 在 D 尚未启用时不启动或查询 DSH。未经以上接线不得把 preview.9 视为已启用产品路径。

## 本地测试和打包
```
node --test packages/dsh-companion-bridge/test/*.test.mjs
python3 -B -m unittest desktop.qa.test_native_official_companion_text
python3 -B packages/dsh-companion-bridge/pack_local.py /absolute/private/output
```
实际 RC1 SDK 软件 fixture 需使用已完整 SHA512 校验的官方稳定包，以 Node-only 模式运行、绝不启动桌面 GUI 或使用用户 DSH Home；按 RC1 适配记录设置 `ELECTRON_RUN_AS_NODE=1` 与 `XK_DSH_RC1_ASAR_MODULES` 后执行 `test/official-*rc4.fixture.mjs` 和新增 `test/official-d-only-owner-rc1.fixture.mjs`。这些 fixture 自行检查实际库版本和摘要，不发真实网络请求。

单独官方本地安装器可通过 Plugins → Add plugin 选择绝对本地 tgz，或者在原官方 App 完全正常退出、选择已经初始化的同一 profile 后用官方打包 CLI: `dsh plugin --profile desktop add /absolute/package.tgz --offline --ignore-scripts`。不改/读现用户凭据；安装或无配对加载不等于真实闭环。真实运行必须审完当前版本。

## 原生单次文字 preview.4
```
python3 -B -m desktop.qa.native_official_companion_text --appimage /absolute/verified/AppImage --official-dsh-home /absolute/owner-selected-existing-dsh-home --confirmed-one-official-text-preview --existing-official-app-normally-exited
```
启动同一官 App（原用户正式 profile）与原本地黑球。桥仅在具该启动器一次随机配对时工作；无配对 App 正常原功能不改。原小球键盘输入 `DSH 你的明确文字目标`；若本人明确要求自动验收，可另加 `--submit-once`（只提交固定通用文字“用一句话解释事件视界”，执行同一原Host入口，完成后仍保留球与官App）；单次，不自动重试、不开麦/屏/文件/键鼠/工具、模型 deepseek-flash, reasoning off, max 1024。实际官方提供者使用已配置 API-key 服务，启动器和插件均不读取/提取/复制 Key。官方正常元数据请求（如模型列表）、安装匿名 ID/真实 session ID 与必要 provider headers 不等同第二模型 Messages；不宣称无额外网络。模型费用以官方实际账单为准。

原 Host 确切 owner/project/task/rev/request 当前且 admit 前不传目标。私有随机一次目录、每启动 HMAC exact grant & ready，actual official spawned peer UID/PGID/SID 核验，不接受无配对 arbitrary same-UID grant。非 OS 防恶意同UID/可信插件。专属 preset、一次准备、实际官方 scoped extension/Headers 及最终 fetch 的精确目的地址、固定 serialized body/单纯文字、必要 header 名，唯一 POST，拒附加已知记录/文件/工具；证据为官方包源码位置与纯替身测试，未独立确认此新门在实际安装后的官 runtime 成功。普通官方任务走原本 AsyncIterable/Fetch，官方配置全局不改。未知或本机撤回后不自动重发；已发远端不能保证撤回，不能宽泛 cancel(sessionId)误停其他用户回合。请通过原官方工作台核对/停止。一次本机 typed preview，非语音或桌面操作旗舰闭环。

## Preview.3 修复与诊断
真实alpha1公开 SessionController.resolveAgent 是有效receiver，原 core registry 无此公开方法。新固定检查点仅报 localDiagnostic 枚举、terminal、promptInvoked/promptAccepted、0/1准备/LLM stream/wire/POST 尝试及fenceIntact，sessionFrameReceived仅bool。不会暴露ID、正文、Key、地址、路径或原始异常。它是本地受控观察，不是计费回执；未见诊断或未知作用绝不自动重发。

## Preview.4 兼容官实际零工具历史
实际alpha1 agent-loop总提供 toolHistory={tools:[],updates:[]}，只增加此原字段精确双空数组形状，非空/额外keys/继承形状仍拒。使用官现成Chat preset同专属optional-working-directory-context required:false，persona includeRuntimeContext:false即可压掉本地工作目录上下文，不将路径交模型。最终wire零工具、确切目的地和内容、单次预算均不改。requestGate/streamGate只报固定枚举从未到达/原prepare/准入原因，不读或输出原错误值。

### Preview.5 independent direct-voice preparation

The existing one-shot text launcher and unpaired Desktop behavior remain the
same. The new voice flag is a separately consented **one complete utterance**
experiment, not a continuous wake or multi-turn service. It shares the already
configured official Desktop credential service, never asks for or reads a Key
in the pet. The official SpeechToText service and exact
`@deepseek-ai/dsh-speech-to-text-deepseek@0.4.0-alpha.1` must be available in
that same actual installed runtime; the optional peer is not an auto-download
or permission. A missing service/module fails closed. Installed-runtime
resolution and the new private Unix path must be verified with a
synthetic/owned fixture before any real user speech trial. See
`docs/experiments/PREP-OFFICIAL-DESKTOP-VOICE-TASK-20261225.md`.
