# 原连续语音 Host × 官方 DSH Team：两轮受控回环准备（2026-12-24）

## 范围与恢复点

基线 main `8a3ad19dffc8dcdec6f2d7af2d0d03dd484af578`（已合真实官方 Team producer 和私有 gateway 组件）。独立分支 `prep/native-voice-team-host-20261224`，代码/测试定稿 `dcaeda3bcb381c58b450c4cff3cce6dc351a4e43`，本机精确三文件树 `9bd22bc0e951d0ea94a228bd854c785b9dc082f6`。关键文件 blob：

- `desktop/assistant/continuous_voice.py` `837c3ba91c1d6c90e6423ee0456676369b238bcd`
- `desktop/host.py` `4029f9830baf3a8f03392ce1012942e537d04db9`
- `desktop/qa/test_native_voice_team_host.py` `2759d65692c1cb378066b37e861792c69671833b`

本次复用**一个原 Host、一个原语音会话和原 DshGateway**，不是天气/其它业务脚本、第二 Agent、独立执行器。只允许受信进程内显式 `natural_team=True` 与精确 `NaturalTeamFixtureAccess` 的两个独占监听 127 接收器；普通 DSH、真实 Team、原 strict 2 子 2 任务、视觉与声源授权不改变。无新的 CLI / 用户设备入口，真实本人首验仍为原固定 3ffa659 一根文字/可选公开 Search，绝不扩大此批。

- 受信合成 ordered_pcm/chat source 不冒充真实语音或设备时钟，只验同源、语段序号与独立 scope。使用原 `decide_wake` 产生合成一致判词；弱声学注意力不能进入本 Team 范围。硬禁 typed、浏览器 scope/字段注入、独立历史删除、设备和实际模型服务。先空唤醒可同源 idle，完整正文进入原 Host，保留原话；改口由原 delegation CAS 送「原始目标（仅供理解，不再执行）」/「当前有效目标」原结构。不发额外分类请求，不强制 Team；synthetic model 自主选择直答或官方团队工具路径的接口实证，不宣称真人模型语义。
- 每次最多 1 子、1 个 ledger 任务、10 model streams、512/off；同根两个修订合计保守预留 20。Host 本身最多接受两轮，未核的 worker admission 不当作可再接受第三轮；第三完整句归本机批次额度拒并回同源待命，不改写已真实终结的当前树。仍活动时静音期不自动结束；新起声先 veto，原 Host 复核并精准修订，旧 group 真退出后才可继任。
- 当前隔离测试只有一个根。原任务 Stop 只终止本根/子工作，关闭该批的进一步 DSH 准入，**同源本机待命保留**；以后合成再唤醒不能送一个新根。彻底关闭语音才退役声源。新 Team 首声创建使用空前驱 CAS（不能接替另一真实本机 profile owner）；仅当前本会话拥有的 task 能 Stop/修订，独立任务不受关闭误撤。以上是一根两轮工程夹具，不等价正式 CORE 多根/长期授权。
- 原 Host live snapshot `dshNaturalTeamFixture=true` / `dshTeamTurn` 精确身份/真实官方进度、终态继续走原私管 `normalize_team` 和已验 gate。连续源 `scope=native_dsh_team_fixture`，只含本机短语状态与已拒次数等 QA 字段；未增加普通气泡计数设计。
- **本步不写新的观察 history ticket**：现有 persistent `local_fixture`/JS 历史解释固定 strict 2/2，若混入 0/0 或 1/1 将污染旧投影；仅本次新专属模式明确跳过持久 observation。旧 ledger 原记录和 active delegation identity 完整保留。下步需单独适配新 source 的真正历史及原 UI 共轨、父/子详情、固定泡和 X，之后再启持久化；不把当前 backend snapshot 当用户看见的原生任务/气泡。

## 实际证据（云端，锁 SDK 0.3.0-rc.4）

依赖锁 SHA256 `9cb0797e7d7cada8a00c20fa135ad9502af15824def99119478d5a66a714c1ab`，复用前一轮本机 exact 锁目录，未重新安装。代码先逐小公开保全：4fe4c83 源、45029c2 主机、6e4cef 空前驱/Stop ownership、32f24c3 两合成测试；首次两项在 Host 创建时报缺少 DshGateway 导入，全部 0 wire，dcaeda3 补 exact class 导入后定向复测 **2/2（2.698s）**。

```sh
PYTHONPATH=$PWD python3 -B -m unittest desktop.qa.test_native_voice_team_host -v
PYTHONPATH=$PWD python3 -B -m unittest desktop.assistant.test_continuous_voice desktop.assistant.test_task_history desktop.assistant.test_team_observation desktop.qa.test_native_natural_next_root -q
```

- 原 source 模拟一次用户启麦，待命合成弱音/环境语句不提交；真一致判词类型的合成裸唤醒无任务 idle 回本机待命（0 wire）；同 source 合成完整原话 direct rev1 真实官方 SDK 1 个 127 POST、0 子 0 task、实际文字终态（无虚构 root_review）。同根 rev2 合成任意更改完整目标的真实原 SDK 7 个 127 POST，真实 1 子 1 task、领取→完成 rev3、同一父任务真实末文 review 与 session/wait 证据沿原私管归一后正常终态。**实际请求 [1,7]，8/20；**完毕后第三句无额外请求，原终态/同根不变，旧 Stop 拒。模拟启闭 1/1，两个接收器错误 0。旧 strict Team 一条观察档案与 Host 同项目旧历史视图逐项相等；不写新 history ticket。
- 另真实同一 SQLite profile 的独立文本委托实际存在，首句 empty predecessor CAS 拒，0 请求。源关闭及 Host 退出后独立 owner 仍 current。
- 原受影响回归 27 项，26 PASS / 1 SKIP（固定离线 ASR 公开资产未配置），无 fail，18.206s。涵盖原 continuous/历史/private normalize/自然多根。
- 独立测试（测试 `2616a83a2b4ca74d0acbc08f4fe50b10804256c8`，最终证据 `e5914ba8255820569fa225c1c11a62d45f1f4b98` / `docs/experiments/PREP-NATIVE-VOICE-TEAM-HOST-INDEPENDENT-20261224.md`，`desktop/qa/test_native_voice_team_host_independent.py`）同两精确生产 blob，在同锁 SDK / 自有 127 回环运行 **2/2 3.567s**。真实 child 领取后持有模型回应/沉默超出 1 秒 idle，实际 `held→team` [5,7] 12 POST / 20 保守额度：合成新起声 veto，旧真实自启 worker group 清退，新同根 rev2 实际子/task-1 独立 ledger 结算，旧版本晚回执/旧 Stop 拒，第三句拒且真实新终态保留。另 `held→direct` [5,0] 5 POST / 10 已预留：实际当前任务 Stop 而同一合成声源待命，后续完整句不新建根、不新 wire，另真实 peer 本机委托未被旧 source Stop/退出误撤。两场接收器 errors/rejected [0,0]，模拟源启闭 1/1，旧 group 真实结束（不是仅替身 event）。
 
上述是真实本地锁 SDK、官方内部任务/子会话/lifecycle、Host/SQLite 的有限合链；声源事件与模型响应为合成/可信替身，真实麦克风、实际 ASR/KWS 推理、用户电脑、真实 Provider/系统操作、原生窗口及完整历史/JS 皆 0／未验。4.3/2.7 等正式验收与 CORE R7 不签，不变更用户已确定的产品交互。下一片是显式新源的原历史/同气泡/UI 接线与独立验收，仍不能自动扩大真实范围。
