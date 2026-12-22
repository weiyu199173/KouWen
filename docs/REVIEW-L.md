# L 轮分支审核 · 语音、双窗与可撤回规划

基线 [9b338a1](https://github.com/weiyu199173/xukong-kouwen/commit/9b338a1)。对比[上一轮](REVIEW-K.md)后的远端快照，43 个新增分支头中 28 个进入合并历史，另 15 个保留作对照。分支存在继承关系，统计按头计，不代表 43 个独立功能。开放 PR 头没有新增或更新。

## 六条集成线

- **98ead3d**　语音修订先在 Host 淘汰旧预览，减少等待下次页面轮询时误用旧目标的机会。保守估计语音时间范围，分开撤销不同来源。桌宠同步候选、停止确认与只读规划共用当前证据。麦克风预热沿用点击时限，撤稿和领取手势绑定具体草稿。自有 Qt 双窗可选短时语音与只读桌宠观察，详见[双窗验证](experiments/G04-OWNED-QT-VOICE-QA.md)。
- **796bb05**　原来入队后的滚动可能不改变子进程账本。现在由原线程重读命中和来源，再由子进程核对票据、期限与队列。仍有最后读回至提交之间的时间差，且已提交的计数无法撤销。详见[交付实验](experiments/G03-QUEUED-SOURCE-WITNESS.md)。
- **247c505、8fda8fa**　解决 [session.py](../desktop/assistant/session.py) 的合并冲突，同时保留「上次结果」与「查看最近对话」。前者按档案结果代次核对，后者只查当前档案最多两轮已保存对话。旧结果被替换后压下迟到回复，疑问句改期先澄清。
- **d633ff6**　[邪月静态分析](../desktop/assistant/XIEYUE-SOURCE.md)复核授权目录身份，直接同名公开定义标记为歧义，避免误报接口兼容。
- **710db80**　保留作者官网的语音、鼠标与小黑洞联动及介绍文件。比对 site 和 OFFICIAL-HOME.md 与作者版本一致。README 与媒体目录沿用基线，没有启用或发布 Pages。

## 复核入口

新增 [双页面回归](../desktop/pet/tests/check_order_pet_cross_page.py)，同一个 Host 分别验证默认关闭和显式启用。用 `python3 -m desktop.host --timeline --plan-preview-fixture` 打开时间轴、展开订单并开启只读同步，指向首行按 P，看到桌宠 A-017 与提示后按 Shift+P，核对两个只读步骤，再按 Esc 等待宿主确认。替换行内容后旧候选消失，过程中无执行任务。时间轴拒绝整屏共享时，测试同步了新提示，并继续检查轨道已结束。

内置订单规划是固定替身，浏览器测试使用虚构数据。Qt 离屏、Win32 逻辑测试、模拟音频设备与本地计数器分别提供证据。尚未验证真实 Windows/macOS 双窗口与物理麦克风联动，也没有证明任意应用中的模型决策、流式执行、读回与重规划已闭环。优先看[下一阶段 G06、G09、G10](../TASKS.md)。

## 逐头取舍

|分支末段与提交|内容|决定|
|---|---|---|
|[g01-g02-g04-g09-clock · 1f7318b](https://github.com/weiyu199173/xukong-kouwen/commit/1f7318bd4dc16b8a0ed863bd4355d663b7922387)|第一核心 G01/G02/G04/G09：同一 Host 保守对齐语音与画面并撤销旧窗口证据|合入|
|[g01-g02-g09-aligned-plan · 6a3ca4e](https://github.com/weiyu199173/xukong-kouwen/commit/6a3ca4e000fd0b61429fa53a029524271291717d)|第一核心 G01/G02/G09：同一个保守语音区间驱动画面与指向|不重复合并。借鉴时间区间算法，由 1f7318b 同时处理自有窗口和语音|
|[g01-g04-g09-owned-fence · 5ec57d7](https://github.com/weiyu199173/xukong-kouwen/commit/5ec57d75b9889ccb72a17cd9a5e09787c853201c)|第一核心 G01/G04/G09：新语音淘汰自有窗候选与迟到读回|合入|
|[g01-g08-draft-gesture · d18db6e](https://github.com/weiyu199173/xukong-kouwen/commit/d18db6e16f3aa8ea0915065fac9b30ebf0277304)|fix(pet): never take a replacement draft with the previous gesture|合入|
|[g01-g09-current-plan · 821a199](https://github.com/weiyu199173/xukong-kouwen/commit/821a199790047500779a3da3e1f4b720674098ca)|第一核心 G01/G09：只读规划与桌宠共用语音证据版本|合入|
|[g01-g09-shared-cancel · ca6d62f](https://github.com/weiyu199173/xukong-kouwen/commit/ca6d62f689281c7c39780aca3b3076597f203eb1)|G01/G09: retire both read-only surfaces on cancel and require new evidence for B|合入|
|[g01-host-voice-fence · 4a59504](https://github.com/weiyu199173/xukong-kouwen/commit/4a59504ff2cf90f7675a2d4395761722763245c6)|G01/G05: reject superseded voice previews at the host before the next observer poll|合入|
|[g01-source-sync-stop · 91169e5](https://github.com/weiyu199173/xukong-kouwen/commit/91169e57f94e3c3c3dc8fd1cc0cb4de6f4d534a5)|fix(observation): clear local candidate and wait for Host stop acknowledgement|不重复合并。由 8ad8456 组合验证停止确认、来源与规划，避免重复修改同一发布器|
|[g01-voice-draft-withdraw · 98f282a](https://github.com/weiyu199173/xukong-kouwen/commit/98f282af79dc14f3650c4522b4affab767f39065)|feat(voice): withdraw only the current unclaimed dictation draft|不重复合并。由 d28f27f 同时保留精确撤稿和预热期限|
|[g02-g04-independent-source-lanes · 74bfa15](https://github.com/weiyu199173/xukong-kouwen/commit/74bfa15bc37c4307f1c5a3214d4154979fa8e6ec)|test(observation): verify independent source revocation on one Host|合入|
|[g02-http-clock-bounds · 446b722](https://github.com/weiyu199173/xukong-kouwen/commit/446b7228c672254414c3759f6f9e64b8550c2b64)|第一核心 G01/G02/G06：用本机请求时间范围校验指向与语音先后|不重复合并。借鉴时间区间算法，由 1f7318b 同时处理自有窗口和语音|
|[g02-live-source-fence · 9b03d97](https://github.com/weiyu199173/xukong-kouwen/commit/9b03d97d0a5466f569ca6b990ead997e6e6fdddd)|fix(observation): retire stale screen anchors when shared source changes|不重复合并。借鉴共享画面失效条件，组合线已同时处理来源切换和语音终态|
|[g03-queued-source-witness · 796bb05](https://github.com/weiyu199173/xukong-kouwen/commit/796bb054b8e0817ac7bd245f51bd980fbeb35d65)|G03: recheck queued owned-source observation before independent local counter commit|合入|
|[g04-g05-coherent-preview · 70def4e](https://github.com/weiyu199173/xukong-kouwen/commit/70def4e6badbf06d4f5bb095ca04c4d893e28f6e)|fix(host): publish a coherent read-only preview scope and candidate|合入|
|[g04-g08-native-preview-stop · 2b56f58](https://github.com/weiyu199173/xukong-kouwen/commit/2b56f5853ad99ca9d0ea788a1bd6fcd11b1912bb)|第一/第二核心 G04+G08：双窗候选保护与停止状态联用|合入|
|[g04-native-voice-preflight · 1dedc5e](https://github.com/weiyu199173/xukong-kouwen/commit/1dedc5e45e93f4cf85e54e44cb1da77864826976)|第一核心 G04：双窗语音 QA 加入只读验收前置检查|合入|
|[g04-native-voice-qa · 004f7ae](https://github.com/weiyu199173/xukong-kouwen/commit/004f7ae074b7f36ba9f7e3a8d4ceea38d885e6e9)|第一核心 G01/G04：同一双窗 QA 宿主接入短时本机语音控制器|合入|
|[g04-owned-console-revocation · 087a968](https://github.com/weiyu199173/xukong-kouwen/commit/087a9689ee8317cfc6637d0786892d788a579e4d)|fix(qa): confirm the local console during owned two-window preview|合入|
|[g04-owned-pet-observer · 00ac8fc](https://github.com/weiyu199173/xukong-kouwen/commit/00ac8fc91855fe4b0e219a738d038579fb1d23cd)|test(qa): reuse the product pet as a read-only owned-window observer|合入|
|[g04-owned-qt-candidate · a68a9d8](https://github.com/weiyu199173/xukong-kouwen/commit/a68a9d887896746aa5dba142ae0c711c51a1d3eb)|第一核心 G04/G06：把自有双窗 QA 的验证证据接到 Host 候选|不重复合并。由 2b56f58 组合自有双窗候选与停止范围|
|[g04-owned-window-evidence · 7c87dcb](https://github.com/weiyu199173/xukong-kouwen/commit/7c87dcbb44ae075f5c2c852fc2b844ea9098b200)|feat(qa): emit a minimal evidence report from owned Win32 windows|合入|
|[g07-owned-voice-click-deadline · 98ead3d](https://github.com/weiyu199173/xukong-kouwen/commit/98ead3da68134ebd9208f7f17dc8c218b422337c)|fix(qa): keep the native owned-window voice click deadline during startup|合入|
|[g07-passive-warmup · 5cccd0f](https://github.com/weiyu199173/xukong-kouwen/commit/5cccd0fa7b91d548d39958d19b9ce4816ade2d7c)|fix(voice): keep the original opening consent deadline during device warmup|不重复合并。由 d28f27f 同时保留精确撤稿和预热期限|
|[g07-tester-review-gesture · 856b90b](https://github.com/weiyu199173/xukong-kouwen/commit/856b90b8354b6b452ef4f383d341bf83fdd60351)|fix(pet): keep explicit review gestures bound in tester candidate|合入|
|[g07-visible-review-gesture · 8ca0b87](https://github.com/weiyu199173/xukong-kouwen/commit/8ca0b8791ab4768607f8383374889ce35173b045)|fix(pet): bind review controls to the visible task and review|不重复合并。保留 856b90b 中与当前任务绑定的确认手势|
|[g07-warmup-draft-gesture · d28f27f](https://github.com/weiyu199173/xukong-kouwen/commit/d28f27f216597c2d681a67307a8d677b1535abe2)|fix(voice): integrate original microphone deadline with exact draft withdrawal|合入|
|[g07-windows-mic-status · adb1816](https://github.com/weiyu199173/xukong-kouwen/commit/adb1816e532c52485a3d0cb1525c96a74ac2139c)|fix(windows): report the microphone state, not a generic active bit|合入|
|[g08-scoped-task-stop-preview · 7212362](https://github.com/weiyu199173/xukong-kouwen/commit/7212362e2df75e6f613dee16feb6088a2c88c087)|第二核心 G08：明确拒绝的旧任务停止不清新的只读候选|不重复合并。由 2b56f58 组合自有双窗候选与停止范围|
|[g09-g01-g07-combined-acceptance · 8ad8456](https://github.com/weiyu199173/xukong-kouwen/commit/8ad84560dc590803d937e4c2ca4ce3918a37d80e)|test(desktop): consolidate current-source planning, scoped draft and expiry branches|合入|
|[g09-g01-source-stop-ack · ebb0b62](https://github.com/weiyu199173/xukong-kouwen/commit/ebb0b626b75082c4953c2725a96d19ea6b21a221)|fix(observation): join plan-source validation with explicit Stop acknowledgement|不重复合并。由 8ad8456 组合验证停止确认、来源与规划，避免重复修改同一发布器|
|[g09-host-plan-preview · f5a4a0e](https://github.com/weiyu199173/xukong-kouwen/commit/f5a4a0e2058b0b59b76cc2b00365f3bdca67614c)|第一核心 G09：为内置订单接入默认关闭的只读流式规划替身|不重复合并。借鉴初版预览，单独引入缺少 821a199 的当前语音版本约束|
|[g09-plan-source-receipt · 7a292b1](https://github.com/weiyu199173/xukong-kouwen/commit/7a292b1cb2c6b2f4e30ef62b800cd3336883ae86)|fix(planning): bind the read-only preview to its current source receipt|不重复合并。由 8ad8456 组合验证停止确认、来源与规划，避免重复修改同一发布器|
|[g09-shared-frame-voice-decision · 4c839b1](https://github.com/weiyu199173/xukong-kouwen/commit/4c839b17d5393ca5ebe1dc0f8e379d980f61cad1)|G09: drive the existing shared-frame anchor from the current read-only voice terminal state|不重复合并。借鉴共享画面失效条件，组合线已同时处理来源切换和语音终态|
|[g10-stop-before-result-marker · 0007f80](https://github.com/weiyu199173/xukong-kouwen/commit/0007f80e4add8b3ae0b1be8d3836b182106c8688)|G10: preserve result state when Stop wins before the editor guard marker|不重复合并。由 247c505 同时处理停止和持久化结果代次|
|[g11-g12-continuity · 5dd9ac4](https://github.com/weiyu199173/xukong-kouwen/commit/5dd9ac4b88eb299a4c22a601b8d57b533b3ea18c)|test(session): join recent-chat readback with the current result fence|合入|
|[g11-recent-dialogue-read · 69f337d](https://github.com/weiyu199173/xukong-kouwen/commit/69f337d0f3db8e644b7a1ef433755b43ac144d2e)|feat(session): read the open profile's committed recent chat on explicit request|合入|
|[g12-confirm-reminder-reschedule · 8fda8fa](https://github.com/weiyu199173/xukong-kouwen/commit/8fda8faade3559337637f400d42ff1cde7eae1c7)|fix(reminders): clarify question-form rescheduling before changing dates|合入|
|[g12-current-result-reply · 32d5a59](https://github.com/weiyu199173/xukong-kouwen/commit/32d5a5902e70ccc380e64c1dcebe86c858bba3c5)|fix(memory): suppress local replies based on a superseded saved result|不重复合并。由 5dd9ac4 同时覆盖旧回复失效和显式对话查询|
|[g12-g10-result-state · 247c505](https://github.com/weiyu199173/xukong-kouwen/commit/247c505ae507c45ab234219c5dc08e414df23469)|第三核心 G12/G10：让最近结果查询和停止使用同一档案代次|合入|
|[g12-result-hint-generation · 89e5317](https://github.com/weiyu199173/xukong-kouwen/commit/89e53177068e4b935879c8f2670a88a95e1c340f)|第三核心 G12：让“上次结果”改用当前持久化代次|合入|
|[g13-direct-name-binding · d633ff6](https://github.com/weiyu199173/xukong-kouwen/commit/d633ff67495c0fe61c4080dd984d3658b9579fa1)|fix(source-audit): report direct public name conflicts as ambiguous|合入|
|[g13-pinned-source-root · fd14836](https://github.com/weiyu199173/xukong-kouwen/commit/fd148361fc2ead082207f56fbf9d7fd039e7ead5)|第四核心 G13：离线静态报告保持同一授权目录身份|合入|
|[official-home · 710db80](https://github.com/weiyu199173/xukong-kouwen/commit/710db802979061a2626ba811444516dbf52b65b2)|官网：增加语音操作时鼠标与小黑洞联动|合入|

## 验证与限制

在仓库根目录运行下列命令。先将 XK_CHROMIUM 和 CHROMIUM_BIN 设为可信的 Chromium 路径。完整可选测试还需准备 PySide6、本机语音依赖、带校验音频的 XK_PREVIEW_MODEL，设置 QT_QPA_PLATFORM=offscreen、QT_QUICK_BACKEND=software、XK_QT_SOURCE_REAL=1 及 XK_QT_VOICE_ENGINEERING=1。单独运行各组，以便定位时序问题。

```bash
python3 -m unittest -v $(find desktop \( -name 'test_*.py' -o -name '*_test.py' \) | sort) \
  desktop.assistant.qa_xieyue_runtime_boundary desktop.assistant.qa_xieyue_report_link \
  desktop.qa.check_local_validation_label experiments.g04_win32_owned.test_probe
export XUKONG_REVIEW_FIXTURE="$(python3 -B -m desktop.test_review_text_block --fixture)"
export XUKONG_DRAFT_FIXTURE="$(python3 -B -m desktop.qa.check_draft_handoff_feedback)"
node --test desktop/pet/tests/*.cjs desktop/qa/check_order_pet_preview.cjs desktop/qa/check_qt_pet_observer.cjs
for t in check_order_pet_cross_page check_spoken_correction check_order_demo check_timeline_privacy check_timeline check_voice_partials check_local_reply_bubble check_order_demo_hit_recheck check_timeline_drawn_frame
do
  python3 -m desktop.pet.tests."$t" || exit 1
done
python3 site/test_site.py
```

- Node 120 项、官网 12 项通过。上列页面与模拟检查通过，另验了撤回复、输入校验、未知结果、澄清四组 Host 到页面映射。模拟脚本不计作真实桌面验收。
- 首轮并发运行时，新观察提交被拒和滚动前预检失败各一次。单独复跑两项通过。第二轮本机语音测试未在两秒内进入唤醒状态。没有证明这些失败全由机器负载导致，未放宽票据时限、等待条件或运行时授权。G03 和 G07 继续追踪。
- 后续复跑在撤稿和溢出两组测试中发现模拟送帧意外争锁。正常输入改用与停止测试一致的同步方式，故障注入仍直接调用回调。新增独立线程占锁反例，验证非阻塞回调立即中止并保留原草稿。生产录音路径未变。
- 最终按测试名去重汇总，非语音目录 722 项中 721 通过、1 跳过，修正后重跑整个 desktop/voice 目录 181 项中 179 通过、2 跳过。共 **900 通过、3 跳过**，分组结果，未取得单次全量全绿。缺少指定本地推理文件、固定 ASR 音频集和 KWS 模型。真实语音样例的部分稿到终稿测试通过。
