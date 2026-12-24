# 3ffa 与当前 cap/relay 的本地绑定间隙独立复现

2026-12-25 UTC+08。本档只记公开源代码及虚构软件测试，不记录真实语音、目标、搜索词、回执正文、密钥、个人档案或设备。真人批次仍用原冻结候选，不以新main替代；缺失最终文字的具体真人原因尚未定位。本轮没有再次调用真实服务。

## 精确代码

- 原独立首验 [3ffa6594834a3d03839eb7a76a20faacca7cafad](https://github.com/weiyu199173/KouWen/tree/3ffa6594834a3d03839eb7a76a20faacca7cafad)：natural_dsh.py=51f39be8e725657bfa251faef39d7ad8bba11b35，public_search_wire.py=b36f68d78be4756c1973cc4b6e7b74b566ba9249。
- 当前对照 main 61b7f6d7bf4d8cedd16a03f9d80a30a00dba1f97：natural_dsh.py=cabac1df8608e0f1341fc7a6c06d90be92169e5e，public_search_wire.py=ffc319a4078b052b35b582627f7331a3d1a26846，同已合af18e70两程序blob。

原cap绑定强制合法当前ticket、同根连续rev、最多3轮且消费不退。relay的 _turn 则对**真正已经进入relay**的上一scope要求rev+1（原443–455；新main450–465），两者不是同一计数。若中间合法绑定消费但在进入relay前撤回，后继有效票会在reserve前误拒。这是真实软件缺陷，与实际批次的后继修订边界相容，但合计回执不能证明实际真人此次正好命中或这就是唯一根因。

## 已实际复现，两版均红

精确公开两模块源码逐字Git blob SHA核后内存导入，直接使用原 NaturalDshAccess.bind/admit/revoke/finish、relay._context_for/_turn。LocalSearchTLS fake-key类型与unused端口sentinel，仅内存方法，不启动server、socket、connect或_upstream；无SDK、真实网络、用户资料、语音、电脑操作。每版三场：

| 合法绑定情形 | 3ffa | 新main |
|---|---|---|
| rev1、2、3均入relay | 第三准、relay3 | 同 |
| rev1入、rev2已bind/admit后撤回未入、rev3有效current | **第三拒、relay1** | **同** |
| rev1已bind/admit撤未入、rev2/3均入 | 第三准、relay2 | 同 |

各场真实本地bound=3，第四bind拒、旧token context拒，M/S尝试0。首次长here-doc只读环境因临时文件而未执行，改纯python -c无写盘方式后执行全部6场exit0、0.285秒。紧凑、可复现实际测试 [030bdf61](https://github.com/weiyu199173/KouWen/blob/030bdf61a67d1da323a4a8e917f634e77fa5236a/desktop/assistant/test_natural_bound_relay_gap_independent.py)，blob671cd710538329343d88801ef1c32ae28282b6eb，两版原脚本再次内存运行同结果exit0、0.299秒。旧源码只传 --observe-known-gap观察已知真红，不作产品通过；后续修后无flag，三场均应准。

当前另许可多根也实见同类缺口：A root/rev1入relay，经过可信合成原Stop情形的exact opaque seal_root successor允许B root/rev1完成本地bind/admit但未入relay后撤回，B rev2的实际ctx/current合法，relay却因旧successor要求first seen rev1拒。正常A1/B1/B2都入，则relay3准。两场真实bound=3，无successor/伪object、已捕获旧ctx直接reserve、第四轮均拒，M/S0。当前精确两blob实际定向exit0，0.583秒。[独立测试 b50ac64a](https://github.com/weiyu199173/KouWen/blob/b50ac64a43817d5100400869b97568e3a2260dde/desktop/assistant/test_natural_multiroot_relay_gap_independent.py)。仅当前fake-only多根候选，与旧3ffa真实首验不是同一权限。

## 边界及诊断合同

原_search_body prerequisite要求同scope第一Model经验证真实tool_use，且tool_id及query严格一致；原_request在本地验证后递增计数、最后current/写HTTP响应前，故验证Search只证明受控响应本地检查，并不证明SDK已消费或最终答复。attempt在connect前占额，不能断定实际远端成功/收费。若缺少第二个已验证Messages，则没有可认作完整end_turn的最终文字，不应归结为已完成结果的气泡遗漏。聚合无法区分未验证的Model是搜索后末轮还是后继修订，亦不能区分本地前置拒、主动veto、外部连接/超时/非200、完整SSE或SDK终态拒。原自然completed仅计当前有效same task结果/失败，旧回执、关闭、超时或撤回丢弃并非全部计为Host失败；idle_returns仅无任务闲置注意力，非全部自然终态返回。

建议最窄修复由可信cap自身给出内部单调、有限的绑定序号及相应root epoch/root-first基点，证明每次间隙均实际合法绑定并保守消费；不可来自浏览器或SDK指定数字，不能松绑scope或凭空跳号。或者在每次合法bind原子登记本地relay序号，不增加wire或结果。防旧context已捕获后才改口/退役的race，原reserve/current、旧票、重复、第四、非授权跨root门保持。原3已绑定轮、6M/3S和每轮2M/1S不退款、不开放其他工具、默认真实单根不变。

最低后续诊断仅本机内存最多三条按绑定序号的固定枚举：bound/admit/pipe handoff/relay登记、逐轮M/S保守attempt与validated、首M tool_selected/direct_final、Search已验证/末M未进入或已验证、SDK完整终态/失败/未知、Host当前结果/失败或已撤回丢弃；原Source/Stop/改口/deadline/worker清退理由。区分当前性、间隙、preflight/schema/tool/预算、connect/TLS/socket超时、HTTP状态类、SSE完整形态/结束限制、已核但下一层拒；不可确认unknown，不把wrapper403伪成官方失败原因。SDK原已有credentials/quota/rate_limited/connection固定分类（agent.ts:63–80）；不采原exception文本。零转写/正文/query/URL/Key/header/SDK ID或绝对时间、用户路径，零新API、无自动重试。若需要时限仅相对粗桶。后续用自有假endpoint/原SDK（已可用才用）的第一M/S后末M在途、模拟固定传输/SSE失败与已消费无wire间隙区分。真接入、用户界面可读性与真人完整闭环仍单独验，三泡/固定X与独立详情不得被静默改成自动续办或权限。

本次仅真实软件复现、独立测试和只读分析；没有正式2.2/2.3或R7验收，真实3ffa不变。
