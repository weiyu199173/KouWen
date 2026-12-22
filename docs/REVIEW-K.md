# 分支审核 · 试指同步、语音撤销和执行证据

基线 [5098c1d](https://github.com/weiyu199173/xukong-kouwen/commit/5098c1d)。本轮 16 个新增分支头，13 个进入主线历史，3 个独立版本由组合版覆盖。另有一个指向基线的分支，没有独立差异。与上轮相比未发现新增或更新的开放 PR 头。未重审所有历史分支。

## 逐项取舍

|提交|处理|原因与验证范围|
|---|---|---|
|[3e36dff](https://github.com/weiyu199173/xukong-kouwen/commit/3e36dffb11cb1655b0dba4e9b6b86cc353d16a89)|合入|组合 G01 和 G05。超长语音丢弃后结束对应试指等待，只有单行候选可以同步。|
|[2c3f529](https://github.com/weiyu199173/xukong-kouwen/commit/2c3f52922201b090f982f9b1b51dd05f2bf4e3ad)|合入|桌宠可按当前同步范围停止预览，旧停止请求不能关闭新页面。|
|[2344395](https://github.com/weiyu199173/xukong-kouwen/commit/2344395008e21b38eeb83ef0827627e08bb38475)|合入|分别处理本机文字回复撤回与停止试指。撤回后迟到文字不显示、不记入最近对话，仍可能等待模型结束。|
|[7967aa9](https://github.com/weiyu199173/xukong-kouwen/commit/7967aa923428b1da4e7820bdc7d14c0c450a2a9c)|吸收，不重复合并|语音丢弃的控制器和测试已经包含在 3e36dff。|
|[f9b8c4f](https://github.com/weiyu199173/xukong-kouwen/commit/f9b8c4f5a533f4026a6a17f3ef5b1a69e6d1971d)|吸收，不重复合并|初版桌宠同步由 3e36dff 继承，单独叠加会重复引入同一套接口。|
|[07856eb](https://github.com/weiyu199173/xukong-kouwen/commit/07856ebe1e0702edf3a4ea20f60e309ca96404e6)|吸收，不重复合并|采用 2344395 中的文字撤回实现，同时保留另一条同步路径。|
|[1f2c472](https://github.com/weiyu199173/xukong-kouwen/commit/1f2c47280d0fe0629c52f0922fdacdc89bb97fe4)|合入|「这个还是那个」进入明确澄清，不把所有疑问句当成二选一。|
|[70005a3](https://github.com/weiyu199173/xukong-kouwen/commit/70005a3cc98e1bd2689e55051d7aa46d1d7ba493)|合入|未配置麦克风时只显示状态，旧客户端查询不覆盖已有结果。|
|[6b06f78](https://github.com/weiyu199173/xukong-kouwen/commit/6b06f78fc8a208c4ab574e153477018bec7d1e84)|合入|指针必须匹配起音时实际显示的图像版本。压缩未完成时不回退到上一张画面。|
|[c3fb9fb](https://github.com/weiyu199173/xukong-kouwen/commit/c3fb9fbb39336d23e3cb5a046f05ff6aeda9d616)|合入实验|用独立计数进程和本机事务检查撤权、单次消费及回执丢失。没有接入模型外发。|
|[9e18c2c](https://github.com/weiyu199173/xukong-kouwen/commit/9e18c2c4162bb5d1cb98b744afbd3bc219738334)|合入实验|Win32 双同标题窗口提供可复跑入口。Linux 仅验证坐标、身份等逻辑，尚不能宣布 Windows 真机通过。|
|[3d2d158](https://github.com/weiyu199173/xukong-kouwen/commit/3d2d158c3e1405d806c8821118ee2cd775a9a53b)|合入|核对请求前后检查实际页面命中，拒绝被覆盖或替换的目标。|
|[01e92c4](https://github.com/weiyu199173/xukong-kouwen/commit/01e92c49a7d92cb97b267f03d1ed62d1e0573516)|合入|本页停止待审批任务后锁定该编号的批准入口。仍以宿主回执为准。|
|[c286d5a](https://github.com/weiyu199173/xukong-kouwen/commit/c286d5a4672caf5864636eb864a77241f67f52c6)|合入|除零和当前不支持的非整除表达式在申请系统计算器审批前被拒绝，不产生新结果代次。|
|[4ec645a](https://github.com/weiyu199173/xukong-kouwen/commit/4ec645ae9d29bc0281c2c787bf06e8a8fcc9689d)|合入|检查编辑器是否发送、次数、读回和停止证据的一致性。冲突时不宣称成功。|
|[892930f](https://github.com/weiyu199173/xukong-kouwen/commit/892930f6b67bdc0c87d2ad635ba19343a3099c11)|合入故障测试|在替身操作完成后、结果事务提交前中止子进程，重开档案验证未知状态。|

## 集成和复核

- [操作步骤](../desktop/TIMELINE.md#把只读候选同步到桌宠)。用真实 Chromium 打开同一 Host 的桌宠页与观察页，显式开启同步。指向内置记录按 P 后桌宠显示 A-017。复用槽位替换内容时，若仍按行号映射会误报旧编号。b0227dc 增加原始节点、槽位、文字和标识检查。替换后的 X-121 只在本页核对，停止同步不产生任务。
- 合并冲突分别在 Host 控制命令入口和桌宠停止按钮。保留文字撤回、麦克风状态查询、审批停止三种处理。全局停止仍覆盖多个通道，见[停止语义](experiments/G05-G07-SEPARATE-STOP.md)。
- 两个依赖 Python 驱动的 JS 脚本改用 .driver.js 后缀，避免 Node 批量运行时等待标准输入。补齐模拟 DOM 的命中检测。实际图像与遮挡单独从 Python 入口运行。
- c6dee0e 将真实 Chromium 自有页面的指针接入独立计数进程。换行后旧票据不能入队，预检后撤权计数为 0，重新授权并移动后计数为 1。这只能证明本地实验的提交顺序。入队后的窗口变化仍需及时触发撤权。
- Linux 下 Python 全量及额外工程模块 787 项，784 通过，3 项缺固定聊天模型、转写语料或唤醒模型。新增的真实浏览器到计数器测试另跑通过。Node 61 项通过。6 个 Chromium 场景通过，覆盖双页、语音改口、订单、隐私、时间轴和临时转写。另跑虚拟 DOM 气泡、撤回、校验拒绝、遮挡和帧对齐。语音使用合成输入，未验真实麦克风到原生窗口整链。

```sh
CHROMIUM_BIN=/usr/bin/chromium python3 -m desktop.pet.tests.check_order_pet_cross_page
XK_CHROMIUM=/usr/bin/chromium python3 -m unittest desktop.execution.test_pointing_probe desktop.execution.test_pointing_ipc_fixture
python3 -m desktop.pet.tests.check_order_demo_hit_recheck
python3 -m desktop.pet.tests.check_timeline_drawn_frame
XUKONG_REVIEW_FIXTURE="$(python3 -m desktop.test_review_text_block --fixture)" XUKONG_DRAFT_FIXTURE="$(python3 -m desktop.qa.check_draft_handoff_feedback)" node --test desktop/pet/tests/*.cjs desktop/qa/check_order_pet_preview.cjs
```

[下一批自主目标](../TASKS.md)。重点是将各段验证连成同一次用户操作。独立验证的窗口身份、计数器和语音样例仍不能当作完整执行授权。
