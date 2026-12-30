# C3 · 目标型持续委托与改口（独立源码原型）

基线：C2 修复候选远端 `f797e840b7f07d6a58475b3cac8927742ed0b1c4`，本机等价树 `b20254d7a12d911ea11054f141d6c51772f2845b`；C2最终软件324/324、VIS352/352、原生55/55，真人仍待复验。此C3独立分支不改变C2当前安装候选或main，不启用真实操作、无需此时改变本机用户授权。

## 用户明确的产品目标

一次完整自然指令就是一项持续委托；一个目标可以包含大量操作、观察、等待和计划局部修订。负责人举例整局游戏、网页论文整理至文档、跨计算器/表格等当前可见应用。真实有授权的控制会话从开麦到关麦；键盘主动发送另有独立入口。相同范围不在每次动作重复询问，系统许可、选屏、映射、真实效果、Stop和撤权始终保留。不能将“动作ACK”“前次结果未知”“模型回合结束”“4个动作预算”定义成整个任务结束。

## 实现目标与不变边界

1. 保留叩问唯一 Host/首脑、原native TaskID/Brain、A/C/D初次判路，仅在当前用户范围内依据明确目标续接。同目标的规划片段、单个物理动作、逻辑任务状态分别记录。
2. 同一原任务每片有界动作/时间/上下文预算。有效控制会话、原真实输入已结算、独立效果验证以及最新可信画面是续片条件，不是重复授权；片段预算用尽而目标未完成，暂停或续片而不是声称完成。全任务硬时限/用户Stop/撤权不续片。
3. 目标结束由用户给定的目标及真实终态核验。长任务保留最小目标、已核实进度、源/文档位置等必要信息。既有动作账本须有界，但不能丢未决输入、重复动作识别或历史不可变证据；同一目标不重复发送不必要内容。
4. 动作效果不明时，同一原Seed持有一个有界的新鲜观察机会；仍未知即暂停物理输入和保留逻辑任务，不重放。不同用户新指令基于实际原生空闲，原任务结果未知≠权限失效。改口走原 `active_c_handoff`/`direct_c_handoff` 的 TaskID+revision、真实旧任务冻结/释放、独立核对、真正新画面，绝不并行两套首脑、伪造旧成功或复用过时动作。
5. 持续视觉需要等待/重观察路径（不是每次画面变化都行动）。对于实时动态任务，必须测帧龄、模型RTT及实际反馈速度，不能以合成测试宣称能打完整一局游戏。C3新增真实可用范围只在之后统一更新一次明确审阅，不隐式继承C2“最多4动作/不改口”的范围。

## 验收记录

- 软件：同一真实原Session/Brain在合成设备/模型中完成至少12个已独立核验的动作，跨3个以上4动作片段，首次判路1；任务和用户目标不变，预算续接不当成完成。无已核验效果不可续片，晚旧ACK不得影响当前动作；Stop/撤权/旧输入不确定等反例必须保持安全。硬预算暂停而不假报成功。原有A/C1/C2软件/真人边界不因C3原型被升级。
- 后续真实：同一个自然语音目标从网页读取/滚动/切换应用到文档整理，清楚记得读写位置，用户进行中改口，按最终文档真实内容验证；每步和目标状态分别记录，单步成功不弹气泡。持续任务多步、并发A、长时间、Stop及权限撤销全部真实验收后才主控审核合入main。

## 06:54 源码原型里程碑（尚未启用）

独立原始运行时软件5/5通过。单个合成真实用户目标进入一个原TaskID、一个原Brain：13个独立验证的物理命令/ACK/效果，首次模型首决策一次、12次续流、13次效果核验，跨四个规划片段（四、八、十二处真实已核验边界续片）；旧已解决账本11项压缩成不可变ACK墓碑、保留两项完整当前证据。原全局C2配置仍4，普通C2无内部显式实验对象仍保持旧限制。有限16动作试验预算耗尽，原任务真实状态为queued/未完成，绝不发第17个输入；旧完全一致ACK不改新任务，冲突旧ACK冻结；第二片实际Stop后无第6个输入。此16仅源代码试验上限，不是生产任务完成标准。此能力只接受进程内显式原型对象，没有任何生产启动器、UI、IPC、env或持续授权路径。没有本机真实操作、真实语音、游戏或实际论文整理验收，原型不安装、不合入main。

仍需产品接线：统一目标层持久暂停/恢复、同任务改口的原handoff（旧指令确切释放与新鲜画面）、等待/非输入观察、受控资源和真实权限持续性。用户示意图已经单独交付供方向确认。本分支保留未启用原型及相应源码测试，待C2真人复验和明确C3范围后再进入真实开发候选。

## 06:59 负责人取消C2受限试验，转向目标任务产品主线

06:54 用户明确关闭叩问并要求不再推进与目标冲突的C2受限试验；旧C2独立分支和实际安装候选完整保留历史，当前工作切换本C3独立分支（以最新main的已验收基础+C2必要真实原生/会话修复为基础）。不再要求用户反复测试C2。C3必须逐步打通完整目标架构及原来的真实目标验收，再陪同真人，不冒认。现阶段源代码建立不同的 `voice-keyboard-goal-c3` 私有选择和 canonical schema8，明确开麦至关麦有效、同任务新建/继续/改口、旧scope拒绝继承，实际首批原生可用动作仍是已验证的安全基础能力，后续扩宽实际native capability，不把此称为全部27项电脑能力（VIS27项是动效/状态）。资源预算当前默认1024个动作、7200秒，属于一次运行上界/暂停边界，不是任务完成标准；允许之后按明确配置扩大，绝不逐动作确认。当前C3仅源代码中未安装/未启用，原生review字段仍 `c2_focus:true` 表示同一实际焦点能力，并由新的scope revision与C3 private selection绑定。旧schema5/6/7字节语义不变；范围/引导26/26软件回归通过。VIS精确 `computer_goal_paused` 为保留原目标的详情状态、无虚假完成或多余气泡，专项19/19。原引擎同目标与原handoff接入仍由分离源码补丁推进。

