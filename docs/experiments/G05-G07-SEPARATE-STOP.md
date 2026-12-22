# G05 + G07 · 两种手动停止不串线

当前 main `5098c1dcd797168ecbe4d27cdfd3586b2a1062a6`。组合差分以已提交的试指停止 `2c3f52922201b090f982f9b1b51dd05f2bf4e3ad` 为应用基线，词句与逻辑仍来自此前独立的 G07 本机文字撤回（详见同目录文档）。只在 Host 和浏览器桥的共同停止分派处有冲突；其余生产改动来自两份原候选，不覆盖原生菜单、页面布局或授权。

| 明确的入口 | 宿主与界面 |
| --- | --- |
| 桌宠「撤回文字回复」 | 只有当前 `localReplyId` 有效；无论接受还是过期拒绝，不去掉独立试指，也不关闭麦克风。只更新该文字回执；响应晚于 B 不再更改 B。 |
| 桌宠「停止试指同步」 | 只撤销当前只读发布代次、清候选号；不影响正在等回话的文字、系统任务的待授权卡或麦克风。 |
| 手动「停止任务」 | 保留原来的任务 Stop 与订单预览撤销。测试只让虚构待授权计算任务收到取消回执「已取消，未开始」，从未批准或执行。 |
| 原生/宿主通用 Stop | 保留 fail-safe 广域含义。例如当本机文字仍在等结果，清预览并撤回文字；不把这一路改成某个页面的专用停止。 |

故障对照：按先前桥接处理所有 `kind:"stop"` 会立刻抹掉同代 A-017，即便 Host 保留。独立故障对照换成 Host 先执行通用撤销才看 `localReplyId`，同一条测试抓到 A 代丢失。真实组合将 scoped 分派放在全局路径之前，包括被拒绝的旧编号，保持 HTTP 和页面分别相符。

## 复现

```sh
python3 -B -m unittest -v desktop.test_local_reply_stop desktop.grounding.test_order_pet_preview desktop.test_timeline desktop.voice.test_partials
python3 -B -m desktop.test_local_reply_stop --projection | node desktop/qa/check_local_reply_stop_projection.cjs
node --test desktop/qa/check_order_pet_preview.cjs desktop/pet/tests/order-demo-feedback.cjs desktop/pet/tests/test_timeline_resize_decode.cjs
```

真实环回 Host/HTTP/SQLite、实际宠物及观察页 JS、最小 DOM、两页虚构订单与受控文字模型替身。四个跨路回归覆盖文字与预览 A、B、旧编号 409、旧 HTTP 200、待授权及通用停止。确认没有设备调用、系统任务执行、外发或自动续跑；已撤回文字没有入档，独立的下一轮正常文字入档。Python 24 通过、2 缺模型/语料跳过；Node 25/25，另外通过独立的 5 个真实 Host 文字投影。未验收真实浏览器、系统窗口或音频。
