# 自然语音委托简报：正在做什么、实际返回了什么

本人真实 3ffa 首验反馈：语音改口后没有看到最终内容，气泡太多、显示不够
明显；希望只显示正在做什么、又做了什么。此前本人已明确语音字幕只显示
其实际口述而非采样数字，任务面板/详情承载全部任务，气泡只做简报。
此独立 UI 小片遵守原 VI、共同三槽流动、固定不自动挤走、X 仅关闭简报。
真实通信间隙修复已在基线，不用 UI 伪造真实模型或电脑操作成功。

## 实际源和展示边界

原 `task-briefing.projectFacts` 逐一把已接纳、私管交接、SDK 收件、模型
步骤、成文、最终答复等技术状态映射成浮动节点，原 pet 再附窗口编号/修订。
它们都是原本机观察，但不是六个用户动作。本轮仅对原自然语音文字的
`native_dsh` / 明确同原回环 `native_dsh_fixture` 作语义简约投影：
核对 exact DSH text fact/完整 events、自然 task/revision/turn、同源 receiver、
chat/ordered_pcm 及无操控授权，不从模型文字、自述或任意消息猜动作或权限。
错误 source、旧 scope、假终态、混 Team/视觉需求的矛盾状态拒绝自然投影。
其他原普通文字、官方 Team 整树、范围核对真实事实、旧设备独立回读、
本机操作等原有专用事件仍沿原合同，不因出现待命语音而遮掉独立本机事实。

- 同一完整已接纳轮至多一个临时“正在处理：安全短目标”，不是“SDK 第 N 步”。
  后续技术级别观察不反复新增同一泡；原真实文本事件向量和观察历史保留，
  无需也不声称模型已进行何种未知电脑操作。
- 只有已核确切原 Host 终态才固定：“文字答复已返回”“已取得公开来源”
  （结论仍需核对）、“查询结论未核实”“本次未取得答复”。首次看到真实
  终态不补播未见过的内部准备步骤。原实际暂停/停止保留其自己的固定事实。
  不从计时器或关键词发“正在查询”“正在操作”，尚无可信同轮 Search
  进行中/资料读取阶段接缝；后续需要从实际 relay 明确绑定，不造进度。
- 仍用原短目标卫生检查。只有原当前已接受 answer、明确 `dshNaturalTurn`
  与实际 `dshTextTurn` 归属、原 Host 固定包裹，才从**现有最终答复原文**
  取至多 28 Unicode 码位（过长省略号），不调用任何摘要模型、不过词法猜
  任务答案。Search 的验证来源必须来自对应原 Access 输出附录；仅去掉其中
  确切已核引用链接/网址，保引用标签及其余实际模型文字；未见引用、未知
  URL、格式矛盾、明显私密字段或危险控制字符时不摘录，只显示实际结果种类。
  搜索整理文字必须明确“结论待核对”，不能宣称模型结论已独立验证。
  本机虚构来源/答复仍显式标测试，不冒称实际互联网事实。这是保守卫生检查，
  不是可保证发现所有隐私的语义分类。
- 原短结果文字仅存在当前本窗渲染的自然短摘要，不进入 brief 模型记录、
  历史、SQLite、旧固定卡或新权限。安全短目标不成立也不摘录结果。变任务、
  旧/错轮、失联、观察刷新丢证时清理该短摘要；旧固定仅保存原观察事实，
  不串继任正文。原全文仍按现有原详情 exact detail-owner 检查显示，
  原本人口述字幕不混入技术状态、采样次数、模型额度或工作结果。
- 三槽、原连续升降/消退和固定规则、原任务列表/历史分页/选择、同根修订
  不复活旧终态、点击详情、X 不发命令全部保留；未做样式重画或另建宠物。
  当前自然标题去本窗数字/修订号，详细任务列表仍保留原身份观察与历史。

## 精确软件验收

以 main `bfb3af3319dd075a3a104cb42d4166a52052dd88` 为父，
本机 `04f0368201078d51e1b43d108615185aef62cd2a` /
tree `ef50e61e1b0e23044b980116d58094bd31a473fb`；远端同树
`f10830e867f16915e7e84740f4b04fe10db14669`，仅四路径：
- `desktop/pet/web/pet.js` 304a1fff30d59efe4360611a612a7e30d957a3ae
- `desktop/pet/web/task-briefing.js` 233278237e0ae02278c989ba96bc5fd26401b67c
- `desktop/pet/tests/test_pet_split.cjs` cd8629a37829cb4d54e5a271ca4f17a37403475e
- `desktop/pet/tests/test_task_briefing.cjs` 05310710773ce7079f90a6fa74a7b11fe9eed558

