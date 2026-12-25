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

### Preview.7：原官 Loader 已装载模块，取消额外 Peer 安装（2026-12-25）

实际本人已经启用原官 Voice Input/朗读、正常退出官App；同原官真实 profile 安装 exact Preview.6 离线 exit0，但实际只读 preflight exit2，companionManifest=true、peerResolved/officialProviderVersion/actualProviderCode/dynamicImport=false，0新语音/API/设备。随后按已核官方小包（23077B，SHA512 SRI aXhIsymzZSbojxEz27NgSjthiqj/BkH7K41Yrzq9VCIeTwXgxGn3aITMckUnKofcz3ska4W78OK3wux40VSInQ==、actual lib fdb34a77…）用同原官 CLI 离线 add exact provider，**实际 exit1 ERR_PNPM_NO_OFFLINE_META，停止**。未网络补依赖、手工 symlink、读Key或反复重试；主控已恢复本人原官正常启动。这是实际安装位置依赖缺口，并非官服务/本人原音故障。

原官现成正式接缝为实际 `@deepseek-ai/cordis-plugin-loader@1.2.2-alpha.3`（public lib SHA256 fe8ee29a990bf89af0bafc64e37d3a3a25fc94ab6bfcb7837306071d0c59b508 同原实物）。官方公开 EntryTree.entries()/resolve(id) 与 Entry.moduleNamespace 返回已实际装载ESM namespace；精确原官方 Voice Input patch 的row id + package name 为 `speech-to-text-deepseek` / `@deepseek-ai/dsh-speech-to-text-deepseek`。Preview.7不再bare import、不需要补peer、不读或修改任何row config；仅取这个唯一原row及其活fiber/namespace、原SpeechToText和原auth service，核应用已加载的函数。原已核官完整lib SHA256 fdb34a77… 的 export apply 标准Function.toString 指纹 **d6e646f62f7abab6679f9df0ed1cca0ce0abbb54453ae26ae202982fbeb456d1（790 bytes）**，在实际公开Loader真加载后逐值吻合；函数指纹不冒完整模块hash，完整原官AppImage与lib已单独核。运行中同entry/fiber/namespace/service不再当前即拒；对应原loader partial-dispose事件即撤该scope，不新增全局ASR劫持、不读Key、不改变原普通官服务选择。仍调用原狭窄API-key exact endpoint及原官provider实现，同一Host、完整PCM、批准与receipt归属、任务/Stop原门不放宽。

云旧缓存丢失后仅重取必要公开小包逐此前已知 SHA512 SRI。实际官 Loader 用原标准 `await ctx.plugin(Loader,...).await()` 完成已加载真实row（此前试错直接构造 cyclic、把await当属性未完成初始化，均为夹具错误，未进真实服务）。实际从真Cordis子plugin context（非root模拟对象）取已启模块，同真实原SpeechToText、真实normal deepseek-asr Provider保留；原语音scoped provider经owned127唯一ASR 1/validated1，缺row/实际卸载拒、对应实际dispose观察、原normal Provider未动，0真实API/设备。旧纯Node13/13 329.45ms，新增 ready 跨JS/Python 3/3 0.223s。旧真实UnixPair2/2已实机验（本片没有变更语音二进制channel或task envelope）。

Preview.7 的配对启动新增可用性状态（非授权）: 同原官方 appReady 后，只有独立 voice flag 的 private pair 写 HMAC固定 ready 布尔，不读Key、历史、真实配置正文，不传PCM、不调用provider；原native等待至多45s，签名错误/缺失/过期或row不可用不出现原音授权/不创建麦源；true 后才现有本机原音许可窗口、用户亲自点麦，原真语音和原同官session仍待实机验收。false/unknown仅退出此次球语音预备，原官App留正常使用。状态 `officialVoiceProviderReady:true|false|null, rawAudioOpened:false, realProvider:0, device:0` 只描述本次配对预检未调用Provider/设备，不冒原独立官App所有网络观测。

下一次主控在本人确认官正常退出后复用原profile、官方安装器的本地包升级，不再安装官ASR依赖：
```
python3 -B packages/dsh-companion-bridge/pack_local.py <新私有输出目录>
# 先核 Preview.7 tar SHA256 b93630a94129ee617591aaf081201a339a6cdf598c404c0a31ad56de0377e7e6
# 用已存在的原官方CLI/原DSH_HOME，离线本地 tar：
dsh plugin --profile desktop add <绝对路径/kouwen-dsh-companion-bridge-0.1.0-preview.7.tgz> --offline --ignore-scripts
python3 -m desktop.qa.native_official_companion_text \
  --appimage <原已核官方AppImage> --official-dsh-home <同配置> \
  --existing-official-app-normally-exited --confirmed-one-official-voice-preview
```
新版无peer，因此旧Preview.6 standalone peer preflight不再是准入；**一次同官方实际配对启动**的签名 readiness 才是新预检。若不真准原音，本人可以取消风险窗，仅得ready事实而没有开麦/真实模型。若准备真人试，仍明确一次原音范围、本人点麦，原1句/1ASR/1DSH、无屏/输入/后续连续唤醒、unknown不自动重试。不可把加载就绪或软件owned receipt冒真实同官session。

