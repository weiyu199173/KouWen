# C3 真人阶段里程碑 · 2026-12-31 00:20–00:34 (UTC+8)

**Owner acceptance is partial, authentic and specific.** User reports continuous voice control over an extended session, successful on-screen five-point star drawing and writing, and microphone remaining connected throughout. User explicitly requests preserving these working paths, accepts merging this milestone into main, and reports inaccurate clicking/other operations attributed to DeepSeek vs desktop coordinates. Coordinate root cause not yet established. Do not claim arbitrary computer operation or DSH acceptance.

## Exact rollback / reproduced installation

- Actual installed runtime source `8eabdac3bae9afac5e3694117b13de9bb599d606` (remote equivalent `7adace6a7aa12a6e319f49500c35bc5d38b5c75b`).
- Previously published integration report `bba6807f6abb15eee7802fb117ac932df8976f42` (documentation only after running source).
- Wheel SHA256 `ca0d30a7cd2d7da722923b1e0cd623a174e977646b68e8a250f639bb8715ad54`; native SHA256 `72d07b21f8328b0c97002ca0f8b9cd8320e48eb4271ded8f11babfd7741bf2d8`.
- Preserve actual installation and code; coordinate development must be a separate branch and test install. No changes to accepted ASR, activation, intent/preemption, continuous goal, or drawing functionality absent specific evidence and acceptance.

## Anonymous actual session evidence

- Session application monitored about 563.55 seconds; exit code 0 with clean owner release. One microphone enable accepted, one mute accepted, zero capture failures. 17,662 valid frames; ASR HTTP 200 on 34/34 attempts, 30 accepted transcripts and 4 empty responses. ASR P50/P95 1.510/2.100 s; endpoint P50/P95 0.769/0.811 s.
- Host: 43 voice submissions written (includes retained re-observations, not 43 independent utterances), 1 text submission, 44 actual model first requests, 44 strict responses, 7 voice + 1 text A published. 33 voice C terminals/claim receipts; 20 scheduled, 13 retained for reobserving. Voice queue P50/P95 7.7/14.8 ms versus previous long stalls.
- Native: 33 physical intents, all 33 positive ACKs (23 click, 10 scroll), 33 settled observations, **not** proof of correct click location. Display marks 41, 40 positive ACK and 40 settled; one false ACK. User directly confirms star and handwriting, not inferred from ACK.
- 11 user pause confirmations, 13 retained new targets / ready, 12 parked goals stopped, one orphan release recovered and confirmed. 109 continuation model requests, 57 admitted plans, 44 recovery plans, 41 line rejections and 10 source rejections. One whole goal verified, 13 stopped, no unknown terminal. Goal counts overlap, not independent success rate.
- Host admission to C schedule P50/P95 1.634/1.866 s; native ACK P50/P95 15.7/81.6 ms; next intent after ACK P50/P95 1.446/3.449 s. Native model first token P50/P95 1.233/1.488 s. Full voice observation to C schedule measured 7 samples P50/P95 3.926/4.698 s.
- Aggregate process tree 113 samples, RSS median 592.1 MiB/max 660.3 MiB, average CPU about 0.90 logical core including sampled application descendants. No raw audio, screenshots, credentials or private task text retained in repository.
- DSH real session not exercised; software tests and known fixture skips documented separately.

## Next isolated fix: coordinate fidelity only

Determine whether model coordinate convention, encoded image extent/letterbox, ROI or rotation, display origin, X11 logical/physical transform, or targeting reasoning accounts for observed wrong clicks. First use synthetic and real nonsensitive calibration points with exact frame identity and observable pointer evidence; do not blindly apply an offset or change normalized boundary semantics. Maintain existing ASR/goal/scheduler/draw path. Human retest of clicking still required.

## 接手锁定卡（2026-12-31 00:38 负责人要求再次核对）

- **唯一真人成功检查点**：`checkpoint/c3-live-voice-annotation-20261231` = `32dc33cee4be593b36c17929ab3c5b21b65351f1`，实际验证源码远端 `7adace6a7aa12a6e319f49500c35bc5d38b5c75b`；两者只差两份记录，程序、测试文件完全相同。合入前主线保存在 `checkpoint/pre-c3-live-20261231` = `77851257486d259fc99d059f47ec879a9f3237c4`。
- 再次从 GitHub 获取 main 与检查点，对比获验候选及本地工作树：1,587 个跟踪文件、完整树 `46a0f8963e837b77b44e2c1b80915680b408fefe` 对齐；原安装源码工作区干净。208 个已安装 Python 源逐个与构建 wheel 哈希一致，零差异；原生二进制仍为上述 SHA。独立测试目录的 upstream/freefall 临时链接是构建输入，不是遗漏的产品代码；其实际干净上游 Git 提交为 `9c899c04a16f013cac4e5ec325580dcf4c4253e4`，按 [固定参考与构建说明](../development/computer-engine-next/README.md) 获取，不复制本机安装或密钥。后续文档修订不改变这些已验文件或此检查点。
- 当前唯一实际 GUI 入口 `desktop/qa/native_startup_guide.py`；开发联调明确传 `--native-c-trial voice-keyboard-goal-c3`，runtime root 与独立 native root 由当地安装确定，保留合法已有设置，不复制密钥。原系统权限、首次范围审核、Stop、撤权有效。默认启动仍为独立只读 A，不能因成功检查点悄悄扩权。
- 核心入口：`desktop/assistant/first_decision_host.py`、`desktop/assistant/native_first_application.py`、`desktop/qa/native_direct_entry.py`、`desktop/qa/native_official_companion_text.py`、`development/computer-engine-next/computer_engine/runtime/direct_owner_bootstrap.py`。运行源还有正式 VIS 与原生平台组件，不能仅拷贝几个文件重建。
- 用户已要求停止代码修改，先讨论再继续；一旦认定坐标任务，使用最新 main 开独立分支及独立测试安装，先确定模型坐标约定、压缩图尺寸、帧与显示器原点、映射是否一致，再做最小改动。无需重做持续监听、首脑、抢占、标记。失败则回退到此检查点，不改写 main/历史标签。
- 新接手先从 [START-HERE](../START-HERE.md)、[AGENTS](../AGENTS.md)、[CORE](../CORE.md)、[TASKS](../TASKS.md) 和 [实证状态](PROJECT-STATUS.md) 核对；历史 C1/C2/Stage9 与当前不一致则以本卡最新证据及负责人明确指令为准，旧文档不代表当前默认。未经负责人认可，不得将后续候选合入 main。禁止用固定业务脚本、模拟成功或 ACK 冒充真人通过。