```sh
node --test desktop/pet/tests/test_pet_split.cjs \
  desktop/pet/tests/test_task_briefing.cjs \
  desktop/pet/tests/test_observed_history_page_independent.cjs \
  desktop/pet/tests/test_native_voice_team_history_briefs_independent.cjs \
  desktop/pet/tests/scope_request_source_contradictions.test.cjs
```

原五套 80/80；加原 DOM 四项及纯投影案例 85/85；最终额外确认自然源在场不
遮挡独立的已确认本机操作、传入旧 text fact 也不能伪造自然短预览，86/86，
2.706s，0 skip。实际原 JS/HTML，用原模拟 DOM/时钟：
全部技术事件增长仅同一 working node，末一固定，短原文和同轮完整详情，
首见终态没有前序补播，Search 已核真实格式链接去掉而保实际短原文、
不同/缺引用和敏感文本明确不摘、未知结论不展示模型结论、
三固定不自动淘汰，一次 X 后候选递补且 0 命令，旧 root 不泄继任文字，
真实原 local 操作/Team/范围请求/历史分页原合同绿。既有两个自然夹具补齐
实际 Host 已有的 `controlAuthorized:false` 字段，没有放宽旧测试。

无真实设备、GUI、用户档案、SDK 或 API，本轮没有发送任何请求。
实际 GNOME 原浮球显示是否更显眼、实际真人读取/安全理解仍须本人现场核对；
不声称此次原生可见性或完整语音→DSH→真实动作已验。原 3ffa 失败记录、
另已冻通信修复及 4.4 当前详情计数候选保持独立。后续模型真实响应和
是否能再自然改口仍须按本人下一次明确授权和实际结果验收。

## 补充独立隐私红与纯 JS 修复（Host 截前另待合并）

C 对前一精确源码独立 6/6；另实际原 HTML/JS DOM 两场红：原 Python
`local_task_label` 截断前未筛掉完整 `/Users/` 路径及前言后截为
`/Us…` 的路径片段，两个原固定泡子场均显示风险短目标；直接文字原合法
Host 包装中 `ftp://example.org/pub` 短答复亦显示。未用真实数据，均 0 POST。

为了不与另一路通信 prebind 修复修改同 Python 源，本片只在原 JS 自然语音
短目标、原短原文共用保守可见卫生规则：本机绝对路径及可见截半片段、各 URI
scheme、www、明显私密字段、方向/零宽控制等不入漂浮泡；保留旧已有凭据和
URL 屏蔽。不改变真正目标、模型完整输入/答复、任务执行、授权或正文详情。
自然标记但缺同源 continuousVoice 不回落到旧泛文字技术泡；独立原本机
真实操作仍原展示。可见片段规则不是全隐私保证，Host **全原词在截断前**
的必要筛选还需独立后端小片及合并复验。

实际 A 原同五套补新用例，首测试脚本正则斜杠转义错误，原该测试模块未载入；
只修测试转义后最终 **87/87**，2.271s，0 skip。另原样运行 C 冻结脚本
`b0488ea51b6152a3135ef6cd265fe0194ef9c5b9`（同源真实 Python 截断标签
+原 DOM），**1/2**：ftp 测试转绿；路径完整/截半两个 DOM 子场均
`leaked:false`，唯一红仅为 Python 尚未截前筛、两个 `hostLabelEmpty:false`。
不把该联合测试称全绿。实际无设备、GUI、SDK、真实模型或外部操作。

纯 JS 最终本机 `3fb280ae32a6d29c8d17252c8db32bfc1019512a` /
tree `0fbbb8ad0d2ac7d8eb4281271ed71af031f3fa01`，远端同树
`3a0f87c993e726b7143e06b7e3060e4276141b9c`，父前版 f10830e。
最终四 blob：
- `desktop/pet/web/pet.js` 6087d3a2da137a268e5c4277921cf52cfc1e9655
- `desktop/pet/web/task-briefing.js` 86db3d4dab5288059dd6e519762a5df5f600f03d
- `desktop/pet/tests/test_pet_split.cjs` bb61f70e34bef693af8a3db8c175627e96b745db
- `desktop/pet/tests/test_task_briefing.cjs` 05310710773ce7079f90a6fa74a7b11fe9eed558（未再改）

原 Search 附录若只有同一行日期、无摘要/片段等原语法未能严格抽取，则保守
保留“已有公开来源/结论待核对”固定事实、不摘录；不把未知文本当正文。
等待 B 的 Host 截前独立收紧，C 按原两红完整复验，主控按精确组合验收。
