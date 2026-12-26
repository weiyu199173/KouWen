# 2.2：官方 RemoteDesktop 单次鼠标设备授权候选 + 原任务/回执/独立同窗读回

父 43c6524008dc6c54b7910b9c12dc4d95c582f1ab / tree b5628e4491166a7b46f9fc3ef5824f796c471662，原GNOME46单窗口actor只读候选、Freefall完整源和strict Portal保留。**不是正式全桌面操作权限开启，不是GNOME实机闭环已通过。** 根另获本人明确同意后，只能在自己新建的无个人数据虚构窗口验设备。本轮云没有设备窗口、真实Portal、屏幕、指令输入、用户文件、模型/API，未合main。

## 已核成熟来源：用户明确全seat权限仍有竞态，不能谎称原子同窗

* 官方 [RemoteDesktop v2 XML 1.20.0](https://github.com/flatpak/xdg-desktop-portal/blob/1.20.0/data/org.freedesktop.portal.RemoteDesktop.xml#L85-L137), blob ff0c4f66f3883a1675ed5caf08dd3b6a206a8605 L36–51/85–137/151–186 是整个desktop session的设备类型授权，可只 POINTER，persist_mode=0，无需同请求ScreenCast。L214–257绝对motion有stream相对坐标，但button**没有stream/window参数**；L425–450 ConnectToEIS后不得混发Notify*。实际 [GNOME portal backend46.2](https://github.com/GNOME/xdg-desktop-portal-gnome/blob/46.2/src/remotedesktop.c#L687-L722) e60fdb90030f13bd2ed9d399c0ecc738d003be7f 可无streams启动原设备session。官方 [window-identifiers](https://github.com/flatpak/xdg-desktop-portal/blob/1.20.0/doc/window-identifiers.rst) fd9a16bab20dedd794c7248187766a971fc70957 无parent可用空串；本试验用独立真实系统对话框，不伪XID。
* 实际 [Mutter46.2 RemoteDesktop](https://github.com/GNOME/mutter/blob/46.2/src/backends/meta-remote-desktop-session.c#L758-L797) 72b54f14f5af3b824a70889cd284363e45c68246 L758–797 对seat virtual pointer注入button；L961–1009 stream绝对motion转为全局motion，变换失败也可能返回ACK；L1900–1958 EIS返回虚拟设备FD而非窗口锁定，L475–504/649–672 Stop/Close清虚拟设备对象。**窗口捕获scope和全seat操作许可不可混淆**，即使前置真实焦点/命中核对，焦点/hover仍可能在IPC与compositor dispatch间变化。此片不装/patch Mutter，不用Shell extension绕系统许可注入。
* Freefall [portal_dbus.rs a85dec96](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/clients/linux/src/portal_dbus.rs#L589-L619) c1e84f0bb38e038c20ab9bd317b57ea6977a9796 L163–184/222–229默认restore键鼠，L589–619成熟公开NotifyPointerButton/绝对motion同上，非原子同窗。这次复用同标准method/evdev button和原叩问typed matcher，不调用Freefall宽入口/Brain/恢复逻辑。原完整MIT gitlink不动。Cua [libei.rs18e31c4](https://github.com/trycua/cua/blob/18e31c4ac9b7a61ddeedf1d3efe565252be130b8/libs/cua-driver/rust/crates/platform-linux/src/wayland/libei.rs#L432-L502) 9e80613f15accf8ba9044f7ef7e277fc4120430b L432–502默认持久授权键鼠；L936–945、L1053释放/ACK guard值得后续复用，GNOME focus guard非天然同目标。NOCA锁0807956 Apache-2.0故意拒Wayland；X11全root截图不能冒作用户选窗。将来用户明确全桌面操作授权＋实际前置焦点/目标/及时Stop/风险分级/独立核验是合理路线，不能默认扩大或假装已有原子隔离。本片仅自有窗一次click。

## 实际接线（不启默认）

1. [PointerContract/OwnedPointerPortal](../../desktop/native/linux_owned_pointer_portal.py) 重用原 [WindowPortalContract](../../desktop/native/linux_window_portal_contract.py) 的request path/phase/双响应校验/owner/Stop/Close；仅抽合法parent、Select、Start result hooks，原SC11项严格合同保持。新设备route用同原GNOME私有connection/真实reply sender/serial/type/FD/长度验证，先订阅唯一service owner/Session.Closed/Response，实际官方Create→SelectDevices(pointer=2,persist0)→Start(empty parent)。结果必须只POINTER，拒键盘、clipboard、streams、restore/persist，不连PipeWire/EIS。私有context及单次，无退款式盲重发/恢复。先完成独立OS设备许可再选自有actor，不能把系统dialog当窗口。
2. [GNOME scope plugin v2](../../desktop/native/gnome-scoped-window@kouwen/extension.js) 原只读Request保留（客户端仍支持1/2）；新的RequestPointerCheck另本人原生菜单核对码/确认选窗。仅本次批准caller能问该实际同一window内指定点的布尔命中：真实global.get_pointer、无按住按钮/modifier、与既定logical point±6px、实际Clutter pick向上找到同actor、current前后；不定时采鼠标、不输出任何全局坐标、不提供注入接口。选窗真实进程generation,scope/current/clock等继承前片。它是**前置观察**不是目标锁定。用户手动将指针放在固定按钮十字，不发送motion。
3. [OwnedClickBackend/execute_fixture](../../desktop/qa/gnome_owned_click.py) 绑定同原source/Portal、自己实际新建child PID+proc generation、固定240x148与固定按钮中心；不能接受任意应用/坐标/键盘/滚动。原ForegroundScreen与control.loop.run、原visual_progress.begin_linked、原DispatchReceipt durable intent和task owner短截止。同步原native.py::_apply仅为显式requires_post_ready_veto加send_checked，额外IPC点位、Portal当前性之后且真正DOWN前重核原owner/Stopped/新鲜度；local mark失败不发DOWN或UP，原其余后端路径不变。实际公开NotifyPointerButton 0x110 DOWN一次，开始写边界之后无论ACK/Stop都仅向同原session尝试一次UP，绝不第二DOWN，未知不重试；ACK非效果或原子窗口保证。
4. [实际自有GTK试验入口](../../desktop/qa/native_gnome_owned_pointer.py) 显式风险flag后自己新建固定child，绘制虚构按钮/红绿marker；只有应用自身native primary press+release后重绘并输出CLICK，parent私有管道ARM仅开守卫、不触发效果。本人亲自选择确切窗口、放好鼠标不自己点击；3秒摆位非轮询。原loop同窗实际新Frame必须变绿＋子app自身按钮事件＋原同task/rev唯一submitted、goal_verified=0才报告本次fixture观察。真实系统不提供“人/助手”事件来源加密证明，用户手离鼠标，仍不能从ACK冒验效，不写user_verified，不发第二笔。无模型或实际DSH、无像素保存/外发；只在隔离临时虚构profile使用原receipt，非用户档案。
5. [QAPointerRelease](../../desktop/native/linux_qa_pointer_release.py) 重用原Windows native marker的独占/fsync/同inode/unknown保守原则。本登录会话用户私有XDG_RUNTIME_DIR/kouwen-owned-pointer-qa/native-seat-release.pending，data-free标志，显式试验前创建；原active/final gate核marker当前，只在同次已知UP（如真的尝试）与Portal Close/Closed及选窗释放确认后清。异常退出/unknown阻塞下一次QA（不自动恢复/清旧）。原任务效果回执和设备release独立，未知结果不重放；标志不是grant或效果证据。若原GNOME当前性/设备释放未知，先本人检查两个共享控制停止，不能自动下一次。

## 实际云软件验收和边界

```sh
node --input-type=module --check < desktop/native/gnome-scoped-window@kouwen/extension.js
node --test desktop/native/gnome-scoped-window@kouwen/scoped.test.mjs
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS /usr/bin/python3 -B -m unittest -q \
 desktop.native.test_linux_owned_pointer_portal desktop.qa.test_gnome_owned_click \
 desktop.dsh_visual.test_gnome_scoped desktop.native.test_linux_window_portal_contract \
 desktop.native.test_linux_window_portal_transport.ActualReplyBoundary desktop.dsh_visual.test_native_scope \
 desktop.dsh_visual.test_windows_release desktop.dsh_visual.test_target_scope
```
Node **6/6** .174s（真lease/capture/point源码，显式actor/texture替身，不是实际Shell）。Python **67/67** 3.030s、无skip，含新7与原GNOME/Portal/BoundSource/WinRelease/TargetScope/nativeScope回归。实GVariant先Response后reply、拒多设备/stream/clipboard/persist/restore；真实原app/task/SQLite/ForegroundScreen/loop+虚构IPC和生成程序像素：1DOWN/1UP→submitted、同源新色和独立fixture receipt，未标用户verified；最后写前Stop→not_sent且0DOWN/0UP；DOWN/UP ACK unknown→unknown、只1DOWN/1 cleanup UP，无重发；wrong point→0；owner换→读回不可用；实际隔离临时marker阻另一尝试/错inode不可清/正确同次清。首轮fixture漏SelectDevices response而假红，修夹具后真正跑各case。实际CLI --help正常、无GNOME明确exit2；无设备/屏幕/模型。
**旧精确入口实际红**：43c树（本机等价ba43beb67ac56fbe6c3bf07c2b773dde98f46cf1）native.py载入独立ModuleType，对齐原不变Surface类型identity；前次fixture未对齐/只读沙箱无temp未进入断言，不计。隔离最后有效 .251s，同唯一新正例实际 input_outcome_unknown != needs_user，旧入口不支持 checked send而新安全backend fail closed，新原入口通过。不是声称此前已可用GNOME输入bug。复建：用git show exact parent native.py加载ModuleType，old.Surface=current Surface（不变类），只patch gnome_owned_click.ForegroundScreen为old，执行 OwnedClickSoftware.test_original_checked_loop_only_one_submission_and_new_frame。
云真实私有socket受限、无GJS/GNOME/Xvfb，未再次启动bus、未装插件、未开GTK窗口/OS授权/实体输入；真实 official popup、投递、焦点、真实应用事件/采样/Stop、完整普通模式仍待本人验。此非真实两窗自主执行证明。

## 本人另明确批准后仅自有虚构窗口验；不自动安装/回退

保原正式DSH/黑洞。按 [前片独立GNOME安装说明](PREP-GNOME-SCOPED-ACTOR-FOREGROUND-20261226.md) 在本人明确批准后更新到本片独立v2（确保原共享已停、用户自行处理可能需要重新登录，不自动重启）。只用于实际native Wayland GNOME46单屏，官方RemoteDesktop v2、明确本人知情愿意承受seat-wide设备和目标竞态：
```sh
/usr/bin/python3 -B -m desktop.qa.native_gnome_owned_pointer --confirm-seat-pointer-test-risk
```
系统原dialog只选本次pointer授权，不其他device/屏幕。然后本人切虚构窗、顶栏核对码允许、把实际鼠标放回十字且停住、不自己点击。一次click后核独立新图+真实app事件+原receipt，失败/unknown立即退出，不补点、不换窗口。用户可用系统共享指示Stop及叩问Stop；unknown marker不得自动删除，需根和本人核实原OS设备释放。回退出止共享，disable/uninstall独立插件或恢复已冻v1；不更改正式默认入口。

## Win/mac成熟官方路径区别与下一步

原 Windows.py 真GetForegroundWindow/process-start/monitor/WindowFromPoint与同步像素；官方 [SendInput](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-sendinput) 把一个INPUT batch连续插入输入流并返回数量，受UIPI权限限制，非窗口原子锁定或效果证据。原实现Move+DOWN+UP、已封NOCA/unknown prefix原release marker；下一步在实际Windows自有窗口走原ForegroundScreen/同task/readback，不迁GNOME plugin、不提权绕UIPI。原 macos.py NSWorkspace/launchDate、CGWindowList geometry与point overlap检查，实际 [CGEventPost](https://developer.apple.com/documentation/coregraphics/cgevent/post(tap:)) 为HID tap，返回void不证应用接收；系统ScreenRecording/Accessibility许可及[ScreenCaptureKit/SCContentSharingPicker](https://developer.apple.com/documentation/screencapturekit) 是成熟正规方向，保现独立新帧/source与自有window oracle，不借AX语义冒纯视觉。两边已有真实调用骨架，未在用户真实Win/mac设备验。
