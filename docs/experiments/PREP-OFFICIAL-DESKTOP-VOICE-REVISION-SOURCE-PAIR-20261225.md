# 原 Capture/VAD 两句 → 独立双句配对 → 同一真实官方 Agent/session（受控软件联合，未启用）

承接 `5076623018a1ab3a6829b15ccee04c87ab21096a` 的独立官端修订 runtime，原确实由本人亲验 Preview.7 单次语音接通及正式内容 UI 证据均不变。没有修改正式 CLI、包 manifest、正式官方插件入口或用户电脑，不开真实麦克风，不读用户的音/Key/官历史，不真实 API，不与视觉候选/main 混合。

## 原 Source 与新配对区分

- 新 `revision_fixture_approval` **只为软件 fixture**，不是 native 用户许可；没有 Key，no prefix，原 quiet gate、原 long 容量（每个原 long 完整末稿上限 666 个 30ms 帧，即19.98秒）、1.5s VAD 自动端点、44.1k→16k 原 FIR/Capture、单次打开。总上限恰为2段完整原音、最多2 ASR、1332 PCM帧/39.96秒、逐次进整≤40秒、原本机采集≤60秒、本批≤150秒；这是开发预备上限，不是已经获得的真人费用/原音授权。旧 P7 一次性授权和 hard seal 行为不变，原旧 P7 Session/factory 特别拒绝新 fixture mint。无默认唤醒/重试、不读屏、文件或操作电脑。
- `_RevisionAudioLane` 共用原 source proof/token/epoch、真实 retained PCM，仅首段被真实选择、ASR回执经 exact hash/MAC 检查且受信本地任务受理后才可有下一段。首段任务处理中继续原 reader；**新真实 onset 到达时，在原 reader 回调前同步 veto 旧 exact ticket**，未完整第二语段不发送第二请求，未受理首ASR时发现新 onset 保守退，不复活旧答。第二完整段后 hard seal，第三句不产生新 intent/ASR；任一源撤权/未知及新完整签名错误关闭，不扩大旧权。此两句同一 root 修订实验不声称已完成自动语义判断“新独立任务还是改口”、持续唤醒、多任务和视觉接管。
- `RevisionSpeechPair` 接口绑定同一 private pair、独立 batchId/taskId、各段 exact source proof/epoch/ordinal、speech nonce/requestId、WAV SHA256、真实 ASR final goalHash/HMAC；任务 ticket 绑定原 root 与 revision 1/2、另一独立 task requestId，不可重复取得，onset MAC 只有原 source 实际检测过的下一 ordinal 可产生。第一 onsets/第二 final 不通过 UI 文本代替。实际 Unix offer/ready/final 接口已编写：固定 `speech-{revision}.sock`，private 0700/0600，O_EXCL、真实 SO_PEERCRED 原同组判断，旧 `runSpeechChannel`，不同 nonce 一次消费；task/onset 文件只是签名的本机控制信号（不含 raw goal/audio），不是单独足够的生产权限。真实生产仍需同官方进程持续 current/veto、原 Host task事务与最终发布核对，不能把文件本身当成发模型权限。**本云 AF_UNIX socket 调用返回 EPERM，故本轮 Unix 代码仅语法/静态检查；真实 Unix 协议尚未实跑。** 不绕限制、没有任何生产 pipe fallback。实际测试显式独立合成私有 stdin/stdout pipe 交换上述同一签名协议，保留完整的源码证据。

## 真软件 + 自有替身实测

云环境重置使之前临时公共依赖消失，本轮分别仅一次恢复精确公开小型 ASR fixture（41 packages，禁 scripts）与 B 已冻结 alpha.1 lock fixture（101 packages，禁 scripts，7s）；未下载/启动 AppImage。ASR 三个已核实际官实物 source library SHA256：

- `dsh-experimental-speech-to-text`: `dd096dc7d1fd34e9a8fc6de311a696643f12178d660b48889157793fd18338b9`
- `dsh-speech-to-text-deepseek`: `fdb34a77387080adc0e832a34b69a92d5634df35fd5a092a5f38c24efb8bf977`
- `dsh-deepseek-auth`: `73bf773e8f9b0f27390b3ae942a9f1823f90c0c80c0b8d4863d4988c33de9669`

