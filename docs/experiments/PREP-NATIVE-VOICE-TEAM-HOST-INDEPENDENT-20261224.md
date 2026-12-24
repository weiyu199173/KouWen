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
