# 独立统一语音开发交接 · 2026-12-29

> 当前状态见 [主控复核与 Dot 真机工作单](DOT-DEVICE-PLAN.md)。bc8f141 已作为可选预览合入。下文独立分支状态按记录当时理解，冻结实证和正式签核不变。

## 基线、归属与验证等级

- 主线 `f327a47ad3dcf3eb3a9a860a447ecf97a2bc170f`，新分支
  `dev/dot-unified-runtime-20261229`，干净检出。不得自行合入主线。
- 原 Dot `2adb62315ae8dabb88c34401858e7c317fde37c0` 与后续
  `253734693d6b91a1b3d8a1eef6deb2d4e5eb164a` 均与主线共同祖先
  `c81bff33115b0b09de2c9238c081666705a2534d`，分别独有 4、9 个提交，落后 5 个提交。
  保留 frame/route、utterance、lease、prepared first 和 sequence 实验，逐项审查，不整分支覆盖。
- 依 [统一计划](UNIFIED-PLAN.md)、[调用核对](HOST-CALLS.md)及[恢复记录](STAGE9-RECOVERY.md)
  继续第二批。Stage 9 冻结证据与公开代码不同；当前 2.2/R7 状态不变。
  这里没有添加新的 Brain、麦克风或权限入口。

## 第二批第一窄片：ASR 在途撤回与任务 Stop 隔离

公开引擎现有 `MiniAudioIngress.disable()` 调用
`SpeechPipeline.cancel(scope='speech')`，已有代次和队列拦截，但旧 ASR 协程不取消，
在它等待期间即使重开麦克风，新语段仍被旧请求阻塞。
改动原 `speech/pipeline.py`：在原唯一 worker 留存一个在途 ASR 协程，关麦时
请求取消，旧代次仍由原关麦及发布检查否决。协程取消不等于远端请求停止或数据删除。
若适配器不响应取消，继续等待该协程完成，不并行启动新的协程，不重发旧语段。
定向 task Stop 不取消其他语音转写。旧回执仅在匹配当前代次时发布；
此补片不改变旧普通/Live 协议、ASR 提供方或设备授权。

注意：异步任务取消不能证明底层阻塞线程、远端请求或设备已经释放。
正式云端适配前验证真实 transport 的实际退出/超时语义。此代码是公开 computer-engine-next
的原入口改动，不是官方单次语音预览的持续授权或真实 Linux 麦克风接线。

## 复测

在 `development/computer-engine-next` 中执行（Python 3.12.16）：

```sh
python3 -B -m unittest -v tests.test_mic_generation_regression tests.test_speech_engine tests.test_audio_continuity_regression tests.test_speech_terminal_regression tests.test_speech_delivery tests.test_runtime_ingress
```

36/36 软件用例通过，无真设备、真实网络/model、原始语音或屏幕。恢复旧 pipeline 单独执行
`ASRRetirementRegression.test_mute_cancels_cooperative_asr_and_reopen_does_not_wait`
实际 1 秒超时失败，证实原缺陷。保留旧回归对不响应取消的传输、过期批次和迟到结果的检查，
等待实际 Transcript 而非仅 ASR 函数调用。新增验证合作取消、非合作取消保持顺序及其他任务
Stop 不撤回独立转写。尚未复跑全引擎、真机、真实服务或性能基准。
可单独 revert 本窄片提交，不变更历史 Stage 9 数据。

## 下一项

优先公共 Host 的 `ContinuousSpeechSource` 与 `ContinuousFixtureSession`、
`OrdinaryAudioApproval` 和官方配对 worker：当前票据只允许单次源/终稿，
须用一次明示范围/期限、逐语段证明、每次释放后新代次的持续授权替代，不能复用单次票据、
也不能把 QA 主程序改名设为产品默认。先测真实调用点的静音、释放未知、重复打开、
撤权、任务生命周期独立，再把终稿交给统一首请求。声画与真实模型按第三批，
先验证官方已配置模型的内联图像、SSE 和独立授权，不以固定 D 或合成模型冒充真实选路。
候选 UtteranceLane 在 ASR 忙时丢弃整段，ComputerSequence 每步独立 Brain 且等待核验后新帧，
两者必须修正上下文/排队/帧等待后方可正式接入。

## 第二窄片：公开桌面实际 Capture 的清退顺序

沿原 `desktop/voice/continuous.py:ContinuousSpeechSource.stop()`。旧顺序先让
`OrdinaryAudioApproval.revoke()` 运行原 ASR/companion 清理，再请求原 Capture
停止。后者可能等在清理调用之后。现在先同步撤销本地授权、调用
`Capture.request_stop()` 令旧 PCM 回调及队列停止；随后才执行原清理。
仍严格保留 `release_known` 实际设备关闭证据、原单次票据、旧代次和原本的
DSH 生命周期，未宣称已实现持续授权或把关麦转换成任务完成。

复现命令（根目录，Python 3.12）：

```sh
python3 -B -m unittest -v desktop.voice.test_continuous desktop.assistant.test_ordinary_audio_consent desktop.qa.test_native_ordinary_direct_audio
python3 -B -m unittest -v desktop.qa.test_native_official_voice_pair.OfficialFinalBoundary desktop.qa.test_native_ordinary_retirement desktop.voice.test_mic desktop.voice.test_mic_clock
```

第一组 29 项，27 通过、2 缺可选旧模型样本跳过；第二组 62/62。新增
`DirectRetirementOrdering.test_capture_veto_precedes_transport_retirement`
持有合成驱动读帧，在同一个真实软件授权及 Capture 上核对 ASR 清理进入时设备本地
Stop 已置位。在旧代码上实际断言失败（device local Stop 为 False），新代码通过；
没有改变原测试要求。未连真实麦克风、网络 provider 或用户设备。
回退只需 revert 本窄片。

## 第三窄片：官方配对通道文件发布唤醒

公开 `packages/dsh-companion-bridge/index.mjs` 的已配对官方插件原本只每
500 ms 轮询语音/任务私有 grant 文件；实际模型请求前存在最多一个轮询周期的
调度等待，每次语音及后续 D 委托都可能出现。现在通过原私有目录的
`fs.watch` 唤醒同一个 `poll()`，保留 500 ms 兜底，语音通道正常结束后
立即再核对是否已有精确任务 grant。无第二 worker、无新增请求，watch 只是通知，
不是授权；原私有目录、socket owner、MAC、nonce 消费、期限与任务匹配逐项保留。
取消/dispose 时同时清理 watcher 与 timer，未配对的官方应用无新副作用。
这是可减少已有链路本地空等的优化，并不改变一次性协议或证明总时延下降。

复测（Node 24.24.0，Python 3.12）：

```sh
node --test packages/dsh-companion-bridge/test/*.test.mjs
python3 -B -m unittest -v desktop.qa.test_native_official_companion_text desktop.qa.test_native_official_voice_pair.OfficialFinalBoundary
```

Node 15/15、Python 15/15。本地实际文件原子 rename 通知在设置的 10 秒兜底之前
唤醒，测试也覆盖缺目录兜底与 dispose；未调用真模型、真 DSH Desktop 或设备。
实际 Linux 操作端到端延迟及 CPU 开销需要第五批测量，不预报百分比。

## 第四窄片：同一个 Capture 的连续终稿与授权代次（软件接线）

从原 `ContinuousSpeechSource` 的现有 reader 和唯一 decoder worker 增一条
**默认为关闭、仅本机合成夹具可选**的连续终稿路径；不是生产第二套麦克风或
第二 Brain。原 `CompanionHost.bind_listening_fixture()` 私有可信接缝调用
`ListeningFixtureController`，真实有序 Capture 与原 VAD；模拟 PortAudio
驱动与 ASR 必须由受信测试端注入。renderer/HTTP 不能选这个入口，
官方已安装应用原一次性 QA 行为不变。

- 独立 fixture 授权不是旧 `OrdinaryAudioApproval` 单次票据的重用。
  一个 scope 绑定当前 source generation，每段有 ordinal、scope、声源和 epoch。
- 仅封口后提交完整语段。原一 worker + 一 pending 槽：下一次起声不取消已封口
  的前一句；超载明确失败并撤回当前代次，不拼接或重放。此容量是隔离窄片的
  保守限制，正式产品根据真实 ASR 延迟确定。
- `mute` 保留 scope，切断旧 generation；真实关闭证据 + reader/worker
  join 都成立才能开下一代。释放未知时禁重开；撤权永久拒绝此 scope。
- 终稿 claim 与同一 scope 的撤权/代次退休在锁内线性化；一次消费不构成
  模型、任务、电脑授权。原 task Stop 入口仍与麦克风独立。
- 明示产品的真实持续授权期限、重复签名的官方语音 wire、真实 transport
  释放及 DSH Session 归属仍待接通；原授权预览只允许单次源/终稿和固定 D，
  不通过重置旧 spent/used 标志来伪造持续。此窄片的 fixture 时限仍为原 30 秒，
  不代表最终产品限制；真实设备/服务未验。

复测（仓库根目录，Python 3.12）：

```sh
python3 -B -m unittest -v desktop.qa.test_continuous_listening_fixture desktop.voice.test_continuous desktop.assistant.test_ordinary_audio_consent
python3 -B -m unittest -q desktop.qa.test_native_official_voice_pair.OfficialFinalBoundary desktop.qa.test_native_official_companion_text desktop.qa.test_native_ordinary_direct_audio desktop.qa.test_native_ordinary_retirement desktop.voice.test_mic desktop.voice.test_mic_clock desktop.assistant.test_continuous_voice desktop.qa.test_continuous_listening_fixture
```

第一组 31 项，29 通过、2 缺可选旧模型样本；第二组 91 项，90 通过、1 跳过；
两组有重叠，不相加为独立用例数。新增 8 项包含实际软件 Native Host 私有入口、
连续语段、静音后的新代次、无声 0 ASR、在途/撤权拒绝、超载、未知硬件释放及
task Stop 不影响独立收音、静音不撤回已接受任务。完整生产链路尚未开通。
回退独立提交即可，保留前三个窄片。

## 第五窄片：统一首决策的严格完整 SSE（第三批准备）

复用固定 Freefall `9c899c04a16f013cac4e5ec325580dcf4c4253e4` 的现有
`OpenAICompatibleProvider.stream` 与原 HTTP SSE parser。公开
`prepare_engine` → `upstream_refinements` 接入新补丁，只在调用者显式使用
`full_completion=True` 时生效，原 legacy C action fast-stream 行为不变。
不启新的模型、endpoint、Session 或 Brain。首决策候选将使用此契约，真实 Host
统一 A/C/D 的调用仍待接。

对于需完成完整决策才允许实际效果的 C/D，严格核唯一 index 0、明确 stop、
[DONE]、HTTP body 正常结束、拒绝第二 choice/工具/拒答/错误结构/终止后数据，
验证成功才置 `StreamTiming.full_completion_verified`。异常真实关闭原 SSE
流，不重试。A 可按有效 A 标注投影正文，但完整终态仍须校验。此项不改变原
动作执行与权限，不能仅依据 parser 成功宣称实际 provider 或 C 已接通。

公开复测：从 clean pinned Freefall 指定提交生成隔离树，
按 HOST-CALLS.md 的 prepare_engine 方法运行 `*regression.py` 全组，55/55
通过（包括 6 项新 strict completion 测试及异常/碎片/取消子例）。
使用实际公开上游源码的 MockTransport，外网函数在测试中被拒；
没有真实请求、D 任务、设备或私有混合 Host 文件。老 action stream 和默认
入口保留，后续真实首请求必须给足原 owner 的坐标空间和动作文法，
不得用候选自造 0–1000 坐标映射冒充原 parser。