云最小可复验实际官Loader：
```
node desktop/qa/official_voice_loader_fixture.mjs \
  <已核公开官小包/node_modules（含cordis-plugin-loader exact1.2.2-alpha.3）> \
  <candidate实际packages/dsh-companion-bridge绝对目录>
python3 -B -m unittest desktop.qa.test_official_voice_provider_ready -v
```

### 本人真实普通云语音到原官 Desktop 任务回执（2026-12-25）

主控真机精确 76853d576ac4f821e927be5d6bf2e0e05c236dfe，复建 Preview.7 包 SHA256 b93630a94129ee617591aaf081201a339a6cdf598c404c0a31ad56de0377e7e6 完全一致。原官 App/只读演示球正常退出后，同本人原官 AppImage/原 DSH_HOME 用官方 CLI 离线升级 exit0、target Preview.7，未新输入 Key 或开第二官工作台。实际单次原生 voice flag 启动收到已签名 `officialVoiceProviderReady=true, rawAudioOpened=false, realProvider=0, device=0`，确认实际官 Loader 已装载唯一 official Voice Input row 及原 service；只说明配对启动时模块/服务就绪，不代表后台所有网络请求或以后配置永久就绪。

本人反馈许可窗没弹；主控发现实际 own GTK 原音许可窗已经 Map，但被官 Wayland 前景遮挡。只对该原窗口提升/聚焦（实际 MODAL+ABOVE+FOCUSED），没有代选同意/代开麦。该次同运行保留，后续应让原许可窗 `set_keep_above(True)` / `present()` 以减少等待（本轮未改候选）。其后许可窗消失，实际原生小球出现。真实本次一次 voice 专属路径，未使用 `--submit-once`；此 flag 不准 typed 任务，原音许可/麦由本人操作。主控仅查该次原 Host 临时SQLite的固定元数据：`observed_dsh_turn` 唯一一行，DSH投递的业务类型 `kind=text`（完整原语音转写后的文字任务类型，不是键盘输入），rev1/turn1，status=reply，真实完整六阶段 `accepted → handoff → sdk_received → model_step → text_formed → reply`。这是原官实际语音路径到同原任务回复收据的依据。未读真实转写、答案、原音、官会话历史、Key或其他个人数据；未独立观察真实ASR/模型请求次数、费用或转写准确率，不能用原软件夹具计数代替。

真人反馈（09:24–09:31）：本人实际看见任务返回气泡，09:31明确确认现在语音与 DSH 已接通。此前本人明确否定该气泡：固定泡头部占据大部分空间的是“文字答复已返回”及被截断任务标题，下一行仍为泛化回执提示而非实际答案；下方三个较大带标签控制、旧任务按钮、完成后仍出现停止和“本次已答复”chip不合设计。本人要求球点击后仅一条细小透明玻璃条、麦与键盘两个无字图标，固定结果直接实际答案、微小X。改口未切换；当前这只是一次完整语音委托，不具备已验连续唤醒/改口、同会话多任务、实时流式语音或视操/R7。本人已确认连接，但并未逐条确认转写精确度、官方会话细节；完整答案可读性明确否定。真实用户原问题/答案/截图不入库。

此次独立窄 UI 修正：原 `plainRealText` 排除了 continuousVoice，原 `naturalFacts` 又沿旧SDK固定摘要标题，且旧 `naturalResultPreview` 期待不同官方文字包装；当前官Host真正答复包装是 `DSH 文字建议 · <answer>`。正式官真实 typed+direct voice 共同使用当前同task/rev/turn的literal content-only brief，只在合法实际reply后用原可读4行玻璃排版和 tiny X，不展示旧标题/来源/回执说明；老真实ordinary-direct SDK fallback也复用正文（旧独立工程调试详情仅对旧模式保留）。可识别敏感内容/矛盾或过期回执不浮窗公开，固定3槽/关闭仅提示/生命周期不变。共享62×28玻璃条，两个原独立28×26点击区、16px glyph无字，idle折叠、点击才展开；工作台/任务按钮与旧手动切换提示移除，真官工作台任务仍存在。一句语音scope没有typed权限，键盘图标不冒可提交。已真实终态并known语音释放后隐藏重复答复chip、停止按钮；未知/在途/真实必要聆听及Stop保持。实际原DOM 80/80（1.644s，包含实际语音未开麦idle与两图标）；不是新真人渲染验收。此次无新的真实ASR/模型调用。
 
有关只读回放：原Host真实 `detail` 存活在本次进程中，实际 SQLite observed_dsh_turn 仅固定元数据/事件不含完整答案。无新增或臆造答案、无读取内存token/官全部历史。如本人愿意明确提供/允许只读获取该条当前真实答案，可用已有只读回放入口输入其一条真实正文并核本次专属SQLite备份（不外发），否则只用标注视觉样板或保现原窗口。不能将视觉样板冒称真实语音结果。没有新模型、设备或用户机改动。
