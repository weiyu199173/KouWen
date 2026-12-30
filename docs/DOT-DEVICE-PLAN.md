# 叩问统一交互 · 主控复核与 Dot 真机工作单

**2026-12-31 最新实机接续：** [C3 真实阶段](C3-LIVE-MILESTONE-20261231.md) 冻结完成；以下第0轮、C1/C2、旧候选记录只作回归和历史。不要回到旧链路重开授权或增加新的业务闸口。当前等待负责人讨论；后续仅坐标校准/映射及其受影响回归，采用明确 C3 选项、原安装独立保留，不修改已成功的持续语音、抢占、屏幕标记。真实 D、R7 和未测可靠性项保留，不擅自扩大验收。

**2026-12-30 05:51 历史 C1 断点：** 负责人已确认C1键盘连续2次、语音连续3次真实单轮滚动全部通过；同源A正常、局部目标镜像/历史证据处置、同钟ACK及独立视觉核验成立，[P0实际记录](P0-READINESS-20261230.md)。C1只开放明确新请求的单次滚动，打开百度按本轮范围拒绝。下一轮C2按负责人最新要求扩大可逆操作范围到鼠标点击、键盘输入与实际多步网页打开；同一次首模型、原执行器、同一任务连续上下文、原授权选屏、真实坐标、Stop、撤权、实际每步效果、普通A不打断，先软件负例及真实新范围批准，再本人真人验证。未验收一般C多步及D，默认A仍只读，旧模式不能自动提升权限，不承诺R7。完成状态只在详情留存，不弹C成功/核验气泡。

**2026-12-30 03:24 当前断点：A 联合真人通过，6/6。** [真实统计](P0-READINESS-20261230.md) 已验键盘、语音、同一首脑只读屏幕及对话窗。优先完成五分钟安静、静音释放、恢复、撤权、回声与迟到回执的独立可靠性复验；再按 P0 电脑输入的单步键盘→语音→多步顺序办理。当前默认 P0 不允许实际输入或 D；不要以许可的 A 扩大 C/D。

**2026-12-30 01:21 历史 P0 限权键盘实际通过（RC.1 候选）**：[真实 A/桌面感知与整改](P0-READINESS-20261230.md)。下一轮为真人开麦前真实 ASR 接收方就绪与一次明确范围，随后按原表逐项测。不要以已验 keyboard-only scope 开麦、操作电脑或派发 D；现行限权键盘与语音权限明确分离，叩问首脑 API 独立于 DSH 工作模型配置。

请 Dot 从当前 main 建独立测试分支，先记录 git rev-parse HEAD。先做第 0 轮，给负责人看环境差异和本轮授权范围，再逐轮联测。每次调整保留旧结果，单独提交，重跑受影响用例和停止、撤权。不要重置用户档案或自动下载本地模型。

**2026-12-30 当前用户启动入口：** [六步图形向导](NATIVE-STARTUP-GUIDE-20261229.md) 替代要求用户手输显示器指纹/API 的 terminal 流程。原命令保留为开发诊断与可信接缝。环境检查完成前不可越过该步；全跳过仅离线待命。原权限、P0 禁 D、真实设备和模型验收标准不变。

## 首轮准入与整改顺序

**原主控准入顺序**　第 0 轮起始结论保留作历史；当前目标机已核实，真人联合 A 与声键 C1 单轮滚动已通过，C2 多步和一般输入仍单独验收。下表优先于下文通用场景列表。每一行只开放本行范围，未通过的路径保留关闭，其他独立项目可继续。这里的顺序用于联调，不给产品新增逐动作询问。