## 最新负责人裁决：首次一次审核，同范围持久授权

已同步 CORE / UNIFIED-PLAN / TASKS 的 2026-12-29 01:45 UTC+08 决定，正式产品不可将隔离测试 30 秒、旧一次性票据或逐动作审核当作默认。持久授权范围仍须用户主动开启、原 OS许可及当前活动代次；关麦/重启保持 OFF，撤销立即失效。此为已确认设计，尚未实现持久档案及真实重复官方 ASR。

## 第六窄片：原官方 ASR 重复签名逐段 wire（仅隔离接线）

在同一个已存在官方 companion listener 增 transcript-only v2 接缝。
旧 v1 speech-before-D 一次性语义不变。新路暂时只允许已有 loopback
fixtureOrigin 与明确 fixture 选择，实际公开默认 launcher 未开启。
`OfficialListeningAsrAccess` 直接由前一窄片 `ListeningSegment`/源代次取得
原有序 PCM，逐段唯一 request/nonce、短期截止时间、generation/epoch/ordinal、
完整 WAV 摘要；原 Unix peer 校验及各段 HMAC，旧 v1 不接受 v2。
Node 使用原已加载的官方 ASR provider、同一文件事件唤醒及独立 ASR lane；
不复制 Key，不重启 DSH，不另建 Agent/Session，不使用旧 D 的 used/spent/hash。
串行等待原 provider 退场后才接受下一协程；失败/未知不自动重试。
静音只关闭对应源和该段 socket，保其他任务及已接纳输入；真实撤权仍禁止旧代次。
实际 provider/服务不可用或权限变化时失败关闭。持久用户范围与每段短期租约分离。

验证（仓库根目录）：

```sh
XK_VERIFIED_OFFICIAL_SPEECH_MODULES=/absolute/verified/node_modules node --test packages/dsh-companion-bridge/test/*.test.mjs
XK_VERIFIED_OFFICIAL_SPEECH_MODULES=/absolute/verified/node_modules python3 -B -m unittest -q desktop.qa.test_listening_speech_wire desktop.qa.test_continuous_listening_fixture desktop.voice.test_continuous desktop.qa.test_native_official_voice_pair
```

使用 Node 24.24.0，原核定三个 provider lib SHA 和 loader 1.2.2-alpha.3
固定摘要全部一致；Node 18/18，其中同一 Node 进程三次原官方 ASR 实现对
隔离 loopback receiver（完成→撤回→完成），每段各一次请求；
Python 52 项，48 通过、4 环境/样本跳过。其中 3 项实际 Capture+模拟 Unix peer
测试分别证明旧 D task 已 spent/reset 仍可再转写、句段代次篡改不消费成功、
静音关闭在途传输并隔离重开后的旧段。无真实服务、设备、用户音画或重放。
上一步连续 Capture 边界另以核定 Node 模块复跑扩展桌面组合 113 项，
101 通过、12 跳过（包含前一轮项目组合及新增连续 fixture），不与以上相加。

下一项：原 app-private 用户档案的持久范围授权和真正 native 主动开启的接入，
并验证官方真实配对服务和同一 Host 的首决策。尚非生产持续监听可用。

## 第七窄片：审查复用候选帧、完整首决策和读回证据（隔离软件）

从原两条候选分支按文件保留 `frame_contract` 与 `unified_route`，
在独立 candidate 明确更新 FrameLease、VerifiedReadback、PreparedFirst、
ComputerSequence 和 FirstDecisionAttempt；未整分支合并旧文档。
旧候选把最新 heartbeat 误当原图失效、核验完成时刻作为新捕获 barrier，
且整体 Binding 相等会阻断同 Task/Revision 的后续新语段。现在保留
原 FrameRing 中实际 bytes/映射/证据和可信 owner current check，验证
实际 post-input ACK 与 verifier 真正所用图，同一有效读回帧直接用于下一观察，
新语段只在同 Task/Revision/authority/project 等绑定通过时继续。
模型图像许可与输入许可区分；无输入许可时 A/D 可合法带图，C 最后仍需输入许可。
取消额外重复首 planner、risk score 的候选仍不得作为正式安全门替代。

FirstDecisionAttempt 在原已有 reserved provider、现有 SessionBrain 原 space 和
原 LineParser grammar 上完成有界一次模型流。DecisionTurn 对当前同一
StreamTiming 强制完整 body/terminal proof，不接受只有旧 terminal flag 的事件；
A 正文可暂时流式展示，未知终态撤回/标识；C/D 未完整不派发。
这是 isolated owner 接缝；空闲无 Brain 的原 Session 入口、实际官方 provider
reservation IPC 与真实原 Brain first-seed 仍在开发，不在生产为 A/D 建 Brain。

复测见 candidate/README.md：使用 clean pinned Freefall 9c899c04、
当前分支 prepare_engine 的独立树、真实原 FrameRing/LineParser/Brain
与 DryRunBackend、MockTransport（外网函数不允许）；66/66 通过，
其中规范坐标 500,500 在 320×180 通过原 parser 映射为 160,90。
未调用真实模型/设备，未验证实际 OS 输入租约，不宣称第三批完成。

## 第八窄片：新持续语音路径的自适应声学句尾

仅新持续 listener 的原 `_Utterance` 增带原 30ms frame 的声学 endpoint：
短而干净的语段 19 帧安静（570ms）；较长发声或已有内部停顿时扩至
26 帧（780ms）。真实人声再起会重置暂定安静计数，不据能量判断语义。
原一次性长句与旧 wake/普通路径阈值不改。新路径使用原官方 ASR 666 帧
上限（约 19.98 秒含句内停顿/支持），超限明确不提交，不将长句自动拼接
或切成未经用户说明的多次上传。新聚合诊断按短/延长 endpoint 计数幅度，
不含录音、转写内容或绝对时间。

实际有序 Capture 合成测试验证长句超过旧 245 帧上限仍一次完整转写、
短/长/内部停顿相应阈值与下一句重置；未针对真实用户自然语言调整 VAD
误切率，不能声称实机断句已达到目标。复测：

```sh
XK_VERIFIED_OFFICIAL_SPEECH_MODULES=/absolute/verified/node_modules python3 -B -m unittest -q desktop.qa.test_continuous_listening_fixture desktop.qa.test_listening_speech_wire desktop.voice.test_continuous desktop.assistant.test_ordinary_audio_consent desktop.qa.test_native_official_voice_pair
```

61 项，57 通过、4 跳过（可选模型/平台依赖）。正式持续授权 + native activation
仍在开发；当前未改变默认产品链路。

## 第九窄片：同范围持久授权的实际档案与私有原生入口

实现负责人 01:45 的产品裁决的存储/激活部分，复用原 Assistant 已有 app-private
SQLite 档案，未增加数据库、持久密钥或活动录音状态。
`InteractionScopeStore` 仅一条 canonical 用途/接收者/配置摘要/画面与输入范围、
授权版本及撤销位，绑定当前真实档案路径和文件身份；同范围重新启麦免重复应用审核，
新档案/复制/文件换位/接收方或范围改变不继承。每次主动开启仍复查 OS 和原能力就绪，
建立只驻内存的新 `InteractionActivation`。撤销先本地 veto 再持久保存；
SQLite writer busy 时用私有空否决标志防崩溃后恢复旧授权，并明确未确认持久写入，
而非假报成功。持久范围/activationLive 均非硬件已收音的证据。

现有 CompanionHost 新私有 native control seam 与 Linux 真 GTK 右键菜单**仅在
显式准备该能力时**接原生首次确认；renderer/API 不可 mint。右键是临时可信接入
供后续真正麦克风按钮迁入，未改变最终 VIS 或现有默认生产/一次性 QA。
当前测试注入 synthetic activation/OS/provider/释放，下一步才将该真实授权
活动代次与同一个 Capture、逐段原官方 ASR wire 完整接通。不能从保存授权推断
已适配真实设备、服务、声画或原输入。

复测：`desktop.qa.test_persistent_interaction_consent` 单独 10/10；
与 `test_continuous_listening_fixture`、`test_listening_speech_wire`、
`test_native_official_companion_text`、`test_native_official_voice_pair.OfficialFinalBoundary`
组合 37/37；`desktop.native.test_linux_overlay`、`test_linux_parent_risk`、
`test_linux_dsh_text` 16 项中 15 过、1 跳过。均软件/本地回环，未发真实外部请求或设备。

## 第十窄片：原公开 ComputerSession/Brain 首动作生效接缝（第三批）

将已审候选 `frame_contract`、`unified_route`、`frame_lease`、
`verified_readback`、`first_decision` **移动**到现有
`computer-engine-next/computer_engine/runtime`，不保留候选重复实现。
原独立测试仍使用 prepared tree；`PreparedFirst`/ `ComputerSequence`
只是旧隔离实验的对照，未用于正式入口。保留来源提交与复测。

新的 idle-owner 首决策实际读 original authenticated ComputerSession/ring 及
原已保留 provider，原 space/grammar；没有 active Brain 的 A/D 不造 Brain。
同一次完整 C 提议被可信 Host claim 后，使用原 native task 映射和
原 Session.brain 工厂同 provider/space，供 `_install_session_seed`；
`prepare_engine` 在 pinned Freefall 的实际 `_turn`、原 gate、
WireSink、run/_early_done 接入 opt-in 私有 SessionSeed 钩子。
原默认路没有 seed 时行为保持，绝非在 shared provider 上伪造第一次流。

在这个软件切片中：
- 首动作使用真实原 FrameRing、原坐标解析、原 native request/command result
  软件路径；同一 provider/Brain 首动作 planner=0、额外risk=0、重复confirm=0；
  不仿造 confirmed，原确定性 hard deny/系统权限/安全字段/未核实目标仍拒；
  真实 Native OS/授权/末端 input lease 尚须 Host 实际证明。
- 第一动作未知/拒绝/Stop/撤权不重试；原 ACK + 可信 post-input 实际核验图
  被保留，后续原 Brain 直接使用已有效图，没有核验之后再等一帧。
- 当前 private scheduler 的 install hook 要求 exact native task 归属，
  真 Host↔owner 的 provider reservation IPC、A/D/C 实际分派、同 Task
  新语段继续与持久 scope 还须接通；fixture 的保守限制不作为产品终态。

完整固定 9c899c04 公共 Freefall clean materialization、当前
`prepare_engine`、真实公开 `*regression.py` 测试 **74/74**（其中
最新 first-decision idle 9 项、SessionSeed 10 项；可写 root 正常 acting
文件锁，未替代为 nullcontext）。另补复制两个原对照 fixture 模块至同一
隔离 prepared tree，运行 candidate/tests **59/59**。使用合成 HTTP/设备回执/
JPEG/可核查 owner 回调，未接真实屏幕/输入/官方云模型，不签产品阶段。

复现方式见 HOST-CALLS.md 以及 candidate/README.md。下一步实际私有 Host
scheduler/原 Session 绑定与 provider IPC；原 Linux owner 已有 idle 1FPS、
active 4FPS，同一 preparing bool 在取消/普通 A/D 下可能高频常驻；后续
以真实 utterance 生命周期 typed hint 退到 idle，不能新增屏幕流，当前无
Rust 构建证据、不声称已修或编译。

## 第十一窄片：持久同意真正连接已有单源和逐段 wire（隔离软件原宿主）

