# 原私有 Gateway 的可选自然语音 Team 假服务能力（独立准备）

**仅工程准备，无真实端/Host/UI/真人启麦入口。** 父基线 main 585753591ff295d88794d2964139eb8383a4ef30 已合前一可选官方 Team producer（本机锁SDK直接1次POST/真实协作7次POST）。本片只提供明确新 fake-only capability、私有 Gateway/worker 和私管归一；真实首验3ffa仍限定原单根文字/可选Search，已有main/原真实Team模式不扩大。完整自然语音接续、原Host task/历史/气泡、高亮/权限集成仍需后一片明确验收。

## 精确接缝

- 新 desktop/assistant/natural_team_fixture.py::NaturalTeamFixtureAccess((server1,server2), deadline=...) 只认2个可信进程内自有 ThreadingHTTPServer 已监听127对象及各真实 socket identity/getsockname/SO_ACCEPTCONN；不能从页面、端口文本、未知服务、真实Key得到能力。每次当前性、launch、admit、实际attempt重新核该socket，已关闭/替换/复用拒。严格taskId/revision/turn/request_id/current；一根只有rev1、rev2两完整绑定，每轮先保守预留10 stream、1 child、1账本task，合计20/2/2，不退不重置；SDK原已验 per-worker 官方admission并行第二防线。两个接收器独立、每轮 actual wire attempt最多10、全批最多20，撤回或未知后不退款不重发。
- 新 DshGateway(..., native_text_only=True, natural_team_access=exact_capability) 仅保留假Key/无通常fixture port/无真实Team/无普通Search/无任何其他权限的可信测试构造。仍原 _exchange，每轮私有 metadata/唯一 admit/progress/final及同root修订。独立 capability 的current（包括原caller current）为实际 _exchange fence，回调前/末reply再核真实admitted当前票；即使外部caller尚未观察到独立close，已经在管道的旧答也不能采用。exact reset_task/timeout/close阻断旧票；未知结果不重试。spawn前的外部callback仍在gateway guard外；worker配置只从同thread ticket、实际已锁的独占socket读。
- 新 packages/xk-agent/experiments/native-team/voice-worker.mjs 仅明确私有fake配置、严格一条pipe turn，共用已验原 prepareTeamSession/runTeamRoot、原官方Team admission和loopback guard。真实模型/任意URL/新工具不在该模式；固定127只假服务，无原音/图/文件/电脑输入。只有实际SDK树completion和私有临时态正常cleanup后才发布文字。整自有Linux worker/SDK继承session清退复用原自然文字 WNOWAIT保留leader期间核组无live＋回收门。未核实的 _draining 即使event set/直系退出也不清空，不允许下一worker spawn/admit；不保证远端已发可撤销、通用OS沙箱或任意异常父进程后所有资源释放。
- team_observation.normalize_team(...,source='dsh_voice_team_fixture') 新明确私管source，仅合法0子0任务直接正文（无root_review），或实际1子1task lifecycle与owner child-1、根review之后不能继续活动，才接受fixture-complete；旧本机2/2、真实Team及默认source要求不削弱。数据出私管只保留既有固定枚举/同scope，不展示模型思考/内部原始消息。该层**尚未接原Host snapshot/task history/JS，不声称新source可在原宠见到**。

## 冻结与验证

从公开 main 小步远端：46c7f05 capability、93e8100 非grant拒、d36519c worker、1653acc 私管normalize、d24bc65 gateway。独审B发现独立access.close而caller暂仍True时旧pipe结果可能采用；cf51a364明确叠加capability current和exact末gate，仅新fake模式。实际测试冻结 **e387723f26261e6d9b8c7de48e0ce184ee33818b / tree 461cb3860440ac39929360445953865eab40f012**。源：
- capability blob 27f23902fbd2c5b63eb42701154575ea3da67896
- private normalization blob 5c62270bd0f4c363829cb2d9bfc1afe1edc2d225
- gateway blob e4b17399359d6d05f4f27c27b972877c3311ec9a
- worker 新独立文件自 d36519c 保持不变。

云重置前以上代码已经远端保全；恢复的是精确公开 checkout，原 lock 667包仅一次安装，Node24.24.0/lock未改。实际锁SDK/自有127模型SSE替身及原私管测试（PYTHONPATH=$PWD python3 -B -m unittest desktop.qa.test_natural_voice_team_gateway desktop.assistant.test_team_observation -v）**8/8（3.780秒）**，0跳过：
1. 同root rev1实际直接首轮 **1 本机 POST**、0 child/0 task、实际root_received/step/complete且无假review。rev2实际官方1 child/1 task（pending1→claim2→complete3/真实child owner及child created/working/settled、父review/actual wait），actual private pipe完整归一与回执。原自有SDK进程组已真正清退旧轮，原gateway才启动新组；绑定2、预留20，实际本机接收计数等于替身实际收件之和且≤20；测试没有输出第二轮/总确切POST数字，**不补造**（上一producer独立7次POST不能替代本轮计数）。旧端点、第三轮、其他root、旧scope的Stop均拒，无追加admit。最终组确认退出。
2. 实际官方 child 已领取账本且其模型请求真在途，精确reset旧root/rev（模拟私管撤回，非Host真实口头改口）并同root rev2继续直接答。旧已送达结果不可采用，旧端点permit拒、旧票后续Stop不影响新、原 group门确认旧实际worker/SDK group清退才启动新；整批仍预留20、实际收件一致且≤20，不无依据填确切POST数。
3. 独立 **capability.close** 时 caller current 仍True，实际第一轮直接答请求已被自有服务器收件并hold，后释放迟到模型答；私管当前性门挡住旧末答/完整terminal。实际1 POST、第二端点0收件、下一绑定拒、group确认清退。无真实供应商。
4. 未知出口确定性安全反例：**注入的、非真实进程** _draining event已set但未观察完整组退出，原gateway明确 Previous worker exit unconfirmed，零spawn/零admit，第二预留已消耗，总20、实际receiver0、第三拒；不是在系统真实杀其他进程的实证。
5. 旧 private Team observation 四项回归全部通过。另测试-only fe757416/tree3539ef19 单项定向1/1：新source 0/0 direct与1/1完整正shape；0/0伪造review、旧严格source伪认0/0、错owner、缺child工作、缺claim、review后账本变化后一律拒。不改生产源，不重复真实SDK测试。

独立B **8/8**（纯 Python，零HTTP/SDK/设备操作），精确cf51a364生产源与同一cap/normalize blob：[独立验收档 7ddeee79](https://github.com/weiyu199173/KouWen/blob/7ddeee79f1a62b2e057b85776d9dc225133c48bc/docs/experiments/PREP-NATIVE-VOICE-TEAM-ACCESS-INDEPENDENT-20261224.md)。含两个owned socket身份、真源拒、两轮/第三/旧票、绑定线程归属、实际post-reserve current阻塞并撤回→False但额度不退、模拟未知组禁止spawn/admit。cloud若再重置，以上远端已完整保全。

本轮 synthetic model 选择工具只证明官方 SDK、原 gateway、真实子/任务事件与私管作用，非实际LLM判断复杂性或正式电脑操作/权限。没有真实API、真人语音、用户电脑、屏幕输入；**不签4.3或7×8，也不扩大3ffa**。下一步才是小片把本exact capability/私管同原Host连续source和原任务表接线：同root2轮，真实原自然句、原Stop、真实新轮budget、已完成非活动任务待命、旧独立任务/源保护，再单独原UI/历史与三泡测试。不能另造Agent、分类器或假任务树。
