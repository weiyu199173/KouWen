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
