# 连续试指与语音交接 · 增量审核

从 [上一轮](REVIEW-G.md) 的合并点 e56d874 开始，按分支头比较旧快照。24 个独立分支头、2 个更新或新增的 PR。9 份完整合入，15 份借鉴，2 份暂缓。未改变的旧 PR 沿用上轮结论。核对了增量范围，重点复核生产改动并在集成树运行回归，未独立复跑所有固定版本实验。

## 合入后的行为

- 1a149e2 保留试指被唤醒词清空后的短时取消反馈，不保留操作目标。借鉴 9a4a404，在采样及显示前检查页面焦点。页面不可见或失焦时重指，不能证明操作系统前台身份。
- d3b2e79 用同一次发布绑定语音和草稿。碰到争用或替换时省略这一轮的语音字段，下一轮重新读取。客户端不能把字段缺失解释成麦克风关闭。
- 6673c59 与 1ca681c 区分确已领取但未填入、超时和审批拒收。只有再次核对同一待审批任务才显示具体提示。6d49444 和 3d9cbd3 共用回复来源，文字聊天与待补充不再用同一完成标签。领取后未填入的内容仍没有恢复入口。
- c362ac9 与 b352e0a 各自保护结果查询或提醒。集成时发现未核实结果仍可把旧成功写进提醒，编辑器读回后查询也可能显示旧计算。258c698 在同一 Host 内统一保护，覆盖保存失败和下一任务未执行即撤回。显式提醒仍可创建。新核实且已保存的计算结果恢复正常引用。重启后标记会丢失，尚不能保证跨会话正确或重复提交安全。
- 9d31417 覆盖注释、路径、签名、同签名实现变化。仅提供邪月的静态证据对照，没有执行样例源码。

## 其余取舍

|提交|保留的价值和暂未合入的原因|
|---|---|
|9a4a404、52f462c、be904c2|已提取焦点反例。延迟指向与换数据评分可继续用于真实浏览器，模拟 DOM 无法证明系统前台或真实布局。|
|52f5407、3dacd52、d6d7c87、694c3b8|保留暂停、反复开麦、迟到领取和设备释放期间独立停止的场景。这些实验固定旧源码，主线增加可随代码运行的快照替换回归。|
|99e3b08、13df195、8d561f3|借鉴离线报播入口、中文资产检查、播放器回执分层。包装器返回无法证明用户听到声音。|
|44e5954、1b4beb2、a929c95|借鉴上下文来源、版本确认与并发编辑验证。版本适配器尚未接入用户实际看到的记忆列表。|
|aeb7e20、1604a97|提醒误指和相对时间丢回执可作为续办反例。前者已用主线测试覆盖同会话保护，后者仍需请求级去重。|
|#146、#151|暂缓整体合入。停止后提示与等待计时有价值，但共同祖先引入 sessionStorage 会话和草稿恢复。建议把计时与停止提示单独对照，存储方案另验清除、刷新与隐私边界。|

## 复核记录

Linux 桌面 Python 测试按文件枚举另加 desktop.assistant.qa_xieyue_runtime_boundary，共 731 项，714 通过、17 跳过。指定 XK_CHROMIUM 后单跑 14 项 DOM 测试全部通过。剩余 3 项缺固定模型或语料。分块请求测试曾在写尾块时断管，现将相同请求字节一次发送，仍核验 HTTP 400 和无任务。

Node 测试使用真实 Host 生成的领取和拒收样本，44 项通过。另跑结果查询、澄清和本地气泡的虚拟 DOM 验证。Chromium 通过 check_order_demo、check_timeline_privacy、check_timeline 和 check_voice_partials。页面失焦由测试模拟，未验真实麦克风与 Windows 或 macOS 外部应用联动。

[下一批开放目标](../TASKS.md)允许同题并行，保留未选分支。

## 逐项索引

