# 叩问 C3 独立审查与候选验证

分支 `agent/review/latest-intent-loop-20261230`。未合入。代码验收到软件边界，真人验收仍开放。

## 基线和结论

- main `77851257486d259fc99d059f47ec879a9f3237c4` 保留 A 和 X11 C1 声键滚动验收，见 [P0 实证](P0-READINESS-20261230.md)。一次授权检查点 `b92bb4cd3b20674ecdd56e67a8f850bfde98674a` 与 main 均为候选祖先。
- 独立克隆最初读取开发分支 `be86d1f437809e1223f313aaefade463382a89ab`。此时新代次回调未绑定，原生挂起续步时，新 reserve 后旧许可仍有效。开发者随后补齐接线和目标传递，在本候选首次提交前快进至 `2e7069a0eccac8a74450fc9d0abbefd2d77629ee` 并重做反例。另复用了三笔已审补丁，代码对照点为 `00cae1af0b438972d1cdf33c24472afcfb1da4cd`。开发分支继续独立演进。只看本轮增量可用 `git diff 00cae1a HEAD`。直接合到 main 还会带入此前未验收的 C2、C3、向导、DSH 等差异，不建议直接合入。
- [22:51 记录](C3-REAL-REGRESSION-20261230-2251.md) 来自更早版本。9 个 HTTP 200 中只有 6 段有效转写，6 次首决策中 3 个 C 只有 1 个被原生接纳。三个点击 ACK 和三张后续画面仅证明机械链路，整体完成无证据。Host 队列 P95 26063 ms 和首 token P50 1.13 s 的分位、起点都不同，不能相减归因。本次反例证明存在阻塞路径，未证明历史每次请求命中了哪一条，也没有新的真人时延样本。

## 从正式入口到结果

| 环节与源码 | 必须保留的判断 | 审查结果与设计 |
|---|---|---|
| native_startup_guide，persistent_interaction_consent，direct_native_launcher | 持久授权匹配身份、接收方、选屏、动作范围，系统权限、撤销及本次开麦代次独立校验 | 同范围启用复用授权。语音会话由麦克风控制，单段 VAD、普通 A、任务结束不关麦。真实采集故障或撤权可退役。设备释放未知仅禁止再开输入。 |
| desktop/voice/continuous.py，direct_listening_asr.py，ListeningFinal，CompanionHost.native_first_user_actions | 完整语音终稿一次认领，键盘只消费一次本地票据。语音起始只做临时派发保护 | 两者进入 HostFirstIngress._enqueue_locked。旧代码键盘在设备退出后先被菜单拦下。现有已授权的 C3 对话可走同一纯文本入口，不申请新设备。 |
| first_decision_host.py，native_first_application.py | 外部终稿推进代次，内部重观察沿用原代次和 utterance。必须拒绝旧回复、错误任务和错误作用域 | Host 清除旧执行资格，保留有界历史和精确取消凭证。跨进程撤销到达前仍有 IPC 时间窗，不能声称能收回已发输入。新意图不等待旧目标业务终态。 |
| first_decision_ipc.py，direct_owner_bootstrap.py，first_decision.py，c3_intent_only.py | 原生校验会话、序号、代次、摘要、nonce。DeepSeek 固定接收方，严格完整响应才可选路。无图仅送授权文本，不发送空白假图 | Host 移出 FIFO 仍可能卡在原生唯一 pending。新代次接纳后释放旧模型槽和未进入分配器的 claim。已进分配器或已转移的动作仍归原屏障处理。原请求是否已提交不明时不改接收方重投。 |
| direct_c_scheduler.py，c3_voice_control.py，c3_intent_readiness.py | 新动作取当前映射、画面、同钟 ACK、原作业、实际空闲和 held 证据。固定释放只证明释放 | 没收到旧 claim 时 Host 无法命名旧任务。新目标可在旧 ACK 未到时成立。原生复用精确停放或未知退役流程，实际释放后关闭旧逻辑任务，下一帧再次检验再规划。继续或改口须重新规划。 |
| action_ledger，verified_readback，c3_goal_slices，首脑续步 | 保存客观回执和后续画面，可接受内容相同的新捕获。C1 保留原独立效果核验 | C3 按新画面继续，分片不能证明完成。同一模型的 goal_check 是额外调用，保留其整体证据门槛。若将来主响应同时携带可审计的当前观察与明确全目标结论，才有理由合并这次调用。 |
| A 投影、VIS、D | A 的发布、界面绘制分开；D 使用原委托身份、授权、会话与 Stop | 独立 C3 试验没有增加 D 入口。原有专业委托另行验证。没有重绘桌宠、改变 provider 或引入业务脚本。 |

## 最小架构与差距

