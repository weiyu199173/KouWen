# 叩问 · 官方 DSH 连接（Linux，0.4.0-alpha.1）
独立 MIT 官方插件预览。原版 DSH 工作台、账号凭据、会话、原官方功能及更新不变；不创建第二 Agent runtime，也不使用任何 owner Cookie。已安装 bridge 无配对即返回，不装 hook、定时器或 socket，旁路 preset 未授权不发模型。仅本人明确同意、原官方 App 已正常完全退出、使用同一已配置官方 profile 的可信原生小球启动器，才启用本次一次性连接。

## 本地测试和打包
```
node --test packages/dsh-companion-bridge/test/*.mjs
python3 -B -m unittest desktop.qa.test_native_official_companion_text
python3 -B packages/dsh-companion-bridge/pack_local.py /absolute/private/output
```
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

### Independent two-final software mode (preview.8; not a real voice mode)

The normal installed text and single-final P7 voice branches are unchanged.
The separately selected `DSH_KOUWEN_REVISION_FIXTURE=1` branch is accepted only
with an explicitly configured numeric `127.0.0.1` fixture origin, the existing
`offline-fixture` key marker, loopback-only network namespace, and the original
private launch pairing. It is rejected for a normal provider/profile or the
P7 voice flag. Do not set it on the user's official Desktop launch.

This branch uses the selected official speech module, the actual same
official SessionController, the original no-tool dedicated preset,
and the original scoped final request fence. A complete first ASR receipt
is insufficient to submit a task; the original Host must commit its real
SQLite task. Actual new source onset invalidates the old local reply but
does not submit a draft or independently cancel the official session.
Only the complete second signed final plus the original SQLite revision
can request the exact known old turn's drain and queue another prompt in
the same Agent/session. The private persistent control socket verifies
the original OS process-group peer and a nonce-bound proof. Disconnect,
unknown write/terminal, foreign official input or expiry forbids retry.
No alternate DSH runtime, workspace or credential is introduced.

The explicit private software fixture with the real original Host/SQLite,
actual official Agent/SessionController and actual official ASR module
software has passed with a private pipe and owned HTTP receivers. This
does **not** establish actual installed-Desktop dual-final activation,
AF_UNIX transport, real microphone/provider use, continuous wake or
unlimited conversational turns. No current user-facing launcher enables
the dual-final fixture. A future isolated actual Desktop runner must
construct `RevisionSpeechPair`, `RevisionSocketTransport`,
`OfficialRevisionDesktopLink`, `RevisionHostBinding` and
`RevisionVoiceWorker` in the original owner, pass only the exact fixture
profile and pairing, then open the original synthetic source. Never use
the user's production profile or credential for that software test.