|提交|来源|处理|
|---|---|---|
|[1604a97](https://github.com/weiyu199173/xukong-kouwen/commit/1604a97a6baffbfd4b59b07f00952c19c8442d85)|g12-relative-reminder-lost-reply|借鉴|
|[9a4a404](https://github.com/weiyu199173/xukong-kouwen/commit/9a4a404904db7ca86f617ac0e72d69eb68a3d2d4)|g02-focus-gap-e56|借鉴|
|[d6d7c87](https://github.com/weiyu199173/xukong-kouwen/commit/d6d7c87fedd8ecf47520611556687cf5fed9a21e)|g07-accepted-handoff-delivery|借鉴|
|[99e3b08](https://github.com/weiyu199173/xukong-kouwen/commit/99e3b082188501b7a2ea1bcb7824ecef419cb9ee)|g08-private-playback-seam|借鉴|
|[3d9cbd3](https://github.com/weiyu199173/xukong-kouwen/commit/3d9cbd3b393287d077d49acbb7f5ac4dd7d89be2)|g08-local-clarify-label|合入|
|[b352e0a](https://github.com/weiyu199173/xukong-kouwen/commit/b352e0acda3f5ce924a3282dccd4343332a5e53f)|g12-editor-reminder-reference-guard|合入|
|[aeb7e20](https://github.com/weiyu199173/xukong-kouwen/commit/aeb7e203ec224a5ba0caeb248a7df7461bfe3955)|g12-verified-object-reminder-proof|借鉴|
|[13df195](https://github.com/weiyu199173/xukong-kouwen/commit/13df195bc9759226e9558a3fad26233e12ceb7f7)|g08-kokoro-mandarin-cpu-gate|借鉴|
|[8d561f3](https://github.com/weiyu199173/xukong-kouwen/commit/8d561f315ebb3d6efc136e0f34fdf59774c3365c)|g08-output-wrapper-receipts|借鉴|
|[6673c59](https://github.com/weiyu199173/xukong-kouwen/commit/6673c59afd7084d677796bc5e117d74a564065f1)|g08-draft-handoff-feedback|合入|
|[d3b2e79](https://github.com/weiyu199173/xukong-kouwen/commit/d3b2e79473c08ee079d330390f3f94a1fac7ff05)|g07-coherent-voice-draft-snapshot|合入|
|[44e5954](https://github.com/weiyu199173/xukong-kouwen/commit/44e5954db6ef0ad551f86eb2fb026de9d8d0c67d)|g11-recent-lineage-limits|借鉴|
|[52f5407](https://github.com/weiyu199173/xukong-kouwen/commit/52f54075abc1e259612cb2e7b3a8d59609f25688)|g07-mandarin-pause-snapshot-race|借鉴|
|[c362ac9](https://github.com/weiyu199173/xukong-kouwen/commit/c362ac9139eb038e37acc6e3af7b14f2f5edf5cb)|g10-latest-result-unknown|合入|
|[6d49444](https://github.com/weiyu199173/xukong-kouwen/commit/6d49444a0156fb93508305ca14a4ca18c0907403)|g08-local-chat-bubble|合入|
|[be904c2](https://github.com/weiyu199173/xukong-kouwen/commit/be904c2d2910be56427c8229fdf982fdc140a38e)|g06-changed-data-e56|借鉴|
|[1a149e2](https://github.com/weiyu199173/xukong-kouwen/commit/1a149e2269f248d405651665d48a3c9a280b0b3e)|g01-order-terminal-feedback|合入|
|[9d31417](https://github.com/weiyu199173/xukong-kouwen/commit/9d314175d9bb282da1b3aba47837d509cfe7769a)|g13-static-runtime-matrix|合入|
|[1b4beb2](https://github.com/weiyu199173/xukong-kouwen/commit/1b4beb23b3bbdab67cf84c067c3d1676c7f279ea)|g11-visible-version-confirmation|借鉴|
|[3dacd52](https://github.com/weiyu199173/xukong-kouwen/commit/3dacd526c616b3ac0ca59b07de990cefae04f90c)|g07-integrated-voice-recheck|借鉴|
|[52f462c](https://github.com/weiyu199173/xukong-kouwen/commit/52f462c33ea21cb6390f149a468e8231b7d7201b)|g02-r13-replay-e56|借鉴|
|[a929c95](https://github.com/weiyu199173/xukong-kouwen/commit/a929c950fdce013d36009b95710a3c6b11acd338)|g11-numbered-edit-concurrency|借鉴|
|[1ca681c](https://github.com/weiyu199173/xukong-kouwen/commit/1ca681cb38d90a014070d984f46e4c435b3bde14)|g08-review-text-rejection|合入|
|[8cc111c](https://github.com/weiyu199173/xukong-kouwen/commit/8cc111c3bf8997e664999ea8200b12554e82593f)|wait-progress|暂缓|
|[7aee48c](https://github.com/weiyu199173/xukong-kouwen/commit/7aee48c84bea75a6bb95ada16da27f1d6ca5335e)|stop-generation|暂缓|
|[694c3b8](https://github.com/weiyu199173/xukong-kouwen/commit/694c3b83cacfa127aa124a7e74f4d92f00338629)|g07-task-stop-during-mic-release|借鉴|
