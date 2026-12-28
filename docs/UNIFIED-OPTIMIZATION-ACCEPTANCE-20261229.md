# 统一优化独立候选：主控审查与真机验收清单（2026-12-29）

> 当前状态见 [主控复核与 Dot 真机工作单](DOT-DEVICE-PLAN.md)。bc8f141 已作为可选预览合入。下文独立分支状态按记录当时理解，冻结实证和正式签核不变。

本页是独立候选的**审查入口**，不是主线发布声明。原负责人确认的 [统一设计](UNIFIED-PLAN.md) / [CORE](../CORE.md) / [TASKS](../TASKS.md) / [VIS](VIS.md) 保持不变；冻结 Stage 9 真实成功证据仍见 [恢复记录](STAGE9-RECOVERY.md)。实际代码与分批证据见 [原 Host 调用链](HOST-CALLS.md)、[交接记录](UNIFIED-VOICE-HANDOFF-20261229.md) 和 [瘦身清单](UNIFIED-SLIMMING-INVENTORY-20261229.md)。

## 主控审查原则

- 来源：`dev/dot-unified-runtime-20261229` 独立开发分支。不要盲合其他历史候选分支，更不能回退 main 或未知私有 Stage 9 版本。逐模块审查，合并须经主控实际验证与所有者决定。
- 本轮软件 fixture 复用固定原 Freefall 和原 rc.4 官方 DSH 的实际代码，通过合成画面、真实软件文件锁、已鉴权本机 wire、MockTransport、真实临时 SQLite（仅合成业务数据）及合成 Session 日志验证行为。**不是实际外网 API、真实麦克风、鼠标、操作系统 GUI 或耗时对照。**
- 真实云账户/key/工作区、用户原始语音、画面、私有日志不得进入版本库、CI 或汇总。真实语音测试须用户主动开启麦克风；有屏范围须确认实际系统选屏。键盘测试不得为了准备而开启麦克风。不得从隔离技术测试推导用户授权。
- 当前 DSH rc.4 的公共 active `session.cancel` 仅 session 范围且返回 accepted，不能证明特定转次停止。原精确待执行 inbox Stop 须有真实读回；active 精确本机撤回请求不等于远端停止，远端状态未证实则显示 unknown，用户可在原官方工作台停止。不可冒称 accepted=实际停止，见 [原 DSH 实际接口审计](../packages/dsh-companion-bridge/official-dsh-executor-review.md)。

## 本次独立软件交付证据

最终 clean prepared 回归：Engine **444/444**、Host **197/197**、Node **76/76**、native core 七组 **26/26**、首决策 wire 筛选 **12/12**、Linux gio-apps lib **141/141**，Windows MSVC all-targets 编译检查通过。源码准备、CI 静态核验通过；不把软件 fixture 数量相加为真机测试次数。原单语段三步 C 联合软件回归：1 次首模型请求、2 次后续规划、3 次独立效果请求及各自的原生 ACK/帧/效果证据。原同流局部 ROI、连续改口/多任务归属、原 claim/retained 窗口的精确 Stop 已纳入准备源码和回归。

尚待真实服务、真实设备、实际 PipeWire/Wayland 证明、Linux/X11 实验与其他平台真实安装、性能与完整 VIS/R7 检验；官方 active D 的精确远端停止仍无足够公共接口证明（本机撤回与远端结束严格区分）。此处不是全平台或正式发布承诺。旧恢复分支、资产与证据保留；需在真实替代验收后再清退相关旧模块。

## 已安装候选入口（真实测试由主控本人授权后运行）

沿用审核通过的原 DSH AppImage/Home、已退出旧官方实例、原用户私有 Assistant profile、真实已选官方 workspace/preset、原准备 native artifact 和独立 engine runtime Home。首脑单独配置本机 `KOUWEN_FIRST_DEEPSEEK_API_KEY`，禁止复制 DSH key 或将 key 写在命令行、文档、日志。默认首脑为官方 DeepSeek Flash 直连 Chat Completions，专业任务仍原 DSH 已配置模型/账户。

先用独立专属 runtime 目录（本人所有、私有权限）和核过的二进制 SHA。以下 python3 须运行于该候选已有 desktop/computer_engine 可导入的安装环境；绝对路径指向已核真实文件和既有私有档案。X11 实验在真实 X11 会话中先运行元数据-only：

