# G09 · 只给本页仍在核对的候选显示规划

工程分支候选父 `74bfa15bc37c4307f1c5a3214d4154979fa8e6ec`，远程 main 开发基线仍为 `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。本候选不把规划试验当作 main 功能，也不合入独立的观察页退出确认 `91169e57`。

## 真实入口与问题

本机已有观察页，明确打开内置虚构订单同步、指向及按 P 后，才用 Shift+P 请求原有只读规划替身。在原分支，站在当前页本地看到 A 被撤下以后，如果 clear 尚在途中，新的时间轴 GET 会把同租期 A 的计划重新显示。甚至 A 的 commit 回执还没回到观察页、没完成本地二次触点复核时，Host GET 就能提前放出 A 的 Shift+P。Esc 已有的撤回水位只针对明确的规划撤销，不覆盖这些来源变化。

## 修改

- 只在既有内置候选 commit 成功时，向拥有当前租期的请求返回已存在的只读候选 `revision`。无新增路由、原生来源、坐标、权限或系统操作；保留原 `seenSeq`、有效期和所有 Host 所有者检查。
- 实际页面收下精确回执后，还须完成已有的来源/几何/遮挡检查才保存本页当前的版本、固定候选号和只读检查。每次消费时间轴计划、以及实际计划按键前，都使用同一份仍有效的证据。任何本页丢失来源、隐蔽遮挡、改选、断开或调换使这份证据无效；临时稍早、稍迟或另一候选的 Host GET 不是本页的新证据。
- B 经本页重新核对并收到 B 的真实回执后，仍须手动 Shift+P。旧 A 的确认、撤销或迟到回执不能恢复 A 或替 B 授权。保持固定替身和两个计划标签，不使用共享屏幕、原生 Qt 证据或外部模型作为规划输入。

## 对照结果

| 既有页面和真实 Host | 原版 | 此候选 |
| --- | --- | --- |
| B 新指向时扣住 A 的 clear，请求尚未到 Host | 新 GET 重画 A 的已完成计划 | Host 原始响应仍可见 A，本页不重画；B 新证据后手动得到 B |
| 扣住 A 成功 commit 的回执，甚至还没画本地 A | 新 GET 让 A 可按 Shift+P | 不展示，不派发启动；改选后迟到的 A 回执也不再启用 |
| 静默遮挡，几何没变，无 resize／变更／指针事件 | 仍可展示与请求旧 A | 观察或按键时核对失败则撤下；仅去掉遮挡不复活，须重新核对 |

三个用例原版 0/3，候选 3/3；独立重复 8 轮 24/24。真实 Host、真实回环 HTTP、实际 JS 与虚拟 DOM 的相关 Node 57/57；Python 相关 56/56（正式 Host、签入的固定规划流、时间轴、Stop、回执关联）。已有固定规划从按键至虚拟 UI 的一例诊断为 56 ms，不是实际模型时延或硬件性能。新反例均没有 `/api/command` 调用；没有系统执行、麦克风、采屏、网络模型或用户数据。未在真实浏览器或目标 OS 验收。

```sh
node --test desktop/qa/check_order_pet_preview.cjs desktop/pet/tests/order-demo-feedback.cjs desktop/pet/tests/test_timeline_resize_decode.cjs
python3 -B -m unittest desktop.grounding.test_plan_preview_fixture desktop.grounding.test_order_pet_preview desktop.test_host desktop.test_timeline desktop.test_local_reply_stop
```

如下一轮组合独立观察页手动停止改动 `91169e57`，需在其统一 `detach()` 清除这份来源证据，保留 `seenSeq`、当前回执与原有规划 Esc；不把相同清除扩为系统权限。目标机仍需真实交互测 A 先刷、主动改选、B 快速再指及按键焦点。