07:00 原首脑选择C3/new源代码里程碑：私有launch明确匹配 schema8预算 `c3_max_actions` / `c3_max_seconds`，经独立 trusted launch args 转为已选原Owner进程私有环境，不经提供方Key或用户文本/renderer，不改变C2。C3真正配置的原Brain目标续片按当前有效scope和预算、逐动作实证继续，超过早期 dormant16不终止。实际原Session合成17步/单首决策、20步已审阅预算下完成；另一8动作预算用尽真实原task queued且v2 `goal_paused`（任务仍未完成）；严格字段预算及旧C2不继承反例，3/3通过。此源代码仅C/new首发里程碑，C3/t1同任务真实handoff、paused Stop和Host实际联调仍在实现，未安装、未运行、不宣称完整。

07:02 C3 Host目标事务软件里程碑：actual Host/原consent、synthetic PCM VAD/ListeningFinal、精确v2 owner IPC fixture 7/7。新C3审阅不能继承C2；原TaskID+rev1精确t1 continue/revise，原目标上下文来自实际严格claimed goal而非任意旧文字，续任务不把改口当全新TaskID。保留已一次认领的真实开麦activation/原语段身份来处理owner真实handoff后的重观察（不用重复ASR/claim），关麦仅精确撤销当前语音候选与保留指令，独立键盘和已接纳A不误停。goal_paused真实保留原逻辑任务，旧异步回执不串新revision；技术未投递不报权限错误。当前仅Host模拟原真实owner回执软件验收；实际引擎t1真实native release/ACK/新画面/续任务接线仍在实现，不安装。一个物理C同时执行，独立新C队列与多个逻辑目标registry后续完善，绝不把无关新指令误认作旧任务改口。

## 07:09–07:12 双层循环与真实未达成语义

负责人进一步纠正：**外层开麦控制会话一直存续，内层当前目标真正完成后只是一次反馈，返回持续监听接纳下一目标。** 例如当前显示网页、应用栏隐藏，目标“打开计算器算12×8”应由模型依据实际画面自行决定如何展开应用栏、找应用、点击、检查是否打开、输入与核对96；并非预设脚本。若用户中途换成找百度论文并整理文档，是不同新目标及新TaskID，同一个控制会话中安全冻结/释放旧物理动作后新观察新执行；同目标改口才更新原TaskID修订。无关独立新目标可排队，不能伪装成旧目标修订。完成单个目标不会关麦或撤权。已交付双层循环修订示意图。

07:12 明确单步三态：预期实际效果已证实、已结算且真实证据确定预期效果未达成、效果/输入仍未知。目标“翻到页面最下面”下模型根据实际画面与滚动位置自主逐步规划、核验、再规划；未到底继续，不误将一次滚轮ACK或失败当任务终止。实际无效果且证据清楚可改变下一策略；不自动重发旧动作或伪装成功。未知需新鲜观察，仍未知保留任务并暂停物理输入。真正到底由整体目标证据决定。

## 07:12 原同任务和整个目标证据软件里程碑

源代码实际原owner精确暂停继续/Stop以及 active revise 原handoff：8个已核验动作后真实queued目标，明确continue在同一native TaskID rev2新画面续接，错误nonce无效，原精确Stop置queued→done/stopped；active语音改口旧动作1次、新revision1次，原native release/reobserve/resume真实合成链路，旧待续动作不重放。C3同一原独立核验请求增加明确whole-goal选择和同一动作/TaskID/revision/真实frame的GoalCompletionWitness，原全任务概率高不能代替目标证据；整包C3源代码相关合成37/37（含活跃改口1、暂停继续/停止、17步目标、generic高分但goal未知不报完成、开麦Host夹具与源/目标位置14项协议）。独立 `c3_goal_progress` 只存当前严格绑定的短观察进度，不是授权或执行证据；无实际新帧/旧回执/过期控制不接纳，待接真实C3自主action/observe/wait/goal_check JSON循环。下一步实现新目标replace/queue真实旧release与新TaskID、C3已结算无预期效果的独立类型、完整native动作扩展。仍无实际设备运行或真人验收，不合入main。

D专业执行独立审计：保留实际官方RC1完整Session而非重造Brain。A/C仅用叩问自己的ASR/DeepSeek，不启动或查询DSH；D仅在精确目标签收后lazy建立受审官方配对、实际校验workspace资源/接收端/模型/preset，原Session CAS/new/continue/revise/observe/Stop；metadata-only配置不执行，独立签名D-only bridge不接ASR/first/用户叩问key。D source-only适配另行推进，后续D-enabled明确独立scope，不因D配置/故障影响A/C，旧不可认证已启动实例不强制退出或偷接私有资料。

07:20 负责人再次简化C3：单次动作是否达到预期的独立模型判定不应是循环关卡。只要整个目标尚未真正完成，首脑继续依据当前真实画面自主规划；原生ACK、全部按键释放及实际新画面是物理输入与事实边界，不是语义成功。**仅选定C3** 将取消逐步独立语义核验往返，改为实际结算/观察状态→模型下一步 action/observe/wait/goal_check；目标完成只由明确整体目标核验，必要时新鲜观察。旧C1/C2及未接真实新scope的通用路径保持历史语义。07:12三态模型仅作为说明问题的历史设计，本轮以07:20最终明确方向为准，不再给每个动作单加模型判定。实际输入本身未知时保持观察、等待真实结算，不发新物理动作；目标/控制会话不自动结束。已交付最终双层循环图。

