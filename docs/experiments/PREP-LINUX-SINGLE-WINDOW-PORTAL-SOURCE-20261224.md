# Linux 本人选定单窗口：Portal/PipeWire 源准备（2026-12-24）

状态：**只读上游实际源码与现有项目契约评估，不是 Linux 视觉/操控验收。** 审查基线 [fc582b6](https://github.com/weiyu199173/KouWen/tree/fc582b6cadb8ed3fd4d269ab30902acf119ff372)。Ubuntu GNOME Wayland/XWayland 的实际 Portal、PipeWire 版本/能力未核实：此前本人机只读 session-bus 能力探测在执行环境被拒，不能绕过。本轮未开 Portal、麦克风、屏幕、模型或输入，也未改默认入口、Phase 状态或已准备的首轮真实语音候选。

## 一、当前代码实况与不能偷换的边界

- `desktop/dsh_visual/pet_scope.py::Platform.open()` 对 Win/mac 以外直接拒绝；`ScopeAccess` 要求真实 Platform，按 local/point/send/input 等受限模式配置上限，本身不是本人授权。`target(screen)` 要求原 ForegroundScreen/Surface 的窗口代际。旧 `desktop/dsh_visual/__main__.py::open_screen` Linux 返回 `desktop/control/x11.py::X11`，不是 ForegroundScreen：拒 Wayland、读整个 root 后按焦点定位，缺单窗口真实 PID/代际。本片不能将它接进正常 Linux scope，也不能取全屏再裁。
- `desktop/dsh_visual/native.py::ForegroundScreen` 和 BoundScreen 对 Surface 身份、实际像素、几何、前后见证、独立新鲜帧及最终输入前 owner 复核有既有硬门。同步抓取开始的 host monotonic 时间不能套在异步 PipeWire 最新缓存上；接收时间、帧序或节点 ID 单独均不等于真实拍摄时刻/窗口 owner。InputOutcomeUnknown 保留未知、副作用不重发。
- `desktop/qa/owned_xvfb_window.py` 的真实自有窗口 XComposite 获取只读自己命名 backing，检查实际 focus、geometry、XID 与自有窗口 witness，FocusOut/Destroy/Unmap/Reparent/Configure 退休；`private_fixture_x11.py` 严格私有 Xvfb；`owned_window_readback.py::OwnedBoundary` 已实际单次私有点击和独立读回。仅借鉴这种见证/撤回/清理设计，绝不移除其私有 display 守卫、冒充共享桌面。平台外新建任意 Surface/PID（包括进程自己 PID）没有真实证明。
- 既有 `desktop/grounding/vision_review.py::VisionReview` 是固定合成图审阅，不是实际桌面权限或实际窗口帧源。

**分两条工程路线**：真实 GNOME Wayland/XWayland 首选用户通过标准 OS chooser 选择 WINDOW 的 Portal；真正本地 Xorg 可研究受限直接 XComposite 单窗口（需另外绑定真实 client/owner）。前者得到「本人选定共享流」证据，不得到通用真实进程/窗口 owner，更没有键鼠权。两条不自动互降级，不补齐原 Scope 缺失的真实证据。

## 二、标准单窗共享实际能力

官方 [ScreenCast](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html)、[Request](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Request.html)、[Session](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Session.html)、[窗口父句柄](https://flatpak.github.io/xdg-desktop-portal/docs/window-identifiers.html)：

1. 一次明确 native 本机使用者动作才能走 chooser。创建专用 D-Bus 连接，固定真实服务 unique owner，先订阅可预测 Request path 的精确 Response（每次非复用随机 token/本连接 sender）；Call 返回 handle 必须一致。CreateSession、SelectSources 一次、Start 一次；AvailableSourceTypes 必须含 WINDOW=2，types=2、multiple=false；在 SelectSources 前决定受支持的 cursor mode（优先 hidden），使用支持版本的 persist_mode=0，不发 restore_token。父窗 x11:XID 或 wayland:exported handle 仅用于将 chooser 关联本机真实原宠，绝非被选择目标。
2. 结果 Response 0 且唯一 stream，source_type 必须明确等于 WINDOW；拒绝缺字段/多流/非窗，而不在读图后才发现。返回 node 不是持久 ID，id 可选会话局部；mapping_id 仅区域关联。协议 v6 可选 pipewire-serial，须固定且唯一；本片先要求明确 serial，旧 backend 若仅 node、serial 不认证就不读图/不打开远端。以后若做兼容，须在同 restricted FD registry 上独立核唯一 object.serial 才能接，绝不 node-only fallback。可选 size 是逻辑尺寸，不等于真实像素；position 通常是 MONITOR 位置。标准响应没有可信 PID、实际客户窗 XID 或其重生代际。
3. 仅有效 session 调用 OpenPipeWireRemote，取得这一授权集合的受限 Unix FD。连接后固定 session、服务 unique owner、连接序代、本机选择/任务/期限、serial。Request.Cancel/超时：一次 Request.Close；Session.Close、Closed、DBus 连接断开、门户 NameOwnerChanged、Stop、超期、owner 改变：先本机一次性永久 veto，立即丢帧，释放 FD/数据消费者再退出。Close 请求提交不是已知 provider 清退；未证清退就禁止重连/复用，不自动重试。
4. [PipeWire portal restricted FD](https://flatpak.github.io/xdg-desktop-portal/docs/pipewire.html)、[pw_stream API](https://docs.pipewire.org/group__pw__stream.html)、[props](https://docs.pipewire.org/page_man_pipewire-props_7.html)、[SPA metadata](https://docs.pipewire.org/devel/meta_8h_source.html)：只在专用 FD 的 core registry 关联唯一 object.serial 与原 node，使用 target.object=serial、node.dont-fallback=true、node.dont-reconnect=true；registry remove/replacement、重复/未知 serial、server 重启均拒。绝不接默认摄像头、全局 PipeWire core 或备用节点。后续 reader 首选审过类型的 libpipewire/SPA 小型 native helper；参考 [官方 video-play 示例](https://pipewire.pages.freedesktop.org/pipewire/video-play_8c-example.html)。仅明确支持的共享内存 RGBx/BGRx、实际正 stride/offset/长度，有界像素复制（原16M上限），校验 SPA_META_Header（seq/pts/discont/invalid）和 SPA_META_VideoCrop；无已证时钟就不产生可作行动依据的 fresh Frame，尺寸/变换/裁切突变先退役。DMA-BUF 后续专项，不不经验证使用通用默认 pipewiresrc 管道。

### GNOME 实现证据与差异

- [GNOME portal 46.2 固定源码 72d01648](https://github.com/GNOME/xdg-desktop-portal-gnome/tree/72d01648ab872c8d849c298fdd9f4d33b5eb820d)：[gnomescreencast.c 290–366](https://github.com/GNOME/xdg-desktop-portal-gnome/blob/72d01648ab872c8d849c298fdd9f4d33b5eb820d/src/gnomescreencast.c#L290-L366) 将 chooser 的 Shell 内部 window ID 送 Mutter RecordWindow；[222–266](https://github.com/GNOME/xdg-desktop-portal-gnome/blob/72d01648ab872c8d849c298fdd9f4d33b5eb820d/src/gnomescreencast.c#L222-L266) 公共返回 node/id/source_type/position/size/mapping_id，不返可信 PID/窗口 ID 或 serial。[已审较新版本 bae15b89](https://github.com/GNOME/xdg-desktop-portal-gnome/blob/bae15b895154a6d111989163600c10fd59adac20/src/gnomescreencast.c#L239-L269) 才看到按能力给 pipewire-serial 的路径。上述不是本人安装版本。
- [Mutter 固定实现 9214ce77](https://github.com/GNOME/mutter/tree/9214ce77d5273766ee94e0401964fa744e7d4b93)：内部 MetaWindow 见 [record window](https://github.com/GNOME/mutter/blob/9214ce77d5273766ee94e0401964fa744e7d4b93/src/backends/meta-screen-cast-session.c#L541-L652)，捕获窗口退管 [stream-window](https://github.com/GNOME/mutter/blob/9214ce77d5273766ee94e0401964fa744e7d4b93/src/backends/meta-stream-window.c#L164-L205)，实际单窗帧和 [VideoCrop](https://github.com/GNOME/mutter/blob/9214ce77d5273766ee94e0401964fa744e7d4b93/src/backends/meta-stream-source-window.c#L407-L422)。窗口流可有预留 buffer（例如监视器尺寸）和实际窗口 crop；这是**已限定窗口流内**的合法裁切，不是全桌面截图后裁切。内部 frame timestamp 路径不能直接当本人实际安装版本的跨模态时钟。不得绕 Portal 直接调用 GNOME 私有服务，也不利用其内部未指定窗口时可取 focus 的 fallback。
- [XWayland 架构](https://wayland.freedesktop.org/docs/book/Xwayland.html)：X server 只是 Wayland compositor 的一部分，DISPLAY 存在不证明传统 Xorg。实际原宠作为 XWayland 窗出现不代表另一原生 Wayland 窗可用 X11 抓取/输入，更不证明真实用户当前焦点。

## 三、键鼠许可单独，直接单窗口 X11 另择

[RemoteDesktop](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.RemoteDesktop.html) 是另一次明确 SelectDevices/Start，EIS v2 优先，不能与 Notify 混用。绝对 motion 可按已绑定 stream 区域映射，但 button/key/axis 没有该窗口 recipient 字段；[Mutter 虚拟设备路径](https://github.com/GNOME/mutter/blob/9214ce77d5273766ee94e0401964fa744e7d4b93/src/backends/meta-remote-desktop-session.c#L511-L634) 不提供同窗口原子输入/目标核验。通知返回不证明目标收到/动作执行；[libei region](https://libinput.pages.freedesktop.org/libei/api/group__libei-region.html) 的 mapping id 关联区域非 owner，resize 可出现切换；[libeis pause](https://libinput.pages.freedesktop.org/libei/api/group__libeis-device.html) 不能保证在途输入未到或实际应用键态已恢复。没有真正 compositor-backed recipient/dispatch/释放证据就不满足原 input 门。首模块不触 RemoteDesktop/EIS/任何输入；只读、手动指引或以后真正另授的范围不能冒称指向单窗的键鼠执行。

真正 Xorg 只可另做本人明确选定的局部源：[XComposite protocol](https://xorg.freedesktop.org/archive/X11R7.7/doc/compositeproto/compositeproto.txt) named pixmap 包含窗口的 descendants，unmap/destroy 后可能仍存，重新 map/resize 对应新 backing；必须订阅生命周期/几何/父子变化、校验前后身份、拒所有不在授权 owner 的可见 descendants，错误/断开/复用即退休，绝不取 root 或通用 WM frame。可研究 [XRes 1.2 LocalClientPid](https://sources.debian.org/src/xorgproto/2025.1-1/resproto.txt) 的真实本地 server client/resource owner，结合实际选定 PID 的同 UID、进程启动代际（仅这一 PID，不遍历私人进程）和连接代际；不可回退客户端可写的 _NET_WM_PID，也不能仅凭同 PID 推断所有窗口。共享 server 竞态和未知 owner 仍拒。[XTEST](https://xorg.freedesktop.org/archive/X11R7.5/doc/Xext/xtest.html) 是全局虚拟物理输入，操作焦点/传播不是定向某窗；合成 XSendEvent 也不等真实控件可接收。过去自有 GTK 定向事件未通过，而私有 Xvfb 单次真实输入与读回不证明普通共享桌面。无 root crop、grab-server 冻结共享桌面、改变系统会话或移除 WAYLAND 检查。

## 四、实际可复用上游、许可和取舍

- [Freefall MIT，固定 67d37571](https://github.com/walidboulanouar/freefall/tree/67d375713405aab12cea4bc5eadab121d822af71) 原许可保留。实际 Rust Linux [portal_dbus.rs](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/clients/linux/src/portal_dbus.rs) 65–114 Request 先订阅、136–229 chooser/FD/stream 属性、258–295 Close、297–401 latest；[pw.rs](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/clients/linux/src/pw.rs) 210–269 restricted core/目标绑定、272–337 format & buffer。值得复用的是请求/FD、serial link、无 fallback 设计和受限像素复制；其 SelectSources 失败后重选、取第一个 stream、缺 source_type/serial 的兼容路径、先取图后检查 WINDOW、latest 不保实际拍摄时钟、Drop 无独立清退回执，**不满足本项目更窄门**。其用户选窗也不认证真实进程 owner；418–468 Notify 非原子 recipient。其 [x11.rs](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/clients/linux/src/x11.rs) 命名 window/frame pixmap、[windows.rs](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/clients/linux/src/windows.rs) 117+ PaintTracker 的局部重绘可借鉴；不照搬 WM frame/多个同 PID 窗组合与属性 PID。
- [NOCA Apache-2.0，固定 0807956d](https://github.com/NVIDIA/NOCA/tree/0807956d52a0da2664259973ceb5d1e9122dd00f)，[Linux x11.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/platforms/linux/x11.py) 376–395 明拒 Wayland、777–844 根窗口抓取再裁、1094 属性 PID；不复用该捕获实现和 root Damage。可借鉴有限重绘等待、实际 process generation 和 input restart marker 的 fail-closed 思路。
- [libportal 固定 dbeb2ba5](https://github.com/flatpak/libportal/tree/dbeb2ba5bdb0ef369980a29070be5d9ccb71eaaa) [remote.c](https://github.com/flatpak/libportal/blob/dbeb2ba5bdb0ef369980a29070be5d9ccb71eaaa/libportal/remote.c) 与 session.c 实际采用 LGPL-3.0-only；若系统已有支持，可单独动态链接其受控 API，不把源码换成 MIT。更窄第一步利用原项目可选 GTK/PyGObject 系统 GIO async/UnixFDList 实现标准协议，避免新 Rust runtime 或未经验证的 ctypes PipeWire ABI。本轮没有复制外部代码，也未安装依赖。Mutter/GNOME 仅协议行为研究，不引入其 GPL 实现。

## 五、第一个可冻小模块与验收

提议 `desktop/native/linux_window_portal.py`（可选 Linux 平台准备，与原 native 目录同位置）：只管理一次 window chooser session 与受限 FD。显式隔离专用 D-Bus connection、固定 sender/path/token、绝对短期限、一次性 WINDOW selection、已证 stream serial。返回独立 WindowShareLease（不可换成 Surface/Task Scope/设备许可），只带本机选择绑定、session、serial、FD 单次所有权及单向退休，不持屏幕/语音/用户信息。**不挂 Host、HTTP/CLI、模型工具，不产生真实授权；没有用户 native caller 就不会实际调用门户。**

小步顺序：

1. 现有 stdlib/PyGObject 能力检查；无 GUI 的隔离私有 D-Bus 服务 fixture 验真实 GVariant/Response/UnixFD 转移和清理。严格 sender/path/token、重复/旧/外来 result、错误状态、缺/多流/非 WINDOW/invalid 或缺 serial、FD 错误或晚到撤回、Session Closed/服务丢失/超时。提前退役，禁止任何重新选择、RemoteDesktop 或替换节点；清退不明不得宣布成功。测试仅合成服务与 FD，不假造系统已选实际窗口。
2. 可选独立 reader 后再验真实 restricted core 唯一 serial、节点重用、尺寸/stride/crop/seq/discont/clock、有限复制和 pending buffer 撤回。保持不知道 producer time 就不作独立核验；不向原 Frame 填接收时间或虚构 owner。
3. 需本人另同意的真实 GNOME test：标准 chooser 明确选自有虚构测试窗，邻近另一自有虚构窗作为不该取到的内容；只本机只读、严格窗口流和期限。原生 Wayland 与 XWayland 各作为独立测试；取消、关系统分享、窗口销毁/同名新窗、resize/monitor change、服务断开、重启均验证清退，未知保守停。不开屏外其它窗口、不录屏、不存原图、不外发、不触输入。
4. 只有以后取得真实 target owner/代际与独立前后时钟/读回，才考虑接原 ForegroundScreen/ScopeAccess 门；如果标准 Portal 无法证明，不能直接补假的 PID 或 mapping_id，也不能让本地单窗流票兑换外发或操控。用户可见界面复用原任务详情风格、如实标「本人选择的单窗口共享流／本机只读，未获外发或设备许可」。

这条工程线路是 Linux 更接近可验证实际来源的一块拼图，不是当前 Windows/macOS owner 合同或真实操作闭环的替代，也不更新阶段验收结论。
