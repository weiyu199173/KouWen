# 正式官桌面首条自由语音候选（独立预备，2026-12-25）

基于稳定组合 bab658a6e2cf9f28c9c5acefd5ac3dc9c5af8a12，前置实际官方 ASR 复用专项 ffe1e2ff36920ed60a96952b2d1affeccd8b4015。原正式文字真实闭环与旧 SDK 真人语音证据均未改，不把二者拼成已经实现的官桌面真人语音闭环。

## 接线

原正式 native companion 新增与文字互斥的明确 voice preview flag。独立原音范围说明确认，**不输入、不读出、不复制 Key**；同一官方 Desktop profile/credential service。本人点麦前无录音，原 Capture/quiet/VAD（50 quiet 帧自动封段）只选一个完整 WAV、无暂稿，最多 666 帧/19.98s、一次 ASR、一次 DSH 文字委托，不读屏、不操作、不启工具，60s 本机/150s 整批原权限。驱动初始缓冲可能含点击前声音，非实际 ADC 时间保证。

ASR 专属本地同 pair HMAC/精确 source epoch/ordinal/audio hash/长度/期限；生产 Unix 对端核同启动进程组/UID，二进制 WAV 仅内存传输，官方原 SpeechToText 和 provider 实现通过实际官 auth 的限定 API-key official URL 候选，拒 account/fallback/错目标。官端发候选回执绝不能自行创建任务。原 Host 从已取 exact complete receipt 一次性受理真正 `source=voice` 本地任务，保原 task/rev/request 身份，actual known 麦源释放后方进入同 official session pair 的原模型委托。用户撤回、期限、未知态关闭不自动重试。

## 真实软件证据与边界

- 原合成 Capture 44.1k、实际 FIR/VAD/quiet 自动封一句，120 retained 帧（含自然暂停、50 quiet 实际端点）；本云最初真实 Unix 测试在 `socket(AF_UNIX,SOCK_STREAM)` 创建即 PermissionError（尚未连接、0官 HTTP/任务），不是产品/硬件故障。未绕过执行环境。
- 改为测试专用显式传输及官 session/model 回执替身，不是生产 fallback：两例 2/2 (1.672s)。正例实际锁版官 ASR service/provider，唯一 owned 127 HTTP multipart 核完整真实选段 WAV、合成转写；原 Host/实际 SQLite 真 voice task 同身份、麦源 known 释放后回执替身答复。负例实际同官 provider 收件后 abort，0原 Host 任务/模型。实际新官 session 创建、真实 Messages、真 Unix peer、本机 GUI 均未验。
- 纯协议与原包 Node 13/13；原 retained CAS、风险和文字回归另保。
- `OfficialVoiceUnixPair` 为后续仅虚构/owned 模块的真实 Unix paired QA，云平台明确无法创建 AF_UNIX，不能把跳过当通过或强行绕。它仍使用 session/answer 替身，不是完整官 Desktop 实物证据。

## 下一次测试的先决条件与命令

仅公共 exact SHA256 官模块、自有127，先：
```
XK_VERIFIED_OFFICIAL_SPEECH_MODULES=<已逐SRI及实际AppImage代码核的公共模块目录> \
 python3 -B -m unittest desktop.qa.test_native_official_voice_pair.OfficialVoicePair -v
XK_VERIFIED_OFFICIAL_SPEECH_MODULES=<同目录> \
 python3 -B -m unittest desktop.qa.test_native_official_voice_pair.OfficialVoiceUnixPair -v
```

再独立实际官 Desktop 空白 profile/owned HTTP 测 Preview.5 包加载及模块解析：确认现官方 SpeechToText 与 exact `@deepseek-ai/dsh-speech-to-text-deepseek@0.4.0-alpha.1` 可用，不能自动下载 SenseVoice/启新麦/改原官配置；同官方真实 session/controller events 与唯一原 Host task 闭环，Stop 和 unknown。缺服务/模块一律拒，不另起 SDK 或接新 Key。此次未执行此安装/运行。

正式候选命令（**尚待上述原官装载/Unix/合成真实官 session 核验及本人明确本次原音许可后，主控实际执行**；不是已准真人命令）：复用已登录同一官 AppImage/Home；正常退出旧官实例，安装审定的本地官方 Plugin Manager tarball，`python3 -m desktop.qa.native_official_companion_text --appimage <原官包> --official-dsh-home <同官配置> --existing-official-app-normally-exited --confirmed-one-official-voice-preview`，不加 `--submit-once`。新风险窗无 Key 框，必须本人明确同意、亲自点麦并自由说一句。真实外发成本/延迟/界面需单验。仍未实现连续待命/唤醒、第二句/改口、真实视操或 CORE R7。

### 独立审查后窄修：未知 Stop 不随退出重试

B 在原冻结 197c88abb0cfae5c71258994be1f668fa6b85473 用上述实际原 Host/源/官 ASR 合成夹具复现：已接纳 task 的首次共享 Stop 被拒，source 退役且本机 phase=error，但 `begin_shutdown()` 再次调用同一共享 revoke，原第二次成功，错误地转为 done（1 项红，0.863s；无真实服务/设备）。根因仅原 Host 正常 Natural 判定没有纳入新官 voice。

