# 1.7 准备：现有入口、撤权和跨边界回归

**这不是阶段签核。** 基于 [KouWen main 59171e6](https://github.com/weiyu199173/KouWen/tree/59171e67ee520556d9580c814b2a7ec160fe3738)，1.1–1.5 仅各自限定工程通过，当前先做 **1.6（P0-4）**。依据 [CORE](../../CORE.md) R1.5/R2.5/R3.1/R4.5、[TASKS](../../TASKS.md) 1.6–1.8、[实证记录](../../docs/PROJECT-STATUS.md)。本分支只加本目录；没有启动产品、安装或调用 SDK/模型、接入设备、改权限、界面或路线图。

这张表审查的是**当前 DSH 统一委托触及的入口及其相邻边界**，不是全仓每个历史后台服务的权限证明。页面访问资格不是任务授权；任务编号不是发送或执行许可证；写下“停止”不是进程与设备停稳；模型回答不是效果证据。

## 入口 → 权限 → 后果 → 现有阻断 → 缺口

文件名指上述冻结版本（分支中相对链接可打开）。基线实测见下；“源码”不计为已跑。

|入口（证据）|本次允许什么 / 可能发生什么|现有阻断|尚须证明／不得推断|
|---|---|---|---|
|浏览器命令：[bridge.js](../../desktop/pet/web/bridge.js)、[pet.js](../../desktop/pet/web/pet.js)、[Handler.do_POST](../../desktop/host.py)|本地同源、对应 token 的客户端提交命令；正文后续由 Host 分流|Host 校验 origin、Host、token、内容类型与体积；DSH 文字、停止、改口等命令检查重复字段；按下/释放间比对任务见证|浏览器 token 不区分同一 Host 的两页；不是跨客户端独占租约。本轮直接调用 Host，没验完整 HTTP/浏览器。|
|显式 DSH 文字／跟进／新任务：Host._ask_dsh_locked、[delegation.py](../../desktop/assistant/delegation.py)|启用 --dsh、显式 DSH 文字走所配置通道；关联同一目标与修订；不因此获准看屏/输入|档案文件身份、项目版本、任务修订，忙、替换、旧回复和已关联看屏由 Host/模型桥分别否决；不自动切 Hermes|已给服务的字节不能撤回；任务目前不是含数据收件人、预算、期限和权限全集的通用授权对象。|
|本机项目进度：Host._dsh_checkpoint_locked、[dsh_project.py](../../desktop/assistant/dsh_project.py)|查/保存/删除只是本地备注；**显式** DSH 续办可连新文字发送所取备注|冻结项目/stamp、档案及前台上下文，前台变更前使旧路失效；过时的可见备注不应授权恢复|重启只读/建议未决，不因旧进度恢复授权、鼠标或旧请求。|
|受邀语音、停止、改口：[controller.py](../../desktop/voice/controller.py)、Host._bind_dsh_onset/_dsh_control、pet.js|本地起声可先暂停；经界面取稿、核对、手动送出才增加同一任务修订。已绑定的本地停令不等云端|采集代次、草稿 id、匹配内容、项目/修订；领取不等发送；迟到或已用草稿不能覆盖新任务|未验真实麦克风、识别质量和全双工。阶段3的“成熟授权内少打扰”不能拿来跳过当前监督确认。|
|文字/按钮/语音停令、前后台切换、关闭：Host._dsh_stop_locked、delegation.pause/revise/revoke、Host.begin_shutdown|只撤销当前精确任务；保存停止事实或暂停；失效后不启动新请求|本地闩先否决、SQLite 写失败不报告成功；旧修订停令不能停后继。正常退出和异常退出不同|1.6 须核实 EOF、挂死、子树停稳、输入释放和新宿主不得继承；数据库记录仍在不等于宿主活着。|
|手工绑定的 DSH 视觉： [dsh_visual.main](../../desktop/dsh_visual/__main__.py)、[VisualModel](../../desktop/dsh_visual/__init__.py)|初始选择档案/项目并确认显示的修订，才可送屏幕预览、目标、必要动作史到模型/Files；另加 allow-input 且逐步确认才可有输入|项目/任务复核、单次 claim、stop、目标同一性、时钟域/帧新鲜度、模型等待和最终投递前再查；预览不执行|真实服务还有下方三个网络/图像风险。请求时限、帧龄不是持久委托 TTL，目标标识也不是宿主存活见证。|
|原生或 X11 提交/读回：[native.py](../../desktop/dsh_visual/native.py)、[loop.py](../../desktop/control/loop.py)、[visual_effects.py](../../desktop/assistant/visual_effects.py)|仅当前完整提议、当前目标、获准的一次输入；有进度记录时先持久化意图|P0-2 目标采样、P0-3 以 intent、not_sent、submitted、unknown 区分；读回失败无盲重放，提交不等核实|保留进行中的未知，不能把闩、终止命令、像素变化任一者当作停稳/释放/达成。真实系统和跨进程边界仍未签。|
|进度查/编辑/忘掉/按编号停止：[visual_progress.py](../../desktop/assistant/visual_progress.py)|本地展示和修订当前可见项目记录；明确编号停止只限同范围|不可变 run 与展示 token 分离；读写核对档案和项目；忘掉投影不等于撤销“此前可能有投递”的事实|另项目看不到不代表多客户端/宿主握手已验。旧用户核实只属原轮原修订。|
|独立 CLI / 本机探针：dsh_visual.main 的非关联分支、[xk-agent/cli.ts](../../packages/xk-agent/cli.ts)|probe 在本机采一帧；probe-owned-input 是受限自有测试窗输入，不是普通 probe；standalone 模型模式授权发画面，可选逐步输入；SDK CLI 显式 send-goal、可选 upload-png-to-files，只回建议|模式旗标、单屏租约、监督等各有边界。带独立 progress-profile 不代表隶属某个命名项目|**未带 profile** 的独立实验不获统一持久效果账本/Host 所有权；不要把它、独立 [control CLI](../../desktop/control/cli.py) 或旧 Hermes 扮成桌宠新入口。未运行上述真实模式。|
|Python↔SDK：[dsh.py](../../desktop/assistant/dsh.py) _exchange、[pet.ts](../../packages/xk-agent/pet.ts)、[agent.ts](../../packages/xk-agent/agent.ts)|同一 owner/scope 的建议请求；私有封包带 nonce/taskId/revision，不把后两者作为模型提示的额外字段；视觉每次单独会话|严格 schema、重复 id/工作器范围拒绝，回复核对，取消/请求终止。发送边界前单次 admit；之后可能已送，不能以进程关闭推定收回；拒绝 SDK 审批请求|入参通道隔离不是数据出站白名单。工具 schema 为空/ask 拒绝不约束非工具请求字段、附件上传及由插件重派的请求。|

## 真模型前的准入证据（只审，不启用）

[包锁](../../packages/xk-agent/package-lock.json) 固定 SDK/DSH 0.3.0-rc.4，对应 [官方源码 22a53e1](https://github.com/deepseek-ai/deepseek-harness/tree/22a53e17f6b4c38096bfa655da76c46f2f9887b3)；[现行补丁](../../packages/xk-agent/desktop.patch.yml) 禁 FS、持久 shell、MCP resources、常规 llm-retry 等，限制 Files 上传重试。[首批 F01/F06](https://github.com/weiyu199173/KouWen/blob/2c5cb9d8e7e2ac833f0aa27c55aacb7da5ed48d8/experiments/puzzle-assembly/manifest.json) 核出如下三行未禁载。**发现默认行为不等于已有用户数据外传。**

- **会话日志。** [session-log-deepseek](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/session/session-log-deepseek/src/index.ts)：符合条件的端点可附加会话事件、工具结果、环境和可选 cwd。关闭 enabled 只管正文，子代理头另注册；之后再开可能补送未确认事件。建议在获准变更前继续禁止真实接入，届时优先禁载整行，再单验基础客户端标识头；不声称关一项即零出站。
- **插件清单。** [plugin-package-inventory-deepseek](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/llm/plugin-package-inventory-deepseek/src/index.ts) 默认可加活跃包名和版本。与 [wire 字段及请求头](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/docs/deepseek-llm-api-wire-extensions.md) 按端点、方法、正文与 HTTP 头另核：普通文本、显式读入的备注、图片 Files/内联、图片降级、父/子会话标识各是独立范围。未配置或不核准的数据不可出站。
- **被替代的图片。** [image-offload](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/compaction/compaction-image-offload/README.md) 在指定超预算错误下可记下图像遗漏，替换为文字/可能的路径并发起重算，不消耗 llm-retry 次数。不能把仅有替代文字的答复当“看了这帧”。图片来源、请求序号、目标修订对不上应阻断视觉提议/输入；验证采用虚构图片和受控接收器，不能为了证明这一点传真实屏幕。
- **证据分层。** [现有 SDK 回环测试](../../packages/xk-agent/test/runtime.test.ts) 使用本地合成接收器，覆盖空工具、图片载荷等若干分支，但本次未重跑；127.0.0.1 缺少仅对特定域生效的日志内容，不等于其它端点被校验。下一轮应在无外网的替身传输层模拟满足端点资格的请求，核查实际最终字段、禁载后的再启用/积压、图片替代和重复发送上限；捕获计数与允许项，不留原始内容。未经确认不发真实流量。

## 提供给 1.6 / 1.7 的验证交接

[第二批特定源码](https://github.com/weiyu199173/KouWen/blob/441301ab741f1562ddd6f2a1cd9e6b91bb9734b1/experiments/puzzle-assembly/BATCH-02.md)：D2-019–D2-027 中的受管范围和待启动子任务收尾，对应“旧宿主不能再生产、也不能让未完成创建的子任务漏出”；D2-036 等仅按持有者释放输入。D2-003 的提议/决定区分可借，但不能放宽现有确认；D2-005 的授权流程是连接权限，不是实际输入许可。三者均未纳入运行时。

1. **独立新增** [test_boundaries.py](test_boundaries.py) 四项：输入视觉请求前的过期/未来/异钟帧不进传输；等待视觉回复时改口，旧回复丢弃且不会重发；等待中帧刚好过期，也不会延长凭据或冒充任务过期；文字入口旧修订在开启工作器前即拒。固定 8×6 合成图、临时档案、替身传输；没有真实模型/采屏/输入。
2. **1.6 原生故障留给主线。** 两客户端、正常关闭、异常死亡、EOF、挂住、失焦、人接管、停令与已开始动作重叠；逐项分别记“阻止新派发”“旧动作未知”“资源释放是否有证据”。只提供停止请求或只有直接子退出，不得变成已释放。等 1.6 的实证代码合入，在同一基线重跑组合用例。
3. **后续 1.7 联合检查。** 主线 1.6 的同一死亡/挂死/重启夹具覆盖文字、受邀语音、看屏授权前/后、模型等待、人工确认、输入保留和迟到结果；分别断言是否新开工作器/图像发送、真实派发计数、提交前后回执与新任务显示，禁相互替代。未证实的单调期限/持久授权关系明确记“未测/不具备”，不把临时 TTL 变成产品需求。
4. **不是本轮完成项。** 阶段 2 的桌宠一键启动/真实授权、阶段 3 的成熟中央风险确认、阶段 4 的 MCP、文件、外部 API、子智能体、定时/跨重启和插件安装需另行准入，不能用本页绕开。现有 legacy、专用实验、独立 CLI 不并入产品或误标为统一授权。

## 本次复测与回滚

在独立云端副本运行，退出码 0，**72 个通过（新增 4 + 基线 68）**：

```sh
python3 -B -m unittest -v experiments.p0_authorization_audit.test_boundaries \
  desktop.test_dsh_delegation_flow desktop.test_dsh_delegation_host \
  desktop.dsh_visual.test_delegation desktop.dsh_visual.test_durable_receipts \
  desktop.test_visual_project_isolation
```

真实云模型、真实麦克风、系统键鼠、Windows/macOS/Linux 真机停稳与完整 R7 **未测**。本次不改 1.6/1.7/1.8 状态、不批准上线，不触碰原始存档。若不取用，保留独立提交即可；若将来主线选择收录，仅移除本目录的文档和合成测试即可撤销准备成果，不改运行时或数据库架构。