07:17 C3原生独立pointer profile源码（`action_profile:'c3-goal-v1'` 与旧 `c2_focus:true` 互斥，schema8 canonical明确绑定，旧scope不能继承）已编译core22/22、Linux helper4/4；实际原native新profile可通过已选画面指针移动、左/右/中/双击、非空有界拖动、最多四个原生滚轮刻度XY。原生实际投递回执含真实checked指针/按钮/轮滚计数和释放证据，非成功或整体目标证据。原合成C3原scheduler 5种连续指针及旧C1/C2 54/54，当前目标核验/新scope Host&guide&native-control44/44。新源尚未安装/构建release，不宣称实际屏幕可操作；文档结构focus/换行、圈选、不同目标真实handoff仍继续开发。

## 07:24 用户要求最终调整后才再测试，既有里程碑不可覆盖

负责人确认继续按07:20目标循环调整，不再使用C2受限试验；原已验收main保持不变，C2/其他历史候选均独立保留。本C3分支源码未安装，完整软件/实际真人验证前不替换成功版本，不将合成测试冒充真实操作。

C3新目标关系的原v2 wire+Host软件阶段：23/23 exact wire parser/旧协议隔离；新目标候选在旧活动目标t1旁可见，模型可选replace（不同目标新TaskID）或queue（同控制会话排队），保留完整实名认证终稿、原语音generation/独立new TaskID rev1/独立等待deadline，旧目标释放与新鲜重观察得到原native严格确证前不投递新物理动作。Host精确替换/排队、迟到/伪forge、麦克风代次撤销、排队Stop不误停旧任务、旧实际terminal必须先到达等新增15/15+旧Host55/55通过，完成反馈后仍有原麦克风控制会话。真实native `resume_new` two phase与原runtime retained slot尚在开发，Host/协议成功不是实际新目标执行通过。无用户输入或安装。

07:27 负责人确认下一次真人验收为未知真实持续目标，不预告具体内容、不使用事先编写的URL、坐标、测试话术或固定动作顺序；在此之前只准备通用真实链路，取消小里程碑真人复验。此前已验收main与历史C1/C2独立保留，不擅自合入main。

D-only完整官方RC1源代码候选：沿ec71136必要工作区资源适配及真实官方Session模块；exclusive D-only模式严格独立签名ready `kouwen-native-owner-d-only-v1`，元数据setup无digest时不可执行；已审review SHA256匹配当前实际workflow/preset/workspace/receiver后才可派发goal-only原完整Session。该模式不启用官方ASR/旧first/旧单任务固定通道，不复制叩问API key，不为A/C启动或查询DSH。Node27通过、1既有环境相关跳过；6组真实 pinned RC1 SDK 夹具均通过（非真实用户模型/DSH实例），完整Session新建、续接、改口、作用域、精确Stop与未知不重发。当前仅独立bridge源码，C3 Host lazy D与单独D-enabled review及真机仍未完成，不安装。

07:38 按负责人最终指示完成选定C3机械观察闭环源码：每个真实原生输入只等待原ACK、释放侧证与更新实际画面；模型下一轮直接根据完整当前目标、实际当前画面及短抽象进度决定action/observe/wait/goal_check。原17步合成原Brain/owner链路首决策1、后续17、整体目标独立核验1、17次原生输入ACK与结算，独立逐步语义效果核验0；5种指针动作、只读观察/等待均回归。目标完成的准确简短反馈只允许最终明确goal_check提出并在真实新画面上独立核对，未完成或不明确时继续规划，非成功时不出具结果。最后物理额度耗尽仍允许最多3个只读观察/整体核验，不授权第N+1个输入；未实际完成则保留进度暂停。原C1/C2保持各自语义，旧main不修改。选定C3独立新TaskID queue/replace原两阶段native+原scheduler源代码已入本候选，多项合成新目标控制回归，非真实桌面。仍待完整文档原生能力、已结算异常恢复、真实D-only官方适配、整体软件回归及独立安装候选，先不启动、不要求用户预告其下次持续任务。

07:42 C3文档正向原生证据与轻量输入源：仅真实AT-SPI multiline DOCUMENT_TEXT经所选屏幕原生焦点/点击/当前目标映射与原input lease检查，允许同一实际文档短文本和一次普通换行，不将所有回车视为导航或发送，不支持假文档焦点。隔离原Brain合成click→type→Return→type共4次实际原生协议ACK/结算、独立整体目标核验1、逐动作语义核验0，换焦点token负例不发送。doc+pointer+handoff+已有C2焦点+新已结算失败native core回归24/24，Linux adapter和engine失败桥接继续，未构建release。D-only Python adapter已合入源码：严格原签名ready、当前工作区/接收端/模型/preset描述哈希验证、仅精确实际D申领启动一个原实体；独立新回归9/9，旧Host/D路径57/57，尚未接入实际C3+D授权/Host冷启动解耦；不能声称已接通真实DSH。合成测试不启动实际DSH或用户麦克风。

07:46 明确真实已结算的失败输入接入选定C3：原ACK仍为false，只有固定类型的原生checked failure、同钟实际释放及之后真实新画面三者完整才归入可观察状态；不合成成功、不重复失败动作、不重启目标。未知/冲突/缺少释放确证仍禁止再发物理输入。独立原调度器失败源11项合成通过（含继承夹具），agent旧C1/C2+新C3相关59/59；最新完整真实pin 9c899c04无人值守源配方可重放，canonical prepared Freefall与原增量stage文件逐一相同。整体目标不明确后持续只读观察及重新规划新物理动作的独立用例6/6通过。C3授权向导现在明确“每步输入释放与新画面”不是逐动作语义核验。界面整体核验反馈只读、无逐动作气泡；JS50/50。原Host改口夹具曾并行高负载超时，单独复跑同一用例通过；先前合并回归100/101（仅未在PATH的Node签名测试失败，已找到官方Node24补跑）。大范围旧引擎发现测试583项中历史Mini/打包/未链接原始上游等环境错误以及2个历史逐动作断言；旧逐动作断言已按本阶段新语义重做并验证，待最后统一回归，不宣称全库已通过。本阶段原态main保持不变；候选仍不启动。