| 顺序 | Dot 先做什么 | 达标后和负责人一起测什么 |
|---|---|---|
| P0 环境 | 检查当前系统、显示协议、桥版本、原生构建、实际导入路径、首脑配置、语音服务、测试档案与工作区。照第 0 轮补齐缺件，验证本机可复现启动和退出。重启默认 OFF，拒绝时零采音、零抓屏、零任务外发。确认撤权、Stop 和官方工作台入口可达 | 给负责人简报，列出可测项、受阻项、接收方和可能费用。未获对应授权前只做离线与元数据核验 |
| P0 限权键盘 | Wayland 明确选择无屏。X11 必须按下文选屏并用只看模式，先清空敏感内容。两者都禁止电脑输入。无屏和只看开关不限制官方 DSH 工具，另核准隔离工作区与只读权限。不能限制 D 时先在 Host 允许路由中排除 D 并补拒绝派发回归，不能只靠提示词 | 键盘先问一句普通问题，确认零开麦、零 ASR、零 D 会话、无输入。权限允许时再单测只读 D，核对一次派发、同会话继续、独立任务互不覆盖 |
| P0 真人开麦 | 保持上述限权环境，验证拒绝开麦、静音释放、撤权和迟到回执失效。由本人主动开启。先用耳机或关闭播报，再在无输入、无可写工具条件下测试扬声器 | 依次做安静五分钟、短问、停顿续说、否定改口、系统朗读、静音重开、撤权。核对每个有效语段一次转写、一次首请求，无自触发委托。若回录触发，先查 continuous.py、controller.py 与系统播报的播放时序和回声处理，补回归再开放语音操控 |
| P0 电脑输入 | 仅在实际 X11 选屏、输入租约、坐标映射、帧时钟和本机 Stop 已核实后，在可丢弃测试页用键盘触发单次滚动。先证实无二次首规划、真实新画面核验、Stop 后无新输入和撤权失效 | 键盘单步及真人限权测试都通过后才做语音 C 单步，再做多步、改口和 A/C/D 交错。失败即退回上一档。Wayland 先完善生产者与捕获时间证明，Windows、macOS 独立验收 |
| P1 可靠性 | 查旧 SDK 团队回放的间歇失败，记录首次失败与复跑差异。官方 D 活动转次无精确停止证据时保持未知，提供工作台核查路径，禁止扩大取消范围 | 先试并发问答、任务归属、停止及断网恢复，再测完整工作台和气泡 |
| P2 性能 | 保留未调优的同机基线。按下文第 5 轮先定位模型往返、核验和等待时间，再调整断句、帧率、压缩和局部图。每次只改变一项主要变量 | 同一组场景对照复测，记录快慢与误操作率。替代路径验收后才清理旧依赖 |

**首轮交付**　先提交环境清单与启动复现步骤、必要补丁和失败回归。每项标注通过、失败、阻塞或未测，附版本、场景、脱敏计数和下一步。真机证据和软件证据分列。发现越权或误动作立即按下文退出。只推独立分支，主控负责合入。

基线 af31a9c 再核查了 X11 预览、持久授权、选屏、安装入口模拟和监听门控，36 项软件用例通过。未连接目标机。复跑时按文末设置环境并执行下列命令。

```bash
python3 -B -m unittest desktop.qa.test_native_x11_preview_entry desktop.qa.test_persistent_interaction_consent desktop.qa.test_selected_target_scope desktop.qa.test_installed_v2_native_joint desktop.qa.test_native_listening_gate
```

## 本次接入范围

