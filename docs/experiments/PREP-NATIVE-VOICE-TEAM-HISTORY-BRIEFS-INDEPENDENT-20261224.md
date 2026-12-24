# 同一原宠的 fake-only Voice Team 历史、气泡与详情独立合同（2026-12-24）

状态：冻结测试准备，尚未执行。父 main `58d2ca0b5753a421c2e1b70544e9469374a6d65e`。此前原 Host 2+2 实际独立锁SDK回环、最小生产器28与capability/Gateway 8项另有真实证据；这次只核原 SQLite、原 JS 展示归属，不重复计算此前测试。没有改变真模型/设备/用户数据/真人首验候选。

与主线明确接口：live snapshot 必须 `dshTextReceiver='local_fixture'`、`dshTeamMode===true`、`dshNaturalTeamFixture===true` 对应新 `dsh_voice_team_fixture`。旧 local fixture 仍要求2子2账本完成，旧 deepseek_team 独立实际文字 Team 规则不因新源改变。新 SQLite 列 `team_source` 按明确 admission 绑定精确票，只有新本机 voice Team 行导出 `teamSource='dsh_voice_team_fixture'`；旧行缺列/NULL和原 receivers 保留，不从被观察树或浏览器元数据反推权限。

### Python 4组（真实SQLite、合成净化历史/无 SDK）

`desktop/assistant/test_native_voice_team_history_independent.py`：
- 由冻结原表 schema 构造无新列的合成旧历史（严格2/2本机及real-source形状1/1，**不是实际真模型历史**）。原 read-only 应直接读，不执行迁移；新真实当前 voice delegation begin 才迁移。旧行逐字段不变，新0/0与1/1同根2 rev分行，重开后全部仍读；无正文/权限/自动续办。
- 新显式 source 仅本机 team receiver；原旧 admission 不可把新树当旧完成。错source/rev/turn/owner、0/0假review、无tree终态、伪ticket改marker均拒，旧票不改新行，不清掉合法旧记录。
- 直接破坏临时库来源标记的合成负例只能拒展示，不从树猜回source；恢复精确标记才允许读。
- 新 voice-only source 不可给独立文字 delegation伪造相同来源。

### Node 7组（原 task-briefing 与原 pet.js 的现有 split-DOM 测试夹具）

`desktop/pet/tests/test_native_voice_team_history_briefs_independent.cjs`：
- 新0/0 direct真实语义只有普通文字答复，不能虚构子/账本/根汇总；1/1真实工作/领办/完成/父review才成功，错源/flag、owner、跳过事实或review后矛盾任务拒。旧 strict 2/2 与真 Team旧规则保留。
- 混合旧、新历史严格 marker+exact task/rev/turn；错标记、新树冒作旧、无真树终态、旧记录误新均拒。历史只历史展示。
- 原三泡共同流：same root 两修订即使复用 child-1/task-1，仍各自身份；最多3固定不自动撤，待显终态不覆盖旧固定，X后自然递补、record保留和旧读不能复活已X。
- 原 pet.js 的实际测试 DOM 进行真实按钮事件（非用户桌面）：点击旧固定显示原旧精确历史而非 B正文，点击新固定显示相同 current Team详情/修订和本机虚构语义，X不派发任何命令、不删任务；0/0普通详情无虚假Team汇总/子任务。两 rev 在历史/当前列表对应而非一条子事件一个任务。

```sh
python3 -B -m unittest desktop.assistant.test_native_voice_team_history_independent -v
node --test desktop/pet/tests/test_native_voice_team_history_briefs_independent.cjs
```

先用精确冻结生产代码跑上述不依赖 SDK 的最小组，保留失败而不修改验收阈值。合成原 DOM 与合成净化历史不是实际原生窗口、真人语音、真实模型或实际费用；A实际原Host新source快照另行核对。云环境本阶段再度 offline，尚无实际运行结论，不为此重新搭667锁包。

## 第一次精确候选独审及真实 DOM 几何反例

生产候选 `a60d55ddd25f2a3b07ee4f835d9cc945924fa4df`（tree `778b6f62471729ba831e6ff575047213b6acb55c`）。独立临时 archive 原精确 Git 树，逐 blob 核：
- task_history.py `b5debdd78b6a0095dce3b9076ba72c1b10780d20`
- host.py `f2492b2f706f311f9aec58ba4aae9ed67ffec6ea`
- task-briefing.js `b3ed5f28ee6478fcdbbdf6793b06942d6886c884`
- pet.js `4e969a8b74a482547aa0492855e9e44a0b3d17dc`
- 独立Python `a75126ef4636a0c8f04d221e27519ec758e3b3c1`、Node `71e4b328552a3b572520f95a9109555bd2909853`（原冻结测试未改）。