07:48 完整原生clean pin配方已从原始9c899c04通过；15个关键生成Rust/Cargo文件与独立测试stage逐字节一致。累计原native core 27/27通过（含X11圈选3、已结算失败3、文档4、新TaskID handoff6、C3 pointer5、旧C2 focus6）。独立仅展示圈选adapter原生源码已准备：单独exact circle、选定屏幕内、有界半径、XShape空输入形状并真实map/query、限时清理、不提交物理鼠标键盘、不借用任何通用绘图或应用启动。Linux adapter实际编译及engine display-only计划/回执/新画面通路仍在开发，不宣称实际X11圈选可用，不启动应用。完整Python canonical wheel独立构建通过（仍是未包含后续圈选/D路的源码快照），旧安装未改变。

07:51 C3 display-only 圈选原完整调度器首次源码回归4/4：独立圈选目标首决策1、后续1、整体独立核验1、实际合成 mapped receipt/settled display1、物理inputIntent/ackTrue/逐步独立效果均0；click→circle→click连续目标物理2+展示1，不借用物理输入额度。错误收据、越界、label、通用draw不发新物理动作。原native完整core27/27与下层Linux软件11/11已通过，实际完整recipe独立release正在编译，旧二进制不修改。原生圈选实际可见仍待真机验证；初始TTL短，另做展示时长与核验适配，不能将映射回执冒充用户已看见。新完整Python prepare已通过；旧C3无圈选的独立wheel安装运行在Python -I，实际123项合成回归仅6项旧进度fixture漏新settled-native-result字段，精确补齐后进度所有15项通过，待最后新的全套安装回归。

07:54 当前完整圈选canonical Python及C3目标/观察/异常/文档相关合并回归64/64；原生展示2.5s可能在真实模型后续判断前消失，已将窄边框、空输入Shape的临时圈选唯一固定显示时长调整为10s，原Stop、撤权、handoff、选屏变化及TTL自动清除完全不变。原生、engine exact receipt、反例同步，旧2.5s回执不可当作新正证，定向24/24软件通过。待新的独立release构建与最后安装回归。之前版本/历史提交/候选均保留。

## 08:04–08:07 首次真人持续目标盲测与修复分支

固定C3-only候选 `fd09dce9f26523e6e14e2124d6135759b85f3af5`。真实用户自主选择目标（未提前公开、不记录任务正文、原始音频或画面）。匿名本机退出报告：ASR提交2次、HTTP200皆2、有效1、另1空文本/JSON不接纳；有效ASR 1593.319ms；ASR封段到判路3137.085ms、语音观察到C接纳4679.863ms。真实C首轮判路接纳1、物理点击1、原生ACK true1、实际新图结算1（意图到ACK433.218ms）；后续模型完整SSE1、后续提案拒绝计数c2LineRejected=1、providerOther=1，整体目标核验请求0、完整目标未证实、paused1、stopped1。独立键盘A接纳并发布1，耗时2210.669ms。用户报告界面“电脑输入释放未核实，不能重新开启”。旧版本此拒绝计数合并了格式与进度上下文判断，不能从无正文汇总确定模型具体返回文本，不能认定输入释放故障的最终因果。匿名本地资源监测正常结束（该测试退出码0，不代表目标完成）。

修复普通选定C3后续规划：首脑的原Drive单行与C3 JSON严格包络两种表达只允许一个精确已有安全原语，严格完整SSE及原目标/画面/作用域/真实焦点/原生gate全部不变；任意多行动作、工具调用、无效或过时方案只消耗一次只读恢复，等待原owner实际新画面并提醒模型重新规划，最多3个连续不能接纳的尝试后保留目标暂停，不盲发旧点击。若旧模型帧在等待中失效，只允许在同目标、真实已结算、仍现行授权且新的所选画面存在时重新观察，不迁就旧坐标。错误类别分别匿名记录c3PlanRecovery与c3PlainActionAccepted。针对真实原调度器合成回归：单精确旧行接受、错误多行后观察再规划、连续4个无效只发最初1个输入、新画面变旧后重新观察；旧C1/C2保持不变。

输入释放：不跳过实际原生释放边界；已实际回收同一个owner子进程后才允许读取原私有管道已缓存的精确终态Stopped事件，否则仍禁止未知输入重启；额外记录poll EOF/协议错误、scope/evidence lost、真实回收/Stop/未知分类。未声称这已确定实际 native 异常根因。合成回归54/54（新恢复、严格管道终态、原Host语音与C3测试）；陈旧模型画面独立回归1/1。原固定盲测版本与此前main不变，本次新分支只修通用能力，不预置用户测试任务。

08:17 新的恢复验收候选独立安装：固定开发源码 GitHub `50fbf9b51cbebcd12ffa9d05214098b669b51c03`（本地等树 `7a2a8a44a3aa0266025b2c3eb92ca520896d0d0e`），原生release未改变 SHA256 `32f7ba530271cad2aeaf97c7f09d6cadafdad39ba158a400a46497b4af652f97`；从全量固定pin配方独立构建并安装wheel SHA256 `4a913820ad0d908d90cf93e04385a2088b9d9392c93cd41418e3192a75193250`。实际安装 Python -I 原调度器、C1/C2、C3、新通用恢复及原生私有协议相关回归170/170通过，Host及原权限/语音相关合成54/54，陈旧画面恢复独立1/1。旧C3初次真人失败候选单独保留；用户真实测试尚需复验，不将合成测试冒充完成。下一轮用户仍可下达任意自然持续目标，若仍出现release_unknown，匿名新分类可识别真实原因；不能把未收到的原生Stop回执伪造为成功。

