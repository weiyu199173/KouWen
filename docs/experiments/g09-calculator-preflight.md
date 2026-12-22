# G09/G10 · 不可执行的除法不应要求授权或覆盖旧结果

基线：`5098c1dcd797168ecbe4d27cdfd3586b2a1062a6`。影响第一核心的本机决定与第三核心的结果追问。这个系统计算器入口本来只支持两方 0–999 的整数、除法只支持整除。

- 原版发出「算7÷2」「算7÷0」「帮我计算七除以二」均会弹审批。审批后实际计算器执行器因不支持分数或除数为零而在打开应用前拒绝，原生打开次数是 0；但更早写入的 SQLite 结果代次让旧的已核实结果不能再作为最近结果引用，重开应用仍提示未知。
- 让实际 Host 和执行器共用无副作用的表达式检查。除数为零与入口不支持非整除分别提示；复用既有「未执行」展示。无审批卡、无任务 ID、无结果代次更新、无计算器或替代模型调用。此前已核实结果保持可追问；此前真正未知的状态也不会被新拒绝覆盖。执行器内部仍独立保存同一参数检查，合法的 0 ÷ 2 必须得到该次明确审批后才会通过执行和读回。这不意味着小数除法在数学上无效；未添加分数支持、自动改算或绕过审批。
- Linux 托管环境，`python3 -m unittest desktop.test_calculator_preflight desktop.execution.test_calculator desktop.qa.check_local_validation_label desktop.test_local_clarify_label desktop.test_host desktop.test_latest_result_unknown desktop.execution.test_editor_draft` 共 79/79 通过。另运行 `python3 -m desktop.qa.check_local_validation_label --fixture | node desktop/qa/check_local_validation_projection.cjs`：5 个类型化拒绝（含新加的两种除法）、10 个普通对照、4 个异常对照，0 个 UI 发出的命令。端到端用真实 Host、计算器合同代码、临时 SQLite 和假按键/读回驱动。
- 局限：没有 Windows、macOS 实机操作、真实听写或浏览器渲染证据。中文句式用实际文本归并入口测试，不冒充语音识别。未回改历史代次，不以此宣称完整多模态。
