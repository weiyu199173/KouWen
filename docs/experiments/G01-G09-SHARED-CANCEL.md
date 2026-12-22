# G01 × G09 · 一轮语音同时撤销桌宠候选和观察页标记

基于 `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。以 G01 的 Host 语音围栏分支为父，组合 G09 的共享画面只读建议；无系统写入或模型请求。旧分支各自保留，未操作 main。

**为何不能直接拼接：** 两条分支都改 `timeline.js` 的事件分发。G09 原来的单项调用不能再负责订单消费，否则会跳过 G01 已消费游标。每个新事件只经 `orderDemo.consumeEvent` 推进该游标；同一个事件另可更新独立的本页诊断标记，从不把画面传给桌宠或当作订单候选。遇到记录缺口，两端仍分别失效。

**这次额外修复：** G09 原来取消后清空当前参考图，但下一句还能把同一旧帧及指针当成当前建议。取消、排除、澄清或本语句超长丢弃后，仅这一共享会话再次给出**当前标记**时，需要浏览器观察到撤销之后的新帧和指针；不删已有的诊断图和采集历史，也不代替手动停止共享。部分稿可撤下前一条提示，但不会要求当前仍在说的语句拥有晚于其起音的证据。晚到旧丢弃不能清除新语句。

```sh
node --test desktop/qa/check_order_pet_preview.cjs desktop/pet/tests/order-demo-feedback.cjs desktop/pet/tests/test_timeline_resize_decode.cjs
python3 -B -m desktop.pet.tests.check_timeline_drawn_frame
python3 -B -m unittest desktop.test_timeline desktop.grounding.test_order_pet_preview desktop.voice.test_partials
```

- 同一次实际 Host、控制器/VAD、回环 HTTP、完整观察页脚本和桌宠桥接。虚构 A 已在桌宠显示；部分稿后，观察页尚未轮询时 Host 已停止投影 A；取消终稿清除观察标记。分别验证已经画出的 A 和仍在等的位图。两条路径迟到的成功提交回执均不能重绘订单高亮，迟到位图也不能闪回。
- 没有新采样的再一句只要求重新指示，不显示旧标记；新帧和新指针收到后，观察页出现 B 的只读标记，另一路真实内置订单命中向桌宠投影 B-025。两条路径没有 `/api/command`、任务或回执。
- 反例：只移除撤销后的新帧/指针限制，两条用例均错误地在历史 A 上输出「请核对标记处」，2/2 失败。候选 Node 38/38、图像时间轴驱动通过，Python 23 项中 21 通过、2 因缺固定模型跳过。
- PCM、ASR、窗口像素/Canvas 与轮询调度按测试夹具驱动。未承诺阻止已经发布并已在画面上的快照立即消失，桌宠清屏仍由当前轮询/到期界定。没有真实系统前台身份、真人麦克风或 Chromium 实测；不发权限、不拼接两个来源当作联合目标。下一步应先在能运行有沙箱 Chromium 的隔离测试机复跑，再引入经独立授权的两个原生窗口。
