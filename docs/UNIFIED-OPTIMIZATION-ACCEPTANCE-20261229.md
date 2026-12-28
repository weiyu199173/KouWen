# 统一优化独立候选：主控审查与真机验收清单（2026-12-29）

本页是独立候选的**审查入口**，不是主线发布声明。原负责人确认的 [统一设计](UNIFIED-PLAN.md) / [CORE](../CORE.md) / [TASKS](../TASKS.md) / [VIS](VIS.md) 保持不变；冻结 Stage 9 真实成功证据仍见 [恢复记录](STAGE9-RECOVERY.md)。实际代码与分批证据见 [原 Host 调用链](HOST-CALLS.md)、[交接记录](UNIFIED-VOICE-HANDOFF-20261229.md) 和 [瘦身清单](UNIFIED-SLIMMING-INVENTORY-20261229.md)。

## 主控审查原则

- 来源：`dev/dot-unified-runtime-20261229` 独立开发分支。不要盲合其他历史候选分支，更不能回退 main 或未知私有 Stage 9 版本。逐模块审查，合并须经主控实际验证与所有者决定。
- 本轮软件 fixture 复用固定原 Freefall 和原 rc.4 官方 DSH 的实际代码，通过合成画面、真实软件文件锁、已鉴权本机 wire、MockTransport、合成 SQLite/Session 日志验证行为。**不是实际外网 API、真实麦克风、鼠标、操作系统 GUI 或耗时对照。**
- 真实云账户/key/工作区、用户原始语音、画面、私有日志不得进入版本库、CI 或汇总。真实测试须用户主动开启麦克风与确认实际系统选屏；不得从隔离技术测试推导用户授权。
- 当前 DSH rc.4 的公共 active `session.cancel` 仅 session 范围且返回 accepted，不能证明特定转次停止。原精确待执行 inbox Stop 有真实读回，active 不确定显示 unknown；用户可在原官方工作台停止。不可冒称 accepted=实际停止，见 [原 DSH 实际接口审计](../packages/dsh-companion-bridge/official-dsh-executor-review.md)。

## 已安装候选入口（真实测试由主控本人授权后运行）

沿用审核通过的原 DSH AppImage/Home、已退出旧官方实例、原用户私有 Assistant profile、真实已选官方 workspace/preset、原准备 native artifact 和独立 engine runtime Home。首脑单独配置本机 `KOUWEN_FIRST_DEEPSEEK_API_KEY`，禁止复制 DSH key 或将 key 写在命令行、文档、日志。默认首脑为官方 DeepSeek Flash 直连 Chat Completions，专业任务仍原 DSH 已配置模型/账户。

先用独立专属 runtime 目录（本人所有、私有权限）和核过的二进制 SHA。X11实验在真实 X11 会话中先运行元数据-only：

```sh
python3 -m desktop.qa.native_direct_entry \
  --native-list-owner-displays \
  --native-owner-executable <verified-native-executable> \
  --native-owner-executable-sha256 <verified-sha256>
```

用户明确选择真实 monitor ID 对应的 signature，不能猜测第一个。真实完整 X11 入口仅显式实验使用 `--native-x11-preview --native-display <chosen-id> --native-display-signature <chosen-signature>`；原默认 Wayland 预览保持不变。当前 Wayland strict capture lower bound/连续生产者证明仍未取得，故不假造可执行 C。显式 `--native-no-screen` 可在原支持的无屏 A/D scope 进行真实验收，而不是已选屏后默默降级。

原实际启动参数（替换尖括号；未实际执行，获得用户真实许可后由主控配置）：

```sh
python3 -m desktop.qa.native_direct_entry \
  --confirmed-native-continuous-preview \
  --appimage <original-verified-AppImage> \
  --official-dsh-home <existing-official-home> \
  --existing-official-app-normally-exited \
  --assistant-profile <existing-private-profile.sqlite3> \
  --native-brain-python <verified-installed-python> \
  --native-brain-python-sha256 <verified-sha256> \
  --native-owner-executable <verified-native-executable> \
  --native-owner-executable-sha256 <verified-sha256> \
  --native-engine-home <private-engine-runtime-directory> \
  --native-brain-port <explicit-unused-loopback-port> \
  --native-official-workspace-id <actual-workspace-id> \
  --native-official-workspace-path <actual-workspace-path> \
  --native-official-agent-preset <actual-preset> \
  --local-aggregate-timings
```

启动后仍 OFF。用户亲自点击、真实范围确认与 OS 权限；不要为测试使用预写许可、强制 wake 或通过脚本固定坐标。实际 X11 实验添加上述三个显式选项；真实 Wayland 只有真正已获准 valid frame 才允许后续 C，缺帧不偷偷发纯文本。

## 真机四类用例与退出门槛

| 项目 | 真实验收/证据 |
|---|---|
| 单一持续语音 | 轻声、短句、长句、自然停顿、改口、TTS、背景语音；无语段5分钟0 ASR、每完整段一次，静音与关麦不撤已接任务，重开同范围不反复确认；不同范围重新审核。逐段记录误切、漏切，不将错切后的丢弃当成功。 |
| A、C、D | 各不少于10条交错，语义不固定；A 零 DSH Session 对其他任务不干扰；C 收藏页打开/真实连续翻页、移动目标/多屏/坐标变化拒绝旧输入，原动作与真实独立读回，首动作不另调用完整 planner；D 实际专业Session新建/续接、并发归属、原任务事件流/结果。 |
| 中断 | 麦克风静音/恢复与任务独立；C 在释放/执行/核验过程中 Stop、旧结果迟到、断网/过期、权限撤销、实际输入释放; D pending exact 停止/原官方工作台 active 控制，未知不宣称已停止。 |
| 状态与VIS | A 的实际回复、C 独立核验、D 原 turn/end 真回执映射且三槽并存；查详细任务面板，失败/未知/停止/过期不伪装成功；最终VIS、27动作、窗口置顶/拖动/透明与原交互不降级。 |
| 性能 | 同一机/网页/网络条件，冷暖分开，至少每类10次，分 P50/P95 与样本数。声学端点估计、末次本地判有声到封口、ASR、模型实际 POST/首标注、原 native 输入 ACK、独立 readback、真任务完成分别记录；零 Files/零无声ASR为计数验收，首动作20–35%/多步15–30%/断句0.5–0.8s 为目标。 |
| 瘦身与平台 | 同机 Host 和专属进程 CPU/RSS 观测（进程根不是全树总量）、实际安装包文件/字节/冷启、依赖/回退、Linux/Windows/macOS分别验。新包禁止旧LLM负载，旧恢复构建仅手动；替代验收前不得把历史版本、仍被使用的旧SDK/视觉资产、轻量VAD与许可证删除。 |
| 正式验收 | 原 CORE 七阶段×八目标与 R7 不降低，主控在实际证据齐备后才合入/发布。软件测试结果不产生正式签核。 |

旧私有 Stage 9 完整实现若无法恢复，不要求用户再次找已证明缺失的材料，不将公开 main 的旧固定D预览当同期速度基线；只有可实际复现同任务且相同设备/服务的版本可比较百分比。无可比基线则报告绝对P50/P95与软件请求数变化，不编造性能提升。