窄修保留同一 task 对象归属判断，仅将它纳入原 exact unknown-stop marker；自动退出/跨档选择不反复改写该未知结果。明确用户另一次同 task、同 revision Stop 仍可走原始核对，不代替新语句或自动重试。修后新官 voice 2/2（1.617s），与原官 voice 正反和已有 Natural 单/双根 5 Stop 对照联合 9/9（3.524s，无 skip）。仍未证明真官 Desktop/Unix/模型。

### Preview.6：官方现成 Voice Input 与实际安装位置的模块复核

本片不增加另一 ASR、Agent、凭据或 UI 脚本，只把现有官 provider 动态导入和同官 service lookup 抽成可离线验证的原包 helper，原作用域/原 Host/原自动封句/Stop/已有文字入口不变。新包 version 0.1.0-preview.6，确定性 tarball SHA256 `dfdf0a8a93108788953028dbb58b15caf2ab213bf0167c725655f1163febce90`。

- 公开实际 `@deepseek-ai/dsh-experimental-voice-input-bundle@0.4.0-alpha.1`（包60,458B、SRI SHA512 ZQL9k8WuhUywpclnK5kzX8gmNvf4XydOtR2o48NCzkbH/DqEqdzNCgXYmgyqJpwJTRp3E1nxXRsd+4r88lNzdw==）patch SHA256 a657462c130e156edd2ba9d8eefa96c24f75b7fddcf0a989449d8912dbac4e63 与先前已核真实官 AppImage 完全一致。官方内置此可选 Bundle 默认未启用；在同已登录官 Desktop 的 Plugins 选已存在 Voice Input（蓝色波形），无需新 Key，挂原 speechToText 与云 Provider。原官文档已配置账号/Key 时云就绪、无需本地模型准备；不点击 Download and prepare，不擅改官方原选择、不选择其他账号/路由，不在原官UI开麦测试。
- 官方 actual `dsh-experimental-api-speech-to-text/lib/index.js` SHA256 3c50a96b2719e9e06b32b696f3eb4847ba51b5b6654b9fcea04f498d9813858b L196–217 校验 WAV base64、explicit provider、调用同实际 service，**只返回最终文字，不写 Session event**；官 `dsh-experimental-client-ui-voice-input` 的公开实际 VoiceInput.tsx L136–151 stop→transcribe→inputActions.insertText，L162保存插入位置，L194手动stop；mount.ts L56调用 speech remote。官方现成听写是点击麦再Stop插入草稿，不提供自然语段自动提交任务或常驻唤醒。本球不绑具体UI按钮/脚本；保原本机源控制，用 in-process 官方 speech service + 同原 sessionController 路线才自动受理一条任务。
- 云旧缓存重配失效，未再下载411MB AppImage。仅重取必要小型公共确切版本包，逐 registry SHA512 SRI；actual provider lib SHA256 fdb34a77387080adc0e832a34b69a92d5634df35fd5a092a5f38c24efb8bf977、service dd096dc7d1fd34e9a8fc6de311a696643f12178d660b48889157793fd18338b9、auth 73bf773e8f9b0f27390b3ae942a9f1823f90c0c80c0b8d4863d4988c33de9669 均同旧官实物。
- 实际 Node24.24.0、独立安装形状（明确 peer symlink）preflight 5项真，另一无peer形状明确 exit2；实际官方 service 与 dynamic import Provider短scope登记、owned loopback ASR1/validated1、正常官 provider untouched、缺 service 拒，0真服务/设备。进一步在新空白 synthetic profile 用真实 PNPM11.25.0、local Preview.6 tar 与已核本地 public provider/deps：首次确知 PNPM11 不读 package.json pnpm.overrides，因此 offline 解析失败；用 v11 pnpm-workspace.yaml overrides 指向已核本地小包，真实 `--offline --ignore-scripts` 安装15包、downloaded0、2.2s exit0（不完整模拟官方 profile，peer warning 保留）。从 PNPM 实际安装后的 companion package 路径同 preflight 全真；实际 PNPM provider 模块与原 service 不同实例仍只在原 service 登记，真实受控 ASR1/validated1，缺服务/peer拒，正常官 provider untouched、0真服务/设备。原Node协议13/13 (239.62ms)。这些证明包接口与实际PNPM解析在受控本地依赖图可用，**不证明用户原已装的官 profile 的依赖一定已满足**。

#### 主控下次最小实际准备（仅已准安装/准备，不授真实原音）