推荐把执行资格收敛到当前会话中的一个单调代次。云端选定一个逻辑目标，物理层只持有已发输入的释放记录。每次派发前比对代次、权限和观测，派发后回传动作事实和新画面。下一步、是否改口或完成由同一个模型决定。暂停保留历史，继续时创建新规划。无图可理解，恢复时由新画面触发安全检查。用户 Stop 对等待、规划和已发动作分别撤销未来资格并核对真实释放。

本次沿用了现有精确授权和交接协议。旧的 _kept_c、_intent_wait、原生 handoff 和停放队列仍并存。把它们合为单个目标记录需要迁移 nonce、旧 revision、Stop 菜单和晚到回执的对应关系。未删除这些证据，也没有实现无限时长执行。现有授权动作与时间预算会暂停，等待目标有期限，恢复依赖新帧事件。自动重连失败没有无限重试。物理 accept 发出后结果不明时不会盲重发，仍可能需要人工确认。持续的新指令和不能取消的网络请求可能占用后台资源，未做长期压力测试。

## 变更、失败证据与回退

每行独立提交，回退使用 git revert 对应提交。整体撤回按表从下往上逆序，保留开发者历史。只撤本轮独立改动时保留三个注明复用的提交。

| 提交 | 影响、修复前后和软件证据 | 前一版本 |
|---|---|---|
| 9428ee5 | 原生首请求槽。旧 HTTP 忽略取消、旧 claim 排队两例在基线超时；修复后第二个 POST 真正进入模拟 HTTP 传输，旧排队请求无分配。 | 2e7069a |
| 876adb2 | 旧 ref 未传回时，即使 ACK 到达，旧任务仍 queued，等待 stopped 超时。复用已核验退役，新目标通过新规划派发，另测停放超时后恢复。 | 9428ee5 |
| b9cd015 | 无图目标在两个请求间 Stop 曾返回 false。现在精确撤销、禁止恢复，错误 revision 无效。 | 876adb2 |
| 321beaa | 复用 378d443。普通 A 也应打断旧派发，旧测试却断言无机械停放。补测真实停放事件与下一次语义暂停分离。 | b9cd015 |
| 39cda1b | 复用 54f87d5。显式 end 的 stopped 曾被误记为 interrupted。保留精确停止回执。 | 321beaa |
| 93b863e | 复用 00cae1a。真实 Stop 入口发出准确取消后再注入原生回执。两项失败的 Host 测试复测通过。 | 39cda1b |
| b94b6fd | 视觉规划请求写出时目标曾被清空。模拟 EOF、干净释放、同一麦克风及替换 owner，确认旧请求无 accept、新目标 ID 保持。 | 93b863e |
| e9d2f8d | 原测试偶发把机械停放早于模型 POST 当失败。改为同时等待实际请求和精确语义暂停，四项 cloud wait 通过。 | b94b6fd |
| a930ed7 | 释放未知时键盘票据曾为空。已授权纯文字仍可送模，无额外进程，撤权后不能重启输入。 | e9d2f8d |
| 08e4459 | 等待目标的 Stop 菜单为空。加入精确请求身份并拒绝过期选项，更新 C1 测试替身以反映现有接口，四项 C1 和一项菜单测试通过。 | a930ed7 |
| 4bd852f | 原生组一项轮询在 5 ms 内错过已清除的语音撤销标记。改为观察真实消费点和原始类型，继续调用原重观察函数，保留输入断言。单例连过五次。 | 08e4459 |
| d4b7181 | 首版独立审查记录，仅文档。 | 4bd852f |
| ac7c319 | 开发分支后续 95e02a8、eeeb572 提示无效视觉结果会丢目标。复用了回归用例，在 d4b7181 复现。候选直接保留原目标，沿用 1 至 8 秒退避，等待新的当前画面。禁止恢复已撤销目标或重发旧动作。 | d4b7181 |

## 可复现的软件验证

使用 development/computer-engine-next/README.md 指定的原版 Freefall 9c899c0 与 MiniSkydive ea82529。以下从仓库根目录启动，Python 3.12、Node，本地参考树独立于提交。无需生产密钥。新 HTTP 挂起反例让两个请求都阻塞并返回 503，断言第二个请求进入传输，不依赖模型答对。其他路由和动作是受控的协议输入，原有测试包含预置的模型输出。真实 Host 配合合成 peer，原生 ComputerSession 配合模拟 HTTP、画面和 ACK，分层验证。没有跑通从真人话音到真实设备的整段链路。