## 08:18–08:21 第二次真人测试：确认首轮仍错误依赖静态内容

恢复候选 `50fbf9b51cbebcd12ffa9d05214098b669b51c03`。本次匿名报告 exit=0；ASR4次尝试（3次HTTP200，有效2、空文本1，1次用户退出期间撤回），A语音回复实际发布1，C首决策响应严格结束；`firstVisualC2TargetBound=1`、`firstVisualRejected=1`、`firstVisualContentChanged=1`，实际物理输入次数0，后续计划/核验未开始。原生owner本次干净退出（ownerReleaseClean=1），用户报告翻页未执行。该证据明确指出不是命令格式/ASR或未授权，而是首次动作仍复用C2冻结ROI像素一致性门；此前恢复仅覆盖后续提案，未修首轮。该缺陷与用户已明确的运动画面、持续观察定位冲突。

修复仅选定C3：完成操作前的可信事实边界为同一真实选定显示器/签名、epoch、映射、原始实际帧及连续最新真实帧、原生作用域、时效、坐标所处区域及最终输入gate；画面像素内容变化本身不再自动否定一个已精确约束的原生指针/滚轮/描画计划。已发送物理动作仍要求实际结算和新观察；短文本/Return仍须当前实际安全焦点。模型原始观察允许实时内容变化，但未精确绑定实际strict命令前不能获得输入。旧C1/C2静态ROI规则完全保留，变更屏幕、映射、签名、scope、失效帧、缺失中间真实证据仍阻止执行。新合成真实原调度器测试：首次滚动期间全画面变化、后续滚动及点击期间变化仍按同一目标执行，最后一次整体目标核验；映射/签名/能力丢失负例，未绑定命令无原生输入。定向14/14，新增观察入口及C3真实原调度器相关44/44；未真人复验，不宣称产品全通。原候选保留，仅独立恢复分支迭代。

08:28 动态同屏修复独立安装候选：GitHub `55ab761705a20952421ab82ab0cabfedd9881de5`（等树本地 `f92e8eb62a01380c2ca1d4499d17eafa85a0a470`），固定上游全量配方 wheel SHA256 `c96785d762c8eb2b39f68a2b75a2c2283ba742c790c3aa9a623bbca2ac3892b8`，原native SHA256 `32f7ba530271cad2aeaf97c7f09d6cadafdad39ba158a400a46497b4af652f97` 不变。隔离实际安装Python -I 测试199/199（包含旧C1/C2、C3动态场景首轮和连续操作、真实映射错误负例、焦点、后续拒绝恢复与释放回执）；此为软件测试，不能替代用户真人验收。旧main、前两次独立候选均原样保留。等待用户明确继续测试。

## 08:29–08:31 第三次真人复验：动态滚动贯通、发现跨语言原生协议版本遗漏

固定动态候选 `55ab761705a20952421ab82ab0cabfedd9881de5`。用户反馈连续翻页后麦克风退出。实际匿名报告 exit=0：ASR尝试4、HTTP200 4、有效2、空文本2；首语音成功判路C并接纳原电脑任务，真实物理scroll intent 3、ACK true 3、已结算真实新观察3，首轮及两次后续模型提案均严格完成（后两次实际为原生单行格式、精确允许），不再有静态图像误拒；ACK→下一输入观测2个样本1470.160/1606.589ms。第四次模型规划随owner退出取消，整体目标没有被虚假标记成功。第二次已有效ASR接纳的用户输入在Host等待实际reserve时owner pipe EOF，`firstReplySendError=1`，`ownerPollEOF=1`，owner实际干净释放=1，用户未作mute/revoke，语音被withdrawn；退出并非麦克风硬件或系统授权主动撤回。

确认原生编译配方中的共同Rust `first_wire.rs` 仍旧版 typed `deny_unknown_fields`：活跃C3第二次新目标 `DirectGrant.c3_new_goal` 及新任务retained/reobserve字段不存在，Python已发送而Rust拒绝；实际 `app_wire.spawn_reader` 遇不符格式会原子Stop原owner，因此导致麦克风跟随退出。此前首次目标暂停/整体核验反馈也有旧Rust FirstReply字段/枚举遗漏风险。这是实测故障与实际源码匹配的明确协议不兼容，不是模型计算能力。用实际系统Python编码器（全合成数据）重新生成17项C3严格正面wire样本，准备Rust原native reader/writer+BrainEvent回归及Python/共享fixture长期一致性检查；保留v1/C1/C2严格字段、原有对错误或不可信控制的原子Stop拒绝。绝不把未知字段一概放行。独立新native仍在制作，无真人已验收声明。

08:39 除跨语言修复外，负责人要求添加麦克风全局快捷键；初选Command+Shift+K因冲突撤销，随后Command+Shift+Space经核对实际GNOME设置已被切换到上一个输入法占用，负责人最终明确选择 **Command + Shift + M**（X11 Linux 上 Super/Command+Shift+M，现有GNOME配置未发现占用）。只处理该单一组合，长按消抖，快捷键与实际浮球麦克风同一开/关状态及授权流程，不偷偷采集、不开新监听链；已有组合冲突明确提示，不抢占，不注册旧K或Space及任何其它组合；退出释放组合。正在独立开发，未实际读用户键盘。