1. 同既有已配置Key的官方 Desktop，官方 Plugins→Voice Input启用原有bundle。不要同时起第二正式App，不新建Key或真实 ASR。主控安排用户看原官正常Voice Input是否可用；如果官提示下载本地模型，先 Later 并查官API-key能力，不盲下载。官方真实设置/个人会话、密钥不读取。
2. 要升级 companion，官方原应用正常完全退出（只关窗口可能仍运行），保同已有 `DSH_HOME`。按当前独立提交复建：
   ```
   python3 -B packages/dsh-companion-bridge/pack_local.py <新私有输出目录>
   # 确认 tar SHA256 为上值；用本人机已存在的官方 bundled dsh CLI/原profile：
   dsh plugin --profile desktop add <绝对路径/kouwen-dsh-companion-bridge-0.1.0-preview.6.tgz> --offline --ignore-scripts
   ```
   不运行网络安装/另一官方App。实际官安装器/目录仍由主控本人机确认。
3. **不启动官App、不读配置/Key、不调用任何Provider** 的本机只读模块 preflight（只读取实际已安装 companion 自己的 manifest/官公共代码；使用既有 Node24 或已经验证的官 bundled Node，绝不打印路径/凭据）：
   ```
   node desktop/qa/official_voice_import_preflight.mjs \
     "$DSH_HOME/profiles/desktop/node_modules/@kouwen/dsh-companion-bridge/package.json"
   ```
   预期 companionManifest/peerResolved/officialProviderVersion/actualProviderCode/dynamicImport 都 true，realProvider/device=0；exit2 表示不打开麦，不能据猜测路径/改全局设置绕过。若官 profile 真实 peer 不可见，最窄可选修复是用原官方插件安装器离线 add 唯一 exact public `@deepseek-ai/dsh-speech-to-text-deepseek@0.4.0-alpha.1` 作为正常直接依赖（它不是独自可激活 Bundle；原 Voice Input owning service 仍唯一），不手工建立 profile symlink，不擅用公网、改配置或复制 Key；受控PNPM已验证direct peer方式，个人官 store是否具备该offline依赖仍待核，失败即止。只图示可试，不称个人已装。
4. 优先按上一节 `OfficialVoiceUnixPair` 实际无真实服务的同pair测试、再在独立空白官profile/owned替身证实际同官Host SDK sessionController完整任务。仅这些门实际通过且本人另行明确本次原音许可后，才由主控以独立 voice preview flag启动同用户原官应用、原球与原本机风险窗、本人才点麦。此候选不代表实时ASR、连续唤醒、自然改口、多任务或视操已经交付。

#### 可重复的小型安装/导入夹具

在空白 tmp synthetic profile 的 package.json 使用两直接依赖：Preview.6本地 tar（file:绝对路径）与真实 public speech provider本地解包目录（file:绝对路径）。PNPM11的 `pnpm-workspace.yaml` 设 `autoInstallPeers: false`，overrides 指向已逐SRI验证的各本地小包目录；不复制真实用户profile/store，不装官App、不运行scripts。执行实际 `pnpm --dir <假profile> install --offline --ignore-scripts --config.auto-install-peers=false --config.store-dir=<私有store>`。另建仅含同companion完整包且无peer的独立 tmp graph（不得有能访问provider的祖先node_modules）。实际官方provider目录包含上述公开小包真实 JS。然后：
```
node desktop/qa/official_voice_peer_fixture.mjs \
  <已核公开小包/node_modules> \
  <假profile/node_modules/@kouwen/dsh-companion-bridge/package.json> \
  <无peer图中companion/package.json>
```
固定受控WAV及自有127一POST，不读真实音频，非真实官会话/业务任务。

### 本人机完整私有 Unix 前置已验（2026-12-25，软件替身）

主控在本人 Linux 真机按精确 04b0f9270c872eeb9b94bc83e704f0cf61e4c0be 执行上述 `OfficialVoiceUnixPair`。直接从该机器已有、此前 SHA512 核定的原官 0.4.0-alpha.1 AppImage 公开 ASAR 模块解包，三核心 actual lib SHA256 与上节逐一一致；未重新下载官整包、未访问个人配置/Key/会话。实际 **2/2，通过 4.598s**，补齐此前云 AF_UNIX 禁止导致的两项跳过：

- 实际原 synthetic Capture/完整 VAD 源 → 真正私有 Unix pair（实际 SO_PEERCRED、原任务签名和归属）→ 原官 ASR 代码、自有 localhost 合成收件/转写 → 原 Host 实际 voice task、原 SQLite、known 源释放 → 同 pair 合成官 session/answer 回执。
- 受控 ASR 撤回导致本地退源、无新原 Host/模型任务。不重试、不出现真实外部 ASR/Messages API 请求。

测试时用户正常原官 App 保持运行，旧视觉只读样板独立；本人已在原官界面启用现成 Voice Input 及朗读（并非本次真人录音/朗读验收）。测试无需操作真麦、屏幕、指针/键盘或用户真实语料，个人官 profile 未安装新 Preview.6。**实际正式同官 session/controller、真实外部语音 ASR 与模型完整任务仍未验。** 下一步只在本人正常退出既有官App后，以该原配置官方离线安装器升级 Preview.6、只读 module preflight；任何真实原音须由本人新的明确范围许可并亲自开麦，保持原一条自由句、1 ASR/1文字委托边界。此实机软件证据不代表待命唤醒、改口、视操或 R7。
