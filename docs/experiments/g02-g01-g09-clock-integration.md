# G02 + G01/G09 · 同一语音区间，同时约束画面、订单与只读规划

候选从 `821a199790047500779a3da3e1f4b720674098ca` 起，远程 origin/main 仍见 `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。隔离副本输入核对 139 个 Git blob。此补丁用于已有 G01/G09 的 821a，不应与基于 9b338a1 的独立 G02 补丁重复叠加。本轮不推送，未与其他原生窗口分支组合。

## 合并取舍

独立时间区间设计的适用原理：Host 的采样时间夹在浏览器请求两端；加 1ms 本地定时器留量，使用保守的起点上下界。执行前原有的 200ms、有效期、2秒限值不放宽；检测时钟跳变或回退时清空旧证据。同一个新的语音事件只算一次时间区间，交给 G01 的逐事件 `consumeEvent` 及共享画面的 `align`。没有新增平行语音通道；未重置 `seenSeq`，同批后面的事件不提前盖章。保留语音取消之后帧与指针必须都新于 `evidenceAfter` 的要求、已失效位图不得画回、旧终态不抢 B。

区间横跨变更帧时不给参考锚；横跨新指针时可以留同一诊断画面但不给标记或候选。代码只改两个投影文件，不改 Host、授权、隐私范围、停止协议、语音采集、计划传输、执行代码或计划范围。G09 仍只用于内置虚构记录且须手动 Shift+P。原有 QA 的手算中点旁路被替换为真实轮询，正向合成点声输入与既有正例一样错开 80ms，不是产品规则。区间重叠保留为专门的反例。

## 同组证据

- 44 组实跑本机 Host/HTTP、实际订单与画面 JS、确定性时钟。RTT 40ms，采样位于第 4ms 或 36ms。旧 821a 产生 29 个只读候选，其中 6 个语音早于或恰同新指向；合并后产生 15 个、误绑 0。24 组重叠，拒绝从 10/24 改为 24/24；最小通过间隔分别 6ms 与 38ms。8 个真但无法证明时序的临界正项改为要求重指。过 2 秒上界、约 55ms 漂移、过慢请求、回跳宿主校时包、迟到 A 响应全部有对照。
- 共享画面两例的旧中点都画了新指针；合并后跨不同画面不显示锚，跨移指的同像素画面只留下诊断图。明显晚于重指的 B 正常显示。合成 PCM→实际 VAD/语音控制器→真实 Host/http→桌宠和观察页脚本：包括取消、澄清、排除、超长丢弃、延迟图像和网络回应、B 独立手动计划；没有调用系统执行器。
- Python 64 项，62 项通过，2 项缺固定模型及 WAV。Node 76 项，全通过；9 个 PCM 定向场景反复运行。此轮是虚拟 DOM 和假媒体、合成 PCM、真实本机控制器/服务和页面代码，不是实 Chromium、真人麦克风、原生双窗或外部模型。网络时钟区间不量化麦克风采样/驱动偏差，也不能证明没有未观测到的漂移。

```sh
python3 -m desktop.pet.tests.check_order_demo_hit_recheck --clock-bounds
python3 -m desktop.pet.tests.check_order_demo_hit_recheck
python3 -m desktop.pet.tests.check_timeline_drawn_frame
python3 -m unittest desktop.grounding.test_plan_preview_fixture desktop.grounding.test_order_pet_preview desktop.test_local_reply_stop desktop.test_timeline desktop.test_host desktop.voice.test_partials
XUKONG_REVIEW_FIXTURE="$(python3 -m desktop.test_review_text_block --fixture)" XUKONG_DRAFT_FIXTURE="$(python3 -m desktop.qa.check_draft_handoff_feedback)" node --test --test-concurrency=1 desktop/pet/tests/*.cjs desktop/qa/check_order_pet_preview.cjs
node --test --test-name-pattern='typed Host voice fence|successful commit reply|one Host voice cancel|voice correction removes' desktop/qa/check_order_pet_preview.cjs
```

复现旧 821a：保留其生产代码，只将改过的区间/画面驱动测试置入临时副本；分别用 `--expect-old-clock` 和 `XK_CLOCK_VARIANT=midpoint`。独立 G02 若尚未随 821a 审核进仓，可从该候选的上一个补丁读取，不是安装依赖。