08:43 用户明确语音控制语义：自然短语「停」「等一下」「暂停」仅是当前C3目标暂停，保留同一TaskID、目标与进度；真实输入停止并确认释放、保持整次麦克风控制会话，用户说「继续」则刷新画面恢复原目标。只有用户明确「结束任务」或点击目标Stop才终止明确任务，关麦/撤权仍各自独立。此前精确任务Stop软件已验证，语音暂停/继续未真人证明，正在独立实现，不能误把停止当暂停。

跨语言修复：Rust共同协议已对齐完整C3 v2 DirectGrant/DirectAccept/retained/reobserve/目标状态/goal_feedback字段，继续严格reject未知字段与非法旧v1、无真实执行证据不出具结果；17项共享Python生产编解码器实际生成纯合成样本，Python重生成断言一致、原Rust协议20/20，实际原App read_control/BrainEvent/write_event及真实UnixStream读管道2/2，明确active reserve/accept不设置Stop，只有显式Stop才退出；旧App pipe/EOF/Stop 4/4。真实native C3新增声明 `kouwen.c3.first-wire.v2`；选定C3 Python在缺此能力时不得发送模型请求或物理输入（旧C1/C2不要求），两项缺cap负例均通过。新隔离Python wheel SHA256 `7477a519b60c2da7af3ef4e596ff29a6143e9f17a36f9beba3fb136b5f2f12a1`，实际安装回归201/201通过。原native最终release编译进行中，未启动应用。快捷键最终Command+Shift+M实现独立进行中。

08:46 原生协议修复独立release已完整编译并安装到新的回滚候选；固定源码 GitHub `5560401dfd168932d8d763c0b041825a43f9c2d8`（本地等树 `313f3b3fc5b031f50e0b29fee47a4796feac4524`），native SHA256 `52b95e2c41c11fb11b1a83955155894f7cd29ce2c19ff0f6706de1b44d51bae2` 与已安装Python wheel `7477a519b60c2da7af3ef4e596ff29a6143e9f17a36f9beba3fb136b5f2f12a1` 精确匹配。原语音会话中途新接续字段已由真实 Rust App管道测试证明不再发出Stop。在用户新增「停/等一下=暂停、继续=同目标恢复、关麦才结束整会话」之后，此版本只作为回滚/协议对齐候选保留，尚不支持新的pause操作，不混用后续pause协议。快捷键最终仅Command+Shift+M，独立测试中。

- Pause-capable C3 candidate: actual installed Python wheel SHA256 `b97a1a5fe30314182f1e7e73a17674a56e19da45cade0b689eee08cdd5c9f33c`, actual native X11 binary SHA256 `37f96db3dfdf918d5059a47f5ee19f7d29a9217665a61d3b8d1dac9805753191`. Separate candidate, not merged; installed engine 204/204, Host 55/55 (including two rerun with required fixture path), native 6/6 targeted. Mic shortcut Super+Shift+M and pause/continue keep original voice goal and activation; actual human acceptance pending.
- Deployment correction: the guide's `Installed.owner_sha` expects a single bare 64-hex digest, not a sha256sum manifest with a filename. A filename inadvertently included at staging caused display metadata detection to fail; corrected the candidate's checksum file and invoked the same real `detect_environment(Installed(...))` before asking for retry. System/native/display checks passed; DSH and microphone remain optional/unopened as intended. Every subsequent candidate must run the real guide preflight, including verified owner digest and display metadata, before announcing readiness. Never suppress a failed check.

- 09:03 real C3 candidate report (user-confirmed continuous scrolling and two attempts to say pause, then a distinct webpage request did not execute as intended): 48 native input intents (44 positive, 4 negative ACK), 13 scroll and 34 click intents, 47 mechanically settled observations, 5 scheduled C goals, 4 handoff records, zero whole-goal verified, one unknown. No verified pause receipt recorded; one user-origin microphone enable and one mute, no missing-slot mute or owner EOF. 15 ASR HTTP 200, 8 accepted, 7 empty responses; sealed-to-accepted P50 1471ms/P95 1897ms, endpoint P50 585ms/P95 811ms. Native intent-to-ACK P50 40ms, ACK-to-next-intent P50 1421ms. These are aggregate timings, not per-utterance attribution or evidence that a new webpage opened.
- Source review found two deterministic blockers in the exact tested code: C3 long-goal pause used `c2_quiescence.ledger_issue` with an obsolete C2-length bound; `c3_new_goal.observe_new_goal` rejected already paused unfinished prior even when a new goal was explicitly requested. Both should be repaired without claiming prior goal completion or weakening original native ACK, held and fresh-frame checks. User asked to test actual new independent goal while paused, not resume the old goal first. No raw audio, screenshots, task text or credentials stored in this record.