```sh
python3 -m desktop.qa.native_direct_entry \
  --native-list-owner-displays \
  --native-owner-executable <verified-native-executable> \
  --native-owner-executable-sha256 <verified-sha256>
```

用户明确选择真实 monitor ID 对应的 signature，不能猜测第一个。真实完整 X11 入口仅显式实验使用 `--native-x11-preview --native-display <chosen-id> --native-display-signature <chosen-signature>`；原默认 Wayland 预览保持不变。当前 Wayland strict capture lower bound/连续生产者证明仍未取得，故不假造可执行 C；有屏范围没有有效授权帧时，该首请求须拒绝，A/D 也不能偷偷省略图片。显式 `--native-no-screen`（原支持的默认 Wayland 预览入口）可验无屏 A/D；纯 X11 实验目前要求真实已选显示器，不能与无屏选项混用。`--native-view-only` 是明确有屏、无电脑输入权限的范围，不允许 C，也不代替无屏选择。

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

启动后麦克风仍 OFF，不因保存过授权自动录音或准备采屏。用户亲自点击原麦克风图标，首次/范围改变通过同一原生审核，之后 OS/实际 owner 权限仍须核实。既有私有档案保留同一 canonical 接收方/配置、屏幕范围（X11 实际目标指纹）、输入范围及版本的授权；同范围主动重开或应用重启不重复应用审核，不持久化活跃录音/逐段票据。撤销或实际范围变化应阻断旧代次。不要为测试使用预写许可、强制 wake 或通过脚本固定坐标。

原键盘图标或原生右键菜单打开本机文字输入；实际按发送才可走同一范围准备及必要 OS 确认，按已授权范围准备原 owner（有屏范围可启动获准的屏幕链），**不启动麦克风 Capture 或 ASR**。后续同范围主动开麦不重复应用审核。本机接纳前取消、页面重载或错位不外发迟到旧文字；已接纳任务不因此撤回。无授权时不得走旧固定 D/HTTP 输入路径。原 Stop 图标/原生右键菜单在多个真实目标时由用户选择 exact 任务和 revision，不用 fresh request 候选冒充正在执行/retained 的任务。C/专业 D 的本机 Stop 请求不是效果或远端停止回执。

实际 X11 实验添加上述三个显式选项；真实 Wayland 只有真正已获准的有效帧才可走有屏首请求，缺帧不偷偷发纯文本。

## 真机用例与退出门槛

| 项目 | 真实验收/证据 |
|---|---|
| 单一持续语音 | 轻声、短句、长句、自然停顿、改口、TTS、背景语音；无语段5分钟0 ASR、每完整段一次，静音与关麦不撤已接任务，重开/重启同范围不反复应用审核；不同接收方/范围/实际 X11 目标重新审核。逐段记录误切、漏切，不将错切后的丢弃当成功。 |
| A、C、D | 各不少于10条交错，语义不固定；A 零 DSH Session 对其他任务不干扰；C 收藏页打开/真实连续翻页、移动目标/多屏/坐标变化拒绝旧输入，原动作与真实独立读回，首动作不另调用完整 planner；D 实际专业Session新建/续接、并发归属、原任务事件流/结果。 |
| 原生键盘与 Stop | 首次键盘发送可触发同一审核/实际 owner 准备，但不得启动 Capture/ASR；既有同范围键盘输入不重复审核，也不改变现有麦克风状态。原实际 GTK 图标（右键菜单备用）校验当前手势、布局和目标。多个目标选择 exact C/D，V2 已接受 alias、retained 改口对应原任务/执行版本；普通 A 气泡挤掉旧进度不隐藏真实活动 C 的 Stop，也不误停未分类 A。取消、重载、已过期选择拒绝，不回退旧 HTTP/固定 D；实测点击、IME 与视觉。 |
| 中断 | 麦克风静音/恢复与任务独立；C 在释放/执行/核验过程中 Stop、旧结果迟到、断网/过期、权限撤销、实际输入释放。D pending exact 停止凭真实读回；已 active 的本机撤回请求与远端回执区分，未知不宣称已停止；可在原官方工作台停止。异常 Drive 进程已 reap 但输入释放未获原 native 证明时，本进程阻止新 owner，提示核对实际输入设备；用户主动重启再进行真实 OS/范围校验，不将重启当旧动作核验。无屏/Guide 或实际未允许输入时按真实资源回收处理。 |
| 状态与VIS | A 的实际回复、C 独立核验、D 原 turn/end 真回执映射且三槽并存；查详细任务面板，失败/未知/停止/过期不伪装成功；最终VIS、27动作、窗口置顶/拖动/透明与原交互不降级。 |
| 性能 | 同一机/网页/网络条件，冷暖分开，至少每类10次，分 P50/P95 与样本数。声学端点估计、末次本地判有声到封口、ASR、模型实际 POST/首标注、原 native 输入 ACK、独立 readback、真任务完成分别记录；首脑与 C 图文链零 Files、语音链零无声 ASR 为计数验收（原 DSH 专业工具能力独立），首动作20–35%/多步15–30%/断句0.5–0.8s 为目标。 |
| 瘦身与平台 | 同机 Host 和专属进程 CPU/RSS 观测（进程根不是全树总量）、实际安装包文件/字节/冷启、依赖/回退、Linux/Windows/macOS分别验。新包禁止旧LLM负载，旧恢复构建仅手动；替代验收前不得把历史版本、仍被使用的旧SDK/视觉资产、轻量VAD与许可证删除。 |
| 正式验收 | 原 CORE 七阶段×八目标与 R7 不降低，主控在实际证据齐备后才合入/发布。软件测试结果不产生正式签核。 |

