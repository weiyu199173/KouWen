# G01 + G05 · 已丢弃语句不能恢复桌宠旧试指

基线 `5098c1dcd797168ecbe4d27cdfd3586b2a1062a6`。这是完整可复跑的**组合候选**，对照独立分支 `7967aa9`（语音过长结束同句等待）和 `f9b8c4f`（内置候选送桌宠）。三向组合时，`order-demo.js` 中的取消动作同时清除本页待处理语句与已发布提议；保留失焦清空和短期展示。不要把两个分支的整个同名文件彼此覆盖。可选只合入一份；此记录说明同时采用的组合方法。

实际回环 Host 改动只服务显式开启的内置虚构订单。新增一条独立用例：已在桌宠显示 A → 下一临时语音清空 A → 精确丢弃通知结束同一句等待 → 重放同一终稿或按 P 都不恢复 A → 新指针重新获取 B，迟到丢弃也不清除 B。两页使用项目真实 JS + 最小 DOM 替身，时间轴丢弃事件由夹具输入；独立的 G01 试验另用合成 PCM、真实 VAD 与 Host 记录事件。只读探测从不调用命令或执行。有意留在内置虚构列表范围，不读真实窗口、截图或用户数据。

```sh
python3 -B -m unittest desktop.grounding.test_order_pet_preview desktop.test_timeline desktop.voice.test_partials
node --test desktop/qa/check_order_pet_preview.cjs desktop/pet/tests/order-demo-feedback.cjs desktop/pet/tests/test_timeline_resize_decode.cjs
```

Linux 组合复跑 Python 18 通过、2 缺模型跳过；Node 18/18。浏览器/系统前台、真人麦克风或两原生窗口未测；撤权包送不达时只保证原有 1.2 秒限时，不能用于真实系统动作或外发。下一步在可启动的授权独占窗口环境重复，再决定接入自有原生来源和实际语音。