- 09:09 user clarified a distinction that the paused-new replacement candidate does not yet satisfy: explicitly abandoning/changing the old goal should immediately supersede it; an intervening independent goal can be a temporary interruption instead. Example: pause continuous scrolling, handle a separate user-requested task, then explicit "continue" resumes the original goal/progress. The session stays open; no automatic resumption, no simultaneous physical input owners. A resumed archived goal requires exact task identity and revision, settled prior input, fresh selected-display observation, and current voice scope. Closing mic retires the voice session and any suspended goals of that generation, not unrelated work. Current replacement candidate is retained as a test checkpoint only; no claim of multi-goal suspend/resume acceptance.
- Safe parked replacement candidate checkpoint `f51239d`: wheel SHA256 `02c560d5c435acacb4cf63ac6d80df7dacb3cfeba40a7d55a8e453c077272a35`, unchanged verified pause native artifact. Installed 208/208 engine, 55/55 Host, actual required guide detection passed. Not launched because user clarified temporary interruption preservation. Keep this independent candidate for rollback only.
- Suspended goal protocol: typed `transition=suspend`, exact retained-final token for parked logical goal; new private v2 `c3_resume_suspended` mutually exclusive with new/reobserve flags, voice-source only, exact old t1 TaskID/nativeID/revision+1, selected-display scope/signature, only A and C:continue. Eleven fixtures generated using actual Python encoders, seven Python schema/old parity tests passed. Real native capability `kouwen.c3.suspend.v2` negotiated separately; no native physical primitive changes. Engine/Host stack lifecycle tests and actual device acceptance still pending.
- Temporary-interruption candidate source `cdac461`, installed wheel SHA256 `86e1164e0a67b5b194182f088012458c3616d9e83d098b3d9bf0fe9f58207592`, native X11 SHA256 `78e3a14b2f550316c3c936e2e655f40f7c4075f99e9d5773d9a660ddeeea9c74`. C3 exact scoped stack (16 maximum, no automatic eviction), current foreground only while executing. Same voice activation, explicit suspend/new distinct task, top restoration only after genuine current task release and explicit continue, exact old TaskID and native ID with revision+1, fresh observation and retained bounded progress; closing microphone sends original exact Stop for each suspended voice goal. Old independent keyboard work remains unaffected. Explicit later queue while already parked is not yet retained across a later resumed revision; do not pretend that path is implemented. Voice-session stacked continuation is the reviewed scope, not independently initiated keyboard-stack parity.
- Software evidence: 216 distinct associated installed-engine tests passed across initial regression and final rerun after isolating one new permit accessor from the legacy non-C3 scheduler; 60 Host tests including five new actual sealed-voice synthetic stack cases passed; 24 Rust protocol and 7 real native pipeline/capability integration tests passed. Actual guide preflight passed (native/display/system), app launched 09:24 for user's spontaneous acceptance; no user audio/capture/task replay or auto-opening microphone. Real acceptance remains pending; main unchanged.

- 09:28 real device report: user confirmed continuous scrolling but delayed pause/changed direction, no execution of a cross-app message task and later new tasks blocked even after reopening mic, excessive progress bubbles. Anonymous report: 19 native input intents all scroll, all 19 positive ACK, 18 settled observations, 4 C scheduled, 5 deferred, 4 native handoff, 0 whole-goal verified, 0 verified local pause; 2 mic open/close both accepted; 12 ASR HTTP 200, 11 accepted, 13 incomplete short/other acoustic candidates across activations. First-route queue P95 6609ms, voice seal-to-route P95 9604ms. No raw user task text, screen, audio or credentials retained. These are not proof of successful multi-app operation.
- Deterministic source defect: old active revise/replace entered native handoff freeze; cancellation closed handoff but left a persistent terminal gate, blocking independent C across new voice activation. Repair uses genuine cooperative park/settled observation and exact deferred cancellation, not removing actual permissions or pretending lost ACK succeeded. New strict v2 voice-generation binding ensures old state never becomes authority for later mic. Speech onset only creates a temporary veto on further physical posts, not a guessed task command. Existing utterance final still required for semantic pause; very short energy-gated C3 utterance threshold is 3 frames instead of 4, old other lanes untouched. Routine C bubble traffic suppressed; A/D and truthful detail remain.
- User requested a recoverable stage checkpoint after this repair. Preserve all prior accepted A and continuous-scroll real evidence plus exact source/binaries; no main merge of unaccepted C cross-app or temporary-goal behavior. New keyboard navigation profile is explicit in one initial review and does not inherit the old pointer-only scope; arbitrary shortcuts, passwords, shell commands and native input outside selected-display permissions remain unsupported.
- Checkpoints requested by user: `checkpoint/c3-real-scroll-20261230` pins real continuous-scroll source (GitHub 203e4e9a5c9ad0bb8aafcc881aeb841797a56745), not full C acceptance. `checkpoint/c3-session-repair-20261230` pins exact new fixed software source (GitHub 875f69f49e8346615c59be273ceef713b31f6645; local source 6ccd608), installed wheel SHA256 `7db3edfcd03e486f2398799f180d7525b7205a1de23658bc355944a9d9a04fa9`, native SHA256 `c066ebdea40198e9e553b7d75c9eb0a572d06dc31fa2e2a0085a9f7510da29a7`. Source and binary are independent from older candidates; prior accepted A main still 77851257486d259fc99d059f47ec879a9f3237c4. Actual required system/native/display preflight passed. New capability allows a narrowly reviewed navigation key set under positive same-screen native focus and checked release; real cross-app typing/WeChat is unverified and cannot be asserted. Real device version remains unopened pending the user's next test decision.
- Software checkpoint evidence: 236 distinct related installed-engine tests passed across initial sweep and final targeted rerun of the one stopped-revision regression (25/25 selected C3, 19/19 independent transition, 2/2 actual original speech-fence tests retested); 199 Host/voice/guide tests, 197 passed and 2 environment skips; actual strict native protocol 26/26, core 12/12, Linux checked key pairing 6/6; self-contained front-end tests 373/373. Actual guide preflight passed. This validates the candidate implementation under software fixtures only; user live multi-app and stop/resume acceptance are still pending.

## 2026-12-30 晚间：C3 云端意图裁决及原生释放解耦

21:20 实机启动、21:22 正常退出的修复检查点（GitHub checkpoint/c3-session-repair-20261230，875f69f）真人反馈：网页下翻成功；自然语句“好，停一下”后停止；随后打开另一个网页、切换网页和打开微信未执行。匿名数据：6 次 ASR HTTP 200，5 次结果接纳，2 次真实首决策请求，3 次在模型提交前 unavailable；3 次 scroll 原生 ACK true、3 次机械观察结算，1 次原生 taskUnknown，0 次原生明确暂停确认。ASR P50 1.747s/P95 2.483s；首决策队列 P50 7.999s/P95 24.459s。现有日志不足以唯一指认三次拒绝的内部校验分支，不推断为模型拒答或 ASR 识别错误。旧实际安装版的本地短语解析对“好，停一下”返回 None，已确认；新产品不应使用本地关键词决定语义。

