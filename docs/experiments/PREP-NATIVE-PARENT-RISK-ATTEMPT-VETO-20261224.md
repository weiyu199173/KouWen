# 原可信父风险事实 → 已有原语音 Attempt 的不可逆否决接缝（2026-12-24）

基线 `1dbdc7d857ab9454a14fe36174226ebd67f9c192`，独立 `prep/native-parent-risk-attempt-veto-20261224`。仅减法，**不是父授权、不是实际用户批准、没有新Scope/Step/Attempt或设备/模型启动接口**。原真人首验 `3ffa659` 冻结、原 scope request 假fixture、真实/默认入口不改变。未改 Host/CLI/HTTP/renderer/native risk UI；C的实际原风险卡呈现准备亦不会调用这个接缝。

## 实际源码与未能启用的唯一真实消费接缝

- 上一片 `PREP-NATIVE-VOICE-DESKTOP-SCOPE-PROPOSAL-20261224.md` 的 same voice root/actual SDK 0或1请求仅 `requested_not_authorized`。Host native text-only 禁 ScopeAccess，真实首验仍只文字/明确Search。新 proposal fixture禁PetPreview启动，不能产生真实准备或父权。本片不以该metadata、自然目标或模型自称替代任何用户确认。
- `desktop/assistant/native_parent_risk.py::_host_scope` 现明确拒 text-only、`_continuous_voice`、dictation panel 或没有实际配置原 Platform/input destination；绑定原 profile file incarnation、project/selection、Host的DSH/lane/platform/receiver**对象本身**、模式、实际接收方公开label/paths。不是权限。源 `LinuxParentRiskPresentation._release` 仅在原GTK当前事件、同一已展示offer、原对话框确证退出时发布同native线程Fact；X11/XWayland下GDK event.send_event==0 不证明本人（XTEST等），需原用户真实确认和本助手自身输入/风险窗排除。没有实际依赖此Fact工作的生产caller。
- Linux 现场硬边界：`desktop/host.py:3064` 原 native Linux CLI 仍拒 `scope_access`；`desktop/dsh_visual/pet_scope.py:24 Platform.open` 仍只开放 win32/darwin，其他系统抛出“single physical display and owner generation unproved”。没有安全真实 Linux 目标/ScopeAccess 平台且没有真实 continuous control 配置；不可直接接假的 native source/Owner，也不可取消此门。父Fact从来不是实际物理用户身份、目标surface、范围或行为的凭证。
- 原 `PetPreview.command` 的真实唯一 private prepare/start → `run_linked(...,provide=None)` 仅 `awaiting_permissions`，原 `bind_scope_veto` 只已started/local_only/voice/exact attempt/未有Scope/原deadline 未过才绑定；不创建权限。随后真实原 `scope_command` 要求当前task/revision/offer/scope/每步action proof、在场独立 challenge、当前 Surface identity/receiver；`run_linked` 中 `visual_progress.begin_linked` 才是原 linked claim 事务，之后独立 source lifetime的 closed/unknown 不证明效果。原 BoundScreen/relay/step/效果核验链保持。
- **仍缺真实消费点**：同一真实 native owner 拥有本人明确、可核真物理风险确认和真实保护目标、受支持平台且真实连续声源/原ScopeAccess被独立批准时，才可在原native线程将已确认Fact向已明确启动的原同任务attempt附加否决。未来呼叫形态是呈现owner本人持有同一个slot/owner、经实际 `read_fact()` 后，`slot.bind_attempt_veto(owner,fact,current_voice_delegation)`；**返回True也只表示附着了更严的否决，仍然不是许可**。必须先实际验证 Linux 单设备窗口/工作区/焦点与输入排除、可信原声源和选择归属，再完成真实调用点；用户的实际授权之后再通过已有独立Scope/Step gates及原效果/读回，不因父Fact跳过。Stop撤当前exact任务、彻底退出语音控制应调用原slot.withdraw及实际生命周期撤回，临时静音与其他独立任务保持原合同；尚未接实际 native owner/voice关闭调用点，不声称已完成权限闭环。

## 本片唯一实现：零权限扩张，已存在attempt的可选附加否决

