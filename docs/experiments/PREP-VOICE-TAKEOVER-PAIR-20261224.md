# 原生双窗配对视觉演练（未接管）

以最新已合 main [ffcf767](https://github.com/weiyu199173/KouWen/commit/ffcf7673f8e3d947909bd202d001bc9332bacf96) 为基线，保留负责人已经确认的原小黑洞、共同气泡流、设置、权限与验收文档。独立摘入 [C 岗透明屏缘 V3 完整冻结 c78a6409](https://github.com/weiyu199173/KouWen/tree/c78a6409f2f729284f24d51e3a1d804d9f32b2dc/desktop/qa) 中五个 QA 文件及[单项说明](PREP-VOICE-TAKEOVER-HALO-V3-20261224.md)，没有用旧分支覆盖 main。新增入口仅用于同机视觉评审，**不是在实际操控电脑**：

```sh
/usr/bin/python3 -B -m desktop.qa.takeover_pair_native
```

在已登录、具 RGBA 与 XShape 的 Linux X11/XWayland 图形桌面，原有 GTK/WebKit 桌宠壳加载真正的现有 UI、已有19幅角色素材及相应状态动效；另一窗用 C 独立原型生成透明边界流光和顶部提示。保留中间透明、不对真实桌面拍照/取像，不调整系统合成器、桌面配置或用户档案。同用一次**合成**单调时间窗，5秒准备后18秒依次演示聆听(0–3s)、操作态(3–11s)、待确认(11–14s)、暂停(14–16s)、操作态(16–18s)，原宠通过原有 phase 映射呈现，光场通过同一 stage_at 代码。顶部明确标记演示、未接管；两窗独立原生调度可能有页面轮询/渲染延迟，不承诺每帧同步。准备阶段原宠闲置、屏缘透明，无虚假操作中提示。

普通生产 desktop.host 不接这种状态，也没有开启此夹具的参数：专用临时 SQLite 档案、新建只读 Host、原本机回环 /api/state 投影，不提供任务ID或成功效果回执；专用 Handler 在所有 POST 派发前直接409拒绝并计数，绝不调用工具、模型、设备、真实声源/屏采或系统输入。配对进程仅继承必要原生显示及语言环境，不把环境中的任意 API 密钥/模型端点传入子进程。父进程共同拥有两组独立子进程和临时目录。两个窗自己在原共同绝对截止时间关闭；父进程在正常截止后最多额外1.5秒只等待进程退出和收回，**不增加任何视觉阶段或授权时长**。任一窗非正常提前关掉、出错或 Ctrl+C/SIGTERM 时共同退出；宽限超时视为异常，仍立即走原先有界 TERM/KILL，仅清理自己启动的存活组；不宣称失联图形进程的销窗具有操作系统原子性。正常两窗均退出0不应再收到父进程信号。原生宠的独立定时器和 halo 自己的截止也会在监督者失联时停止演练。退出不保留真实用户档案或模拟任务历史。若平台拒绝所需窗口/透明/穿透，不假冒浏览器或真正接管。

限定工程回归（云，无真实显示）：

- `python3 -B -m unittest -v desktop.qa.test_takeover_pair_native desktop.qa.test_takeover_halo_native` 8/8（配对5＋透明3）：共同阶段边界，实际本机回环5种命令全部拒绝（text、voice_capture、dsh_preview_start、dsh_scope_grant、stop），原无任务/模型/声音/设备执行器生效事实不变，父子启动相同 start/deadline，最小子进程环境不传模拟密钥，早退保护，两个自建的短睡眠测试进程组及时回收。这里的进程测试不是 WebKit 全树实机退出证据。
- `node --test desktop/qa/test_takeover_halo.cjs` 7/7：纯生成纹理及透明安静中间、阶段均未接管、原 recessed 顶部凹陷与粒子、减少动效；不是 GPU/物理屏幕测试。
- Linux 原生首次配对现场（代码 [fb8a003](https://github.com/weiyu199173/KouWen/commit/fb8a003a298b513c50b8169e02b3802f12c535d7)，独立 B 岗）：halo 实测1440×872、y28、depth32/ABOVE/空输入区/不获焦，中间自有窗像素 alpha=0；顶边变化，真实阶段回执 listening→acting→waiting→paused→acting。原宠388×540、depth32/ABOVE/透明空白/不获焦；状态切换处原素材像素有变化，部分操作态采样未见变化，不声称全程连续帧。两个窗最终销毁，命令0、真实设备0。**正常整体退出失败**：halo 已打印演示关闭，父进程仍在共同截止时终止它，子进程退出码 [0,-15]，父退出2、clean_exit=false。该失败保留。
- 修复范围仅父进程清理：再加4项确定性时钟反例，Python 联合12/12，Node 原7/7。近截止宠先退、halo 在共同截止后正常收尾时父不发信号；1.5秒绝对宽限超时、子进程非零和过早正常退出都仍失败；原子时间轴截止后 stage_at=None，原19幅角色素材、原美术和两个窗各自截止不改。另有原先两个自有真实临时睡眠进程有界清理测试。当时需 B 在同一实机重新验证正常结束退出码0，不以云替代；第四稿组合已做该次复验，见末节。
- 未调用真实语音、屏幕模型或控制设备。阶段2.2仍红、2.3/2.6未签、R7不改变；本实验不进入普通主线。

如需复看只运行此 QA 入口，退出仅关闭演示创建的窗口；不用真实账号、密钥或私有素材。回退不采纳独立预览分支即可。

## 用户现场追加的第四稿组合

第三稿双窗实际展示后，负责人亲眼确认“基本效果有了”，并要求顶缘凹井与屏边视觉联动、提高边缘流速和张力。本次最终配对将父监督修复 [cc57b702](https://github.com/weiyu199173/KouWen/commit/cc57b7029e90d04fc9ac829527e834ce9b18f2e1) 作为唯一父基线，精确摘入 C 岗完整冻结 [d684314a](https://github.com/weiyu199173/KouWen/commit/d684314ad5acbea264ce0be0b503c9384042074a) 的三个独立文件（[第四稿](PREP-VOICE-TAKEOVER-HALO-V4-20261224.md)、渲染器、Node 专项），不覆盖上述真实首次退出失败与正常销窗宽限。两臂同相位连续沿屏边入暗井，动态约1.7倍，仍只自产纹理、中央透明、无图标、稀疏粒子、明确未接管。不改原宠、真实授权、原生窗口或两子绝对截止。

组合树实际云端复验：上述 Python 联合 **12/12**，Node 新视觉 **10/10**，零跳过。云端仅合成、回环、虚构进程。

## 最终配对现场（Ubuntu GNOME Wayland + XWayland）

独立 B 岗实际验证冻结组合 [4e0c4ae](https://github.com/weiyu199173/KouWen/commit/4e0c4ae5f0e6d43a19d85cd5382b0aaf5ce99dbd)，Git tree `65f2273c4ab0a08268b33eb0e86a1be6720357db`，真机仅原生合成视觉夹具：

```sh
/usr/bin/python3 -B -m desktop.qa.takeover_pair_native
```

- 两窗实际同开，没有任何辅助窗口；共享18秒合成阶段 listening→acting→waiting→paused→acting 全部实际回执。42份仅自身窗口样本（不读取用户桌面）：halo 1440×872、y28、depth32、实际 ABOVE、ShapeInput 为空、不获焦；中央225/225样本 alpha=0，屏缘与顶部提示区自身像素动态变化。原宠仍为独立388×540原壳，空白360/360样本 alpha=0、原19幅角色资产状态切换有像素变化。部分 acting 间隔样本原宠像素静止，不能称全程连续动画或每帧严格同步。
- 第四稿吸收同相位两臂在井内延续与加速的设计，云端模型1.7倍时钟已验证，实机只证边缘及顶牌变动，非实测合成器帧率/精确流速。第四稿本人主观满意度截至归档尚待明确回复，不将第三稿“基本效果有了”当第四稿最终认可。
- 正常共同截止和销窗这次通过：`reached_deadline=true`、`both_closed=true`、`clean_exit=true`、`child_exit_codes=[0,0]`、`exit_reason=normal_exit`，父进程退出0，自建演示进程清理后无残留。初轮 `[0,-15]` 的双窗退出竞态仍保留在上节；此次证明的是修正后的正常收尾，不是全部强杀/后代/系统极端情况。
- 真实设备调用0、改变状态的 HTTP 命令0、真实麦克风0、真实采屏0、模型调用0、系统输入执行0。原生观感与原宠共同出场是实际的，操作状态和光流均为本地合成演练，并未接管电脑。不声称纯 Wayland、其他 Linux 桌面、Windows/macOS、多屏或真授权路径通过。

下一步：仅在负责人确认新稿观感并明确授权后，另行决定真实产品接线；须以可信当次获准语音/实际任务状态驱动真实屏缘提示、停/撤回即时移除，沿原小黑洞与现有授权门测试，而非让演示时间轴驱动实际操作。真实能力、其它平台/R7、阶段2.2/2.3/2.6的验收状态不变。旧第三稿、独立改动和主线均保留，回退只不采用本独立预览，不启动真权限。本次仅归档，不修改任何代码或 main。

## 现场体验尚未通过：上层关系与真实绘制节拍（第五稿原生准备）

负责人随后指出第四稿顶部仍显静态、屏边像PPT低帧切换，且整层没有在最上：产品是必须醒目的接管提示，不能凭生成图或 ABOVE 自证观感。真实第四稿数据保留：生成器自身更新约3.8–6.4次/秒（不是屏显 FPS），原高亮和原宠都采用 WM 管理的 ABOVE+UTILITY，没有证明两者实际叠放顺序。上一轮正常销窗通过不代表新观感通过。

本轮原生侧只改 QA 独立提示层及合成专项；对本机 **GNOME Wayland/XWayland** 的短时、完全无输入提示，使用 GTK3 POPUP / X11 override-redirect、NOTIFICATION 类别，自己的 RGBA depth32/override_redirect/空 ShapeInput 均在映射前实际复核，输出自己的 XID 供独立复核，不对其他 XID 操作，不重复抬高，不抢焦，不加系统 dock/全屏强制、strut、输入监听或任何全局设置。仍局限原有一个显示器可用工作区、不覆盖 Shell 面板；超时与提前退出逻辑不变。不在未知桌面偷用此层。依据 GTK [WindowType.POPUP](https://docs.gtk.org/gtk3/enum.WindowType.html) 与本机 Mutter [46.2 compositor.c](https://github.com/GNOME/mutter/blob/46.2/src/compositor/compositor.c#L40-L50)，这是短期提示层高于普通被管理应用窗口的候选，不是所有合成器/系统窗永恒最高。GNOME Shell [46.0 layout.js](https://github.com/GNOME/gnome-shell/blob/46.0/js/ui/layout.js#L250-L295) 保留更高的 modalDialogGroup，并在 [无普通会话窗口或 Overview 时](https://github.com/GNOME/gnome-shell/blob/46.0/js/ui/layout.js#L972-L978) 隐藏普通/OR窗口组；[解锁模式](https://github.com/GNOME/gnome-shell/blob/46.0/js/ui/sessionMode.js#L23-L79) 不另开放普通窗口。额外只读本机已存在的 org.gnome.ScreenSaver 服务，启动前 GetActive 必须严格 false，连接及服务拥有者不变；ActiveChanged(true)/异常/失联随即关闭，不解锁、不调用任何系统权限。上游 [锁屏信号可能迟于动画](https://github.com/GNOME/gnome-shell/blob/46.0/js/ui/screenShield.js#L604-L637)，故信号不是安全系统层的原子证明；不试图盖过真实锁屏/安全系统窗。不会在用户电脑锁/解锁作验收，本机安全界面和其他桌面实际未验。

移除原每次 RAF 再强行24Hz的门槛，按真正的 RAF 单帧回调调用 renderer，不用并行定时重复发画；与 C 轻量缓存渲染的 prepareFrame 接口对齐，在原透明准备期只预热一次几何资源、不呈现合成阶段；实际原状况变化才绘制，减少动效继续只画静态状态。生成频率与每周期 JS 绘制均值/峰值耗时单列，不称真实帧率。云端实际原生页脚本+伪DOM/RAF 测得单次预热，准备阶段0绘制、模拟60Hz每回调1次、几何变更重建、隐藏暂停、减少动效不续帧；锁屏布尔、无服务、服务变代、断线、非法值停止反例均通过，不启动任何真实设备。Python 联合15/15；旧实机观感仍失败，最终必须待 C 的具体流动优化同时组合，再由 B 只用自有原球、普通和ABOVE对照窗实际核对叠序/可见性与空输入，毁掉辅助窗后看真实联动/节拍，记录生成更新、实际自身窗口变化间隔与用户观感，不把 X11 排序扩展为全部原生 Wayland 安全窗口证明。此次不是实际接管。

### 第五稿组合冻结（等待实机）

以原生层/RAF/锁信号修 [442d269](https://github.com/weiyu199173/KouWen/commit/442d269e71ff2c15fd5f4643b649750c6a514fbf) 为组合唯一父，精确摘 C 完整视觉冻结 [78004cc](https://github.com/weiyu199173/KouWen/commit/78004cc63d955a6fc3fa526b838af7b6814bc10c) 三份 QA 文件（[第五稿缓存旋涡](PREP-VOICE-TAKEOVER-HALO-V5-20261224.md)）；保留两边各自证据及旧用户不满意反馈。不另改美术、父监督、原宠或权限。体积材质只准备缓存一次，热循环只合成位图、动态轨道和井内旋涌，顶部文字稳定。C 在1440×872逻辑尺寸测8纹理、705096字节、冷缓存约87ms；600帧假Canvas热调用 p50 0.021ms/p90 0.061ms、零逐帧上传与RGBA重生成（不代表WebKit/合成器FPS）。程序帧井面色差、中央透明详见 C 固定证据。组合实际再跑 Python **15/15**、Node **10/10**，零跳过。下一次仅 B 同机一次检查实际屏边/顶牌明显流动、自有窗叠序、全穿透/不抢焦、原宠共享阶段、真实自身像素时间证据及正常退出，听本人观感；当前新的真实合成器效果尚未验。命令仍同上，不需要真实屏幕读取、语音、模型或操作权限。
