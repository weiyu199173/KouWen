# NOCA复用窄片：Windows 原生输入释放未知的持久阻断（2.5/3.6）

负责人07:16确认融合归档，当前主线4d60085e0052a4d7612f11a193a328c19c1c23db/treeadcea9c7392c74ed2917fb9bc779c7638808d4d1；本地实际测试工作树旧主线代码9c3c987对应6c1f939，逐文件核新4d中 native.py/windows.py/test_platforms.py/test_scroll.py，以及现有持久 visual_effects.py/visual_progress.py/effect_boundary.py，七个父blob均逐字节完全一致；向4d仅挑本六个新增/改动生产测试文件及本说明，不覆盖新版全库文档、A的原宠/语音代码。原真实设备、任务/画面/输入/预算批准及验收不变。

## 可用拼图与已证缺口

对照 NVIDIA NOCA 固定 [0807956d52a0da2664259973ceb5d1e9122dd00f core/physical_input.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/core/physical_input.py) 及 [test_physical_input_authority.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/tests/test_physical_input_authority.py) 中同桌面不重叠、可能持有的输入事前登记、原native in-flight结束前禁止并发清退、未知清退阻断新lease；其 [LICENSE](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/LICENSE) 为Apache-2.0。**本次只复用安全思想和反例思路，未复制其Apache文件/代码、未引入依赖、未运行NOCA控制器或第二runtime**；KouWen自有MIT不变。Microsoft [SendInput官方接口](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-sendinput) 报告已成功插入输入流的数量并按序插入；不证明应用实际处理或物理设备状态，UIPI拒绝不保证可从last-error判定。保留原当前键鼠状态与目标复查，绝不绕过UIPI。

原Windows.send的精确已知部分前缀：click move/down/up中返回2、key down/up返回1时，本任务确定已接纳DOWN而未接纳UP；原代码补必要UP一次但未核返回数量。若返回0/异常未知释放，新的实例仍可能继续；原receipt与设备物理清退是两个不同事实。原 Journal/DispatchReceipt 已有真实SQLite先写入intent、同run的unknown及同根任务/修订hold、进程终止/忘掉显示历史仍不重放；原设备逐桌面跨进程 lease bind socket 避免同程序重叠，但进程退出后socket会释放，原任务事实独立，**不足以证明其他新任务没有旧物理残留**。

## 最小实现与边界