- `ParentRiskConfirmation.bind_attempt_veto(owner,fact,task)`：同slot原native线程，exact current Fact/owner（任何JSON/等值副本/不存在或过期/其他线程不行），重新核配置/receiver/profile/project/selection及原absolute cap；原 Host lock 内只取已经存在的当前 exact voice Delegation/Attempt，以原 `PetPreview.bind_scope_veto(...,parent_current=...)` 缩短上限、保原私有offer/Scope/Step及更早截止。原bind门未放宽；失败不造新Attempt、不绑定别的任务。每个Fact在本片仅成功附着一个原Attempt，不等价长期父权限、不是要求产品每个语句重新风险确认；新任务不继承这一旧否决对象，真实多任务授权需要另行真实owner事务。
- slot 的 `withdraw` **先**设置不可逆 Event，再仅发布过的原 `attempt.stop.set`，不等待 Host/GTK/IO/provider/设备；binder 在原 Host lock 内核 setter 实为同一原 Event.set并发布，再复核撤回 latch，覆盖 setter 出版前的并发撤回。只否决旧对象，不停止/误触继任或独立委托，也不证明已送出的远端请求撤回或物理输入/录音已释放。
- 只读 `parent_current` 在原worker/gates使用 weak refs 到原host/attempt/slot、原immutable config witness和monotonic cap；不在worker调用原GTK owner callbacks，不占用 Host lock。文件身份/配置检查是只读path/stat及对象/配置比较，非新的授权、网络或数据库事务。原完整 Host/SQLite/target 等始终独立复核。Observed 不一致、缺slot、异常、到期均不可逆旧attempt Stop latch；前次未通过不能因后来还原配置而恢复。此为每个原相关gate的 fail-closed 检查，不承诺侦测从未被观察到的任意可信进程内部瞬时ABA变异。
- 原 Scope 仅复制 same callback identity和absolute deadline，active/私页读取/明确grant/step保持所有现有gate。同一已父绑定的Attempt不可借“再核对”重新做无该否决的本修订offer。普通原无parent guard的deadline/独立权限及已有原路径不改变。已绑定 guard 在原 early disabled/platform/profile delegation failure 之前观察；原媒体/Scope清理沿旧锁与worker事务，withdraw本身只置位不会等待。Fact本身仍无许可/API或设备调用能力；没有将它用于任何真实入口，也不成为控制高亮或执行完成证据。

## 可复现精确证据

- 初远端checkpoint `9b6fef4aeff6b885c0750a44136d601823e8f256`，原risk+scope lifetime22/22（4.380s）。新12项此前先跑9项，**首8/9实际红**：绑定后本机虚构档案路径换成symlink时，原私页 delegation.current 先拒绝返回，导致附加父guard未观察该失配、还原inode可能复活。保留失败；只提前该已绑定guard，原无guard路径不变。修后初9新+22旧31/31（5.075s）；再新增3个指定负例，最终新12/12（1.097s）。原旧22在同一最终生产源码已通过。
- 新测均是**真实原Host/metadata Attempt/私页Scope软件事务** + mock native fact/本机 fake Gateway/模拟 Surface identity（仅mock选择身份，不真实屏幕、像素grab、系统input、外部网络、SDK或麦）。原grant事务仅在专门核deadline时允许进入原accepted元数据，`launch` 被显式hold，未启动任何实际operation。确证：没有Attempt/仅prepare未start/错误owner/复制fact与task/错误线程/typed/已有Scope均不能附着；合法已启动同voice task仅绑guard，不造scope、旧grant/step拒；实际旧offer限制仍更早；非native worker检查不调用 native owner；原最终grant检查中跨线程withdraw不等待Host、0 worker启动，setter发布竞态不漏；receiver同port对象替换、观察到的profile inode/symlink变化、platform缺失还原、过期和slot消失都 irrevocable；原Stop不撤父Fact，只旧Attempt，无继任/独立任务误撤；原事实选区往返变更不能附着。
- 最终精确代码/test `ef695b7baee289c56336534fa899a75178b691be` tree `208afa97e939fe8fad2cb48df99f81339534bbd9`，实际 git fetch/tree readback。生产三blob `desktop/assistant/native_parent_risk.py=19bed716e666d9fc202238f29dc5bf6733362821`、`desktop/assistant/pet_preview.py=f02f89ec57558551a15262306594ab2eeece7856`、`desktop/dsh_visual/pet_scope.py=45a93b7a7ba6b13126149d6c93086b80f3f69801`；新测 `desktop/assistant/test_native_parent_attempt_veto.py=b07ac0f49e97042cb63f9140a7bd32afb1be6963`。没有安装SDK、没有连接用户机。
 
复现：
```sh
python3 -B -m unittest desktop.assistant.test_native_parent_attempt_veto -v
python3 -B -m unittest desktop.assistant.test_native_parent_risk desktop.dsh_visual.test_scope_lifetime_veto -v
```

不签 CORE/TASKS 正式验收；**真实物理用户授权、真实 Linux scope/target、真实连续语音操控、provider/屏幕/输入/读回全未实测**，实际调用0。请求/事实/否决/范围/每步/结果仍必须分别有自己的证据；不能因为这条可撤回附着的软件接缝而把原许可门放开。
