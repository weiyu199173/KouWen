# G01 · 观察页撤下候选，不冒领宿主确认

基线 `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。实际入口是本机工程预览「观察时间轴 → 试指同名订单 → 停止同步到桌宠」，只用页面内置虚构订单；不需要来宾机、真实窗口共享、麦克风或模型。

## 问题和更改

原先观察页一按停止就显示「同步已关闭」，但回环 close 请求还可能未到 Host；观察页也没有同步清除已有的 A 高亮与坐标。这个入口和桌宠端的「停止试指同步」、本地人工任务 Stop、规划试验里的 Esc 都不同。

现在先撤下本页高亮与指向、废弃进行中的本页核对，再用已有租期发送一次 close。只有本轮仍有效、未超时且回环 Host 返回已有的准确确认形状，才显示「本机已确认停止同步」。拒绝、无法读取或丢失响应都显示「未确认」，不重试。再手动开启、改页/失焦或关闭后，不再用 A 的迟到响应给 B 更新状态。B 仍须重新明确开启、指向并发出原有的核对命令。自动失效不扩为动作权限；没有改任何 Host 路由、数据并发闸门、设备、CSS 或规划器。

## 结果

- 真实 Host 仍保留 A 时，人工扣住观察页 close：旧代码本页继续显示 A，且误称同步关了；新代码本页 0 次保留旧高亮、0 次使用旧点发核对、只提示在等待确认。
- 等 Host 完成 A 的 close 后，显式开启 B 并给新坐标才得到 B；扣在传输层的 A 迟到确认不会改变 B 视图或租期。拒收、丢包或非预期的 200 JSON 不显示已确认。
- 新增 2 例基线 0/2，候选 2/2，重复 8 轮共 16/16。Node 同域 29/29，Python Host/时间轴/语义回放等相关组 59/59。测试进程使用真实回环 HTTP、真实 Host、实际产品 JS；浏览器 DOM/时间调度用夹具。没有关闭其他任务，没有发 `/api/command` 执行调用。当前云机无可运行 Chromium 目录，不等同原生 UI、目标机、实际语音、模型和系统操作验收。

```sh
node --test desktop/qa/check_order_pet_preview.cjs desktop/pet/tests/order-demo-feedback.cjs desktop/pet/tests/test_timeline_resize_decode.cjs
python3 -B -m unittest desktop.grounding.test_order_pet_preview desktop.grounding.test_order_turn_cancel_v2 desktop.grounding.test_order_turn_replay desktop.test_host desktop.test_timeline desktop.test_local_reply_stop
```

## 合用注意

独立 G09 `821a199` 保持工程替身、本机、手动触发以及原有 `seenSeq` 链路。本候选不将该试验合入，也不能证明真实规划器可用。主控如合用，只需将源页的 `onStop` 回调保留在 `seenSeq` 参数之后，并将 G09 已有的 `forgetPlan()` 保留在统一的本页 detach 中，保证显式源撤回也能立即清除 plan；同时保留 Host 端当前候选引用和 A、B 的独立范围。真正的浏览器验收仍需同一已授权开发机。
