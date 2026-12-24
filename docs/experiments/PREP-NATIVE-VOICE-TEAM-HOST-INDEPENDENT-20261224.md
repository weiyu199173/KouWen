# 同一原 Host：fake-only 连续语音 Team 独立合同（2026-12-24）

状态：独立测试先冻结，未执行/未验收。父公开 main `8a3ad19dffc8dcdec6f2d7af2d0d03dd484af578`。原最小 producer/admission 独立28项及 fake capability/Gateway 独立8项、A实际锁SDK本机回环已存档，不重复算本切片。原真实首验3ffa与实际许可不变。

测试 `desktop/qa/test_native_voice_team_host_independent.py`（冻结 `2616a83a2b4ca74d0acbc08f4fe50b10804256c8`），复用原 `GatewayVoiceTeam.setup_fixture`、实际 `TeamReceiver` 与锁版官方 SDK。不造新模型脚本/Host/worker；只用真实原 Host、实际 SQLite、实际本机独立 synthetic HTTP 接收器。OrderedSpeechMark/SequenceScope/已核 WakeDecision 仅明确合成可信事件，不代表真实 KWS/ASR/人声。两个任意自然虚构目标由同一源交给原可选官方 Team 模型替身；替身的决定不等于真实 LLM 自主判断。

## 两场最小真实锁 SDK 证据

1. held→team：第1轮真实 child 账本已领取 in_progress rev2 且 child 模型请求已到本机接收器 hold；超过无任务 idle 后仍 awake。相同 source 新起声即时 veto，完整自然改口同一 taskId/revision2、同一原始目标与实际当前 JSON。第2轮真实 child/task 即使短 ID 均为 child-1/task-1，也必须属于新 task/revision/turn，完成 rev3 + 父 actual review/wait 才终态。旧 receiver 和错/旧 Stop 拒、旧组确切退出、释放旧回复不得覆盖当前，保守预留20/2child/2task；第3条完整目标真实本地拒、teamRejectedTurns递增、不再向任一接收器发送，仍同一捕获源/授权态待命、上一真实终态不丢，不创建新根。
2. held→direct：对第1轮真实 held child 原确切 Stop；同一 source/listening/capture revision 保留、无其他设备权限；实际 worker group 清退、旧 receiver 失效、一根批次结束，下一真实完整句只给本机拒绝且第2个接收器0。随后在同一临时虚构 profile 由另一个真实 Assistant 实例建立独立文字 delegation，旧 voice 任务/错误 Stop 与关闭源/Host 不能把 peer 任务撤掉。无真实 Key 或其他真实 provider。

```sh
python3 -B -m unittest desktop.qa.test_native_voice_team_host_independent -v
```

必须有精确冻结候选/锁 SDK；依赖缺失记录不能用测试替身代替实际锁 SDK、不能把 skip/未运行当通过。应只做有必要的两场，失败保留。原 Host 的新枚举和 snapshot 是工程证据，未做实际原宠UI/气泡：本轮明确没有 JS 接线，必要安全兼容应避免既有任务历史失效；新 source 历史暂不称已持久化。实际音频、模型/费用、用户桌面/屏幕、系统输入、原生GUI均不启用。

## 精确原 Host 候选独立实际执行

候选 `dcaeda3bcb381c58b450c4cff3cce6dc351a4e43`。公开 compare 确认父 `32f24c391466108f175c5d163b570754fd70198d` 至该 commit 只修改 `desktop/host.py` 一行 import。独立云临时目录由精确父 Git archive 导出，替换并逐 Git blob 校验公开 Host（`4029f9830baf3a8f03392ce1012942e537d04db9`），continuous_voice.py `837c3ba91c1d6c90e6423ee0456676369b238bcd`，独立测试 `262ca1cc132493d9a93c85e0bd9919f10aa773b7`。原锁依赖只读复用、锁文件内容相同、没有重装。子进程使用隔离临时 HOME/TMP 及原假密钥、只允自有127模型替身的 SDK 工作器；不是 OS 级 sandbox。

实际结果 **2/2 通过，0 fail、0 skip，3.567s**。独立测试冻结后未改断言，首次执行通过：
- 场① held→team：实际 owned 接收计数 [5,7]；两轮实际12，严格预留20/2child/2task。真实 child 已领办后持续 awake；可信合成同源新起声即时 veto、原当前目标与原目标 JSON 准确、同根rev2和新turn；旧进程组已观察退出，晚旧回复/旧 receiver/旧 Stop 拒。新 actual child-1/task-1 已 settled、账本完成 rev3，父 review/whole-tree terminal 和原 Host dsh_text_reply 通过。第三条完整合成语段拒、请求不增、仍同source待命、上一整树真实完成未被覆盖。
- 场② held→direct：owned实际 [5,0]，exact Stop 后真实旧组清退；预留10/1child/1task、实际5。确认语音源授权的待命路径保留，后续完整唤醒目标不新开根或发第2轮。另一原 Assistant 在同一个独立虚构档案真实创建的文字 delegation 未被旧 voice Stop、错误 peer Stop 或 source/Host 退出误撤。
- 两场实际接收器错误均 [0,0]、拒绝均 [0,0]（额外越界请求在本地前门直接拒，未达到接收器）；源 start/stop 各1/1，是显式合成可信source动作计数；真实麦克风/ASR/KWS、真实模型/API、用户设备输入或屏幕均0。实际 SDK 使用的虚构模型选择与内部官方 Team 工具不等于真实 LLM 自主决策。

这只是最小新 source 的真实原 Host+锁 SDK 工程回环及两种旧保护，不是用户真实测试、首次交付、实际原宠 UI/气泡或生产 Team 许可；新 source 历史持久化/JS 接线本轮明确不验。前一 main 原普通文字路径及其他回归由 A 另行保存，不混加本2项。后续如修改受测 production blob，应按具体差异核查/限定复验。