用户最新决定：VAD 只负责暂缓物理动作，完整话语进同一云端首脑；语义暂停/继续/同目标修订/独立新目标替换由云端判定。新目标不排在旧目标完成之后；原目标的语义成功、视觉结果未知均不应阻止新模型请求。只有实际原生键鼠释放、当前显示映射、OS 权限与实际输入范围需要重新核对。旧阶段中的临时任务栈/自动 queue/suspend 不是当前 Host 产品交互，历史 checkpoint 和旧原生协议回归仍保留。本候选隔离于原 main，已开 agent/dot/device-c3-cloud-arbitration-20261230。

Freefall 原仓库调查：原项目 main 与固定的 clean pin 9c899c04a16f013cac4e5ec325580dcf4c4253e4 的普通 Planner 使用 Session.start/queue_next 与 tasks/queue.py:run_list 顺序执行明确列表；Live 双工的 live/agent.py:_barge_in 则在 VAD 上升沿撤销正在运行的工具调用、将被插话状态返回模型。原项目也存在某些本地短语与瞬时指令捷径，叩问不将其作为新产品语义依赖。原代码链接：https://github.com/walidboulanouar/freefall/blob/main/src/freefall/server/session.py#L1658-L1684 、https://github.com/walidboulanouar/freefall/blob/main/src/freefall/tasks/queue.py#L261-L291 、https://github.com/walidboulanouar/freefall/blob/main/src/freefall/live/agent.py#L1053-L1113 。

已新增回归：未发送 FIFO 事务按最新真实 prior 重建唯一 manifest（同 utterance/request/seq/deadline，不重放已经提交的请求）；语音正式交给云端后持有输入阻断，短噪音和迟到的旧决策不能解除；明确暂停与结束为经精确绑定的云端控制类型；新独立目标在旧任务实际释放前仅保留模型意图；已完成但语义未知的旧任务不阻塞模型且可凭真实机械结算及新帧关闭；同一旧任务暂停释放进行中，两次新目标仅复用一个旧释放 worker；短暂停顿已解除后迟到旧计划不执行。新增匿名拒绝原因，不读取/留存原始个人语音、截图、密钥、任务正文。

截至此记录，专项软件回归通过；合并引擎扫测 154 项通过，另有一项模块名拼写错误未加载（将用正确 C2 模块补测），Host 扫测 79/81，另两项合成驱动负载时序失败，单独原样复跑 2/2 通过；已使合成驱动在等待时持续提供静音帧，待最终包统一复验。并未声称真实跨应用已验收。独立的透明屏幕书写工具需求另起候选，原 circle 保留历史，新增笔迹、文字/数学标记、箭头、清除等独立原语与无物理点击的真实绘制回执待合并验证。

### 最终安装候选与阶段检查点

已锁定合并候选源代码 GitHub checkpoint/c3-cloud-annotation-20261230 = 220c923f8e3c0c24bb115741610f432637404f20（本机源码树 e411e139f56982fdabd7d37f9a10c7f94393480b），main 77851257486d259fc99d059f47ec879a9f3237c4 及先前 checkpoint 875f69f 保持原状。安装候选目录 kouwen-device-c3-cloud-annotation-test-20261230，独立源码与虚拟环境，未启动真人应用。

- 从 clean pin 9c899c04 重建 Python wheel，SHA256 b83911c01d4d9ce19c8787e6a6efb16733a1ff77696ab15ba9713f5006b7c0ea；安装后以隔离解释器确认实际加载新 wheel。
- 原生 release 0.3.1 Linux x86_64，SHA256 805533682ead869c46c1a46c463e27edbb7b86d1f0bce5b6a129d92ec34d6a15，6,833,304 bytes；91 个原生实现/配方文件与独立实画布测试工作树逐字节相同。Cargo/Rust 1.98.1 离线锁定构建。Xvfb 私有屏幕实际画布渲染通过，输入形状为空，鼠标未移动，撤销/区域擦除/清空/Stop 恢复画面；原生 23 项（含隔离实际渲染 1 项）通过。Release 同源构建后实际安装引导检测已通过：系统、原生运行环境、显示器；DSH 本次不启用，麦克风未开启。
- 安装版 Host 127 项、引擎 195 项，首轮分别有 2 和 1 项测试资源目录/fixture 缺失（不是产品断言），在同一已安装 wheel 中补齐测试资源后精确复跑 3/3 成功，累计全数通过。真实 ASR 与 DeepSeek 模型语义决定、实际跨应用、永久/临时输入释放故障及真实用户绘制体验仍待真人测试。
- C3 持久授权 schema9 新增 presentation_profile=x11-annotation-v1，原物理 action_profile=c3-goal-v2-nav 不变。用户在引导中看到选定显示器透明书写范围，旧圈选授权不自动扩大。本阶段支持 Unicode 公式文字，非完整 LaTeX 排版；不跟踪页面滚动位置，圈选10秒、其他标注最多60秒，清空/停止时清理。
- 旧动作 ACK 丢失时，仅可复用原生已属本任务的固定 release all 清理。后续新目标须获得独立实际释放 ACK、最新正向空持有状态和新画面；历史 ACK 与效果保持未知，不补造成功、不重放旧任务。恢复不明或原生 OS 输入释放 sticky unknown 时可继续云端决策，但不得注入新的键鼠动作；下一次明确新指令可在同一真实范围内重试实际释放。无故障时正常任务不经清理额外往返。
