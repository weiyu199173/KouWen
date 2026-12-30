# C3 授权与状态门槛审计（Host / 引导 / 云端首决策）
基线：cab5e9fbbc965407e7d7ed210bd8ccfab11a01a3。独立候选，不改 main，不接触实际语音/画面/密钥；无真人验收结论。原 C3 已有 58bd47f 的键盘/语音统一模型语义暂停；勿重复改回关键词逻辑。引导 UI 由并行任务负责。

## 一次授权的正确边界
首次明确选择接收方、用途、画面/输入范围、显示器真实指纹、原生能力清单及资源额度，保存可撤销正向审核记录。完全相同范围重开应用/开麦仅核验实际本机权限和当前有效记录，不再次请求同一授权。每个用户完整语音/键盘终稿是一项意图，不是授权弹窗。开麦期间所有完整终稿应进入模型；旧任务按暂停、继续、revise、replace 的模型意图和实际原生释放管理。技术暂不可用不是权限撤销。实际系统权限改变、接收方/作用域/真实显示器/能力清单改变、明确撤销须重新审核。没有未知权限下的输入或私有媒体传输。

## 逐项审计
|序|源文件（相对路径）及函数|性质|实际作用、问题与处理|
|---|---|---|---|
|1|desktop/qa/native_startup_guide.py: Installed.check, detect_environment, navigation_gates, step_allowed, launch|技术启动|安装哈希、真实环境、显示器、端口、API 密钥格式、可选连接验证；并非每项任务的授权。保留明确技术失败原因。|
|2|native_startup_guide.py: guide_scope, guide_scope_text, _NativeGuideReview.commit|真正持久审核|完整 canonical scope 与 revision 的实际审核提交。原 wizard 每次进入最后页面清空 checkbox；并行 UI 任务负责精确复用已审核记录，禁止自动批准变化。|
|3|desktop/assistant/persistent_interaction_consent.py: InteractionScope.__post_init__/canonical/parse|真正授权范围|接收方、用途、屏幕与输入、真实 target_signature、C3 action/presentation profile、资源界限入 schema9。旧 C1/C2 或不同能力审核不能当新扩权。仅显示器名称改变不重复审核。|
|4|persistent_interaction_consent.py: InteractionScopeStore.observe/matches/_approve/revoke/_current_state|真正持久审核|正向审核行+撤权 marker，CAS 防并发授权和撤销竞态。SQLite BUSY/LOCKED 为技术未知，不得用缓存正向许可发送隐私数据。|
|5|persistent_interaction_consent.py: NativeInteractionConsent.enable/starting_current|真实开麦/启动|本机可信动作 mint activation，检查 owner、serial、busy、release、同一作用域；仅 store 不匹配才 native review；实际 OS Gate 后才 Capture。重复 selected/preflight/ready/OS 采样由父任务合并，不移除实际检查。|
|6|persistent_interaction_consent.py: NativeInteractionConsent.current/owner_scope_current/status|授权+技术分类|原 DB BUSY 直接 retire，UI 读也可能误杀 promoted owner。已修 C3 实际检查最多60ms只重试 fresh positive read，真 mismatch 不等待；持续 unknown fail closed、技术 unconfirmed 与 durable revoke 区分，不改持久审核；显示轮询 BUSY 对同一实际 scope 不 destructive retire，scope changed 即使 BUSY 仍撤旧 owner。|
|7|desktop/qa/native_official_companion_text.py: bind_native_interaction_consent, native_interaction_scope_control/actions, native_interaction_mic_view|本地动作/技术 UI|本机私有 owner、真实 GTK 动作、一个有限 startup worker；不是云端任务授权。泛化“核对服务、系统权限和授权”容易误读，应显示具体技术原因；并行 UI 任务处理。|
|8|desktop/native/native_mic_control.py: project_native_mic|技术 UI|actual source.current + generation 才显示 listening；reader join/release_known 才可重新占麦。旧设备实际释放未知不等于旧任务效果未知。|
|9|native_official_companion_text.py: _begin_native_text/_submit_native_text/native_first_text|本地键盘手势|一次实际输入 ticket、serial、同一 profile/project/scope、owner 准备，已有 owner 不重复启动；首个 owner 提升短暂并发保护是真实生命周期条件。正常键盘/语音共享 C3 模型入口。|
|10|desktop/assistant/direct_native_launcher.py: selected/preflight/_base_current|真实接收方+技术 readiness|固定配置、独立 API、选定 scope、时钟。无密钥/配置改变不能发私有媒体；网络波动不是新用户审核。|
|11|direct_native_launcher.py: _evidence/os_permission/ready/_capability/_current_capability|真实 OS 权限|真实进程、Gate、receiver、owner generation、revision、目标指纹、原生能力匹配。已在 standalone C3 bind/current 使用同一本机 _os callback（自身核验 actual selected/evidence），避免刚取正向 sample 后重复 selected。|
|12|direct_native_launcher.py: _monitor/_poll/_release|技术/真实 scope loss|原 owner 周期核对实际 scope/OS evidence；真正丢失须停止释放；storage BUSY bounded fresh retry。owner 死亡/释放未确认是物理条件，不等于模型意图拒绝。|
|13|native_official_companion_text.py: _bind_activated_listening/start/retire/released|音频授权及生命周期|固定 ASR receiver、同一 opened mic activation；旧麦实释放才重开。关闭麦影响 exact voice generation，不影响独立 keyboard/D。无逐句弹窗。|
|14|ordinary_audio_consent.py: activated_listening_direct / ListeningFinal.claim；native_official_companion_text.py: _accept_listening_fixture|真实一次性音频授权|完整终稿、source/token/grant/ordinal exact and one use；保留防重复伪造，不是关键词。|
|15|desktop/assistant/direct_listening_asr.py: DirectListeningAsrAccess.provider_ready/_exchange|真实接收方+技术 ASR|固定 HTTPS/API、一次真实 PCM、实际 current scope before/send/response；HTTP 401/403/429/503 等应区分，不要求每句重审。|
|16|continuous_listening.py: _capture_onset/_capture_end/decision_done；native_first_application.py: capture_hint|技术安全 veto|语音开始暂停新物理动作，云端决定正式暂停/继续/新旧。已修：C3 exact current local voice + 同一原 owner private pipe 可发 veto，不受模型 ready/OS/store 技术状态阻挡、不授权新输入；stale generation/closed/muted 拒绝；解除仍 exact cue + 实际云端决策规律。|
|17|first_decision_host.py: admit/admit_text/_enqueue_locked|真实已确认用户输入+技术 FIFO|正向 ListeningFinal 或可信键盘、generation/epoch/ordinal、MAX_ACTIVE/deadline；不是授权。cab5 已去旧关键词。到限报告等待或过期，不静默 replay 已发请求。|
|18|native_first_application.py: bind_input/_standalone_c3|历史过度耦合|原 legacy h.task/_local_reply 阻塞任何请求。direct-only Host.__init__ 明确无 legacy executor/DSH；只在孤立 C3 去掉旧 UI/foreign record veto，A/NEW 均到模型，其他路径保持。|
|19|native_first_application.py: _consent|真正正向持久审核|同一 scope/controller/profile/revision 才绑定模型。临时 BUSY 30ms fresh read retry，不缓存授权，display read 不阻塞。|
|20|native_first_application.py: _bind_multi/_c3_prior_selectable/_trial_fresh_c_permitted/_fresh_c_permitted|模型候选与旧状态|cab5 已修 claim gap latch；继续移除同 scope 旧终态/无可用/超限 prior 和无关 D 记录对 NEW 的抑制。NEW 是提议，非实际输入。实际可选 prior 才提供 t1，invalid old ref 不伪造身份；native 单独核验 release。C1/C2 原策略不变。|
|21|first_decision_host.py: _build_unsent_ticket/_refresh_queued_c3_locked；multi_target_wire.py: valid_header|真实绑定+技术 manifest|sealed utterance identity、receiver/scope/nonce/target_set hash/target ref 防变造。只对尚未送模型队列重绑定，已发不可 replay。|
|22|first_decision_host.py: _ticket_current_locked/_live/_send/_next|真实数据发送或 claim + 等待技术|原空等每25ms重查 SQLite/OS/capability（3s约120次）。已修 C3 空等 25ms local veto/peer/deadline，150ms periodic fresh scope，收到任一 packet 必做新鲜完整检查，发送前亦完整检查，不缓存权限供发送/输入。|
|23|direct_owner_bootstrap.py: prepare/current；FirstOwnerIPC._open_entry|技术准备和真实授权|native scope/receiver/generation/clock、manifest、当前帧。native Agent 独立解除旧任务状态污染模型准备；generic unavailable 不能断言 API/权限失败。应使用有限 owner prepare 原因码。|
|24|first_decision.py / multi_target_route.py / multi_target_wire.py / unified_route.py|模型理解、非授权|严格模型完成；C3 A/C，pause/end 云端 typed disposition，continue/revise exact t1，独立新目标 replace。model output 不授权限；prompt 不得把技术 target absence 表述成未授权（父任务）。|
|25|native_first_application.py: current/authorize/_model_control_target；direct_native_launcher.py: _authorize/_claimed|真实执行关系匹配|实际 C alias/ref、同 scope、live voice generation、frame hash、原 owner。跨键盘/语音暂停已于58bd47f统一，旧 muted voice continuation 仍不得自动恢复；当前新指令可独立 NEW。|
|26|first_decision_host.py: _complete_multi/_retain_c_multi/_observe_kept；native_first_application.py: _c3_resume_new_current|模型到旧目标实际释放|model replace 后逻辑替代旧目标，旧物理动作仅真实释放收尾；新鲜帧再规划同一新 TaskID，不重授权。旧 retained token 不覆盖最新。当前 scope 正向有效的 tx.accept/typed-control 技术失败显示 blocked_owner_input 而非 route_not_authorized，明确未投递。|
|27|native_first_application.py: report/report_c_state/finish_input；first_decision_host.py: _cancel/retire_c3_voice|真实 native claim/状态|实际 authenticated scheduled/terminal receipt；lost claim gap 不伪造 prior；先前已修 C3 latch 只在实际 claim 后记录；迟到旧状态不覆盖新。|
|28|native_first_application.py: _c3_user_paused/_c3_suspended_top/_c3_can_suspend；旧 queue/suspend 协议|历史隔离|当前 model NEW 只允许 replace；旧 stack 软件路径不再自动进入，不在当前 prompt 暗中挂起旧任务。待真人验收后明确归档旧版本。|
|29|native_parent_risk.py|旧路径|实际 direct launcher / Host / first-decision 路径未找到调用，无第二风险打分模型或每动作确认。源树存在不等于实际运行。|
|30|原生执行 gate（并行审计）|真实物理授权、安全及技术|当前显示器、可验证坐标、输入能力、真实命令释放、禁止盲重试、Stop 优先都保留。未知效果不得阻碍模型理解和新意图。具体 native 释放由并行审计负责。|