- 新 windows_release.py 的进程级原生 Windows fence 不做设备动作。真实Windows实例共享同一默认用户安全目录 marker，原外部desktop lease/原 DSH receipt/原scope仍保留。ForegroundScreen仅对明确该能力的Windows适配器，先非阻塞guard；持有时覆盖最终原整图复抓、真实owner/原writer准入、本次SendInput与已知必要UP、receipt，然后退役。新任务/新实例不能趁旧native/cleanup in-flight获得本进程guard；其它平台/普通观察/backend原代码不变。持久guard标记先在原新鲜像素复抓和最后owner/SQLite gate前提交，最后短20ms窗未加写盘/延时；ready继续查marker实际身份、当前键鼠空闲、目标、帧、stop、原短租约。实际backend begin_dispatch仅检查同owned内存attempt，不加磁盘读取或阻塞。现有用户停止、revise/owner撤回、原人当前前台门不改。
- 当前用户固定默认应用目录下 native-windows-release.pending（不是可切换项目/档案、固定常量文本；无目标/真实坐标、键值、账号、task、权限或用户内容）。独占O_EXCL写+检查文件身份及fsync后才允许输入型key/click候选后续准入，旧或任何畸形存在即拒，拒链接/junction/reparse目录、不删外部替换文件。未知始终保留、不在开机/新实例/用户切任务/删聊天记录时自动重置。此marker不是持久效果回执，也不凭它推称已投递：若在建立后、原意图提交前崩溃，仍故意保守地拒后续物理输入，不能推定发生了动作。原同根receipt保持独立，未知不重放。
- 已知前缀小于DOWN序（key=0；click=0/1）不补UP，仅证明没有这批已接纳的DOWN。完整正常返回包括UP；或确切DOWN已进入前缀、同backend原始对应UP仅补一次且实际返回字面int 1，才允许删除**本次拥有**安全marker。必要释放保留即使Stop在DOWN后触发，不重发DOWN、move、wheel或其他键，不扫描后释放用户所有按键。任何非可信数值、未知前缀、抛异常、补UP非1、标记生成/清理失败按保守未知，不凭键盘状态单样本/重启找其他键试释放。完整/明确UP的只是本机系统输入队列提交事实；真实物理键是否仍按住另由原GetAsyncKeyState（全部键鼠空闲）及当前目标再查，原独立效果读回也不因此跳过。partial原receipt仍unknown，即使必要UP真有本地返回1，旧任务不重复；Wheel本身无持有键、原不重试局部wheel，已有未知持有期间同样禁止任何新的wheel/click/key；只读观察仍可用。native调用未返回则原进程guard不放出，marker仍在；不为取消另起并发release或假装可中止OS native阻塞。
- 明确范围：当前应用采用同用户固定home默认应用目录与已有原跨进程desktop lease；非当前用户、不同实际home、其它工具/应用、外部本机人为删除/破坏marker、断电及实际Windows重启卷的物理持久性不作全局保证；未声称Windows继承ACL、真实NTFS或原生ABI已验。本次真正测试的是同用户根目录内的跨实例/进程退出、同项目和另任务不允许新物理输入。若marker留存，显式人工核实实际设备与原应用效果后方考虑未来受控恢复入口，此次无自动清除接口、无指导盲删文件、无假回滚；单纯重启绝不判已释放。

## 证据

最终本地126项，123通过、3既有可选资产/环境skip：12 Windows新增小专项、原平台/scroll/native_scope、原持久动作receipt实际process exit与任务隔离、delegate、loop、target scope、authority。全部真实输入/网络都未使用。

新增模拟真实Windows API前缀反例：click/key所有0至完整计数、补UP=1、0、2、None、非bool、抛错，原样释放key flag与mouse up，未知DOWN前缀无UP、动作数明确；同marker新实例、另执行尝试和真实跨进程 os._exit 后新进程拒 guard（固定非私密marker仍存在，不再有SendInput）。同一线程真实等待替身UP期间原guard和独立实例都拒，完成前不重叠；Stop发生第一批DOWN后依然仅提交原必要UP且effect未知；Stop在marker写入时零post、marker归还、无新receipt；fresh像素变、原最后readiness否决零post；原sender中的本机先后顺序 marker→fresh→intent→gate→native→receipt。创建时fsync失败、旧/替换marker、链接目录拒，未删除外部门，不写用户目录（测试全部临时虚构home）。第一轮123项120过3skip、扩3项后上述126。实际Win11物理桌面、实例DPI、用户点击、Win32 native调用、真实应用效果/实际UP释放和未知恢复尚待各平台明确批准后的独立证据；不能将这里的合成设备和真实文件/进程测试当作用户实际体验或控制功能验收。Mac旧驱动仍保留，下次独立评估其Quartz void退出/释放未知；不为此抢改现A线。

复验：PYTHONDONTWRITEBYTECODE=1 python -m unittest desktop.dsh_visual.test_windows_release desktop.dsh_visual.test_platforms desktop.dsh_visual.test_scroll desktop.dsh_visual.test_native_scope desktop.dsh_visual.test_durable_receipts desktop.dsh_visual.test_delegation desktop.dsh_visual.test_loop desktop.dsh_visual.test_target_scope desktop.dsh_visual.test_authorization_boundaries

回滚代码: 仅撤独立本commit；实际可能存在的未知marker应保留并明确人工核实，不能借回滚代码重新允许旧未知操作；不得把实际Win物理按键未验证写成通过。未改真实设备、main、原个人项目或权限、真实API；2.5/3.6无需降门签核。交互式开发以实际用户见到可用状态和实际独立读回定阶段，不以本机替身数代替。