`CompanionHost.bind_activated_listening_fixture` 是原 trusted native action 到持久
`NativeInteractionConsent` → 同一个 ListeningFixtureController →
原有 ordered Capture → OfficialListeningAsrAccess v2 → Host exact final claim
的实际软件调用链。旧 reader/ASR 都 join 且实际释放确认后才 rebind 新 activation，
不增加第二个 controller。新已验证 activation 在原 Capture 内有类型化资格，
不沿用旧30秒诊断时限；裸秒 None / 布尔 / 普通 Event 拒绝。短期单段 wire 时限不变。
本机撤销 Event 即时生效，reader 以有界周期复核当前持久 scope/OS/provider，
外发和最终接纳仍校验现态，PortAudio callback 不直接读 SQLite 或调用模型。
自然故障/超载/帧停顿只退休当前活动代次，不删除同范围持久批准，用户仍必须
主动重新启麦并证明上一代真实释放。没有自动启动或重开。

新增五项实际软件 activation→Capture→签名终稿反例含 native 首审一次、同范围
mute/reopen 新代次免审、OS撤回、在途原 socket 关闭、故障保持持久 scope、
裸取消对象无无限期权限。使用真实 app-private SQLite、合成 driver、模拟 Unix peer,
明确不是真实物理授权/服务。正式可信已安装官方应用、provider 接收配置、
原 Host首决策 admission/IPC 与真实 OS grant 还需接入；当前仍 fixture-only，旧 QA 不变。

同时新 listener 原有诊断增加最多128个成功终稿的无内容耗时窗口：
封口至 ASR 启动排队、ASR 用时、回执至 Host 接纳、封口至接纳，
分别记录 P50/P95 和 sampleCount/completedCount。仅同一宿主 monotonic
相对时长，不保存绝对时间、任务文本、声音、截图、秘钥或身份，不是物理起声时刻
或实机端到端性能；失败/撤权不计为成功样本。后续首路由/首动作/核验时钟按第五批加入。

扩展回归（Python 3.12，已验证官方模块目录）：
```sh
XK_VERIFIED_OFFICIAL_SPEECH_MODULES=/absolute/verified/node_modules python3 -B -m unittest -v desktop.qa.test_native_official_voice_pair desktop.qa.test_native_official_companion_text desktop.qa.test_native_ordinary_cloud_pipeline desktop.qa.test_native_ordinary_long_source desktop.qa.test_native_ordinary_retirement desktop.qa.test_native_ordinary_direct_official desktop.qa.test_official_speech_source_probe desktop.voice.test_continuous desktop.assistant.test_continuous_voice desktop.qa.test_native_continuous_dsh desktop.qa.test_native_continuous_local_recognition desktop.test_dsh_delegation_flow desktop.test_dsh_delegation_host desktop.qa.test_continuous_listening_fixture desktop.qa.test_persistent_interaction_consent desktop.qa.test_listening_speech_wire desktop.qa.test_activated_listening_wire desktop.voice.test_mic desktop.voice.test_mic_clock
```

184 项，172 通过、12 跳过。跳过为环境 AF_UNIX 拒绝及可选公开本地
ASR/LLM/合成语音模型样本/SDK-TLS 条件。包括本轮五项和原旧路径反例，
未调用真实外部服务或设备。

## 后续批次准备：D 多任务和瘦身的实证断点（仅清点，未改路径）

- `desktop/assistant/delegation.py:_db/_row/start/current_in/revise/pause/revoke`
  中 `dsh_delegation` 为 CHECK(slot=1) 单行，start 替换 prior，且
  `host_life.Owner.bind` 的 `dsh_host_life` 同样是单 slot；只改 UI 或变成
  多个 DSH Session 仍会撤掉原任务。`Host._ask_dsh_locked` 将 task、
  _local_reply、完成、unknown Stop、历史 ticket 同时写成单槽。
  正式 D 须在同一档案事务按 TaskID/Revision 保存并复用准确的官方 Session/
  turn 回执，对各 task 进行定向生命周期核查。一个唯一叩问 owner，不为每个
  任务新增 Brain/重复完整运行时；A 必须绕开此委托写入。保留旧单槽兼容
  直到真实迁移通过，不能见到单次 D 配对即宣称多任务闭环。
- 原公开主线 f327a47 的 tracked 工作树实际 1317 文件、25,153,189 bytes
  (23.99 MiB)，不含 Git 历史、node_modules、模型、安装包等。主要大文件为官网
  motion-reel.webm（约8 MiB）与最终 DSH VIS 补丁（约1.8 MiB），不是本机
  实时推理负担，不擅删最终 VIS。隔离复测 npm ci 后 packages/xk-agent
  的 dev node_modules 约865 MiB（非正式发布包、未提交），实际运行内存、
  启动、下载/构建依赖另测。旧 GGUF/llama-server 等未作为新版实时产品目标。
- 旧引用仍在根 main.go/相关测试、packaging/model-catalog.json、
  scripts/fetch_model.py/engine-build.py/prepare_bundle.py/assemble_usb.py，
  CI .github/workflows/portable.yml 与 release-usb.yml 仍构建/下载 GGUF/Go。
  第六批待实际替代启动/发布及回退证据后分组清理；不删历史原件、许可证、
  正式视觉源、轻量 VAD 依赖或用户档案，不把 Git tracked 字节减量冒充运行时优化。

## 第十二窄片：现有 authenticated ComputerSession 首决策 IPC

`ComputerSession.bind_first_ipc` / `receive("kouwen.first.v1")` 是可信 existing
owner 的私有可选接入点；默认未绑定拒绝，保留旧 text/speech/cancel。
`FirstOwnerIPC` reserve 只送当前任务/版本/权限代次、目标 provider 和
text/context/frame 摘要等有限元数据，owner 以真实 reservation 回调核准并回 nonce；
request 回核 exact 内容、授权与短期窗口，同一 provider 不并发重复消费。
首模型 provisional/terminal receipt 分离，C 只返回 proposal 摘要，
原动作和 FrameLease 保持在同一个原 owner；accept 复核 exact receipt/current
authority 与任务，实际 C transfer 成功后才声称本机 claimed；失败/撤销/超时
隔离本请求，不能重发或 reset 其他任务。A/D 不创建 Brain/Session；
D 的实际官方 Session 分配仍由唯一叩问 Host 的后续真实委托入口负责。
不是新 socket 或另一个 runtime，现待原 typed pipe/Host caller 和实际配置的
official keyless provider reservation 接上，当前软件合成已认证 owner 回调不代表
生产真实权限。旧 single-shot 官方 D 不用作首决策 fallback。

当前 replay ledger 的保守容量是隔离工程上限，后续正式长期运行使用真实
Host immutable request/deadline 与过期清理，不得以固定请求次数作为永久授
权产品限制，也不能驱逐有效防重复记录。原 system permissions 和 Stop 不改。

从 clean 9c899c04 公共上游运行当前 `prepare_engine` 的 `*regression.py` 新全组
**83/83**（包括新增 9 项 first owner IPC），MockTransport 和软件 scope/owner；
未真实云、实际 Rust typed pipe 或设备。正式 Host/native scheduler 待接。

## 第十三窄片：真实原官方 ASR 的 explicit native gate（尚未真正启麦）

在原现有 official paired link/lifecycle 上增 **默认 OFF** 的 native listening mode，
旧一次性 text/voice QA 与 fixture v2 保持独立，不通过 reset 旧 spent 或另开
speech service 造持续。受信 installed launcher 才能调用
`main(native_first_owner_factory=...)` 并显式选择 native continuous preview；
无真实 first owner，直接 CLI 在 AppImage/启动/开麦前拒绝。已有正规私有用户档案
仅在所有启动预检通过后打开。无需重复原生审核同持久范围。

Node 从现有 loaded official provider 和配置的 API-key route 仅核真实接收方
和 configured metadata，不读取/复制 Key/reference。实际 native ASR 调用原
`transcribeApprovedOfficialSpeech` 固定官方路径，native v2 signed grant/ready/final
带真实当前 scope revision、receiverConfiguration、generation/epoch/ordinal/nonce/
deadline；旧 v1 和合成 v2 domain 不可互认。Host实际 profile/link 换位或
ready/系统授权下降立即拒旧段、退休声源，原耐久批准不迁入新档案。
原 NativeInteractionConsent/连续 controller/真正 Capture.start 代码入口只接受
exact native link 和实际 private NativeFirstInputBinding；生产 first-owner
reserve/admit 尚未供给时必须不上麦，不回退旧 fixed D 或原文字发送。
公开完整默认启动器尚未切换，真实官方 App/账户/OS/设备必须另经现场验证。

复测：固定官方模块摘要下 Node 20/20；native gate、activated v2 与
listening wire 组合 Python 13/13；原扩展桌面组合含新增 native gate
合计 **189 项，177 通过、12 环境/可选样本跳过**。
真实 Python Capture/Host代码形态、模拟 PortAudio/Unix peer/配置、官方
provider 到本机接收器；未启动真实 AppImage、麦克风或外部 API。
测试真实生产 gate 分支不等于真实模型配置已接通。下一步原 Host
first-owner IPC/实际既有 provider 与 typed owner 接线，最终原 mic icon。

## 第十四窄片：原 C scheduler 与实际 first IPC 转移门

现有 `ComputerSession._schedule_claimed_c` 将可信已完成 C claim 原子映射同一
native task ID，调用原 `FirstDecisionResult.adopt_c` 的一次原 Brain 工厂、
`SessionSeed` 和原 `Session.plan` job，不再走 `Session.start` 或 instant.match。
A/D 不分配 native task/Brain。已结束且独立核验/释放的任务允许同 TaskID
continue/revise 映射同原 native id、新 final 与对应 revision，保真实 history title；
活跃旧 C 任务暂时明确 blocked_active，保留新用户 final 给 Host 后续安全交接，
不能将该状态冒充续接、再发过期提议或停止其他任务。未知 prior outcome 禁复用。

将 `FirstOwnerIPC._accept` 与原 scheduler 接为 async，claiming 状态在等待前
一次性置位，防重复 accept。新增本地 `CExecutionBarrier`：可信 C 调度建立
原 Session.plan job，但必须 actual OwnerReservation.finish(transferred) 成功
才能放行；失败/撤销只退休相应原 native ref 和 lease，零 input。
真正的 Host callback 仍应核 task admission/本次 provider transfer，不能以
fixture bool、renderer 或外部输入代替。新增集成软件测试从真实 existing
ComputerSession.receive、strict MockTransport 一次 C 首模型、IPC claim、
原 scheduler、原 Brain/gate/WireSink 到 synthetic native ACK+实际 ring：
成功 1 次首模型/1 次实际软件 input，失败 transfer 时 0 input，不重试。

IPC replay 由可信 Host 单调 request_seq、原 deadline 有效期内 ID ledger
和 Host immutable reservation 共同约束；不再固定 lifetime 4096 次。原 C
seed ledger 也按有效 deadline 清理，不驱逐有效未过期证明，旧 request 不能续命。
已有的 deterministic/system 权限和输入 lease、独立读回及 Stop 不降。
真实 Host 任务 context/revision、active C 新语段安全排队、原 native typed
IPC 与官方实际 keyless provider 仍要接通。

公开 pinned clean prepared engine 的 `*regression.py` 此次 **98/98**
（实际原输入 acting lock、原 provider MockTransport、无外部真实调用）。
包括新增 C 调度、transfer barrier 成败、异步 accept 重入/撤销、长 generation
防重/超期 4200+ 请求容量反例。软件效果≠真实物理输入/真服务，正式阶段不变。

## 第十五窄片：原 NativePipeOwner 到 authenticated Brain 的真实 typed wire

