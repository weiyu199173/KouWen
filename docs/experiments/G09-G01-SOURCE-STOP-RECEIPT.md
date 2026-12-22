# G09 + G01 · 源页停止同步与同一候选回执

**第一核心，固定自有样本的只读集成。** 当前核对的 `origin/main` 为 `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`；补丁严格基于 `7a292b1cb2c6b2f4e30ef62b800cd3336883ae86`，仅合入 `91169e57f94e3c3c3dc8fd1cc0cb4de6f4d534a5` 已发布的源页手动停止回执。未改主线和 Host，也没有新的执行或授权。

观察页的同一个按钮，主动停止时先丢本页拥有的租期、坐标、高亮与计划，再只向当前租期发一次现有 close。保持 `seenSeq` 参数、本页已确认的 commit revision、DOM 来源/遮挡检查，统一 detach 调 G09 的现有 `clearSource()`。只有当前关闭请求在有效期内从真正 Host 得到 HTTP 200 以及精确空 JSON，才确认本机已经停止；未知与过期响应不能替后来 B 写提示。桌宠独立的 Stop 和 G09 的 Esc 不变。

## 实际链路对照

| 对照 | 实际结果 |
| --- | --- |
| 精确父：A 替身计划完成时扣住源页 close | G09 原来立即清计划，但本页仍保留 A 高亮；这个组合反例 0/2 |
| 候选：close 先到 Host 或桌宠独立 Stop 先到 | 本地立即清 A 高亮、候选和计划；Host 未收撤销时仍可读到完整 A，但不重画。真实 close 回 200，或被桌宠 Stop 超越后回 409 |
| 等 B 明确重新同步、重新指向 | B 使用新 scope 及不同 revision；即使 Host 已确认 B，扣着 B 的 commit 回执不能启动规划，只有本页收到该回执且再次手动 Shift+P 才显示。迟到 A 不改 B。零 `/api/command`、零重发 close、零替代 clear |

Python 56/56，Node 62/62。两个新场景都通过；也跑原有回执成功、丢包或非预期回包、G09 来源证据、独立停用、G02 区间和相同窗口标题回归。目标场景各约 0.9–1.1 秒，包括测试子进程和人工延迟，不是浏览器、模型或实机的响应速度。

```sh
python3 -B -m unittest desktop.grounding.test_plan_preview_fixture desktop.grounding.test_order_pet_preview \
  desktop.test_host desktop.test_timeline desktop.test_local_reply_stop
node --test desktop/qa/check_order_pet_preview.cjs desktop/pet/tests/order-demo-feedback.cjs \
  desktop/pet/tests/test_timeline_resize_decode.cjs
```

真实认证回环 Host、实际观察页和桌宠 JS；本机固定替身规划、虚拟 DOM 和可控传输，没有操作真实截屏、麦克风、系统目标或外部模型。后续实际浏览器仅需手动打开自有固定订单、A → 停止 → B，核实光标和 Esc、失焦与网络回执行为；不能用这份结果替代目标 OS 验收。