旧私有 Stage 9 完整实现若无法恢复，不要求用户再次找已证明缺失的材料，不将公开 main 的旧固定D预览当同期速度基线；只有可实际复现同任务且相同设备/服务的版本可比较百分比。无可比基线则报告绝对P50/P95与软件请求数变化，不编造性能提升。

## 同机性能记录的证据边界

上面启动命令里的 --local-aggregate-timings 只用于本人明确开启的本机会话测试。
正常启动省略；仍保留原本地状态/无声段计数，真实语音的详细时延 rings、首路由/HTTP、
启动及资源统计、额外 Portal provenance 报告均默认关闭。Portal 的原 frame metadata
及系统/坐标/严格时钟核验不依赖额外报告，启停采样不改变权限。
冷连接起声事件仅在现有批准 direct owner 与空原连接池尝试一次无内容 HTTPS HEAD；
它是连接元数据请求（可能暴露接收方所见 IP/UA 和时机），不是模型或 ASR POST。
不要用零 ASR 计数冒充零全部 HTTP 流量。

测试时仅将退出输出的已验证 JSON（kouwenLocalTiming、kouwenLocalNativeTiming、
kouwenLocalResources）按场景保存，禁止收集整份应用 debug/HTTP body 或凭据。
kouwenLocalPortalDiagnostic 供本人单独本机核对，含本地 scope/clock/command 的摘要、
序号、原始单调时钟及 producer artifact 哈希（非请求正文、身份明文或截图），
不是性能汇总；勿将它与普通报告一并上传。没有报告即未知，而不是成功或零耗时。

同机相同目标/显示比例/网络条件，冷新 owner 与 warm 复用分别跑；每个要比较的
A/C/D、语音/键盘场景单独分组，优先同一连续 activation 完成不少于10次。
各累计计数和最近128样本分位数只代表各自实际边界；ASR汇总是最近 activation，
原native报告是最近owner。若期间关麦、重启、撤权则分组保存退出结果。
不要把不同阶段的 P50/P95 相加或把每次退出的 P50 直接再求分位数；
跨进程完整首物理动作/整任务时间须每一试次有独立同钟或实际人工计时起止证据，
现阶段 Host 的 scheduled C 既不是物理输入也不是任务完成。记录样本量、
明确失败/漏切/误切/回退次数，不挑掉慢失败。无对应总耗时证据即只报告实测阶段。
新原 inline 只可用实际获准路径级请求计数核对默认零 Files；
模型 POST 数不能推导全部外网 Files 数（尤其官方专业任务）。

包体/依赖另按实际已解包的 native staging 清单核对完整文件树和已固定许可、摘要；
拒绝直接 GGUF（包括更名的权重头）和旧 Go/llama payload 并不等于已经建立旗舰
签名安装包，也不自动证明任意内嵌归档/运行时所有依赖无旧内容。实际安装后大小、
整应用进程树空闲及真实任务资源须另测；现 owned-root CPU/RSS 不代表整个机器。
旧 portable Go 自动推送构建已退出，只保历史手动恢复入口；私有 USB 流程不作为新版发布。