新 `first_wire.rs` 作为原 pinned Freefall protocol 的 typed schema，通过当前
native prepare patch 进入原 `Client.send_kouwen_first`、`BrainEvent`、
Linux owner_runtime/pipe 和 Windows gui_owner；Python `NativePipeOwner`、
`ComputerSession` 仍用同一个原 authenticated WebSocket/继承私有 pipe，
新增有限 output queue 与结构验正，不新增 socket/runtime、renderer 权限入口。
仅原 trusted owner 绑定即可路由，default 无 first owner/provider 仍拒，C 原动作
与画面不经 UI reply。原 Stop、输入前检查、退出和会话归属不改变。
Host 的实际官方 keyless provider reserve、真实 first ingress、活动 C handoff 等
仍需继续接，typed 消息不代表真实模型或设备执行。

已按现有 CI 精确安装 Rust 1.98.1（官方 rustup-init SHA 校验），使用 clean
Freefall pinned 9c899c04 和原 Linux prepare_owner_stage 实际 materialize：
- Rust core `--test kouwen_owner_speech` 5/5（包括同原 authenticated wire）。
- core `--lib app_wire` 3/3；protocol `--lib first_wire` 2/2。
- Linux 原 `--lib` 默认 feature 113/113，实际编译 typed owner 及 MemTransport；
  本云机无 PipeWire/GIO 开发先决条件，未声称完整 features 或 Linux GUI 通过。
- Python public prepare engine `*regression.py` 102/102（含4项 typed native
  pipe/模拟中间 Rust 转发；真实 Rust的上述测试独立）。
无真实桌面、模型请求或系统键鼠，阶段签核不变。macOS原 Swift wire 尚未扩，
三平台真实 device/UX 闭环留待验收。

### 第十六窄片：Linux 原生唯一麦克风入口（软件验证）

- 原桌宠 `#voice` 仅保留原几何槽，由同一 GTK owner 的可见控件接管真实指针/键盘按下与释放；不新增入口、不依赖 renderer 授权或 HTTP 伪造点击。原生右键保留撤权，正常切换窗口不关闭持续监听。
- 同范围持久授权可再次开麦；显示状态来自当前实际 Capture、代次及硬件释放结果，不将已有授权显示为录音。当前没有可核 readiness 的正式首决策 owner 时拒绝开麦，不能借 UI 声称已接通生产路线。
- 原生槽异常只隐藏麦克风，已校验的原 orb/Stop 等区域不被误清除；完全失去有效控制或窗口退休仍关闭当前代次，不撤掉持久授权。保留原设计的控制尺寸、图形、状态、三槽气泡。
- 软件复核 26 项（25 通过，1 缺 Gdk 环境跳过），Node `--check` 通过。包含当前控件坐标/布局、真实事件契约夹具、原 scope/native listening wire 及撤权；尚未进行真实 GTK、麦克风、模型或真机端到端验证。

### 第十七窄片：活动 C 的继续/改口、原生定向 Stop 与首决策暂存回执

- 原 `VoiceRuntime` 可由既有可信 Host 安装终稿入口；同步交付收据只代表 Host 持有终稿、不是模型调用或执行。A/D 与其他语段不会因 ASR correction hint 携带旧任务字符串而阻断 C；真正 Stop、关麦的生命周期分别处理。
- 活动 C 的同 task/revision 继续/改口：Host 确认实际保留不可变终稿后，冻结原 job/seed；仅保留正待改口的文字与身份索引，不保留旧动作、帧租约、deadline。typed `deferred` 是本地等待读回收据，绝不转交 provider 与 execution barrier，不发旧首动作。旧任务不确认释放或效果未知时不得继续 C；同一源真实新帧、独立释放和旧效果核验通过后，重新用有效帧路由同任务的最新 revision。
- 保留真实任务调度器与同一 native task ID；实际 OS release/error 证明仍缺，现有 native NACK 的空 released 列表和 job.done 都不是可靠硬件释放证据。生产接线继续 fail closed，不拿回调夹具当真实验证。
- Python exact upstream prepared 回归 112/112 通过，含 9 个活动 C/终稿、deferred 不 transfer、禁止复用原帧的新断言。Rust typed protocol 3/3。Windows 独立正确 GUI stage（不是 Linux stage 混用）在 x86_64-pc-windows-msvc 上 cargo check --locked --features owner-gui --lib 通过；这仍是交叉编译检查，不是 Windows 真机输入测试。

### 第十八窄片：公开版官方 rc.4 首决策 provider 核实（文本可行，原图不准入）

- 使用现有官方 LLM 服务的 `agentDefaultModel.currentSelection`、`llm.prepareCall` 和原准备好的单次流，不建立 DSH Session、不创建第二认证客户端；原 wire fence 加独立 no-Session 作用域，严格识别原 API-key provider、模型配置、接收方、授权代次、文本与唯一发送。原有非首决策的官方调用不改变。
- 实际公开 rc.4 DeepSeekAdapter 是 Files-first 图像流程，只有 Files 失败后 fallback inline；不能借故意上传失败、私有 cache 或重注册 provider 伪装成零 Files。当前 carrier 如实给出 `inlineImage:false`，拒绝任何请求中的图像，不静默降级。私有 R9 已安装版本和唯一实际 Host↔官方 carrier 仍待真实接线确认。
- 原官方 LlmRuntime/DeepSeekAdapter 软件 SSE 夹具在内存受控传输下验证成功、截断、已发撤回三种路径，阻断额外 POST、Files、工具/Session、换接收方、过期权限。原 companion Node 回归 20/20，rc.4 夹具 PASS。未调用真实外部模型或读取真实凭据，未将 NativeFirstInputBinding 标为 ready。

- 后续补丁：已匹配原 nonce/header/终稿哈希却在本地 attempt 准备失败时立即返回不含正文的 `not_admitted`，避免用户无谓等完整模型超时；篡改请求仍静默拒绝。关闭官方文本 carrier 时，只有真实迭代器 teardown 或未启动预约清理完毕才允许同一服务重新绑定，避免重复 carrier 或无法恢复。实际 prepared Python 回归 113/113；rc.4 SSE fixture（含重新绑定）再次通过。

### 第十九窄片：原 Host 首决策入口到原 C scheduler 的组合软件回归

- 新 `HostFirstIngress` 通过当前 `CompanionHost._accept_listening_fixture` 已消费的真实 ListeningFinal 契约进入原 Host lock 的精确预约；单调序号、代次、nonce、正文摘要、原 scope、task/revision、deadline 与最小上下文。原 NativePipeOwner typed lane 送首请求；A 正文原 Host 投影，独立三槽暂存不遮挡现有任务/Stop；C 仅报告原 scheduler 已收或 deferred；D 通过原 Session adapter seam 一次派发，不使用固定 D preview。
- 云端 writable 隔离 prepared tree 实际组合 10/10（8 原 Host gate + NativePipeOwner 用脚本回执夹具；另两条走实际 prepared ComputerSession、原严格模型 provider 的内存 SSE、IPC、C 原 scheduler/Brain 与合成输入）。A 一次模型、零 Brain/零输入；C 一次模型首决策、同原调度器的合成输入一次，无额外首步 planner。没有真实云模型、麦克风、屏幕、DSH Session 或 OS 输入。
- 官方可配置的 provider/Session adapter 与现有 Host task registry、原 launcher 和原生 frame/release proof 的真实绑定仍未齐全；现有安装默认启动仍不能宣称统一 A/C/D 上线。继续按原生产路径接线，不建立第二套运行时。

### 第二十窄片：Linux 原 native Client 后端释放证据与冻结（软件验证）

- 仅 Linux 独立 prepare stage 接入原 Client 的 checked handoff release/resume。保留原 user-input NACK 和 Stop 行为；真实后端结果、原 native monotonic clock、已取消 command IDs、frame floor、精确 handoff sequence/nonce 本地形成收据。真实释放错误/部分输入失败成为 sticky unknown，后续空 Held 或空成功不能洗白。XTest 原生 release 检查服务器 cookie / sync；Portal 的 native send/cleanup 失败保持 unknown。
- 旧输入冻结，只有原 owner 同 nonce、更新且仍 retained 的实际帧才能由可信 Host 请求解冻；Host 必须先有相同任务 revision/范围、独立旧效果与帧核验。未接真实 native typed request/receipt 的调用关系前不宣称 C 活动 handoff 完成；尤其不能在单 WS reader 的 receive 中等待该 reader 自己提供回执。
- Rust exact public prepared stage：freefall-client-core strict release 测试6/6，freefall-linux 默认 feature lib114/114（含新增 tracking）。真实 Portal/PipeWire、GIO feature 和 OS 输入释放未实测；没有添加新的审批/授权，不将 release status 当作操作结果。

### 第二十一窄片：实际单屏流的轻量 VAD 限时升频

- 原 ordered VAD onset 回调生成私有 `kouwen.capture.hint`（activation generation、ordinal、active）。无 PCM、文本、截图、模型或 Stop 指令；只交既有 trusted owner 调度队列，不能由 WebKit/HTTP 伪造授权。在完整终稿或该源退休时结束 exact hint；旧 ASR 返回不能使更新语段降频，提示本身不能影响任务执行或让合法语音段失败。
- 原 Linux/Windows owner 的现有 capture loop 保持空闲约 1fps，VAD hint 时约 4fps，12秒有限兜底；终稿/撤回恢复低频（有活动原电脑任务仍保持原任务帧率）。不会新建截图、capture source、Brain、模型请求；只有原已获准的流才能响应。原 Linux speech_end/cancel 不再遗留下无限 preparing。Mac 真机/完整 Host factory 仍待接；实际延迟和编码资源无实测指标。
- 原 native VAD/签名 ASR/Host gate 与相关回归27/27；prepared Python 114/114；Rust App wire4/4，Linux 默认 feature lib114/114 后补实际原 owner burst 测试2/2（合成 backend 一次抓取、不产生 speech/model 事件、恢复 idle）；Windows 独立 owner-gui 交叉 cargo check 再通过。非实际硬件。

### 第二十二窄片：公开 rc.4 官方 D Session 执行入口与持久归属契约

- 使用原 `SessionController.create/resolveAgent`、原 Agent.followup/inbox、原 Session.readEvents；D new 由原 Host 预留唯一 Session candidate（不重复 mint），继续使用原 session + task identity/new revision；实际 pending revise 仅替换确切未领取 message，无法证明 active claimed turn 的公共 rc.4 CAS 时明确拒绝，不伪造安全改口。异常且可能已提交→unknown，不自动复送。
- 仅核对已有合法 workspace/preset/model/会话/真实 task revision 和 goal hash，原完整 DSH 专业执行能力由实际官方 Agent 维持，不使用旧固定 D 预览 preset，不创建第二运行时。查询 bounded message log 与原 request ID 去重；当前 32768 event/ID 安全上界，未来长时需采用 Host 持久递增序列及经核验的增量日志游标，不应将永久耗尽当正常产品。
- 实际官方原 Session+message log 夹具通过（Controller create/resolve/Agent inbox driver 为受控 synthetic）；原 Node20/20。真实官方 App、真实 DSH Session 与 tools execution 未验；仍需原配对 typed request carrier 及原 Host task ledger 的调用入口，不宣称已安装上线。

### 第二十三窄片：原三槽气泡首决策反馈读入

- 原 task-briefing/pet.js 增加独立 exact `nativeFirstDecision` snapshot lane，既有三槽、动效、固定 X 关闭及详情入口均保留；scope 轮换清除旧 projection，普通 A 答复/后续输入不覆盖其他前台 C/D task/Stop。C deferred/scheduled、D submitted 只标等待核验或等待真实结果，未知不冒充成功。
- 点击新卡片只展示该原输入的字面详情（非其他 task 的执行/授权控制）。原 JS 回归与新用例34/34，pet.js 语法通过。实际 Host snapshot 绑定由现有 launcher/Host registry 后续接入，尚未进行真实桌面 GUI 验收。

