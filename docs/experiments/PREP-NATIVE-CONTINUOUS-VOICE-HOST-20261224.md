# 持续语音主线第一接缝 · 原 Host / 同任务 / 原 SDK（2026-12-24）

## 依据与当前断点

基线 main `248de740868ece5dda063f0e3c5f9c26d7cc2d19`。CORE R2、2.2/2.3/2.6/2.7 原边界不变。先前 `1945bad` 一次真实视觉批次未完成，真实API/输入数0；本机无Key独立诊断 `f34df88` 精确定位本人实际麦克风默认44100Hz，原timed-arm拒（0有效帧，实际关麦已确认，0外发/操作）；独立证据 `208edeef`。诊断手工取稿/核对仅用于查症状，不是正式体验。44.1兼容为独立声学线，不改本接缝的采样门。

本人06:42–06:55明确最终交互：初次默认麦关闭、主动授权后可见本地待命；「你好，叩问」或「叩问，帮我」唤醒、同句完整意图接续，无需逐句点麦/取稿/发送。点击是备用注意力及手动关闭。唤醒本身不授权电脑；普通语音对话与操控授权不同，只有真实独立核验的授权范围内自主行动，超出仍应确认；半句、引用、否定/歧义不触发操作。原已确认的气泡流、角色、停止优先保持。

**最终收口为两个不同操作（覆盖06:54早先第三操作方案）**：
1. 口头完整「停止」或原浮球停止仅终止当次真实任务/相关子树，不取消已有效的本次操控许可、不关麦，同一本地源回待命；旧副作用/远端投递是否撤回仍独立核实。下一次新唤醒可提出新目标。
2. 关闭麦克风即关闭此次语音操控并撤回本次授权，不保留继续执行相关任务的语音权。立即阻断迟到声段/新增动作，停相关不确定语音委托，真实设备释放单独核实；再次开启需要明确新授权。不额外造第三按钮或撤其他独立非语音委托。应用退出/声源断连/不可核实等亦安全关闭本次权限；本轮不声称正式跨重启、永久待命或所有平台。

## 本轮 Host 第一接缝（限制）

- `desktop/assistant/continuous_voice.py` 是原Host内部一次显式合成测试会话的所有权/时限/事件桥，不另造运行时。构造仅精确现有 native-text-only Host、精确真锁SDK DshGateway offline-fixture、无Team/ScopeAccess；正常CLI仍不同意语音+DSH自动开权限。原 popup/Native生命周期/HTTP的版本化 `voice_capture` 明确开启一次，默认off；原 non-supervised Capture 30s边界不扩大。初次原生页面载入无设备请求；实际声源由独立C组件打开/核验，页面不能伪造源代际或完整声段。
- 先本机待命。使用既有 wake.py 和 kws_policy.py 的允许词表与完整本地融合（仅 `WakeDecision.source=agreement`）；弱/错/引用/非唤醒不立任务/外发/保存原文。真实合成测试接受完整同句后缀、裸唤醒后下一句话；备用点球只注意力，不授新权限。该接缝的声事件和声学命中目前是合成，**尚非真正本机KWS/ASR或实际用户声音验证**。
- 新实际声学起声信号先在短锁中置旧turn否决，单独Host worker走原 `_bind_dsh_onset`、pause、旧私管停止与同task revision/CAS；完整final经可信 fixture verdict 和原会话范围检查后才送原 `_ask_dsh_locked`，无取稿点击。fixture意图标签不是训练/真实理解模型；未来把已授权连续模式内的真实语义决策接现有DSH并不意味着DSH可授予执行权限。当前一个前台任务只能原同根修改，显式Stop后新根。
- 原Host同样的SDK accepted/handoff/SDK received/model step/text formed/reply 与历史/气泡状态，不用字幕或模型建议冒充操作进度。电脑输入、抓屏、图像、真实费用/API均未启用；当前结果只文字建议。原浮球 Stop 与同源完整口头Stop同一撤回根；真实子树仅先前独立Team fixture证据，本轮Team不开放。关闭该次语音会话只撤其精确拥有任务，其他无关任务不纳入；实际声源释放由原设备owner核实。

## 已有实证（合成声事件、真实锁SDK严格127）

`python -B -m unittest desktop.assistant.test_continuous_voice -v` 5/5：两个连续完整句无需再次唤醒、原根同 taskId/revision+1，实际两轮本机 Messages/6原SDK进度；晚到旧末句与错源/重放拒；实际在途旧回环时持Host锁新起声仍即时置旧turn veto，之后原暂停新revision，原曾送达结果不当可撤。片段不完整/含糊不新发；「不要停止」非精确停止。原口头停止、原浮球Stop都保留同一Capture和权限、本地standby，之后新唤醒/备用注意力完成新本机文字轮；关闭声源只此语音权限/相关根且不再开始。chat模式不能越为control；预唤醒ambient/弱唤醒无网络，裸唤醒没有模型请求。真实收件器仅127，无真实云/麦/图片/输入。