实际云 Python 3.12.16 / Node 24.24.0，不装SDK、不真实API或设备。SQLite **4/4**（0.021s）通过；Node **6/7**（177ms），唯一真实原 split-DOM 逻辑 red：
`original pet DOM opens correct historical and current details; X only dismisses a notice`
在明确 X 一个旧 fixed 后，54秒模拟时钟仍 `assert(current&&currentRoot)` 失败。其他纯投影、源/终态负例、最多3状态和0/0原DOM详情均通过。保留原失败，不把 10/11 当全部通过。

一次定向诊断同生产源码：原旧task、第1轮旧root、第2轮新task三个fixed。明确 X 旧task 后，已真实移除；再推进54秒，原测试DOM只存在以下2个节点：
- 旧 root rev1，fixed Y=-58px
- 新 task-complete rev2，fixed Y=-116px
- 原任务列表提示3条待显示；新root未可见；派发命令0。

这不是要求第四条气泡同时出现。所需旧root+新task+新root合计恰3；原共轨 birth 要从最高fixed+58=174起，174+distance174>max290，非固定前序无法生入，终态仍受原顺序门阻塞并永久排队。用户已认可不能为显示新终态而自动淘汰旧fixed。

另唯一获准双X对照：再明确 X 剩余旧root rev1，推进54秒，实际只剩新task-complete rev2 fixed Y=-116；队列仍3、新root仍不可见、派发命令0。由此不是旧固定全满而是固定区低位空洞几何死锁。主控指示主线窄修原共享队列；不能靠擅自关闭当前或旧提示、降≤3/真实顺序、提前终态伪造来绕过。正式独立 Node 测试保留原断言及精确 blob，待修后对原11组复验；不动用户原生窗口。 

## 最窄共享队列修复后的精确独立复验

最终受测 `d4d39446e5527b76325ccaf7d02ceacec7ef346d`（tree `9b391bba` 开头）。精确公开 compare 只修改原共享 briefing/projector、renderer 和其原专项测试，原 SQLite 与 Host 仍为上述 b5debdd7/f2492b2f。新 production blob：
- task-briefing.js `f9ea2d2647aedf18b6e79bc816f8054e729d228d`
- pet.js `6452f4be6c0969794d266a2f92e18783ee0dfdba`

独立从新精确 Git archive 复验原冻结测试（Python a75126ef、Node 71e4b328，不改验收阈值）**11/11 PASS**（SQLite4/4 0.022s；Node7/7 186.8ms；0 fail/skip），原唯一 X 真红正常通过。另在同一原真实 split-DOM 测试的局部诊断加保留节点/坐标/queue/0commands 显式断言，定向 **1/1 PASS**（71.1ms）；已将原断言与加强断言一起冻结 `7e5ca0cd1959fbb9cbd5e953117493ddc2df1442`，增强 blob `b4831369ae2affb5d8237fdff9dd8a41609b8975` 与实际定向执行文件逐字相同。

同一根两修订在实际原DOM中的固定简报：
- 用户 X 前：旧 task rev1 Y=0、旧 root rev1 Y=-58、新 task rev2 Y=-116；3 fixed、3 waiting、0命令。
- 只手动 X 最早旧 task 后：旧 root Y=-58、新 task Y=-116 **原 DOM 节点及位置完全不变**，真正可用的低位 Y=0 显示本轮 root rev2 完成；3 fixed、2 waiting、0命令。未显示的两个前序仍在队列，不丢失、未假装过去或提前完成。
- 点击旧固定进入原正确历史 rev1/turn1，点击新固定进入 exact rev2/turn2 详情与官方 task-1 所见/当前账本修订3；X不取消任务、不执行或发命令，原2修订记录仍在。无第四条、无自动关闭固定、无改变常规临时动效。

本修复极窄：仅既有待显示前序临时的原 full route 被当前固定区永久几何阻断，且本 same-group 实际固定终态有真实安全空槽，才允许该真实固定递补；不排除/清除前序临时，不扩任意工作源/模型权限。旧普通文字、旧 strict 2/2/real 历史与新0/0普通措辞、1/1确证均通过原独立合同。A 的同码实际锁 SDK → 原Host/SQLite → 原pet脚本 test-DOM 另有原线证据，B这11+1不混加。仍不是原生物理GUI、真人声学、真实模型/费用或正式Team上线验收。
