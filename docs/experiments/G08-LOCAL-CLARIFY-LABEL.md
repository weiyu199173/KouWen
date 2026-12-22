# G08 / G12 · 提醒等待补充，不是已完成

基线 `e56d874600a183a81d4884b2e1f1d7ddb839284d`。在主线里，「五分钟后提醒我」缺事项、「空下来提醒我核对虚构清单」的时间不明确、「取消提醒1？」仍是疑问式。真实 Assistant 返回 `kind=clarify`，没有创建/修改/取消提醒；Host 完成这条文字请求，页面却显示泛标题「已完成」。原版 Host 快照交给真实 pet.js 投影时复现。

## 只分开用户可见的反馈

- 只从已提交的本机 Assistant 结构化 `kind=clarify` 给现有 `replySource` 增加展示值 `local_clarification`。不解析正文关键词，不让聊天或模拟答复产生这个来源，不改 Host 的既有任务阶段或存储。不把问题文本作为授权或完成回执。
- 前端仅在已收到文字答复、没有当前任务 ID 或当前回执、且确实带这个枚举时，把标题改为「需要补充」、缩略名为「待补充」。回复正文和已批准样式不变。已核实操作仍显示已完成；明确提醒、正常聊天、待审核原流程不变。替身聊天故意返回同样的「请补充提醒事项」却不进入澄清分支。
- 同一 worker 附近存在 `b352e0a` 的编辑器结果引用护栏和 `6d49444` 的本机聊天气泡，未来合入时应合并两段 worker 修改并保留各自的来源，不能整文件覆盖。本 patch 直接基于 e56，不依赖它们；另用隔离组合树复核。

## 验证

```sh
python3 -B -m unittest -v desktop.test_local_clarify_label
python3 -B -m desktop.test_local_clarify_label --fixture | node desktop/qa/check_local_clarify_projection.cjs
```

Linux x86_64 / Python 3.12.16 / Node v24.24.0。真实 Host/Assistant 临时 SQLite 与最小 DOM 替身：候选 3/3，页面三种已存在澄清通过，基线「等待说明仍显示已完成」断言失败。已有提醒被询问式取消后仍在，派发与设备动作没有增加。组合 b352 与 6d 后再跑候选 3/3、四种澄清投影（含编辑器结果引用）、原 Node 20/20、原 G12 六项和原本机文字气泡九场景通过。可在同一组合树把 `--fixture` 改成 `--fixture --combined`，直接复验附加 G12 场景。没有运行真实通知、数据库以外的用户资料、浏览器绘制、设备或外部模型。