## 尚未假装彻底解决的架构限制
云端 first model 仍通过唯一已认证的 native owner pipe，完整 C3 schema 要求 selected-display，模型数据请求也依赖该 owner。如果整个 OS owner 已关闭且真实未释放（并不是某个旧任务效果未知），现有实现不能凭空保证新模型管道/画面；后续应把“理解用户意图”和“当前可执行输入/画面”独立表达，在没有画面时可文本理解，但不得伪造截图或继续输入。本次不绕过真实设备释放或 OS Gate。generic unavailable 在 wire 尚无全部具体原因；应持续使用 native 审计固定分类，不泛称用户没授权。最终需要真人验证一次 scope review、连续开麦跨多任务（普通问答、暂停、继续、替换）、关麦重开同 scope、真实范围变化、真实 Stop。

## 软件回归
精确补丁 /tmp/kouwen-c3-host-gate-audit-exact-base.patch：孤立旧 UI/D 记录 A/NEW、空等降采样且 packet 重验、Host BUSY 正向重查、实际 promoted owner BUSY 显示不中断 + actual fresh positive retry、真实 scope change 即使 BUSY 仍 veto、active speech veto 不受 readiness 阻塞并拒绝 stale generation、旧 queue/suspend 技术拒绝状态。7 个定向案例通过；无真实设备与模型服务操作。