### 第二十四窄片：同一 Linux 原 Brain/native WebSocket 的真实释放/恢复调用

- Linux 信任原 scope/Drive/授权已成立且支持严格后端释放时才宣告 capability，原 authenticated owner WS 中接 typed `kouwen.handoff.v1`。严查 session、old native task、task/revision/request/scope hash、owner generation、nonce/seq、原 scope 未改变与真实已保留新帧；仅 wire 自己的 NACK 加 exact tag，真正用户 Stop NACK 不变且撤销旧 proof。
- 原 ComputerSession/Brain 通过一个受当前 Session 管理的 handoff receipt worker 先确认 Host 真保留终稿，旧 seed 即时 veto，再实际停止旧任务、等待 matching tagged NACK+ReleaseReceipt。唯一 WS reader 不等待自己处理的回执。独立旧效果/目标与 post-release FrameIdentity 核验仍必需；原 gated plan 在 provider transfer 后等待严格 ResumeReceipt 才能真实开始输入，不额外重抓图或重复首步。
- 不支持 capability 的公共候选仍不算实际 native release；同一 nonce 未知、错误、撤权/明确 Stop 均 fail closed。明确 Stop 后旧暂停不能自动解除；未来安全的终止旧暂停与重新开始需要真实 release/独立 current 证据，不靠创建假 task 或 synthetic success。
- 实际 exact prepared Rust 5/5 typed wire、原严格 release6/6；修正 upstream parser 对未知事件返回 Err 的真实行为后通过。prepared Python 119/119（含新5条 actual Session/Brain/FrameRing/scheduler + synthetic native wire 回执、实际 acting lock，旧测试均保留）。仍未使用真实设备、真实外部模型、真实独立视觉效果核验，不能宣称 Stage9 真机恢复。

### 第二十五窄片：首模型前锁定下一执行版本，避免提前猜 continue/revise

- 原 C continue/revise 的不同 revision 条件曾要求路由前先猜模型关系。现在 Host 可在首请求前真实预留同一旧 task/native id 的唯一下一递增 execution revision，`advance_current` 回调证明原实际预约；模型二者皆可选而无需修改 Binding、hash 或重发。continue 仍同 task/Session，版本只是该新语段执行序号，gap/过期/未获 Host permit 拒绝。旧同 revision continue 保留既有精确授权兼容路径。
- 活动 C 多次语段/改口若锁在同一下一 revision，只能依据 Host 实际 retention order 使用最新不可变终稿；旧同 rev 文本不可重播。root writable exact prepared tree 123/123（新增4条 revision gate/旧语段拒绝，保留原 acting lock）。真实 Host permit 的生产 adapter 接线尚待合入，不增加用户审批。

### 第二十六窄片：原 Host 正式应用接缝、实际授权与本地 D 归属事务

- 原 CompanionHost 的可信 launcher factory 可绑定一个 `NativeFirstApplication`；复用实际 NativeInteractionConsent 持久范围版本、当前 profile/project/OS/visual selection 和已有 native pipe；scope 需要图而 provider 只有文本时不 ready。A 独立答复不绑定麦克风活动代次；C 真实 prior/next revision permit 与现有 scheduler authority callback 对接，VAD capture hint 由同一 pipe loop 非阻塞发送。原三槽 snapshot 接回原 Host，关闭沿现有 owner 生命周期。
- D 新任务必须在原 delegation 同一 SQLite 事务内预留唯一 task/revision、Session candidate、request/goal/scope hash，真实 owner 消费 CAS 后才可提交原官方任务；继续/改口保留原 Session ID，continue 不改原目标归属；unknown/未消费回执不重复派发。未核实旧 session 时不自动覆盖崩溃留下的 unknown。
- 当前公开旧 Host 依然只有原单前台 D slot、一个活跃首模型预约，未实现完整多任务 D manager 或忙时第二语段有界接纳/恢复；不能将被拒语段算自然持续对话通过。真实原 paired Node carrier 和原 C owner 的 callback 尚须接入；仍非安装默认 ready。
- root writable 实际 Host/SQLite/synthetic paired peer 6/6，含原 durable grant、A/麦克风解耦、C next revision、D same task+Session、unknown 与 scope 不支持 inline、capture hint。与既有 Host/native ASR 组合合计27/27；原 delegation/Host 相关回归47/47。未实测外部 DSH Session 或真实设备。

### 第二十七窄片：原配对 bridge.sock 的 native typed first/D 事务

- 原 paired Python OfficialDesktopLink 和原 Node index.mjs native-only 分支复用原 bridge.sock/grant.json；短期 one-use HMAC、payload hash、nonce/sequence、实际 owner peer 核对，D consume 原 Host 精确 scope CAS 在确认同 peer 后才送任务。独立 ASR socket/activation 不受完成、关麦或单请求取消牵连；不引入新 socket/service、Session 伪造或第二 credential client。旧 fixed-D v2 在 native mode 仍不允许。
- 原官方文本 provider/D Session API 接此 transport，实际首模型 Brain 的 typed provider relay 仍需接完，且 inlineImage:false 明确拒绝有帧；status metadata 并非产品 ready。真实 provider/selection 变化应在原 Host 外的已验证短期 metadata cache 刷新，不在 Host.lock 内做 socket 请求。
- Node suite21/21，D fixture PASS；Python 原 metadata HMAC/tampered proof/actual scope consume callback 软件2/2。真实本地 Unix 域 socket integration 在云端实测 socket(AF_UNIX,SOCK_STREAM) 返回 EPERM（即使隔离权限尝试亦然），只该真实环境依赖按既有测试规则明确 skip，不降低断言。不能宣称实际跨进程 wire/外部模型/设备已验证。

### 第二十八窄片：原 WireSink 最末发送和同 owner ACK 的选择性旧效果台账

- 原实际 `WireSink.execute` 最后发送边界只记录 exact cmd_id、原 FrameIdentity、verb/瞬时 keyed digest；不保存命令正文、JPEG、错误文本、长期敏感输入，不另起执行器。原正常 ACK 与真实同 session 晚 ACK 更新同记录；严格 checked release 的 cancelled IDs 明确旧未运行队列，原应急清理不会被已经取消的租约拦截。
- 原首动作已产生的真实独立 VerifiedReadback 直接复用；活动 C handoff 无 unresolved 项时无需额外 effect verifier；有不确定旧发送才在已经 retained 的真实新帧要求 exact per-action proof，不用截图变化/whole-task score/裸 bool/新规划冒充旧效果。缺ACK等真实结果核对，不盲重试；无新增风险评分或逐动作询问。
- root exact public prepared 源与正常 acting lock 回归127/127（新增4项同 owner action ledger 软件测试）；真实视觉效果模型/接收端和原设备输入仍未验收。现有公开 provider 与正式 owner 的 proof 生产接线尚未完成。

### 第二十九窄片：ASR 忙时已有终稿的有界 FIFO，与真实未接纳提示

- 原 HostFirstIngress._turns 原预约容器按 FIFO 保存至多8个已消费、不可改绑的实际 final；一个原始首模型 lane 串行处理，排队者不能提前 reserve 或发模型。原期限/Scope/task/predecessor 仍复核，旧归属改变即明确 queue_retired（未发），不暗自换任务、重试或部署新Brain。已接受终稿不因仅关麦而丢；Stop 单独撤待发记录。待理解/排队气泡在 admission 时按实际时间排序，显示失败不把实际入队回执变为失败。
- 原麦克风界面仅在实际 capture 当前且已知 stream issue 时呈现未接纳、ASR backlog、未确认片段/转写提示，仍聆听，不重开麦、重复审核或投影原内部数据；恢复正常或退出后清除。跨新任务候选的同次模型多 target 预绑定和真正多个 D Session manager 仍未完成。
- 云端 prepared 实际 Host/SQLite/synthetic peer、原 native input/ASR/mic 综合37/37（含两个已接纳 A 随同原持续 D、原 D task/Session 不变，用户暂停麦后已接纳 FIFO 继续；旧 task 变化/Stop 不提前发模型）。气泡 JS35/35；纯软件，不代表真实连续人声/外部服务负载下性能通过。

### 第三十窄片：原 Linux 同源轻量帧与可选局部真实细节

