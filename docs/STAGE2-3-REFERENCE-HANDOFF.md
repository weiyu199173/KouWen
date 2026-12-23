# 2.3 并行接线：这句话、这段指针、哪两次观察

**状态：可供接线的本机只读片段，不是 2.3 验收，也没有放开 2.2。**
基线 [6af1a12](https://github.com/weiyu199173/KouWen/commit/6af1a123d5786d1dffcf5edb5cb94ca00c0758df)；[纠偏约定](STAGE2-REALIGNMENT-20261223.md)；[实验来源 dbdb21d](https://github.com/weiyu199173/KouWen/tree/dbdb21df92586384ae4c470316fcdbc2364d2379/experiments/perception-contract)；[本次冻结生产代码 dc63ec6](https://github.com/weiyu199173/KouWen/commit/dc63ec6e37d436bafc8048ea722424179cab4dc7)。阶段状态仍只看根目录 TASKS。无 UI/设计、核心要求、DSH 配置、设备权限或接收方变更。

如果用户说“这个”，有了可靠资料，后台现在能分清“说这句话时**已经**观察到哪几帧、真人指针在哪两点之间移动”和“说完后**另一次**观察到了哪一帧”。找不到的就标缺失。当前普通桌宠不会因此新开屏幕、麦克风或指针监听，不会替用户点击，也不会把这段资料送给模型。**暂时只有原范围 runner 接上了屏幕侧；真实语音和系统指针还不是已接通的来源。**

## 接在哪里

- 原桌宠 → 本机 HTTP → 原 Host 的同一项目/委托/修订 → 私有明确选定范围 → 原 `operate/source`。此前无观察器。原来就会抓图的 `BoundScreen.capture` 在抓图前后用同一个宿主单调时钟夹定时段；原有事前/事后目标见证均通过后，只记时段、像素几何及轮内序号。从不为了补历史或更新“当前”而多抓一张。未知输入的独立回看路径也不顺带取资料。
- [关联器](../desktop/dsh_visual/reference_evidence.py) 只保留当前轮在内存中的至多 16 个帧记录、96 个指针样点和一组语音区间。无像素、录音、转写、永久档案、提权或可重放动作。只向本进程已绑定的受信来源开放接口；页面/API、模型、普通聊天及“已准备”票无权投递这些资料。取证与读表不是抓图许可。
- 每次授权/runner 创建独有 Origin；即便项目、任务、修订、窗口和尺寸完全相同也不能继承。音源 capture_id、utterance 和任务 revision 各自独立。候选的整个采集时段须落在**确定**的语音区间内；当前要严格晚于**最晚可能**的语音结束点，且满足原帧的 30 秒新鲜上限。轨迹至少两点，只称已有样点，不能推断中间运动或意图。回调到达时刻、不同钟域、旧源、半跨界帧、原来就会进行的目标见证发现失焦后的旧轮和丢失必要历史都不能补猜。
- 这仍是瞬时的元数据判断，不是当前画面保证、像素历史库、外发协议或动作批准。关闭、撤回或运行退出后清空历史；旧句柄不能再次取用。已经取得的数据不代表用户仍在指、当前窗口还在，或者已经执行了任何事。

## 可重复的证据

在只用云端虚构数据的独立副本中，先在 `packages/xk-agent` 执行 `npm ci --ignore-scripts --audit=false --fund=false` 安装锁定测试依赖。以下命令在根目录运行，测试组有重叠，**不要相加换算产品进度**：

1. `python3 -B -m unittest desktop.dsh_visual.test_reference_evidence -v`：7/7。原两页脚本/模拟 DOM → 真实本机 HTTP/Host → 同一监督循环；已批准的合成场景原有两次观察（白、藏青），记录首帧=候选、第二帧=当前、自愿注入两个已计时的虚构指针样点。模型为进程内确定性替身，只返回 wait/ask；没有 Files/Messages 收件或系统输入。未授权零抓；本机单帧没有语音时不造资料。另测同字段不同代、语音 ID 错置、不确定/异钟/过期、历史驱逐、几何变化及关闭。
2. `python3 -B -m unittest desktop.dsh_visual.test_pet_handoff desktop.dsh_visual.test_pet_scope desktop.dsh_visual.test_authorization_boundaries desktop.dsh_visual.test_scope_access desktop.dsh_visual.test_reference_evidence`：首版 658fed35 为 **65/65**；最终代码 dc63ec6 重新完整运行 **64/65，没有跳过**，具体见下。沿用原授权、撤回、失联、每步监督、仅本机回环模型收件器的固定反例和正例。
3. `python3 -B -m unittest desktop.test_timeline desktop.voice.test_mic_clock desktop.dsh_visual.test_target_scope desktop.control.test_target_scope desktop.voice.test_controller`：53/53。原时间线、语音时钟和前台归属功能未改。
4. 确保 `chromium` 指向可启动的云测试浏览器后，`python3 -B -m unittest desktop.qa.check_reference_browser desktop.qa.check_scope_browser.BrowserScope.test_uncommissioned -v`：真实 Chromium 156，2/2。未开放为 **0 抓/0 Files/0 Messages/0 输入**；只同意本机观察为 **1/0/0/0**，旧句柄已清。不是 Win/mac 原生签核，也不是 Linux 真实用户桌面或线上模型试验。

**保留未通过的一次正常正例，不用补跑抵消。** 最终联合里，原 2.2 的 `desktop.dsh_visual.test_pet_scope.PetScope.test_input_grant_is_not_step_approval_and_refusal_never_returns_input` 在等逐步确认前已 finished，实计 1 抓/0 Files/0 Messages/0 输入；无未授权投递，但不能算成功。仍用原断言，候选定点 4/4 成功。再用同一云机/锁版依赖/命令/虚构设备，独立进程交替运行原 main 6af1a12 与候选 dc63ec6 各四次，两个版本均 4/4 到达该步、逐步拒绝后正常停止，每次 1 抓/1 Files/1 Messages/0 输入。对照是同条件定向复测，不是重造历史负载；未定位那一次早停原因，不能推断基线也有相同原因或候选绝无误停。候选附件不新增数据库门或设备采样。按已约定的有限停止规则列观察项：若冻结版正常基准能重复失败，再凭具体证据定位；不为随机旧尾延迟放宽 2.2 或暂停全部独立工作。

独立复核还检查了同字段的两个不同授权不能取对方数据；异钟、未来、非法坐标、语音结束边界重合的帧均不能冒充可用指向。时间/身份有歧义时保守缺失，不启任何重试或设备动作。

## 恢复与下一步

1. 从以上固定提交进入，只查 `desktop/dsh_visual/pet_scope.py` 的 `source`、`BoundScreen.capture`、`Scope.retire` 和 `reference_evidence.py`。不需要改另一条 2.6 线、重做桌宠或另起 Agent。
2. 下一块是**带源代际的原始适配器**：只在已有独立授权、能够证实同一 Host/档案/项目/修订、同一运行代和同一表面时，提交受时间界定的语音及真人指针元数据。回调绑定起始运行代，不能收到回调后用“最新任务”补身份。没有可信来源或坐标换算就直说缺失。现有 Timeline 的 `revision` 是语音段编号，最后有声帧的首采样不是整段结束；原 Host 的指针提示不是用户指针。真实起声可以优先暂停/修订委托，绝不能为补齐证据绕过撤权。
3. 如需历史图像、改变原外发范围、真实模型对多帧的理解、跨窗口操作或任何输入，均不在此分支。另走既有阶段/授权和真实平台验证。回退只回退本分支的被动接线、测试及说明，无数据库迁移或持久数据要回滚。
