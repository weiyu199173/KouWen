# 原文字/语音任务的真实准备答复简报 · 2026-12-26

基线：锁定联合父 `29bbe316cd14bf2d3b6c06e1f1de1301957e0c3e` / tree `cfd4cf4705f188a0059e681cd6474dbda9ce9739`；按 CORE 的 04:19 真实进展及 01:19、后续 12-25 本人气泡仅内容要求，补 2.7 / 4.3 一项有限展示缺口，不签阶段，不改 CORE、TASKS 或默认权限。不得另做工作台。正式 P7 单任务、零工具、无 Team 不变。

## 真实既有接缝与缺口

- 官方公开固定 alpha.1 tag [e018ed8b99eca2bef24dcd5299146e4e9ab002c4](https://github.com/deepseek-ai/deepseek-harness/tree/e018ed8b99eca2bef24dcd5299146e4e9ab002c4)：[SessionController types](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/api/session-controller/src/types.ts) blob `938718bade8881dc0fd71042658ae8cc4e077476` 的 SessionFollowRequest/Frame 430/497/508 行，[controller](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/api/session-controller/src/index.ts) blob `8d887acef50c580711272ffe91d29094caf3ac93` 439–443 行，真实 follow 提供 durable 同会话序号事件及可选无游标 assistant stream；[core session](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/core/session/src/types.ts) blob `a269c9e65a0ba440d7b3517c31417fe13c281581` 299–301 行明确 `turn/end` / `step/start`。官方 agent-loop blob `c07836b886c743aa38fff613d7d9e6c8d2535b38` 353 行实际 append step/start，415 行 actual terminal。Step start 不是网络已到、答复正在流回、工具已执行、操作成功；公开 tag 不冒称同实际 AppImage build。
- 现原 `packages/dsh-companion-bridge/index.mjs` 249–284 已经在原独占任务中观察真实 `input_accepted`／`step/start`，只转 `model_step`，从完整匹配 turn/end 等实际门才给 answer；实际官方原版 P7 既有真人单句连接与本机6阶段证据已存档。此处无新官入参/事件、无子智能体/推理/全任务读、无新增 Provider 请求。完整任务由官方工作台负责。
- 原 `desktop/assistant/official_desktop_link.py` 295–328 已按 exact peer、task/revision/request/session、顺序和 current 确认原回执；Host progress 在原锁内只收实际有效事件并生成 snapshot.dshTextTurn（带原任务/rev/turn/序号）。原普通内容式 `plainRealFacts` 却在任何 waiting 快照固定用 events[0]；真实新模型步骤即使发生，也没有新提示，首泡8秒后消失。旧真实 DOM 反例两红：延迟到 model_step 后没有第二泡 (0 != 1)；初次快照已达模型步骤仍显示笼统处理中。
- 仅原 task-briefing.js 与 pet.js：完整 `accepted, handoff, sdk_received, model_step` 原证据前缀，等待阶段新增一次简短「正在准备答复…」，使用实际 model_step 的既有 event sequence；首次只呈现当前已见阶段，不补播过往技术事件，等待延时不造进度。旧接受泡如仍在则用过去式「已收到你的问题。」；已观察准备阶段退离当前仅「已开始准备答复。」。未知、旧修订或较短旧快照不产生新事实。同一原 Stop 已请求即使用既有本机显示 veto 遮蔽该修订新的等待阶段；这不是停止成功回执，真实 Stop 判定不改。固定终态仍真实正文／原未确认文案，保最多三泡、流动/生命周期、微 X 只关闭本窗；无额外按钮、导航、授权/设备/网络。既有真实语音和真实文字共用，不改 Team/原 fixture 展示。
- 不给出未公开结果、内部思考、技术流水、用户目标、百分比或假定工具／模型执行；P7 既有限文本单任务不扩 Team/工具。所需更深入实际任务步骤在真实官工作台，待相应实际权限及官方同一会话验收。

## 实际复现、边界

```sh
node --test --test-name-pattern='real ordinary typed and speech show|preparation notice is not' desktop/pet/tests/test_pet_split.cjs
node --test desktop/pet/tests/test_pet_split.cjs desktop/pet/tests/test_task_briefing.cjs desktop/pet/tests/test_review_text_feedback.cjs
python3 -B -m unittest desktop.assistant.test_official_session_history desktop.qa.test_native_official_companion_text
```

旧 2/2 定点失败（同实际原 DOM、虚构文字/语音快照）；修后定点 2/2、相关原 Node 165/165，Python 19/19 (1.429s)；后两项新增用实际原 Host、真实私有 SQLite、实际 original companion parser/admit/current/真实 snapshot，私有 peer/socket 为受控 in-memory 替身（非实际 OS peer 认证/真实官 runtime）。有效模型步骤只在当前准确原 receipt 后出现，wrong-session model_step 不进入当轮事实、未确答复失败；其他原HTTP/私有历史回归未变。定点涵盖语音/文字、首泡寿命结束时实际后来步骤、首次只见当下、不重复、X、旧修订/旧阶段、Stop 等待/未知、真实终态文字；DOM fixture 非实际浏览器图形验收。

额外广跑所有 `test_*.cjs` + scope_request_source_contradictions.test.cjs：304/308，4 红原 29bbe 以完整原 tree 单独复验 6/10（相同四红：旧 Team 历史 DOM 夹具硬编码 fixture() signature 与两项旧 layered renderer 无 window 注入），非本次新增；未修改或隐藏它们。第一次过宽 glob 将 stdin replay 脚本当 test 导致挂起，已终止该自有进程，不计结果。

未启真实 API/麦克风/屏幕/键鼠/实际 Official Desktop 或用户电脑；真实 UI 同一官 App 验收和全部 Team、屏幕/操作独立核验仍待单独实际联合许可。无真实样例正文/历史/Key/原音。本次单独分支；退回两生产 JS 即回到旧单条等待显示，原配对包/授权/数据不迁移。
