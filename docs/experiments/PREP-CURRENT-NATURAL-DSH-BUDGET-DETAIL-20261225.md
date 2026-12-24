# 4.4 当前自然文字任务详情：模型配置及本批请求计数

这是仅展现已经存在的原可靠本地事实的独立小片，不新增模型能力、模型选择、
价格/费用推断、授权、网络请求、持久执行、第二状态总线或 UI 的发起指令。
基础 `7b814278bf903acec836be3a29ce554fe3d657fc`；原 3ffa 真人首验冻结不变。
其后真实首验未完成、另发现改口间隙等通信故障，本候选暂独立保全，不与通信修复混合。

模型配置来自原 wire 的 `deepseek-flash`、同一出站输出上限 1024、
thinking disabled/off；这不是实际模型已被使用的主张。额度仍为原单批最多三
绑定，Messages 每轮最多二、公开 Search（若确已允许）每轮最多一，
整批上限六/三。原真实多根候选另外显示 Host 已接纳完整语句数与原绑定数，
两者非同一事实。旧单根不伪造未有的 Host 接纳计数。

本批 Messages/Search 尝试指本机 relay 已在发送前预留；可能没有真正送达，
未知或失败不退、不自动重投。已验证回执指本机 relay 的协议/内容核验，
不是模型最终效果、任务完成、某项远端费用或当前任务独立耗费。显示本批
累计而非旧轮答复内容；零与未核对分开。没有金额或 token 实际消耗推算。
本机回环配置必须明确并非真实模型、实际互联网查询或计费。

原 Host 已核实自然文字任务的 exact task/revision/turn 后才发布
`dshNaturalBudget`。其实际 `_LocalReply.id` 留在本机，
同一 ContinuousFixtureSession/profile/project/selection/current task/源/截止，
同原 NaturalDshAccess 当前实际 ticket（正常完成的末回执可读），独立撤权、
旧 ticket、过期、关闭、未 bind、未证明当前失败，均不给假零值。不读取
旧用户正文、Key、本机票、价格、SDK 环境或日志；不把配额记录持久化进任务
历史，未改原已有发送或权限逻辑。读取现计数不新建任何请求。实际失联、
未知或当前已撤的情况下，详情只能说未核对或隐藏，不宣称没发送。

原任务详情独立段，仅在本人打开当前同 exact Task/revision/turn 的详情时显示；
正式真实来源和本机回环标志须与原 Receiver、voice、original text fact 相符。
错 source/旧 revision/伪造状态/历史页/Team/本机范围请求/其它任务不可显示。
原气泡仍只简报、原本人语音字幕仍只其所说，固定三泡、X、历史和分页不改。
本轮真实用户关于简报更简洁显眼的反馈另片处理，模型技术阶段和计数不塞入泡。

## 精确受测

本机 `d7354ddacc42cd037e78ac20bc25e7ed169822cf` /
tree `9d6d15f16eef4f1ad41a6df72356ac3a51c34907` 对应远端
`999ceaea8293f6ae52eb7133216d4d450a9ce178`：

- continuous_voice.py 4628ecdbedcb4033c971e28765026d05bdc1d5db
- natural_dsh.py 10a311254b8a1087442b2f7c6daa751be07512f3
- public_search_wire.py 63ad8b90e0b9e0147ea8bfe3af6bded8c8050ace
- host.py c4dceeeef6741bbd4c5cbc62c902952ec97a1fec
- test_pet_split.cjs ceef7e34921df0b520d9b902156261144882c39c
- index.html 2e4cab3513ae0feaa11758300cc2a54b621f28f6
- pet.js 16326e0a0a35e18e296de89bfc978984568b4e73
- test_native_budget_detail.py 8a2bea4880c5ad7a1d756b22d558cc709831946e

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -q \
  desktop.qa.test_native_budget_detail desktop.qa.test_native_live_multi_root \
  desktop.assistant.test_public_search_wire
node --test desktop/pet/tests/test_pet_split.cjs \
  desktop/pet/tests/test_task_briefing.cjs \
  desktop/pet/tests/test_observed_history_page_independent.cjs
```

最终 Python 33/33 2.073s，Node 73/73 1.394s，无跳过；首次测试直接导入旧
SDK TestCase 多载入 5 跳过，不是源码红，改模块引用并加强迟回执同步后再测。
新实际原 Host 私有 HTTP、实际 SQLite 原任务、受信合成有序声源，原 gateway
能力、实际自有 HTTPS 接收器、SDK 私管以 mock 替代：绑定后 0M/0M 验证、
实际接收待定 1/0、原回执 1/1、第二根公开查询后累计 3M/3M +1S/1S 且
模型引文未核实，第三轮接收时 4M/3M、本人关闭测试源后真实旧 HTTP 请求
403，旧末回执不产生新验证；实际五条自有接收请求，无真实模型、屏、输入。
另未 bind、真实配置但外部 transport 被硬禁、旧票、撤回、旧详情/新根/
错误 DOM 状态均按合同。原全功能、真实原生 GUI、真正服务回执及费用仍未验。
独立 gate 与之后的主控组合需根据实际优先级重新验证冲突源，不直接使用此
先行分支替换真实用户候选。