- 原 LinuxOwner 使用每原 capture backend 固定 light cap1280 / 原 JPEG70，旧 CLI/global 默认1920 保留；原 integer box scaler 使 1920×1080 屏实际 960×540（四分之一像素），不声称四倍网络/时间收益，OS原屏读取仍有成本。仅一次原 RGB→原隐私 mask→主流编码，不多重编码或改变活跃租约映射。
- 可信 local detail 仅在当前 latest full frame 上 arm 一个 ROI，下次原正常抓取从已经过原隐私遮罩的真实 RGB crop（不放大低清 JPEG），cap1920 / Q85 / 面积及字节硬上限；主帧尺寸/seq unchanged，不把 ROI 当全屏点击坐标或偷偷给模型多传图。默认零额外 ROI/编码；实际 Stop、异常、scope变化或 stale frame 退休并禁止再次取用；root 增 capture 后 take 前的 scope/privacy 双核。
- DeepSeek 官方公开 [图像接口](https://api-docs.deepseek.com/zh-cn/guides/vision/) 与 [Anthropic Messages 兼容协议](https://api-docs.deepseek.com/guides/anthropic_api/) 确认 Flash 可以在同次模型请求中直接 base64 JPEG；目前公开锁版 SDK rc.4 Files-first 是障碍，不把 API 文档当作原实际配置已验证。局部 detail 尚无获准实际模型消费者，待合法 inline provider/Host 绑定；Wayland Portal 原密码管理器枚举限制仍存在。
- 实际 prepared Rust core native same-source detail 4/4（含新增 capture→take 过渡 scope 变化），freefall-linux 默认 feature lib119/119（新增真实 mask/crop/JPEG像素测试和原 owner burst）。非真实设备性能、非外部服务，仍需实测。

### 第三十一窄片：原 Brain 与原 Host 配对官方服务的 no-Session text relay

- 原 FirstDecisionAttempt/DecisionTurn 仍是唯一首决策解析/claim；同原 authenticated Brain/native App pipe 新方向严格 typed provider 流（request/delta/terminal/withdraw，不含 key/raw命令/图像）。Host 原 active-turn authority 核对原 prompt、context/hash、scope/recipient config、唯一消费；通过已有 OfficialOwnerAccess 的 verified pair relay 实际软件 SSE 正常结束证据，不伪造 HTTP timing 或额外 Brain。first/D 精确 op 撤回，避免同 ID 误关闭其他已接纳任务。
- 该公开 rc.4 relay **只能文字**，有帧严拒绝；不是统一图文正式路线，也没有真实 startup capability/authority 注入默认启用。官方公开 Flash 两协议本身可 direct inline；当前 SDK Files-first 无公开 per-call 禁止开关，另行明确的原 direct provider 配置可能是合适零 Files 路径（必须显式授权 scope/recipient 与实际配置，绝不读/复制 DSH 凭据或静默换路）。
- root 最新 exact prepared Python132/132，原 Host/native/pair软件综合34项（33通过、真实AF_UNIX环境权限1跳过）；Rust 原 owner speech/first6/6、协议4/4、Linux默认lib119/119；Windows owner-gui cross-check通过。原实际外部模型、屏幕及授权本机未验，须明确区分软件候选与生产接通。

### 2026-12-29 03:11 负责人最新正式产品裁决

负责人明确选择「首脑用官方 DeepSeek 直连接口，DSH 保留专业执行」。据此更新
本独立分支 [UNIFIED-PLAN](UNIFIED-PLAN.md)：原 Freefall provider 的 DeepSeek
Flash 官方 Chat Completions 单次内联图文作为正式首脑，仍是唯一 Host/Brain；
用户在叩问本机单独配置首脑 Key，ASR / 首脑模型 / 原官方 DSH 等收件范围在
首次启麦一次明确确认、持久可撤。同范围不重复问；旧授权不能静默扩大。原
keyless rc.4 text relay 已验证的工程价值保留但不再作为默认首决策，不自动
降级已获准视觉请求。开始真实启动、scope 迁移与原帧绑定的生产接线；不调用
外部真实服务、不读用户真实凭据/本机，本分支所有软件测试不写成真机结果。

### 第三十二窄片：原 native main frame 的真实源尺寸、时钟域与布局 sidecar

- 原一次 Linux 抓取/遮罩/编码已产生的实际 source dimensions、编码尺寸/region、
  frame seq、布局 revision、capture epoch、scope/source ref、原时钟 metadata 进入
  原 `media.frame.meta` 私有可选 `kouwen_geometry`，仅已认证 native owner，
  原 CLI/非新 owner 不受影响。X11 实际同步 grab 前取 Linux CLOCK_MONOTONIC
  保守采集边界；clock_ref 由本机 boot/time namespace 真实标识求摘要（不出模型）。
- Wayland Portal 原缓存 raw frame 保留真实 producer seq/observation，不把读取缓存
  或 Host 收到时间冒充 fresh capture。当前尚无 compositor PTS 与 Host 单调域的
  可信证明，`captured_mono_ns=null`，严格 C FrameIdentity 不得生成。只在真实
  源时域证据成立后才启用 C；禁止用抵消或估计填假时间。
- 实际 native frame geometry Rust core2/2，Linux默认 lib122/122；云端
  `/proc/self/ns/time` 真实不可用（ENOENT），测试确认 strict clock identity
  必须返回 None，有完整实际命名空间的环境仍核 exact hash 与 monotonic。
  软件运行并非 X11/Wayland 真机捕获；Python 原 FrameRing 真实身份工厂、实际
  Host factory/已授权直连模态输入仍待合入。无新增截图、编码或用户审批。

### 第三十三窄片：原 Python FrameRing 的实际 native 帧身份工厂

- 绑定原已认证 ComputerSession、本机真实同一 monotonic clock_ref、owner generation 与
  原 WS sidecar/capture capability；从原实际 binary-JPEG FrameRing 与 matching metadata
  建立 FrameIdentity/FrameMailbox/原一用 FrameLease。缺 meta、scope/layout/epoch、
  原 source dims/encoded dims、SHA、时钟/seq 错、guard 或原帧未保留时不猜；现有
  授权前预准备的合格原帧可直接复用，无额外屏幕抓取、重编码或第二模型图。
- 缺原图/Portal无已证明 capture PTS/云端 time namespace 缺失时保持严格 C unavailable。
  默认 exact target 比较对所有中间 heartbeat 的目标映射与原实际图像做保守核对，
  已证明变化后再复原不复活旧 lease；后续需要更好的同源独立目标证据避免不必要等待。
- root exact public prepared Python139/139（新增7条真实 Session.media/FrameRing
  软件帧工厂、伪时钟及 scope/layout 反例）；此前广泛当前桌面相关回归173项
  168通过5环境/样本跳过。仍非实际用户 X11/Wayland 或外部 API；正式 direct 首脑
  owner factory 与 Host 真实授权 typed claim 正在接入。

### 第三十四窄片：正式直接首脑 provider 与独立范围版本、typed Host 真实选择

- 负责人批准的 direct DeepSeek Flash 官方 Chat Completions 使用原
  DeepSeek/OpenAI-compatible provider，单次主 JPEG Base64 inline、thinking off、
  严格完整 SSE；独立明确用户本机 `KOUWEN_FIRST_DEEPSEEK_API_KEY` 配置，不读取/
  复制 DSH Key，不默默用默认 Key/任意 base URL 或改模型。不使用 Files。
  provider 可在真正 C transfer 时由同一原 owner 生命周期保留；不新增 Brain/模型栈。
- 原 InteractionScope 持久授权 schema2 区分 ASR/direct 模型/原官方 DSH
  接收方；用户第一次开麦仍只做一次范围 review，明确新范围才迁移旧记录，未扩权
  的历史 v1 保持可核历史行为，不复制旧凭据或假造新 scope。
- 原 authenticated typed IPC 兼容 v1 历史字段：真实 Host 已审 scope 在原
  reserve signed-header digest 中包含 `direct_grant`（配置指纹、屏幕和输入范围、
  D recipient config、allowed route/relations），模型后同原 accept 携带 exact
  `direct_accept`（任务/版本/授权代次/帧哈希与模型 receipt hash），由真实
  accept_authority callback 证明选择，不从模型字段生成权限。无 callback、
  配置/范围或 receipt 改写、未知接收方均拒绝；无额外模型请求或用户对话框。
- root exact prepared Python143/143（direct实际原provider+synthetic inline/SSE
  等、explicit direct grant/accept）；真实原 SQLite 持久范围与 Host/native ASR
  组合43/43；Rust strict typed protocol5/5、原 owner speech6/6。真实 external
  direct API / 凭据和本机未验。下一步原 owner startup bootstrap、C scheduler
  真实 callback、独立 D receiver/任务队列；默认安装仍未 ready，不能先启动未获准屏幕。

### 直连原生 Owner 首次 A/C/D 接线（软件回归，非发布）

- 原 `ComputerSession.create` 在经实际 owner generation 选择官方直连后安装 `DirectOwnerBootstrap`，使用唯一原生 FrameRing/FrameLease 和原 provider；未选直连保留原预览入口。Host 通过原 authenticated first IPC 显式授予/确认匹配接收范围。旧消息不能在直连会话中偷偷绕过统一首决策。
- C 的首动作使用实际原 `DirectCScheduler` / `CScopedScheduler`、原 SessionBrain、原输入租约/acting lock 及 WireGate。模型提议的同一条首动作只走一次真实原 planner seed；独立效果核验并入原结构化核验请求，不增加风险评分。C 声明回执带精确 NativeCTaskRef，不把排队视为执行或完成。
- 实际准备源码（固定 Freefall 上游）软件回归 159/159，独立 C 回归 6/6；其中 5 项原 ComputerSession.create 集成 fixture（A/C/D、缺帧、陈旧授权），使用严格 SSE MockTransport、合成帧与原生 ACK wire，实际文件锁在临时 HOME 内验证。不是外网 API、用户授权、真实屏幕或鼠标测试。
- 开发未完成：真实 GTK 启用/一次授权后的 OwnerGeneration 启动和实际接收方 capability、保留 native task 的继续/改口、实际 D 多任务生命周期、Wayland 来源证据。须实测：官方 ASR/DeepSeek/D 服务、Linux 实际输入与画面验证、端到端性能对照；当前无性能提升实测值。

### 原生屏幕流选址和 Portal 诊断（软件通过）

- Linux X11 显式选定真实 RandR 显示器 ID，原 Session.create 的显示器顺序对齐实际选中项；原名字、outputs、几何冻结，热插拔/重排失效时不获取伪新帧、不提交输入，release 不受阻。
- Wayland 只从同一原 PipeWire 0.9.2 流的可选 Header 元数据和真实生产者来源保留诊断：PTS、seq、源内存类型/时间域等；PTS 不是已证明的捕获时间，不据此签发严格 FrameIdentity。未开启第二路采集或额外截图。
- 软件回归：原准备源码 Python NativeFrameFactory 与实际首决策 14/14；Rust core 几何 2/2、显示器选址 2/2、Linux lib 125/125。PipeWire feature 编译、真实 compositor/OS 权限与设备仍须验证；云端缺 libpipewire/spa/clang，不能宣称真实 Wayland C 已可用。

### D 官方 Session 独立生命周期（软件测试）

- 沿现有 authenticated bridge.sock 的单一 owner carrier 读取原 rc.4 Session message/inbox 生命周期；实际提交 proof 绑定 insertionSeq，兼容旧 proof。按 task/revision 保存真实原 Session 状态、Stop CAS 和 readback，已提交不是完成。原官方模型/effort/接收方与首脑独立。
- 对实际排队中的原 inbox 项执行精确 Stop 并读回；处理中 Stop 未知不假宣称，也不影响邻居任务。官方状态与三槽气泡/任务列表按真实状态投影，保留视觉上限。真实官方账户接收方元数据与 effect 仍由原服务校验。
- Host/SQLite/授权测试 43项（42通过，真实 Unix socket carrier 在云沙箱不可用的1项跳过），Node/briefing 27/27，原 rc.4 Session log 合成实际代码 fixture PASS。这里未调用外网模型、未读真实用户 Session 历史；真实任务完成和 Stop 待服务验收。

### 实际安装预览启动链与一次授权（软件通过）

- 原 CompanionHost 的 `PreparedNativeFirstBinding` 现有明确安装配置入口 `python -m desktop.qa.native_direct_entry`，仍调用原 `native_official_companion_text.main`。显式已验证解释器/原生可执行文件 SHA256、独立原 runtime home、同既有官方工作区/agent preset、独立首脑环境变量（不复制官方凭据）。没有启动第二 Brain 或第二只麦克风。
- 真正点击开麦 → 原持久范围审核 → `OwnerGeneration.launch` → authenticated 原生 inherited pipe 的 typed direct consent → 实际选定 OS 范围与 child 自身接收方/代次 attest → 原 NativeFirstApplication attach → Capture。未审核不启动，旧 consent 文件不自动写，缺帧/OS权限不偷降级。语音静音不关已接受 owner；彻底撤权立即本地 veto，必须实际进程释放才能重新启动。
- exact C Stop 软件验证：错误 native task id 不停止现任务，正确 id 停止该任务且原独立 pending A 完整答复。避免 Stop 误撤 A/D；活动中 C 挂起的旧任务映射续接后续另验。
- 路径软件 fixture 2/2（真实原 Host/profile、NativePipeOwner typed wire、原应用与持久授权；显式模拟 subprocess/OS 与 local D meta，不读取用户凭据、音画或网络），授权、原 Host 32/32，原 Python direct fixture6/6，native control+owner generation+原 direct bootstrap17/17；Linux126/126、core owner6/6。当前是明确安装预览入口，不是已发行真机；Wayland strict frame provenance 仍阻塞 actual C，C后续与界面继续联调。

### 原 C 同任务连续指令与改口（实际代码，合成服务/设备回归）

- 已结束且**独立核验**的原 C：Host 保存私有 `claimed.native_ref` 的实际任务身份，下一次统一图文首流的 `direct_grant.prior_c` 明确绑定旧执行和下一 revision。原 scheduler 激活同一 native task，原 plan 复用发送记录与授权上下文，当前首提议只执行一次。拒绝错误旧识别、未解决的旧输入和已停止任务。
- 仍在执行时的继续/改口：Host **先**保留已接纳的原语段，才在已鉴权的 `direct_accept.retained_final` 确认。原 owner 有且仅有这份确认时才冻结精确旧任务，走既有 release 及 NACK。真实效果不明不重试；若 ledger、原生释放、独立新帧与范围均有效，按同原语段/任务/修订和**新请求号**在新画面重观察，再通过原生 resume 回执恢复。被废弃的旧提议不发送/重放。只有活动任务需重新确认已变的场景，空闲且有准确结果时没有这一额外往返。
- 待释放时首决策 FIFO 立即空出，普通 A 可直接答复；未保留不打断旧任务，Stop/过期只清理相应待更新，陈旧、重复或伪造回执不重新路由。已有气泡区分已保留、重新观察、结果不明、停止和过期。
- 试验使用固定 Freefall 实现、临时 SQLite 与 HOME、原文件锁、合成 JPEG、MockTransport 和 typed native release/resume wire。不是云服务、真实键鼠/音画、性能或跨平台验收。未决已发送动作不能自行当成成功；当前该 case 明确维持不执行，并呈现为未核验。多目标新任务/真实平台/性能仍须分别验收。

### 视觉连续流与真实 native ACK 同一时域（软件）

- 原单一 JPEG 流正常先 JPEG 后 meta 的极短窗口，仅允许同 epoch 已完整验证且仍保留的 frame witness 保持已提交的 SSE；不签发新租约或新帧身份，不增长 frame age。新模型图、C claim 和最终 post 仍要求严格完整最新帧；Stop/hold、变范围、序列异常、过期立即退休。
- 支持经当前原真实 Linux owner 发回的 `kouwen.command-clock.v1`：native 命令实际返回之后采 monotonic 上界，严格 readback 仅接受同 clock 的真实 frame capture lower bound 不早于该 ACK。缺 stamp/clock mismatch 时不伪造证据，不重放旧动作；旧客户端兼容原相对时域。Portal PTS 未证不启 strict C。
- 原 Prepared Python visual/strict clock/joint software 33/33，进一步原 Host/C联合时钟和异步取消回归18/18，Rust 原 command clock 3/3、Linux126/126；原 C连续整批 prepared167/167、Rust protocol6/6、renderer7/7。仅合成 HTTP/设备与原实际 code，真实服务/设备/性能待验。

### 显式无屏授权与独立 D 可用性（软件）

- 仅用户明确选择 `--native-no-screen` 时启用同一原 authenticated Client 的真正 NoScreen backend：无 Capture/Input/AX、空真实显示器清单、不创建截图或模拟帧，原严格首请求只可 A/D。普通已选屏路径即使 OS/帧缺失也不自动降级。原 typed Gate 验证 child 的实际 no-screen capability 与空目标。
- 已取得真实 D 接收方元数据的持久范围不因临时 DSH busy/metadata expired 擅自打断 A/C；D 新提交仍必须 fresh exact descriptor、原官方 Session 与真实接收方检查。若真实签名接收方变化，旧范围立即失效/需要重审。D/Stop 只抢占原 carrier 的确定只读 metadata/观察，不能抢占另一个 D/首请求。
- 原 preview/consent/gate/首决策 Python 29/29，read-only priority 3/3（含24 subcases），原 Rust Linux127/127（包含实际 MemTransport 无屏代码软件 fixture）。仍未开启真实麦克风、外网 API、屏幕或操作设备。

### X11 精确选屏、持久 scope 与原生签名一致性（软件）

- 原 native 只读 `--list-owner-displays` 校验真实 RandR monitor/connector、可安全校验 EDID 摘要、几何/拓扑，不打开 capture/input/Brain。实际安装预览入口仅接受真实预检列表中用户显式选取的 id + signature，拒绝数字猜测；`--native-list-owner-displays` 与 `--native-display-signature` 仅本机元数据。Wayland/无屏不用伪造签名。
- 原 GTK 同一次范围审核显示真实选中名称（仅本地显示、非持久字段）；非秘密签名进入 scope schema3，兼容旧 schema1/2 原 canonical，实际目标变化重审核；原 child 启动前/鉴权后再次核同 signature，原 FrameMeta、authenticated first grant 和 DirectPermit scope/current 同一目标。初始错误/缺签拒绝不污染后续正确范围。
- 软件根回归 scope/metadata/pipe/app 54/54，进一步真实原 direct first/IPC/installed fixture42/42（实际合成签名匹配才允许、错误/缺签无模型无输入），原 Linux lib 129/129、core frame geometry2/2、Linux native bin cargo check、Rust first_wire7/7。原主机已有 Wayland 预览 UI 条件和 native OS picker 不变；真实 X11/Wayland 整体 GUI、实际硬件及外网尚未验证。

### C 真实状态到原三槽气泡（软件）

- 原 plan 实际进入 b.run 才发 running，原任务完成结果必须与独立 VerifiedReadback、同任务 seed、效果证明和完整已发送 action ledger 一致才发 verified；一个原 task.updated done 或 native ACK 均不足以判成功。内部 killswitch/未获 ACK 归 unknown，不伪称用户停止；真实取消/挂起分别反馈。严格原已鉴权同 lane 绑定 request/nonce/header/NativeCTaskRef，迟到旧修订不覆盖新任务，保留独立 D 和 A。
- Software: 原 joint/Host/direct combined48/48，原 prepared182/182，Rust wire8/8、原 renderer8/8；合成实际原执行器/HTTP/设备，无真机。C5 单独 fresh pinned Linux 构建验证发现 witness 依赖 Portal diagnostics，调整 staging 顺序以保障 clean prepare；不盲信增量工作目录编译。

### 原生自适应核验等待（软件）

原 Linux owner 在真正成功的 native mutation/open submission 后仅提前安排同一个现有屏幕流下一帧（ACK 后约75ms且最小125ms间隔，耗时慢的采集自动保留上张 encode/grab/transfer 代价的两倍下限）；idle 1FPS/语音 active 4FPS 不变，当前 deadline 与原 WS pump 同步而不固定多等50ms。纯释放/移动无效、失败、不确定结果及无屏不触发额外画面，不新增源/截图/模型调用，Stop 仍先观察。原 Rust Linux 131/131 包含 actual original MemTransport deadline/wire fake device 证明；真实 CPU/帧延迟改善仍未测。



### 只读性能观测：原 Host 首请求与官方 ASR 的本机汇总

在可信 native 启动器的 `--confirmed-native-continuous-preview` 增加
`--local-aggregate-timings` 可在退出时打印一条 JSON；不加标志默认不收集首路由统计。
此路径不新增麦克风、server、provider、HTTP endpoint 或远程遥测。固定指标名、按文字/语音
分组，计数是各边界真正到达的累计值；每项时延保留最近128个样本（nearest-rank P50/P95，
含样本数），没有出现的阶段不造0ms。没有原始音频/图像、文本、Session/请求/任务ID、Key。
只在显式请求汇总时排序，不在 Stop、SSE token 或音频帧热路径做磁盘I/O。

`queue` = 已完成本地接纳到原 Host 开始处理；`reserveIPC` = 开始处理到原 Owner
保留回执；`requestToRoute` / `requestToA/C/D` = 请求写入开始到 Host 看到首标注/
终态；`admitToAPublished` / `admitToCScheduled` / `admitToDSubmitted` 是三条
不同终点。**C scheduled 不是原生输入生效；D submitted 不是专业任务完成；
requestWritten/submitted 不是 HTTP POST。** 旧语音源已有 queue/asr/host/
sealedToAccepted 的采样，直接复用最近一次激活，不把没观察到的阶段填0。
真实 HTTP 发送、物理输入位置、动作后效果、Files 调用和整机 CPU/RSS 仍须各自原边界
验证；软件 fixture 上的代码通过不代表外网、真机或吞吐提升。


同一原生语音源同时计两类端点：最近128条已封口语段的最后有声本地判定至封口
的单调实耗，以及真正连续静音帧数 × 源 BLOCK_MS 的音频尾长。两者不同：设备/
驱动缓存和读队列会影响实耗，不能将任一冒充真人口型或语义断点。只在正在交付
且已被原 Host 真正 claim 的同一 ListeningFinal 上，把这两个本地绝对时刻临时
绑定到原 _Turn 计算 voiceSealToRoute、voiceObservedToAPublished/CScheduled/DSubmitted，
不发 IPC/模型，不复制音频、不重取语音权限、不拼接不同样本的分位数。静音零样本
保留 null，不报“0毫秒”。ASR 耗时仍是既有完整转写调用观察，非纯网络耗时。


### 原生 C 与原始 HTTP 发送边界（同一项本机显式观测）
可信实际启动工厂在用户选择 `--local-aggregate-timings` 时可将
`local_timing_sink=core.record_native_timing` 交给原 `OwnerGeneration.launch`，未选不传。
原 provider 在实际创建 HTTP 请求后、调用同一 httpx 客户端 send 前计 POST 尝试，
区分 first/continuation/verify、响应头、流耗尽及经严格 SSE 验证的终态；网络尝试不是
服务端接收或推理成功。复用原有 headers/token/done 单调时钟 mark，无第二次推理、HTTP
客户端或截图。不把 first 侧观测不到的 ASR/DSH 传输或 Files 调用计为 0。

源帧龄、reserve 至首输入 intent、intent 至真实原生 ACK 接收、ACK 后至下一
intent 和 ACK 至原独立效果核验，直接位于原 FrameLease/ActionLedger 链路；不计
清理/release。intent 是原输入写入前最后准备位置，不等于 OS 已操作。发送 JPEG
统计原压缩帧字节合计（非base64/HTTP总字节）。窗口128/nearest-rank，
sample 中时延 p50/p95 单位毫秒，jpegBytes 是字节；只输出计数与数字分位数，不传
原图/文字/凭证/命令/用户身份。采样不作授权或任务完成依据。可信子进程退出时经已
存在的 stdout 返回最多一份严格数值字段的结果；异常退出没收到则 null，不伪造 0。
软件回归使用严格 MockTransport 与真实原命令回执代码，不宣称真机、外网或提速。

51 原 computer_state 的精确 verified 终局另记 reserveToVerifiedTask；running、unknown、stopped、handoff 独立计数不作完整任务成功样本。此值从同一实际原 reservation 到已核验终局，仍不等同末次人声到任务完成。

### 综合性能样本采集回归

实际 installed native preview opt-in `--local-aggregate-timings` 已接原 Host/Capturer/官方 ASR/原 DeepSeek HTTP send/strict terminal/native input intent/ACK/independent effect/actual verified C task boundaries，并读取拥有的 Host、官方与原 child 进程根 RSS/CPU；最近样本 P50/P95、样本数、计数，不收正文、密钥、原图、语音或设备私有资料。默认关闭，不增加模型往返。CPU/RSS 是直接进程根而非机器总量或完整子树。明确证据类型：root fresh pinned prepared183/183，Host综合80/80；独立组在原51精确基线上 fresh full engine397/397、Host153项150通过3环境跳过。测试中的时间是 MockTransport/合成软件耗时，禁止当作真机速度或20–35%达标。

### 启动/退出异常与真实最终输入释放

首次审核后实际启动原owner但麦克风 Capture 启动失败时仅退该新owner，保存合法持久范围；同范围恢复失败与一般mute不打断原有C/D。原 official paired process handle异常退出时不继承陈旧签名状态，attach未成功时清原 watcher/ingress，实际 release 流程可重查。显式范围撤销与偶发native/ASR失败区别处理：专业D已接任务不因屏幕断线整体宣称停止。原 Linux direct final Stop 只有实际backend release proof且无单调unknown、held空才发送确认/正常结束；异常Drive已reap但输入释放未知在本次进程阻止新owner，不伪造成功；无屏/Guide与权限前未允许输入按实际reap确认。需用户真机查 OS 释放；root Python综合84/84、Rust真正原 release fixture7/7、Linux131/131，仍为软件测试。

### V2 真实统一多目标首请求与任务归属（软件）

- 闭合原 HostFirstIngress/同一 configured DirectOwnerBootstrap/原严格 SSE/原 C SessionBrain/官方 DSH 的同一实际运行路径：一次首模型请求绑定不可变 fresh request + bounded authorized TargetSet（最少 alias context，与实际 TaskID/Session 证据分离）。V2 首回执/accept/claim/状态、retained final/reobserve 均实际强绑定 manifest hash、原 nonce/request/receipt 与独立 selected ExecutionRef；V1 保明确兼容，不重新构造/替换原 Binding、不把另一路 target 指令当作当前权限。
- Native C 真实 oldTask continue/revise 使用同原 native ID+新 revision/保留实际输入及核验账本；活动中改口先 exact parent 原语段 retained→旧输入真实release/读回→同目标新图重观察→原 resume；普通 A 与专业 D 可在等待时继续。旧C 只有实际 verified 终态才同时开放独立 C/new，正确新 TaskID/nativetask；active/unknown 不把旧操作当成完成。C/D 的 Stop 只影响 exact selected request/target，不撤同一尚未分类的 A。
- D V2 实际选择原 keyed native session/prior CAS、实际 dispatch 与同一现有原 Session 生命周期及独立回执，多个原 Session 不串归属、不重复预留/派发，A 仍不建Session。原未迁移的 legacy slot 保明确旧兼容。
- Opt-in Host 计时同样记录 V2 actual reserved/requestWritten/terminal/claimed、A published、C scheduled/deferred、D submitted/unknown/denied；首脑HTTP实际发送与任务独立核验仍由原边界采样。重新观察不是重复执行，不声称首动作/真机速度已达标。
- root 原 prepared V2 定向93/93、clean fresh runtime204/204、Host综合130/130（含6项原 C/D/A 跨组件 joint 与真正已核验后独立C、新旧D同原 Session），Rust原 first-wire12/12、native core6/6；均软件 fixture（原 SQLite 与 Freefall/rc.4实际代码+合成 upstream/设备/服务），非实际外网、真人/物理输入或性能验收。

### 实际 installed factory → 原 V2 端到端软件联合证据与启动分段

- 新 joint fixture 通过实际 `DirectNativeLauncher` 的 scope/gate/authorize/claimed callbacks（不替换这些权限回调）、原 Host/SQLite + NativeFirstApplication + NativePipeOwner + 原 prepared ComputerSession/strict SSE/文件锁/原 action ledger。合成进程/OS、MockTransport 与原官方 D carrier fixture：A一POST且零Brain/DSH；D一POST+唯一专业提交记录；C/new 与同C/revise 各一首流+一独立效果请求，合计6 POST，唯一各一个实际软件点击、同原 nativeId rev2、fresh request Binding 不重标任务，真实原C verified卡/strict ACK 与帧 clock 一致、D仍独立。原 installed 撤权路径确认软件 release。
- opt-in 本机启动分段：实际配置校验、原AppImage预检、实际spawn到官方D metadata/首次scope观测、持久范围审核完成到新原native进程返回/typed Gate ready、warm同owner复用、原Capture实际arm+attend；不把UI可见或新进程误作OS冷缓存，不生成无语段ASR或模型POST，纯键盘/失败没有伪造Capture成功样本。
- root installed joint1/1、综合 startup105/105；旧完整软件与真实平台验收边界不变。

### Wayland 现有 owner 的真实本机验收诊断（不授权 C）

同一原 Portal/PipeWire stream 的 exact selected source/node/registry 初始绑定、MemFd 无modifier、真实 producer Header/PTS/flags、原 compositor 实际加载 ELF digest（非路径/PID/图片）、同 native ACK upper bound 及实际前后观测分开记录。当前 reviewed source contract 的候选为 GNOME Mutter 48.0 monitor/MemFd；尚无用户实际 reviewed artifact SHA 的可信预审和连续 producer binding 证明，实际 PipeWire feature/硬件未验。因此报告强制 `installed_artifact_reviewed=false`、`continuous_producer_binding_proved=false`、`strict_readback_accepted=false`，不因为 timing consistent 突破 strict input/readback gate，也不为诊断发动作/另抓屏。

主控真实试验时选择原 `--local-aggregate-timings`，退出的独立 `kouwenLocalPortalDiagnostic` 本机JSON字段是该实际 private inherited pipe 最后已核形状的**诊断快照**（不是当前授权），仅本机输出、没有原图/正文/key/路径/PID，不默认采集外发；无实际报告为 null，新owner清以前快照。真实Wayland在首真实帧即可有 provenance；没有实际原授权输入时ACK为空，禁止为采报告绕过 strict C。root Python27/27与opt-in release后export1/1，实际原 native core diagnostic test1/1、Linux lib134/134；真实PipeWire feature和compositor现场证据仍待主控。

### 原 C 转移到原生执行后、Host claim 到达前的 exact Stop 竞态

在实际 installed native factory 软件贯穿复现原问题：首决策真正转移至原 job、Host 尚未收到 claimed，真实用户 Stop local callback accepted，原 job 却3秒未结束。修复保留唯一当前实际转移的 C permit/nonce/header/manifest/selected native ref/job/seed —— 只允许同 exact 用户 Stop 撤该原 task；其他 A/D、错误 nonce/hash、旧 revision、未知普通撤回均不能误停。原 ack queue/发送故障针对 exact transfer 而非范围外其他任务。原联合实际复测错误 nonce/targetset/header不影响job，正确用户Stop在迟到claimed前真正撤原job且邻A仍答、0 click、迟到claim不复活。root Host/installed/IPC/direct78/78，独立完整 prepared204/204+Host86/86，非真实设备。

### 原 GTK 键盘与 Stop 实际入口（软件）

不让原 renderer HTTP mint grant：原 WebKit pet keyboard/#stop 仅投影真实 native slots，原 GTK 同窗口/设备/layout/time press+release 的实际用户手势进入本机一次性 dialog ticket 或 exact task stop。首次键盘提交使用同一范围review与原Owner prepare，`text_only` 明确不启动Capture，成功后局部麦克风veto保留已审核原owner；随后同范围实际开麦不重复review。取消/reload/serial变更撤迟到本地手势，不影响已接任务。原右键菜单备用。

Stop 仅从原 exact native C observed status（不是上下文）、V2 actual selected execution target/confirmed retained ref 和原专业任务所有权获取选择，而不使用 fresh候选request代替实际任务；D unknown可本地精确撤回，未确认的 Stop不宣称远端成功，原官方工作台能力保留。视觉/GTK输入法/真实点击待真机。root actual Host/consent/native slots/installed joint113/113、renderer8/8、JS syntax；原软件fixture只替代实际Gtk dialog呈现与设备/外网，仍核真正当前手势predicate。用户控件不是模型或安全权限替身。

### 实际起声冷连接与持久原Stop入口

原经过实际用户review/OS typed Gate 的 current activation VAD hint 通过既有 private native pipe/原 authenticated WS 给原 DirectOwner 同一 HTTPX event-loop pool。仅固定官方 HTTPS根、尚无该pool的首次冷代次 HEAD一次，无 key/音/图/正文、2秒上限，不是ASR或模型POST；真实reserve/结束hint/Stop/revoke/close立即取消不等待，既有pool/失败/重复hint不重试。原官方ASR global fetch保持原完整语段请求，不制造预热ASR。用户review说明 HEAD 本身可能暴露连接IP、UA、时机；真实提速不由此保证。原顶部/本地Stop当前原C/retained和专业任务 actual choice，不因三槽A简报挤掉真实C而消失；即时键盘拒绝直示未提交。root warm+UI联合121/121、Linux134/134；独立完整源码 Engine428/428及Host192项189通过3环境跳过，仅软件。

### D 明确未接纳的修订与旧实际任务归属

在当前 revision2 被官方明确 not_admitted/no proof 而上一 revision1 已实际提交且仍运行的情况下，不因本机单调 revision2 记录就遮挡旧真实 Session。仅紧邻 exact old proof，同 profile/project/owner generation/authority epoch/Session/config/descriptor/submission hash 全一致，可保持旧 revision1 原观察/精确Stop入口，与明确失败的新revision2分别显示；不回滚/复用原请求、不改变旧 proof、不自动从失败/unknown重新派发下一任务。未知或不匹配不做旧proof推断。实际 GTK 本地停止从原 app.view / pending exact helper 选择真实 revision，作用于已确认持久目标，而非未分类文本或其他任务。原当前停止仅本机请求/真实 pending readback，active官方接口限制造成 unknown保持。root真实软件SQLite/Host/installed/原V2联合112/112。空显式首脑key在scope review前即不准备，不读其他凭据/不输出值。

### 可见真实目标、慢设备刷新与本地Stop反馈边界

- V2 fresh request 的原 waiting 卡仅在真实当前同request admitted proof 才一次性绑定实际旧 C/D target+next revision；不重绑A、不复活迟到旧态、不显示双份假任务；D definitive拒真实旧任务卡与失败新修订卡独立。unknown D显式本地撤回标 stop_unknown（原DB proof仍unknown），不是远端终止。原GTK实际当前手势精确检查（window/device/event/slot/layout/time，排斥旧/合成send_event）保已有视觉和用户权限。
- 慢机 active/readback 仅调度 gap 受实际上一张耗时和严格3秒frame age预算约束，idle原资源下限不变；若真实截图自身不够快，帧仍严格拒绝，不用刚到达的超龄capture冒充fresh或复活旧lease。
- root 原Host/V2/gesture23/23，真实frame age+native slots16/16，Node原renderer10/10，D exact SQLite9/9，fresh Linux原生134/134。GTK实际物理点击/IME、真实屏幕更新和CPU/等待耗时需主控验收。

### 本轮独立候选最终整合与复验（非发布）

- 单语段多步 C 接通原 SessionBrain 后续执行：首流一次直接给首提议；后续动作使用同目标/上下文，不重复首规划。实际软件三步回归为 1 次首判、2 次后续规划、3 次独立效果请求；每一步都有原 native ACK、前后新鲜帧、独立结果，未知不继续，旧回执不复活。精确 Stop 覆盖原转移未 claim、已 claim、已保留旧任务等窗口；迟到 Stop 不停止新 revision，邻 A/D 不被误撤。
- 同一原生流在模型确有需要时单次受限 ROI（原像素裁剪、单独请求 ID 与原范围/帧有效性约束，不添加 capture owner）；正常轻图维持默认，局部 inspect 不与同任务新动作并行，不让 ROI 改写主画面坐标。未经原 owner 真实 advertised capability 不启用。
- 详细 ASR 与额外 Portal artifact digest 仅本机显式 opt-in；原严格权威 gate 不受诊断开关影响。新增 CI 对应原 native test targets 的静态核验，没有宣称 GitHub hosted workflow 已运行。
- 最终 clean prepared（固定原 Freefall、MiniSkydive 及原 rc.4 软件 fixture）复验：Engine 444/444，Host 197/197，Node 76/76；native core 七组 26/26，原 first-wire 12/12（4 个其他测试未在该筛选运行），Linux gio-apps lib 141/141，Windows MSVC all-targets cargo check. 源码准备及工作流静态检查通过。各组可能覆盖相似行为，不合计为独立真机测试数。
- 当前不在云测试环境启用实际 PipeWire feature，亦未获真实 Wayland compositor artifact review/连续生产者证明，故 strict C 仍不得在未证明的 Wayland 画面上执行。X11 实验入口仍须用户真实选屏及 OS 权限、原 GTK/Electron/native 实测。真实 DeepSeek Flash 图文/SSE、官方 ASR/DSH Session、录音/输入、跨平台安装及性能目标均待主控验收。官方 active D 的精确远端取消仍受接口能力限制；未知绝不称成功。旧路线不在新候选发行入口，未验收替代之前不清除旧恢复资产。
- 按 [主控审查/真实验收清单](UNIFIED-OPTIMIZATION-ACCEPTANCE-20261229.md) 审阅本独立分支。无合入 main、正式 R7 或发布签核，也无真实耗时下降百分比声明。
