# 桌宠简报 · 本页状态投影准备与交班（2026-12-24）

## 基线和范围

起点：Linux 独立原浮球候选 `198e7421`，负责人确认的交互基线 `8800a31cb054eb10a560875335ada229e76201d4`，最后仅文档补充设置边界 `e256d6af5a9633cda545dc966d38b83034a294ba`。当时公开 main `f61cfad316ee71e98f4850c1db708baf362ff86c`。遵守 START-HERE / CORE / TASKS，不变更既有阶段验收。

协调分工：本支仅两份独立文件 `desktop/pet/web/task-briefing.js`（生产纯状态模块）和 `desktop/pet/tests/test_task_briefing.cjs`（隔离检验）；原 DOM、主题、窗口几何、Host 接线、真实 Linux 入口由主线处理，不能把本支独立测试说成用户体验完成。

## Host 真实可用边界

- `desktop/assistant/delegation.py:114–138,161–186`：只保存 slot=1 的前台 DSH 委托；新任务替换旧任务，不是多任务账本。taskId 与 revision 不是公开跨档案历史索引。
- `desktop/host.py:876–939,985–1007`：snapshot 有公共本机 taskId、taskReview、receiptCurrent 与当前 DSH 委托/修订/paused；部分任务另有同身份 dshPreview。公开快照未提供可信档案/项目 epoch、任务全量列表、全历史或子任务树。
- `desktop/assistant/pet_preview.py:76–85`：实际预览状态只绑定当前委托，不等于屏幕/外发/输入完成；`host.py:1814–1831` 文字答复成功不是电脑操作回执。
- `desktop/task_review.py` 确认具体本机读回证据或停止回执；原 Host 留有此前结果，必需 receiptCurrent 和同任务身份，普通 phase=done、帮助、对话、模型答复都不是执行成功。
- 本页记录只保存观察到的公开任务身份与有限枚举映射的固定文案。不存原正文、目标、图像、项目名称/档案路径、私票或任务工具，不跨会话重放。原“查看最近对话”不是独立任务历史。没有历史查询能力时，旧项只能显示“曾观察”的状态，不用当前任务内容冒充旧项详情。没有稳定任务身份的普通文字不虚构匿名任务，仍由原文字回执呈现。

## 接线契约

```js
const m = XukongTaskBriefing.create({ttl:8000});
m.ingest(snapshot, {scope:pageScope, sequence:++readSequence}, performance.now());
const state = m.view(performance.now(), {hold: false});
// state = {visible: Card[], queued: number, records: Card[]}
// Card: {key,kind,taskId,revision,status,title,summary,fixed,current}
m.dismiss(card.key, performance.now()); // 只关闭本页简报
const selected = m.select(card.key);  // 只返回同一观察身份，无授权或请求发送
m.reset(); // 断连或明确页面/档案/项目切换；序号高水位保留
```

使用同一私人 Host 页经过校验的成功 GET /api/state ，不得把本地临时错误/文字/动画状态的 render 当成可信 Host 事件。readSequence 在一个模块实例内单调递增，pageScope 是本页显示域而不是项目权证；断连/域切换清除历史，序号低/相等的迟到快照拒绝。未新增 Host 档案/项目身份 API，不能声称实现真正跨项目通知保留或完整历史。若将来接多项目账本，需真实 scope fence，另验，不靠页面文字推断。key 当作不透明身份；点击当前卡仍需用**此刻**原有 Host 绑定与授权校验，不能以 current=true 代替授权。点击旧卡不可用继任者状态打开原任务内容，旧项只展示降级信息。

同任务/修订重复状态不重新堆叠、不延长自动气泡；状态变化更新同卡，已经固定的通知在同卡后续进展仍固定直至本人关闭。新状态可重新形成新的告知。三条可见上限，固定优先，自动项被挤出则保留剩余时间，关闭补位。计数是本页待显示条数而非真实并行任务数。自动气泡按可见时间8秒，hold 暂停（由主线悬停/聚焦接线），不会根据时钟生成进度。清状态/关闭通知/选择详情只操作 JS 内存；没有 fetch、命令、设备或权限。相同 Host 下没有可核对的当前状态时旧待确认降为 stale；旧真实结果只是本页曾观察到的结果。非持久历史内存仅限当前页生存期，不主动丢固定项。

## 证据

纯模块代码：`57e85a13931e8dd2732f68382f61fe97c4493077`。测试：`939788adceaf7a9b3d1aa0af03f8f70f7779ead9`。云端 Node v24.24.0 直接执行原模块与原测试文本，只有测试 require 路径映射至同一模块的导出，13/13（零失败/跳过）。常规复现：

```sh
node --test desktop/pet/tests/test_task_briefing.cjs
```

正反例：5个合成真实结构回执、最多3固定可见+2待显示；长时间不消失、X后递补与旧记录保存；固定等待转 scoped/expired、同状态重复不重新开；悬停停钟、临时项被固定挤出后按余时回归；旧任务/旧版本/低序号/作用域 reset 不串；普通 done/error、矛盾图片身份、错误操作 evidence、非布尔凭证、非法/可强转字段和 refresh pending 不误报；文字回复、只读预览、暂停与独立操作核实各自严格区分。全部是合成快照单元试验，不调用真实 Host、设备、浏览器、外部模型或 API，无真实用户数据。

下一步：主线按实际页面成功读取接入本模块，仅用真实已有状态；B验真实原 Linux 浮球、点击区及通知选择/排队/收起/输入法/焦点。隔离四泡组合不得成为生产按钮或伪造任务。缺少完整任务对话、持久账本及子任务投影的后续工作依现有 TASKS，不提前实现设置人格或模型配置。未测实机、未合 main、未发布；撤回时不采用本支三个新文件，现有生产入口和档案无变更。