B [b0a268d9](https://github.com/weiyu199173/KouWen/commit/b0a268d9f48ef2747982526c9f756a3ce0138a71) 的 `package-lock` SHA256 `4d0e6c73df9688cf3bf8e2216e75acf7ee6241064406822bedafe987dd5bae66`，官方 `SessionController` `21f09ea0038ae70ae6b148c9c26b112b66a4ed41a4a297f9748289f96874d936`、`Agent` `db13e92994f14c64909089daca2339f52bd515684773d300d9a4b922ea76bcc1`、`AgentLoop` `4b558910f6f59a3549054dbcaf3575807cd256bb6d2884a8bd17be96442feb3e` 三库逐字节对照全真；沿前片实际 testkit/公 controller 方法、同 owned fake model + 原 request/final wire fence。原语音字节仅来自脚本 PortAudio 原 Capture 的合成 PCM，不是实际真人讲话；**真实官方 ASR provider software** 构造并发送两次独立实际原 WAV multipart 到自有数字127 receiver，逐字节核验，两个 text response 是有意给定的不同虚构自由句，不代表 ASR 模型识别准确度；没有用户隐私文本。Model HTTP 为独立自有127 model substitute/实际原生产 request/wire guard，不是官方实际 DeepSeek 模型 serializer/network 或实际费用。两个独立测试进程之间显式合成 pipe/no Unix，真实官方 runtime 内同一 Agent/Session。

实际先开启一次原Capture，第一完整句收到真实官 ASR 软件回执，签名同root revision1进入 actual official session，监听到真实软件首model POST held；此时在原 source feed 第二自由句的 onset，旧 Event 已设才触发源回调，原官 runtime 仅作旧结果veto（此时1POST/0cancel），第二完整选段和真实官 ASR回执后才实际原 SessionController exact cancel1，观察旧真实 turn/end aborted+idle，真实同session修订2进入第二模型请求，实际最终内容核验仅第二答，旧晚答0。两个实际替身 ASR POST/模型 POST 各2，原 Capture 打开/关闭各1，零外部、零设备。最终实际聚合：`actualJoined=true asrOwnedPosts=2 captureOpenClose=[1,1] authenticatedVoiceFinals=2 sameOfficialSession=true posts=2 cancels=1 streams=2 knownOldTerminal=true latestPublished=true oldLatePublished=false terminalTurns=2 realProvider=0 device=0 blockedExternal=0`。

最终 10/10 (6.976s)：联合真实软件正例+bad final MAC关闭、首ASR尚未受理就新 onset 拒、两段上限/旧立即veto/第三段拒、旧 P7 hard seal、短第二段不复活或派发（新6）；旧 P7 实际官ASR→原Host原有成功/撤回、原 unknown Stop 不被shutdown重试/另一明确Stop仍允许（旧4）。额外原 P7 Node + B 纯合同 20/20、前片实际官执行层六场 6/6 全部 exit0。保留首次联合失败：真实第二ASR替身原 probe 内另有一个断言尚固定首句，导致返回失败，不是用户麦/模型问题；改为仅本 fixture 允许两条固定虚构返回后，同入口最终全绿。实际结果/旧试验计数不加总为真人或生产完工百分比。

## 可复验（只公开合成软件）

1. 复用 `b0a268d9` 对应公开 package.json/lock、`actual-revision-guard.mjs`，如临时环境已清空，按 B 的官方 [验收文档](https://github.com/weiyu199173/KouWen/blob/b0a268d9f48ef2747982526c9f756a3ce0138a71/docs/experiments/PREP-OFFICIAL-DESKTOP-VOICE-REVISION-ACTUAL-20261225.md) 准备 `controller-src`/node_modules，另将本实验 `packages/dsh-companion-bridge/experiments/revision-runtime/node_modules` 指向该仅开发 fixture graph，不写本人官配置。此链接不入库、不入包。仅 `@deepseek-ai/dsh-experimental-speech-to-text@0.4.0-alpha.1`、`@deepseek-ai/dsh-speech-to-text-deepseek@0.4.0-alpha.1`、`@deepseek-ai/dsh-deepseek-auth@0.4.0-alpha.1`、`@deepseek-ai/cordis@4.2.2-alpha.3` 独立精确公共包安装（`--ignore-scripts --no-audit --no-fund --save-exact`），逐上面三库hash核对，实际 probe 也会逐库核。全部仅有隔离软件合成 graph，不加载用户配置/真实 app。
2. 运行以下开发测试，未准备对应 graph 时实际联合明确 skip，不声称通过：

```sh
XK_VERIFIED_OFFICIAL_SPEECH_MODULES=<已核ASR-fixture/node_modules> \
KOUWEN_ALPHA_FIXTURE=<已核B-alpha1-fixture> \
python3 -B -m unittest desktop.qa.test_official_voice_revision_pair \
  desktop.qa.test_native_official_voice_pair.OfficialVoicePair \
  desktop.qa.test_native_official_voice_pair.OfficialVoiceUnknownStop.test_unknown_official_voice_stop_not_replayed_by_shutdown \
  desktop.qa.test_native_official_voice_pair.OfficialVoiceUnknownStop.test_unknown_official_voice_stop_different_explicit_retry -v
node --test packages/dsh-companion-bridge/test/*.mjs packages/dsh-companion-bridge/experiments/revision-runtime/revision-contract.test.mjs
KOUWEN_ALPHA_FIXTURE=<已核B-alpha1-fixture> node --experimental-transform-types packages/dsh-companion-bridge/experiments/revision-runtime/actual-runtime.mjs
```

## 后续尚未接线，不能真人或安装本候选

1. 新 Native 本人明确的独立两段原音授权窗、仍同原配置/Key（不读取 Key）、同本机 profile 与原 DSH 唯一工作台，原真实微音控制；明确首句执行期间仍本机采音、两原音上传及费用上限、初始缓冲、停止权限，不能自动扩旧 P7 许可。本轮没有真实 mint 或真实启动选项。
2. 在原 `CompanionHost` SQLite task/revision 入门、原 active request ownership、原 `_bind_dsh_onset`、旧回执 publication fence 之间接新 pair exact `RevisionVoiceTicket`；本轮本地 `admit` 是明确 fixture callback **尚未做该 SQLite 原 admission/修订真实事务**。新官端实际 same Agent/service scope 接 `attachRevisionRuntime`，同时受信原当前音频 source/独立批次授权与官credential变化撤权；同pair旧请求回执通道退役不 reset 整 pair。真实原 Unix 开发验收须在允许该 syscall 的独立环境完成，并验证任务/onset/终态通知 transport current、失败/未知清退，不能单凭签名文件认为已接通真实用户任务。下一步正式插件全链合成与实际官方 serializer 检查之后，才另由本人授权真人测试。

保留已本人真实验收单句连接的 P7 安装包与原正常使用，不从本分支直接打包或上线。语音持续自然改口用户验收、Siri-like 待命和多独立任务、R7屏幕/操作真实闭环仍未完成。