基线 [f327a47](https://github.com/weiyu199173/KouWen/commit/f327a47ad3dcf3eb3a9a860a447ecf97a2bc170f)，[交付分支固定版本](https://github.com/weiyu199173/KouWen/tree/bc8f141891811c8ea4c5ef222566982c1a6e1fe2)，69 次提交，204 个变更文件。保留原提交关系。合入范围是可选 Linux 预览及软件回归，旧 portable 自动构建已关闭，历史手动恢复保留。正式默认入口、旗舰安装包、原 Stage 9 私有成功版本、R7 及跨平台签核分别管理。旧语音实验分支不叠加。

| 环节 | 本次核对的位置与行为 | 真机需要回答的问题 |
|---|---|---|
| 授权和启动 | desktop/qa/native_direct_entry.py → native_official_companion_text.py → desktop/assistant/direct_native_launcher.py。首次范围保存在私有档案，同范围主动重启可复用，设备与动作不能自动恢复 | 真实 GTK 授权文字、按钮可达性、撤销及系统选屏是否一致 |
| 语音 | desktop/voice/continuous.py 用 30 ms 能量判定，预缓冲与自适应静音尾，speech-bridge.mjs 接官方语音 | 能量判定不能证明识别人声或消除回声。必须测扬声器回录、环境人声、半句与丢帧 |
| 首决策 | first_decision_host.py → first_decision_ipc.py → direct_first_provider.py。A 可显示流式暂态，完整回执才确认。当前多模态预览需要独立直连凭据 | 验证实际模型支持内联图片与完整 SSE。现有免单独密钥中继限无图，不能当作已复用 DSH 视觉凭据 |
| C | 原生帧和任务种子进入原执行器。取消额外风险评分、逐步询问和重复首规划。保留范围、系统许可、映射、Stop、撤权、效果核验 | 同一动作的输入 ACK 不能证明结果。三步夹具仍有 1 次首请求、2 次后续规划、3 次核验，逐项测实际成本 |
| D | official_first_dsh.py → 官方桥和会话，任务 ID 与 revision 归叩问 | 真实工作台的工具权限继续有效。rc.4 活动会话取消缺少精确转次证明，未知时须明确显示并在工作台核对 |

主控修复了标准 CI 无法导入 desktop 的问题。复现界面刷新与 D 回执同时访问 SQLite 的竞争后，将最终授权复查和本地提交置于同一 Host 锁内，外部调用仍在锁外，不重试派发。A 逐片统计 UTF-8 字节，避免每片重复散列全部前缀，保留总量上限与终稿一致性检查。浮球仅在原生麦克风接管和交还时修改可访问性属性。补充键盘外发、后续画面和静音说明，授权长文可滚动。

## 真机顺序与放行条件

0. **只核对环境**。按[已安装入口和完整命令](UNIFIED-OPTIMIZATION-ACCEPTANCE-20261229.md)核验 AppImage、原工作台正常退出、桥版本、已准备的 Brain Python 和 native owner 路径与独立可信 SHA256、工作区、接收方和端口。不要直接运行带占位符的示例。若只有源码，先按开发引擎 CI 准备固定上游、编译并记录产物和依赖，核实官方应用实际装载本次桥，再进入设备测试。缺少任何产物就记录缺口。首脑使用本机私有环境变量 KOUWEN_FIRST_DEEPSEEK_API_KEY，不读取或复制 DSH 密钥。不要把密钥写进命令行或报告。选择隔离测试工作区与无敏感信息的桌面。
1. **先键盘**。Wayland 用 --native-no-screen 跑 A 和只读 D，确认键盘不会开麦。X11 先执行文档中的 --native-list-owner-displays，用户核对目标后显式传 --native-x11-preview、显示器 ID 与签名。用 --native-view-only 复查 C 被拒。切换权限范围须重新确认。Wayland 未证明严格帧时间下界前不放行有屏 C，也不能悄悄改用无图请求。
2. **再开麦**。拒绝授权、重启未启用时零采集零外发。明确启用后安静 5 分钟 ASR 为零。测轻声、短句、停顿续说、否定、长句、播放系统答复、断网、静音恢复和关麦重开。每段至多一次 ASR，旧回执不得触发请求。静音期间已有任务可结束并显示气泡。撤权后重启无旧源和旧动作。若 TTS 自触发，先关闭有输入权限的试验，补回声控制后再测。
3. **交错执行**。先在可恢复的测试网页单步滚动，再打开收藏页、连续翻页、中途改口。穿插 A 问答和两项独立 D 委托，A/C/D 各至少 10 例。A 无新会话，C 首动作无重复规划，D 继续时沿用原会话，新委托只建一次。切换显示器、过期画面、窗口移位、黑帧、缩放变化时检查是否拒绝旧坐标。仅执行已授权的可逆操作。
4. **中断和反馈**。分别在排队、模型流中、已接纳未输入、输入后待核验时 Stop，随后撤权。观察指定任务无新增输入，无旧动作重播，其他任务不受单任务 Stop 影响。记录提交、实际收到、独立核验、完成四个时间点。D 区分待执行和已运行，无法证明远端停止时提示未知。检查三槽气泡、27 个动作和工作台外观，另按 VIS、56 项和 R7 逐项留证。
5. **性能和调整**。仅在本人同意后使用 --local-aggregate-timings。键盘与语音、冷启动与热复用、相同服务和页面分别记录，每组至少 10 次，关键组扩至 30 次。末次有声→封口→ASR→首路由→物理输入→ACK→新帧核验→气泡。记录各段及同钟总耗时、P50/P95、失败率、模型/核验/Files 次数、图像字节与尺寸、CPU/RSS。预热 HEAD 单列。缺总耗时就留空，不能相加分位数。无同机基线只报绝对值。首动作下降 20–35%、多步下降 15–30% 待验证。

任一越权、重复输入、串任务、误报完成、Stop 后继续执行立即停该场景，撤权并核对官方任务。保存脱敏复现条件，回到上一个已验证构建；禁止倒退用户数据库或重写 main。原代码对照点 f327a47 仅供软件排查。优先根据实测减少重复模型往返与动作等待，随后调帧率、压缩和局部图，最后按[瘦身清单](UNIFIED-SLIMMING-INVENTORY-20261229.md)做干净安装和分平台复测。未经实测不删除旧 SDK、视觉资产和依赖锁。

每轮交回下表。只分享脱敏统计，保留失败样本，不上传原始语音、截图、密钥、私有日志与 Portal 诊断。

| 版本及平台 | 场景和授权范围 | 样本/失败 | 预期与实际回执 | P50/P95 与请求数 | 结论、变更及重测 |
|---|---|---|---|---|---|
| 待填 | 待填 | 待测 | 待测 | 待测 | 未签核 |

## 主控软件复测记录

使用 Python 3.12、Node 24、可写临时 HOME 和锁定的上游。运行前核实两个 upstream 检出、官方语音依赖目录及原 xk-agent 锁依赖。以下从仓库根执行，只用于隔离软件回归。实际硬件、云端接收、GTK 排版与 Rust 平台构建本轮未独立复验，候选自报结果见[原清单](UNIFIED-OPTIMIZATION-ACCEPTANCE-20261229.md)。

- 标准引擎 444/444。原测试在不可写 HOME 及未准备源码时失败，按正式准备流程修复导入后通过。
- Host 扩展集 378 项，368 通过，10 项可选本地模型、声音素材或相关 SDK/TLS 组合跳过。另做 12 次连续安装入口模拟，均通过。原 D 回执竞争复现于同一工作区。
- Node 桥与浮球 337/337。旧 main 对照有 4 个夹具失败，已更新 DOM 函数签名、窗口和空闲计时器模拟。另跑 5 个 rc.4 脚本。旧 SDK 语音回放由 Python 提供输入，5/5 通过。团队用例曾间歇停在模拟子任务，独立和组合复跑均通过，原因未定，后续保留观察。

```bash
export HOME=$(mktemp -d)
export XK_VERIFIED_OFFICIAL_SPEECH_MODULES=/absolute/verified/node_modules
engine=$PWD/development/computer-engine-next
stage=$(mktemp -d)
(cd "$engine" && python3 -B -m computer_engine.ci.prepare python "$stage/engine")
export PYTHONPATH="$stage/engine/src:$engine:$PWD"
python3 -B -m unittest desktop.assistant.test_continuous_voice desktop.assistant.test_keyed_delegation desktop.assistant.test_official_dsh_observation desktop.native.test_native_first_gesture desktop.native.test_native_first_slots desktop.native.test_native_mic_control desktop.qa.test_activated_listening_wire desktop.qa.test_continuous_listening_fixture desktop.qa.test_direct_native_launcher desktop.qa.test_first_decision_host desktop.qa.test_first_turn_metrics desktop.qa.test_installed_v2_native_joint desktop.qa.test_keyed_dsh_owner desktop.qa.test_listening_speech_wire desktop.qa.test_native_continuous_dsh desktop.qa.test_native_continuous_local_recognition desktop.qa.test_native_first_application desktop.qa.test_native_first_resources desktop.qa.test_native_listening_gate desktop.qa.test_native_official_companion_text desktop.qa.test_native_official_voice_pair desktop.qa.test_native_ordinary_cloud_pipeline desktop.qa.test_native_ordinary_direct_official desktop.qa.test_native_ordinary_long_source desktop.qa.test_native_ordinary_retirement desktop.qa.test_native_owner_pair desktop.qa.test_native_x11_preview_entry desktop.qa.test_official_speech_source_probe desktop.qa.test_original_native_c_joint desktop.qa.test_original_v2_c_d_joint desktop.qa.test_persistent_interaction_consent desktop.qa.test_selected_target_scope desktop.test_dsh_delegation_flow desktop.test_dsh_delegation_host desktop.voice.test_continuous desktop.voice.test_mic desktop.voice.test_mic_clock
node --test packages/dsh-companion-bridge/test/*.test.mjs desktop/pet/tests/test*.cjs
for f in packages/dsh-companion-bridge/test/*fixture.mjs; do node "$f" || break; done
PYTHONPATH= python3 -B -m unittest desktop.qa.test_native_voice_scope_request_host_independent desktop.qa.test_native_voice_team_host
```