```bash
E="$PWD/development/computer-engine-next"
T=$(mktemp -d)
(cd "$E" && python -m computer_engine.runtime.prepare_engine "$T/engine")
export PYTHONPATH="$PWD:$E:$E/tests:$T/engine/src:$E/upstream/miniskydive/src"
python -B -m unittest -v \
  desktop.qa.test_c1_pending_stop \
  desktop.qa.test_c3_no_frame_intent_host \
  desktop.qa.test_c3_latest_physical_host \
  desktop.qa.test_native_c3_goal_host \
  desktop.qa.test_c3_cloud_wait_host \
  desktop.qa.test_native_startup_guide \
  desktop.qa.test_persistent_interaction_consent \
  desktop.qa.test_native_first_application \
  desktop.qa.test_native_direct_asr_p0 \
  desktop.qa.test_ordinary_asr_host \
  desktop.qa.test_native_ordinary_cloud_pipeline \
  desktop.qa.test_native_ordinary_direct_audio \
  desktop.qa.test_native_ordinary_retirement \
  desktop.qa.test_native_ordinary_task_handoff \
  desktop.qa.test_direct_native_launcher \
  desktop.voice.test_continuous
node --test desktop/pet/tests/test_horizon_crossplatform.cjs desktop/pet/tests/test_pet_split.cjs
node --test packages/dsh-companion-bridge/test/*.test.mjs
git archive 7785125 development/computer-engine-next/tests/test_direct_c_keyboard_scroll_trial.py development/computer-engine-next/tests/test_direct_c_voice_keyboard_scroll_trial.py | tar -x -C "$T"
cd "$E"
python -B -m unittest discover -v -s "$T/development/computer-engine-next/tests" -p 'test_direct_c*scroll_trial.py'
python -B -m unittest tests.test_c3_generation_fence tests.test_c3_latest_physical_generation tests.test_c3_claim_lane_reader tests.test_direct_c_keyboard_scroll_trial tests.test_c3_latest_final_history tests.test_c3_voice_generation_wire tests.test_c3_speech_fence
# 只选下列模块直接定义的用例，避免重复运行继承来的父类测试
python -B -m unittest $(python - <<'PY'
import ast,pathlib
for name in ['retained_intent_release','retained_goal_payload','physical_release','orphan_release','unknown_revision_recovery','preallocation_retire','intent_only','intent_visual_plan','independent_goal_scheduler']:
    p=pathlib.Path('tests/test_c3_'+name+'.py')
    for c in ast.parse(p.read_text()).body:
        if isinstance(c,ast.ClassDef):
            for f in c.body:
                if getattr(f,'name','').startswith('test_'):
                    print('tests.'+p.stem+'.'+c.name+'.'+f.name)
PY
)
```

| 软件证据 | 结果 |
|---|---|
| Host、监听、原生向导、启动器、授权与 Stop | 增补最后一项回归前 263 项中通过 260，GTK 调色控件和两项可选本地 ASR 跳过 |
| main 原版两个 C1 测试文件在候选运行时运行 | 30 项通过。依赖的是候选运行时和候选公共测试工具 |
| 原生代次、claim、续步、C1、历史、语音 | 首次 80 项通过、1 项超时，修正测试同步后 81 项全过 |
| 释放、改口、已选目标载荷、无图等专项 | 44 项通过 |
| VIS 两个 Node 套件 | 108 项通过，未目测真实桌面 |
| DSH bridge | 27 项通过，缺少精确官方模块夹具跳过 1 项。未连接真实账户或执行专业任务 |

增补后复跑上方四个 C3 Host 模块（test_c3_no_frame_intent_host、test_c3_latest_physical_host、test_native_c3_goal_host、test_c3_cloud_wait_host），50 项通过。对投影异常增加保护后，再次运行无图模块 14 项通过。未再整批运行其他 Host 模块。复现命令针对最终树，会包含新增用例。

各组存在继承和覆盖重叠，不加总。未运行全部仓库测试、平台原生产物构建或发布。未读取或上传用户截图、音频或密钥。

## 真人复验仍待完成

1. 在授权的测试桌面单次开麦，交替语音、键盘，验证同范围不二次授权。短噪声不推进代次，完整改口立即撤销旧派发。关麦、Stop、撤权分别检查。
2. 让旧模型请求悬置，再提交 A 和新 C。按代次关联本地接纳、实际 POST、首 token、严格终态、accept、claim、首个原生输入和界面绘制。单列队列分布，不能用模型延迟代替用户等待。
3. 在旧动作发出后延迟 ACK，核对新目标已留存、旧计划无后续输入。恢复时验证空 held、同钟回执、新帧和新规划，人工核对没有重复输入。分别试暂停后继续、改口、无图、执行器退出和释放未知。撤权或等待中 Stop 后恢复画面应无派发。
4. 选用可独立观察结果的多步测试目标，分别记模型选择是否合理、真实机械结果、模型是否判定整体完成和用户看到的结果。保留匿名计时和计数。复测 main 的 C1 声键滚动、普通 A 实际绘制、VIS 与独立 DSH 委托的创建、继续和停止。