原UI `node --test desktop/pet/tests/test_pet_split.cjs` 31/31：专属可见状态、备用注意力原可信点球只发当前capture rev、本次麦按钮明确关闭、原任务Stop不受干扰。非专属普通原宠、共享流/团队/历史行为保留；未测试真人视觉观感或持续声源组合。

## 第一Host接缝冻结时的下一步与退回

当时C独立声源拟复用原唯一Capture/审定ADC区间和本地完整ASR，分独立有界读/识别worker；唤醒前本地KWS/ASR，未吻合不递交Host原文，完整同句末稿及实际起声以同代际/序号/时间范围交本契约。源停止、Task Stop回standby、备用attend各有独立真实回执，不自动重开。然后真实**合成输入设备**连锁ASR/源→本Host→真实锁SDK回环/原泡评估；不以这次事件路径胜利代替该联合实证，实际用户麦克风和外发另获准。原操控的独立受信屏幕/输入scope及前后证据随后按2.2/2.7接，不能凭唤醒或文字模式越权。若C实际声源接不通，单独保留本Host接缝并关闭该受限入口。回到main无需更改用户配置/权限/任何实际外部状态。


## 联合连续源、一次DSH理解判词（后续）

精确集成 C `8452e060de496f21f9a91d0ed263ae6c3c638b51` 审定44.1数学（真实设备仍未验）和 `b30dfa7507f06dce4f31f2695308e4436da57e35` 的原唯一 Capture 连续源。实际联合公开样音锁ASR+脚本44100 PortAudio/ADC源，先以明确合成wake hit和首句（不宣称真实KWS），再原Source单读取/完整末句及异步ASR两个真正公开0.wav本地转写，均与固定16k真转写相同。一个明确起始授权和实际open一次，原同一Host使用已锁DSH SDK严格127回环 **恰好2 Messages**、每个完整后续句仅一轮，no extra classifier。原Host从完全相同voice taskId新revision，发给原SDK的只读理解提示允许 task/revise/clarify/reply/stop_candidate 等**候选**，实际合成模型返回严格解析；普通语音纯文字答复仍可用原普通格式，不强制JSON。恶意/错误额外scope、工具或坐标字段、重复key、误宣布另一根、格式错误拒且本机澄清/no execution。模型仅公开候选描述，不覆写用户原目标，不提权/执行。任务Stop后同一真实替身Capture本地待命仍打开、授权保留；关麦即本次操控授权撤回、已确认实际fake driver close一次，续开拒。真实本人44.1修正后再测仍timed_arm_rejected（0帧/0模型/输入），没有凭本台普通合成测试签真实设备。普通只读对话若无可核验ADC，只可能经另一显式有序源准入，不是自动降低动作/指认门。

测试入口：

```sh
PYTHONPATH="<固定离线ASR依赖>:$PWD" XK_POINT_ASR_MODEL="<固定公开模型>" python -B -m unittest desktop.assistant.test_voice_intent desktop.assistant.test_continuous_voice -v
```

8/8（含上述实际联合真锁SDK/本机ASR，合成声源和模型回执）。原受影响Capture/连续声源/听写/真实公开ASR声DSH修订/原Host反馈及原生overlay联合96/96，原UI 65/65（测试集合不相加）。待B独立复核；证据未宣称真人/真实KWS/真实云语义/电脑执行。限额30s仅本轮原非监督Capture准备，不是产品最终待命期限。正式真实入口仍默认不监听、未有设备/外发/输入新许可。


## 冻结后的安全定向修复

联合首冻 948dbe736beec68fa10ce22a67cad01637cd418d / tree 6a109e38ab018afe99b5306be23e7ce3fdca94f7 已经通过原联合96/96、原UI65/65、B独立相关16/16。自审发现具体启动竞态：Host已受理一次麦请求后、源尚未mint token前，撤回调用原C.stop会因无token返回；旧start随后仍可能打开设备才在on_open被拒。不是该次真人故障的推断。最小修：原source同一条件锁内，预token stop也不可撤销地置取消与结束、start见取消即拒；无token表示确知未打开，仍不生成虚假声事件。已reserve后原Capture.start仍用原取消开关；Host调用start前再核本机撤回，异步实际on_open复核真实当前source identity。没有持Host锁等待麦驱动。三确定性专项：预token撤后旧start/query/open全0；实际fake driver首次open已进入、stop并释放后只close1且无迟到on_open；Host accepted flag与旧start屏障之间撤回成功，后续0开源/0收件、错旧source on_open拒。相关源+同Host真公开ASR/SDK回环19/19，保留首冻不宣称当时已修。

07:07用户正式新增临时静音/恢复与真实任务全程高亮目标。当前候选仍是受限文字意图+实际本机SDK，不把普通文字建议当真实操控状态，也不打开真实屏/输入或伪高亮；待后续用真实已获准任务生命周期、原scope/readback连接屏缘/顶部状态。临时静音只撤声源/未接纳旧末稿、保留已核准任务与授权；恢复需本人显式操作、同有效许可、新源代际且旧源实际释放，不自动续期。顶部Stop独立随时否决当前实际任务，完成/Stop后回待命（若静音仍保持关麦直到显式恢复）；球面板彻底关闭仍同时撤本次授权。已有合成特效预览不当实际操控证据。
