# 原真实官 Session 的本机历史关联（2026-12-25，独立窄片）

基线：正式 main 29ba56ea6e088662399711cda576c748372b133c / tree ba7872826f90de596af4b28c612f2987adbcb5ee。已核 START-HERE、CORE、TASKS、PROJECT-STATUS：2.2 待验、2.3 局部工程、七阶段56小目标与R7不变。本人电脑过热，本轮暂停任何实机/隔离App操作，不调用API、开麦、看屏或输入。最新 P7 官真实单句已接通，f8d 活动Pair视觉授权仍仅独立合成，官工具实物及Unix未验。原 Linux Portal single WINDOW + serial / 受限FD、source/owner/clock 和既有 NOCA/Freefall 证据已核；云无DISPLAY/Wayland/PipeWire/Xvfb，旧GNOME Portal缺可信PID/generation/真实采样时钟，不能再造纯模拟当真实设备资格。按主控明确同意转一项不依赖设备的同任务历史增益。

## 原缺口与修复边界

已有 OfficialDesktopLink.session_id 仅进程内的官创建Session回执，早于实际 sessionController.prompt accepted。原 observed_dsh_turn SQLite 没有对应会话身份；重启/后续任务不能凭标题、时间、用户转写或创建Session帧恢复「这条历史属于哪个官会话」。官工作台是正式完整任务界面，本片只补实际 accepted 身份事实，不开启导航/API 或自动打开官应用、读取官方历史正文、恢复任务或创建工作台。

- 原实际官方插件 index.mjs 验证唯一实际 Session 列表/follow 及 controller.prompt 回执 accepted 后，才发送已认证原 pipe 的 progress:input_accepted。原 Python OfficialDesktopLink 原 signed ready/admit、实际同peer、same task/rev/requestId/sessionId、当前 owner 的否决不变。仅该 accepted 帧、整型 revision、原 peer/current/已admit 仍当前才产生 private immutable receipt；创建帧或裸 session_id 字符串不足，不改变原P7答复、模型/音频/权限条件。
- 原 Host genuine begin 成功后、原 ask 开始前，私有 gateway **仅一次绑定原 exact Observation 对象**（同 task/rev/turn/epoch 和 owner/request）。accepted receipt 含此唯一原对象，原 sdk_received 当前 LocalReply 才取。缺原观察，或者与任何其它原历史票不一致，均不留会话ID、不阻健康原任务答复。绝不按新epoch/turn重建旧receipt。B 原红详下。
- 原 SQLite observed_dsh_turn 加两个 nullable 字段 official_request_stamp（本机原 requestId 的域去分隔 SHA256，避免存明文）与 official_session_id（仅已证 accepted 的 opaque ID）。重复 stamp 在同scope/epoch另一行拒；append 同一原观察真实事务只在已有 sdk_received、旧状态未终结时填空，真实 receipt/原Observation/当前 profile、项目、任务、rev、请求stamp、receiver 均一致，不覆盖已确认字段、不对终态或旧表 backfill。关联未知不损独立合法历史进度，不新增外部请求。
- 原 task_history.forget_in 精确删除同scope观察行并换 epoch，同时删除新增字段；已忘旧receipt不能从任何内部新票恢复ID。原已 accepted 随后 failed 或确定Stop，仍只是相应本机历史身份，不表示远端完成/清退；原未知、旧表、错项目/档案/历史turn均无关联。公开历史分页/原球 snapshot 原结构不增加任何ID、stamp或正文。不主动删除或读取官App自身的历史；本地forget后的旧本机历史不可读或恢复（原已退休临时 receipt 不具权），不把本地forget等同于远端删除。
- 新 official_session_association 仅本机受信内部 exact(epoch,task,revision,turn,project) 历史只读事实，带 receiver/status。local_fixture 关联不能冒作本人官实际记录；未来精确导航须另外认证当前官方profile、核实际已有Session且本人触发，不能把这份本机历史关系当作访问/任务恢复/工具授权。

## 实际隔离软件证据

中途云重置，只恢复精确29ba 公开源并重写三文件，未恢复大依赖或安装用户机。实际 OfficialDesktopLink.ask 原 signed ready/admit/JSONL accepted 解析、actual CompanionHost LocalReply/委托与真实SQLite；底层传输明确为本机私有**内存peer**替身，未核实际 OS SO_PEERCRED/Unix 或启动真实官方App/模型。测试均虚构目标/会话ID，不读取本人私有资料。

实际软件命令：

    env -i PATH="$PATH" HOME=/nonexistent python3 -B -m unittest -q desktop.assistant.test_official_session_history desktop.assistant.test_task_history desktop.assistant.test_task_history_page_independent desktop.assistant.test_task_history_pagination desktop.qa.test_native_official_companion_text

原终修 A **35/35、2.431s、exit0、0 skip**，新12+原history/分页/P7文字23；初次新9+旧13实测22/22 1.309s，增加错官session及同路径真实档案替换34/34 2.886s。

- 真正原 accepted 回执→原Host同 task/rev/turn/epoch 写入实际SQLite，重开档案仍可读这一私有关联（未恢复任何任务）；原 public history/snapshot 无ID/stamp；所有 fixture 记录仍 receiver=local_fixture。created-only、伪布尔rev、错实际官Session不绑定。accepted后失败/确认Stop保持相应本地历史状态，不伪造远端结果。错turn stamp/重复同epoch request/裸字符串不关联。跨project/profile、同path真实文件更换、错epoch/rev/turn、旧schema读均正确拒旧映射；后续迁移只加NULL、不回填未知。forget前等晚回及forget后均无法复活历史。
- B 独立原真实SQLite红（基线本机63edbe7/tree147a）：真实Host manual accepted 后原forget成功，内部同current task重新 begin(new epoch+turn+1, same request_id) 后旧 accepted receipt 可关联新票，1项.049s FAIL。真实现UI清除旧ticket本来能阻普通晚回，但原内部exact契约不充分；保事实，不掩旧红。终修 bind_history_observation 在 original begin/ask 前一次绑定原Observation对象；append additionally receipt.observation is ticket。终实际同一旧真实合成receipt after forget 新epoch不同turn，再forget后新epoch同turn、同stamp均只能记录新进度而不能恢复ID；原旧票append仍拒、原正常合成reply不受影响。无新的外部/共享写动作。

- B 终修原旧跨epoch红同断言独立1/1 .069s，旧receipt新epoch关联False、原reply完成。另两轮独验新12分别11过1红（.529s、.588s）：原 forget-before-late-accepted 测试执行真实 zero-wait SQLite forget 时与 own Host handoff 写、再与原 _Lines.take valid/reader 轮询相撞，实际返回False，还未送迟到accepted，不能误报删除成功。仅改该类受控夹具先由原 Host.lock 同步实际 handoff 持久，再在原 valid 核SQLite已返回时显式 held memory recv，沿原Host锁一次forget/内部受控写，随后投真正原协议迟到accepted。生产事务/权限/取消/重试一律不改。A最终旧forget定向4/4 .246s，同原完整35/35 3.312s exit0无skip。保留两次夹具红，不把复验计费或产品真机经验。

后续：先回真实任务2.2–2.7安全窗口/源时钟与独立批准视觉；官真实历史点击精确导航仅待另明确授权、实际同一官App/profile/session核验，已有本机历史事实不能替代。此片未改变原P7默认授权、仅原本机历史私有元数据，无官真实会话实际检查/跳转、无真实原音、看屏、任务执行、费用或R7验收；不合main。
