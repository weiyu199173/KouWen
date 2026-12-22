# 增量审核 · 结果可靠性与四大核心

集成基线 eaf46e9。对照[上一份分支清单](REVIEW-H.md)，另有 6 个独立分支头，均从 ed4f7a4 分出。没有新增或变更的开放 PR 头。保留原分支和固定基线实验。

**主线判断**　本轮改善了执行结果、桌宠反馈和长期记忆的可靠性。第一核心仍处于只读指代验证，G03/G04 的实验没有变成原生系统执行能力。下一批以[两窗口连续操作场景](../TASKS.md#四大核心与验收顺序)为主，测试数量不计作产品进度。

|来源|处理|复核和理由|
|---|---|---|
|[1395ad1](https://github.com/weiyu199173/xukong-kouwen/commit/1395ad1) G09|合入桌宠|本机校验未通过时显示「未执行」。同文模型回复仍是文字回复。校验了 3 个拒绝、10 个常规和 4 个异常输入对照，投影不创建命令。|
|[1fc7271](https://github.com/weiyu199173/xukong-kouwen/commit/1fc7271) G11|合入工程入口|列表及版本同读，写事务中复核，拒绝过期和并发修改。原有普通编号命令尚未绑定用户可见列表，项目隔离仍待实现。|
|[e75fcd8](https://github.com/weiyu199173/xukong-kouwen/commit/e75fcd8) G13|合入离线验证|把外部审核、版本、静态证据和报告时间分开，防止错版报告被采信。使用虚构报告，不能说明真实运行兼容。|
|[c49bd85](https://github.com/weiyu199173/xukong-kouwen/commit/c49bd85) G10|借鉴并重写|复现旧成功后执行未知、再撤回下一任务、重启误引。原实验断言旧行为并用旁库模拟标记。主线改用同一 SQLite 档案的代次保护，见 026dfa3。|
|[0c1fc7b](https://github.com/weiyu199173/xukong-kouwen/commit/0c1fc7b) G12|借鉴|保留 61 秒重发与明确新建的对照。测试调用端能提供原请求编号，真实客户端暂时不能跨重启证明请求身份，未引入实验表。|
|[65d6b43](https://github.com/weiyu199173/xukong-kouwen/commit/65d6b43) G08|暂缓接入|两窗口竞争时，单凭空槽和相同文字无法确认谁领到了草稿。保留本人窗口的确认回调和二次手势实验。失焦或回执丢失时不自动回填。|

## G10 接入范围与代价

- [Host](../desktop/host.py) 经批准后、调用系统工具前，在[档案](../desktop/assistant/session.py)提交单行 result_guard。写失败不启动工具。没有新增自动重试、恢复授权或外发。状态只包含代次与类别，不保存编辑器内容、任务编号或审批令牌。
- 已核实的计算结果和状态在同一事务提交。编辑器只记已核对类别。查询、隐式提醒和本机模型的结构化结果引用均不把旧记录当成最新核实结果。删除会使旧代次失效。升级前无代次的结果仍能作为历史查看。
- 单行按开始记录的先后排序，无法还原多任务完成先后。写标记后进程崩溃、工具不可用或中途停止也可能提示未知。旧版本程序不认识新状态，避免与新版本共用同一活动档案。未知提示不能阻止用户重新手工发起任务。
- 回归覆盖旧结果与撤回组合、进程重开、写前失败、晚到回执、删除竞争及旧表升级。后续补真实进程崩溃与跨进程并发。

## 可复验记录

基线实验在隔离目录重放 G10/G12 共 6 个 Python 用例及 G08 的 15 个 Node 用例。集成后 Linux、离屏 Qt、Chromium 和本地临时转写环境运行桌面单元测试，另含 qa_xieyue_runtime_boundary、qa_xieyue_report_link、check_local_validation_label。751 项中 748 通过，3 项缺固定的聊天模型、转写语料或唤醒模型。Node 45 项通过。5 个 Chromium 场景覆盖改口、订单、隐私、时间轴和临时转写。另跑虚拟 DOM 的聊天气泡、澄清、校验拒绝和未知结果展示。

```sh
python3 -m unittest desktop.test_latest_result_unknown desktop.assistant.test_host_draft_reminder_reference desktop.assistant.test_memory_list_review_fixture desktop.assistant.qa_xieyue_report_link desktop.qa.check_local_validation_label
python3 -m desktop.qa.check_local_validation_label --fixture | node desktop/qa/check_local_validation_projection.cjs
```
