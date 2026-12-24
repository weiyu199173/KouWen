# 4.3/2.4 准备：一个真实受限 DSH 配置内自主三择（独立安全合同）

2026-12-24，锁基线 [d924c157](https://github.com/weiyu199173/KouWen/tree/d924c157f87a1013aaaf256014d25dcc9b519717)。**只读原实际源码研究及独立验收约束；未实现新能力、未调用真API或设备**。3ffa备好的首次真实单根测试及已准备的独立多根候选均保留，不把其既有用户许可升级成本轮新模式。

## 当前真实源码差距

- [agent.ts](https://github.com/weiyu199173/KouWen/blob/d924c157f87a1013aaaf256014d25dcc9b519717/packages/xk-agent/agent.ts) 904c62e0、[pet.ts](https://github.com/weiyu199173/KouWen/blob/d924c157f87a1013aaaf256014d25dcc9b519717/packages/xk-agent/pet.ts) f8488a2e：现 real bounded text/Search 只走独立私人127 relay，SDK仅短临时令牌。scopeRequestFixture 明确旧合成fake-only，与native text/publicSearch互斥；其maxTokens=512，不是本轮1024/off。现 [desktop.patch.yml](https://github.com/weiyu199173/KouWen/blob/d924c157f87a1013aaaf256014d25dcc9b519717/packages/xk-agent/desktop.patch.yml) 7f9491dc 保留禁FS/shell/Pwsh/MCP/历史上下文/图片offload/自动重试等。
- [public-search-admission.mjs](https://github.com/weiyu199173/KouWen/blob/d924c157f87a1013aaaf256014d25dcc9b519717/packages/xk-agent/public-search-admission.mjs) 0bfb49d 与 [desktop-scope-request.mjs](https://github.com/weiyu199173/KouWen/blob/d924c157f87a1013aaaf256014d25dcc9b519717/packages/xk-agent/desktop-scope-request.mjs) 39564121 已各自有全局 admission hooks，**直接同时挂载两套原gate不可行**：各只认可自身工具、message/tool history与stream计数。应在同一真实配置用单个共享选择状态，不启动另一产品/运行时或为每种目标写关键词分类器。
- [public_search_wire.py](https://github.com/weiyu199173/KouWen/blob/d924c157f87a1013aaaf256014d25dcc9b519717/desktop/assistant/public_search_wire.py) ffc319a4：固定重建web_search schema、同goal上下文、一次Search receipt、首模型SSE选tool、下一轮exact首轮block与实际rendered结果，SSE重新框装后去未知metadata。_wire_tool/_message/_safe_sse/_model_body 当前按名称web_search及query字段写死，不能原样透传新scope tool或以同形查询伪造scope。
- 原Node [public-search-loopback.mjs](https://github.com/weiyu199173/KouWen/blob/d924c157f87a1013aaaf256014d25dcc9b519717/packages/xk-agent/public-search-loopback.mjs) 3d7f675a 只允许确切两个127 HTTP POST路由和每worker2M/1S，redirect:error；不是OS沙箱。Python relay 真端固定官方DeepSeek域，真实Key不发SDK；无第三网络路径、Files、Models、Fetch、任意URL访问。新scope本地工具不需外部HTTP路由。
- 原scope producer实际使用原锁rc4 defineTool，固定 `request_desktop_scope({need:'observe'|'operate'})` 和 REQUEST_ACK：`已记录本轮范围核对请求。没有授予权限、读取屏幕或执行输入；等待本人明确核对。`；无真实设备/Scope/执行器、额外数据、任意provider回调。原锁SDK [scope专项](https://github.com/weiyu199173/KouWen/blob/d924c157f87a1013aaaf256014d25dcc9b519717/packages/xk-agent/desktop-scope-request.test.mjs#L44-L48) 2fbfe14 实测第二Msg tool_use_id保留实际模型ID，但对raw content仅做includes ACK，**未证明完整第二Msg tool result exact shape**。新真实wire必须从固定SDK翻译/实际隔离receiver认证精确形状，不能仅includes或猜测SDK额外前缀。

## 新模式硬合同

用户本人需要对新明确有限真实配置另行批准；显式允许**模型提出未授权范围核对请求**不等于本人确认任何风险/屏幕/输入、也不改变已有Search许可。继续同一原native小黑洞/Host/锁DSH/短时原scope身份；不改其他真实入口默认值。

每完整用户模型轮只有以下三种且工具由模型自主决定；无业务词命中、无强迫tool：
1. direct：纯文字最终答复，1 Messages、0 Search、0 scope proposal；模型正文自称已要求/已完成/已获准不算外部事实，不产生metadata或权限。
2. Search：一次已许可 web_search，最多2 Messages、1 Search，真实同轮Query/来源/引文的原guard不放宽；没有scope proposal。
3. scope：一次原 request_desktop_scope，最多2 Messages、**0 Search及0设备**，只可向当前委托的本人展示“请求核对／尚未授权”。

**三者互斥、单槽、无续跳**：同一root/rev/request/token明确绑定原grant。首Messages重建明确可用工具定义（Search仍按已有授权、scope按新显式proposal许可），不转SDK自带任意name/schema/description/system/past records。实际SDK tool list须精确符合该配置、重复/未知拒，必要时合法第二轮tools名单可依真实锁SKU形状收紧，不靠空工具作为伪授权。首SSE只有唯一受支持的tool_use或纯文字；逐block/index/stop_reason/secret跨delta与重组校验。scope arguments JSON精确一个need，enum严格；拒附坐标、目标替换、窗口名/PID、文件、图片、原因/正文、任务/权限/receiver ID、重复键及中间夹带。Search与scope同时/连续、同一tool重复、第二Messages再调用任何tool、未知/服务器侧工具、额外步骤、未核实终态均整轮拒。第二消息 exact 首轮合法blocks + **同一实际 tool_use_id** + selected tool的唯一真实结果：Search为原已核rendered结果，scope为原SDK实际成功settle的固定本机ACK，is_error=False、无额外上下文/内容。若上游实际锁版有未知形状则停，不把含ACK的任意字符串当合法成功。scope branch的_Search_body/provider应严格拒，绝不为scope使用额外网络。

**双向独立证据**：scope复用原官方SDK exact root/callId/rootCallId/token/definition及当前signal的工具准入和settle，单次数组、actual user receipt/claim、同一durable turn、唯一最终completed、完整非中断纯text、最后step/end、真实canonical ToolResult，不接受模型正文猜测。Python relay独立记录首模型真tool call ID/need与exact第二ACK、同轮完整最终消息；最终Host proposal必须将两边证据按当前 task/rev/request/turn/token/need匹配。原锁SDK已证provider tool ID继续保留；如真实内部call标识不同，须可核明确对应关系才接，不能根据need相同猜。relay scope selected而SDK缺proposal/need不符/终态不完整，不得降级报纯文字成功；反之无真scope call或仅文字ACK也不得输出scopeRequest。旧Search来源receipt完整规则保留。所有原 progress只公开durable事件，不增假百分比、推理、raw tool args或额外外发。

原Host仍**native text-only、ScopeAccess无、Platform无、执行器无、屏/麦数据不外发**；最多输出原同root/rev/turn的 `dshScopeRequest {taskId,revision,turn,need,status:'requested_not_authorized'}` metadata（A按原UI口径使用）。不得自动建立Attempt、调用PetPreview prepare/start、风险卡确认、grant/私页challenge、可消费Scope/设备凭证或以tool_result冒称人类授权。任何真实看屏或电脑操作是后续另一条已真实本人授权、独立实际owner/新鲜帧等安全门，不能由这次模型局部请求直接兑换。

## 独立最小验收矩阵（待冻结）

- 三个合法配置场（工具可用状态明确）：直接答/规划无工具、实际官方SDK选择Search、实际官方注册scope工具一次。私有合成or mock transport（若没有SDK须诚实承认只验证wire/prepare）；逐个统计1M0S、2M1S、2M0S，scope固定ACK、确切同任务请求未授权状态；无Files/Models/Fetch/设备/输入/parent risk/真实API。普通真实入口仍无proposal opt-in。
- 首SSE两个工具、重复scope、未知、额外/重复need、假工具定义、错误call ID/旧grant、ACK自称/拼接/错误（或者scope selected但SDK无结论）、错step/terminal、第二工具/第三Msg、scope路径试Search、Search路径试scope，均不能发布成功proposal或额外请求。
- 总量：单完整用户轮2M/1S，原批次最多3已接受完整用户轮、6M/3S。scope只是占现有模型/工具槽，不新增请求额度；新增root或改口、Stop、旧工具在途、超时/未知发送不退费额度、不盲重试。真实scope route也继承原精确current/close cap原子门及未知worker group阻后续spawn/admit。旧模型/工具已撤回而迟到的scope不能给继任者权限。用户本人未确认新模式，不能在本机开真实Key或换既有首验。
- 原气泡/详情仍同一任务；历史请求不得活成当前授权/死后自动重播，最多3固定泡保留，X仅关闭提示且0新命令。模型给出“请授权”即使任意普通文本也不是实际proposal。新mode不把原合成source或已验原Search试件称为真人验证。

本档不是新功能交付或真实模型验收；云若现不可用，不强制重装原依赖或连接用户机。新源码/真实锁SDK可行性和独立定向结果后续分别标明。
