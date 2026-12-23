# Linux 原生同一个小黑洞：明确独立本机听写草稿（2.3 准备）

**冻结与恢复**：main `5a661a793e9db8c56ac1add9012c5be28fbc85d1`，
独立代码 [fe42cb2](https://github.com/weiyu199173/KouWen/commit/fe42cb231408e697b45348226d2ed32687171cf0)
tree `89f4b5ae1e4188113c95eddb303d69d5137a0b16`，后续同分支增加
公开音源 QA launcher、用同一真实节奏的源替身复测及本记录。
与并行 2.4/2.5 或 Team 进展集成须按最新 main 保留本次差异，
联合复核 `--dsh-team` 与 voice 互斥，不能用旧分支覆盖其进展。
不改 CORE、验收或实际用户授权；2.2仍红、2.3仍黄，R7未签。

## 用户看到什么，什么明确不是

保留原原生19层小球、独立快捷、原语音状态/局部字幕、键盘短框和既有草稿领取控件，
没有另画UI、没有 WebKit 录音权限。普通 `--native` 仍离线关麦。
仅明确独立选择本机识别目录，且用户主动点原麦克风小按钮，原 Host 才按既有
`captureRevision` 申请一次本机捕获（最长30秒，仍须设备批准）。等待唤醒、
听指令、临时字幕/完整听写草稿，手动领取后填入原输入框并核对，普通内容绝不自动发送。
本次非直接连续语音命令控制、非真正多模态指认或 DSH 任务；没有新高亮、模型、
物理输入、真实屏幕权限或费用。

- 原 `Host.main` Linux 准入只去除一律禁止本机语音配置；明确与
  `--dsh`（Team仍要求该开关）、`--dsh-project`、其他模型/服务、timeline、
  监看、vision、scope_access、会话链接导出互斥。保留 `--wake-model-dir`/
  `--voice-partials` 必须同本机模型目录的原限制。原 DSH 文字及 Team
  严格回环路径不扩权。
- 复用 `Host.configure_voice` 原本机验证、VoiceController、PortAudio Capture、
  LocalASR、草稿 ID/取用否决和关闭回执。缺模型在尝试加载录音组件/设备前拒绝；
  没有默认设备不选择其他设备，无转云端或自动下载。
- 原 Linux GTK 自己的右键菜单在已配置语音时另显示「关闭本机语音」；
  真实自窗 GTK 右键可直接打开原菜单，mute 直接走原 `Host.mute_voice`，
  不需新的 JS/HTTP 请求。原窗真正 unmap、WebKit 开始新的装载、load-failed、
  renderer 进程结束均请求同一撤回，原失败/退出处理继续运行。普通小球收起、
  用户焦点移到其他窗口，不自行重新开麦或延长会话。
  退出沿用现有 `serve_native→begin_shutdown` 有界等待核实释放。未知释放不谎报
  成功、拒绝再开，退出也明确警告。云端验证信号回调和退出，尚未在真实 Gtk 窗
  验证实际菜单/信号到达或合成器路径。

**工程入口**（真实设备测试必须本人/主控另行核对批准，不能从本记录推定授权）：
```sh
python -m desktop.host --native --voice-model-dir /path/to/verified/model --voice-partials
```
实际 Linux 可选工程依赖既有 sounddevice==0.5.6（Linux 需要系统 PortAudio 库）
及已锁识别器；仅当主动准备语音依赖时配置，不自动安装组件、启动麦克风、
读取其他录音设备或改系统设置。没有本机模型/系统库时明确失败并继续文字。

## 验证事实（无真人音源/真实模型/设备）

- `desktop.voice.test_linux_native_voice` 8/8（初次7通过、1失败仅断言对原
  release_unknown 汉字提示写错；实际提示始终未确认，未改生产逻辑）。
  最终加入 QA 源后 8/8（12.772s）：真实原 native CLI、原 Host/HTTP、真实锁 ASR，
  图形 runner 与 PortAudio 硬件替身；只用固定公开0.wav和一次明确标记的
  **脚本唤醒**（不验证真人/唤醒词成功率）。QA 源按30ms节奏至原
  VoiceController，实际临时识别、完整草稿文本等于独立解码同真实分段 PCM，
  未显示私有转写于记录。原 `take_voice_draft` 一次收件，重取409、没有任务。
  未认证/旧revision/配置混用/链接导出拒绝，默认配置不调用设备，识别器不可用
  不先开麦；真实原关闭清退，释放异常显示未知并拒开，renderer事件/装载/unmap
  的直接回调与退出，解码中撤回无迟到草稿。
- 原声道、释放及生命周期、Linux 原生壳、原 DSH text 和旧官方 Team 回环联合
  47/47（33.855s，含上述早期8专项；使用相同锁文件的真实SDK，非真实模型）。
  文字唯一虚构POST；Team成功/失败/撤回真实回环14/13/8 POST，撤回2条在途关闭，
  每直接worker[0]，不代表真实远端/费用或新的 Team 正式准入通过。
- 原 compact pet UI、草稿夺取/输入保护、关麦未知/延迟回执等 Node 58/58
  （1.25s）。所有集合可能重叠，不能相加作产品完成率。生产 UI 文件无改变。
- 未启动用户麦克风、打开实际屏幕、操控系统、获取 API key、发往任何真实服务，
  没有真人声学/实时延迟、目标原生 Win/mac 或 Linux 真窗实际控制签核。
  模型与样音文件、正文、用户私人数据不入仓。

## 固定公开音源的原生真窗 QA（不是真麦）

此脚本隔离地运行**同一个实际生产原生Host/原宠**，只将本机 audio driver 换为
既有 PortAudio 测试替身，固定一次脚本唤醒及实际公开音源，原 final ASR 真正跑
本机CPU。无需配置任何真实账号。它不会打开真实设备，也不提供虚构任务/画面/模型
回执；标签“公开音源演练（未使用真实麦克风）”。必须先点原麦克风按钮，只有一次
公开音源；关闭、撤回和结束不会转到真人麦或自动重试。独立临时档案、最长60秒
原生退出、无本机会话链接输出、仅脱敏布尔计数。不是正式产品音源选择功能。

公共资产、校验值、上游和许可限制见[同源ASR留档](PREP-2.3-TIMED-POINT-SPEECH-20261224.md#本次真实本地-asr-资产与结果)；
从其固定 release **原样校验**模型、tokens、test_wavs/0.wav。工程依赖
Python3.12、Sherpa-ONNX 2.0.4/core2.0.4、NumPy2.3.5，及原生已有系统
GTK3/WebKitGTK、Pillow；脚本无真实 sounddevice/PortAudio 依赖。
不分发样音/权重、不自动联网下载，避免把真实设备历史授权混入演练。

用精确候选的仓根，在可导入以上依赖的实际系统GUI Python 中：
```sh
python -B -m desktop.qa.native_local_voice_loopback --model-dir /path/to/verified/model --self-check
python -B -m desktop.qa.native_local_voice_loopback --model-dir /path/to/verified/model --seconds 60
```

第一步已在云端验证（`assetsVerified=true,publicFrames=218,realMic=false`），
不会启动窗口；第二步已通过相同源 feeder/生产 CLI 而用替身图形 runner
的实际工程回归，真实 Gtk 窗未呈现或点击（待主控批准安排独立验证）。
GUI 验收：普通闲置原球无采音，点原小球再点麦克风小按钮，观察真实阶段/字幕/
待核对原草稿（不写录音、无实际任务）；键盘短框领取一次不自动发送；
原本机菜单直接关麦或关闭原生窗，临时文字/未领取草稿不再复活。
另验证识别中撤回、reload/renderer失联和原生退出，原可核释放提示。
正常完整一轮脱敏输出应为 `scriptedWake=1,actualOfflineDecodes≥1,
partialObserved=true,draftObserved=true,taskObserved=false,scriptedOpens=1,
scriptedCloses=1,realMic=false`；若确实点击领取 `draftTakes=1`。
未主动开启/用户提前退出/自愿拒绝不视作功能失败，但没有任何一次具体成功证据；
退出码0只是程序正常退出，不能把布尔 false、未观察或单项脚本自评算通过。

回滚先关本次窗口，确保授权清退，保留实际档案/
其他工作；单独撤候选的 Host CLI guard、Linux native revoke hooks、Linux 可选
依赖行、专项和QA脚本/文档，不重置主分支、不触其他候选。
下一步：独立实机原宠公开音源验收、同原VoiceController/PointSpeechReader 的实际
owner/原 task/revision/语音-指针时钟接线；真实麦只在授权明确的自有音源环境测试，
真语音直接DSH和设备不得因本轮早开放。
