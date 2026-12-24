# 普通云端原长语段自动收尾——独立候选（2026-12-25）

## 范围与真实前情

基线 `fabbd246b11266851981db9fc4a605106c97d569`；实际受测本机
`6f862b588047cdb3b21edabb614a6d0d3ae25169`，远端独立候选
`498174d9603a1eb7de273336dcd73fc8de19df0b`，同一代码树
`2d482ce87427bd90835db35b084aeefd225e83dd`。16 路源码/测试变更，
不替换此前短档真人 `f523`、语音只传文字及其他授权入口。

此前真实短档只有 1 次 ASR 暂稿 POST/200/实际核验（34 帧，逐次计量2秒），
末稿未交原 Host，0 DSH Messages；本人反馈一句还没说完就显示结束，且只点了一次
开麦。不知道真实讲话长度和停顿。保留前版两个实际软件可复现分支与固定诊断，
不把其中任何一个当作已确定的真人根因。

本独立长档不将旧 7.35 秒限制视为普通模式最终设计。需本人另行明确同意：
新直接开麦（默认关、本人点，实际初始安静门）、独立掩码 Key；设备新流初始缓冲
可能含点击前物理声音，不能保证物理采样在点击后。仅官方 DeepSeek ASR 与
原 DSH text-only：最多一条完整的自然语句；不读屏/文件、不操作电脑、不搜索。
麦克风最多60秒、整批150秒不可自动续期。在等待已封完整语段的模型过程中
麦可能仍在本机采集，后续声音不形成第二段、不上传；显式关麦可撤回，
已送达数据不能保证撤销或删除。此边界有意不是持续待命、多任务或完整 R7。

## 唯一原链路及新约束

- 仅显式新 `long` consent：原 Capture/ContinuousSpeechSource/实际信号切段、
  编解码及同 Host 受理；非本机 ASR/KWS，非另一个 Agent、手动发送或新任务脚本。
- 最多666帧、19.98秒保留 PCM，含前滚、支持和段内停顿；不承诺20秒纯发声。
  原实际50个 quiet 帧（1.5秒）自动硬封；短暂停顿仍为同 ordinal/原 PCM。
  上界只裁有效的末尾静音，不裁有声及不可分割语段内静音；超界拒。
- 单可选暂稿恰34帧/1.02秒，初始语音门不足则不补发。暂稿不能委托。
  两独立完整 multipart WAV 尝试，累计最多700帧/21秒，
  每次向上进整合计至多22秒（不选暂稿20秒）。不是原生增量 streaming，
  非费用总额保证；失败/未知不退款不重试。
- 长档限60秒录音的实际内部权据只能来自同原直接来源、确切 owner/token/reader、
  new approval、同 deadline 及固定 profile；原30秒/245帧/quiet30 默认不变。
  官方 ASR 严格固定目的地/路径/身体及唯一真实 endpoint receipt；原 Native DSH
  仅1轮、实际无工具、至多1 Messages（成功验证）；1024输出请求上限、关推理。
- 真正硬封后旧选定 PCM 不因后续响声退役，本机直接丢弃后续帧但保持健康/veto。
  显式关麦、Stop、源故障、未知、期限仍 fail closed。任何假授权、真服务未确认
  或错 scope/epoch/receipt 均不能进入实际任务。新的 read-only 相对时标仅量测
  原收到帧、ASR及 Host terminal，不是物理声学时刻或提供方计费。
- 原 UI 在 proof 绑定前待就绪，hard seal 后“语音已收·处理中”，不伪聆听/接管/
  成功。明说麦仍开、后续不成新段/不出站。真实原 Host reply 决定答复。
  原本机源正常已知释放后让已接受任务继续等待，与显式撤权分别处理，
  是另一后续实际生命周期片；本候选未宣布完成此功能。

## 定向证据（所有模型/ASR均自有数字127 TLS替身，0真实服务/麦/设备）

- 早期纯 A 长额度/风险/旧 wire 24/24；首测试曾因测试脚本未 import
  LONG_RISK_TEXT 报错，修测试后通过。真实 wire 最大34+666=700、22逐次计量秒；
  旧 short 对666及 long 对667拒出站。早期 C 真实44.1k FIR测试纠正“raw零帧
  等于实际quiet”的错误假设；实际旧 final 发布门仍245 的实红仅在新 long 修。
  C 最终 `781bb96ba2be05f0c5e182bddc9ae2ce2addf8d8` 五 source 项5/5,
  受影响旧组此前73发现71过2旧资源跳过；原87 JS曾全绿（非本最终组合全跑）。
- 实际组合两端点完整 pipeline + C 五项 7/7，7.056s。首次实际短长 exercise
  已执行，但 long 测试尾部错误引用局部 summary 导致 NameError；仅校正该
  测试中断言位置后完整7/7，不把首次视为全绿。长路径是真软件原44.1k
  Capture/FIR→exact proof→一次短暂稿→超过0.9s、少于1.5s停顿不另分段→真实
  quiet50自动末稿→ASR→唯一原 Host/DSH回复。硬封后增加响声不新开语段，
  原任务只一次。短档正常仍保留。
- B 独立在最终精确同树执行原7 + 长 consent + CLI 选择 = 9/9（6.076s），
  separate long direct DOM 1/1；实际15个 numeric127 connect，外部0。
  B 长：ASR 2/2、457帧/15逐次计量秒，1原 DSH reply；短2/2、98帧/4秒。
  独立真实软件相对测试计时（ms）：worker proof 71，prefix 154→334，
  临时字335，final 892→908，Host handoff909、accept910、实际最终反馈966；
  source lastVoiced799→hardFinal874 ms，actual quiet count50。时标起点不同、
  驱动加速，不是实际1.5秒物理延迟、更不是公网模型时延/实际费用。
  真机启动/真实云速度/自然口述体验仍待另一次本人现场确认。

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u XK_POINT_ASR_MODEL \
 PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest \
 desktop.qa.test_native_ordinary_cloud_pipeline desktop.qa.test_native_ordinary_long_source -q
node --test --test-name-pattern='separate long direct profile' desktop/pet/tests/test_pet_split.cjs
```

真实测试入口只在新的明确长档许可下，由本人本机输入 Key、本人开麦：
先 `python3 -B -m desktop.qa.native_ordinary_cloud_dsh --check-assets --node-root <原锁定运行时>`
（0窗口/麦/API）。随后独立 `--confirmed-ordinary-long-raw-audio-preview`
替代 `--check-assets`，旧 `--confirmed-ordinary-raw-audio-preview` 仍 short。
exit0 需真实同原 Host 接纳1/回复1、ASR validated1–2、Messages1/1及终态、
source/worker/group 已知退出；exit2 未确认完成，无自动重试。
本次开发没有真实 API Key、真实 endpoint/音频/设备/用户机动作。主线是否纳入
由主控另行审定；现场测试必须新的明示许可，不能从旧短档或通用开发授权推定。
