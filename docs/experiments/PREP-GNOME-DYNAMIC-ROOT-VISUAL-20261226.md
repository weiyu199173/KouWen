# Linux：同一叩问任务的动态视觉与真实选窗鼠标候选

独立代码，不改变当前正式文字、语音、DSH、人格、记忆或默认权限。父公开候选
[52240d4](https://github.com/weiyu199173/KouWen/commit/52240d4ab8ed04fcb837836da68ef4118740aeb5)
（tree `847f14fbeedebf89fed1c1ca285391d7e38ee77d`）实现实际 GNOME helper v3
与标准 RemoteDesktop 一次相对位移、独立位移/按钮凭证。其父 2ca02db 保留独立
视觉 provider 与先前已有的真实 native 组件。此片把它们接入原同一个 Task、
Scope、ForegroundScreen、Executor 和 Stop 的**单线程可运行入口**，不是第二个助手。

## 真实实现，及仍然明确的限制

- 叩问自身拥有 Task 与权限。可信调用者提供现有 `Assistant`、精确
  `Delegation` 对象、原 Stop、单次不可变 `SelectedWindowGrant`（本人明确
  授权的原 Task 修订、收件方、实际选择范围、当前许可、短期时限）。
  `desktop.dsh_visual.gnome_live.run_selected_window(...)` 同一 source thread 内完成
  原系统 RemoteDesktop 的 pointer-only consent、真实 GNOME 菜单六位码核对、
  客户端/窗口/进程代际、原 ForegroundScreen、原 DSH-independent direct vision
  capability、原操作凭证、新帧核验与两个 native 资源释放。原普通模型或 DSH 任务
  的 proposal、文本、renderer ID 都不是这项许可；Host 后续只能从真实受信
  root/native 用户授权入口注册此 capability。**当前正式普通语音/文字 launcher
  未注册 visual kind，不能声称下一句普通委托就能操作。**
- 真实跨平台方向为 Freefall 的采集、操作、释放架构作为叩问能力主干，Cua/NOCA
  补 OS 层；本片 GNOME 46 实际窗口 actor 捕获借 Cua MIT，官方 RemoteDesktop
  接缝与 Freefall 的成熟原生方式同源。Freefall HEAD
  a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a 原 Rust PipeWire 已编译证据仍归档，
  但现原始 FrameSlot 缺物理源身份/时钟/可确认释放，不能直接把缓存帧冒作新鲜
  窗口帧。本片不是冒称 Freefall 整个客户端已运行；不复制它的 Brain、独立任务、
  记忆。Windows/macOS/Linux 均为正式平台，Linux 在当前设备先验。
- 窗口限定真实 GNOME46 native Wayland、单 monitor、选中真实 Wayland 窗口。
  仅该一个 actor 的纯内存捕获，不截 stage/monitor、无 AT-SPI、无自动 restore。
  私人收件方当前仅显式独立 DeepSeek inline-image `/chat/completions`
  （deepseek-flash），使用单独提供、绝不回显/保存或从 DSH 读取的 Key。
  不用 Files/DSH durable attachment；云端仍然处理图像，不保证远端零留存。
- OS pointer grant 是**整个系统座席设备**，相对 motion 和 button 调用无原子
  目标锁。实际仅允许当前同窗、真实鼠标从同窗内起点相对移动一次（若已精确处于
  目标则无 motion），再重新验证同窗当前 point 和独立新鲜像素匹配；原 task
  owner 的最终 submit gate 才允许 DOWN，精确一次 UP cleanup。切换/移动/锁屏、
  scope 过期、Stop、错误落点、hover 改画、未知不重试。motion 和 button 各自
  进入原写前 SQLite 收据，不拿 portal ACK 冒充 app 接受/目标完成。
- 初次硬件试验限制 44s、最多八帧、两次模型请求、一次主键点击；这是当前
  自有虚构窗口验收边界，**不是普通正式产品的任务长度、动作次数、并发或额度**。
  本机退出或未知释放保留同登录私有 sticky marker，不能自动删除或换输入路径。
  结果中的 `cleanup_known`、`uncertain_input`、同原 task/rev 的收据独立；
  模型 done 或应用回执都不自动称用户验证。实际 goal 不预定，坐标模型由当时
  图像理解，而非测试脚本写死。原可见任务简报能力未改变；正式主拍入口以后
  需要把此结果/真实 stage 明确映射原气泡，不另建工作台。
- Source 仍有 GNOME/KWin 真实差别、多屏及高DPI、指针加速度/真实落点、窗口移位、
  真实应用接收、真正 Stop 释放待实测。此首件只验证自有窗口；不借座席许可
  声称全桌面可控制。原硬件测后按用户明确选择扩大操作范围，而不是偷偷放宽。

## 真实设备测试（根另获本人明确同意后，尚未进行）

先检查实际 GNOME Shell 46、native Wayland 单显示器，系统标准 RemoteDesktop
可用、有已锁 Python/Pillow/GI/GTK3。标准 GNOME extension，仅当前候选源的真正
`metadata.json extension.js scoped.mjs CUA-LICENSE.txt`。不装上游整个 helper，
不注册其他共享能力。确认旧共享已结束，已有 v1/v2 先按标准方式停用；若本机安装/
启用不支持，停并保原正式球，不自动重启或替换桌面。

```sh
# 从这条独立候选 repo 根目录执行；由本人明确许可后才安装
repo="$PWD"
install_tmp="$(mktemp -d /tmp/kouwen-gnome-v3.XXXXXXXX)"
zipfile="$install_tmp/kouwen-scoped-window.zip"
(cd "$repo/desktop/native/gnome-scoped-window@kouwen" &&
 zip "$zipfile" metadata.json extension.js scoped.mjs CUA-LICENSE.txt)
gnome-extensions install "$zipfile"
gnome-extensions enable gnome-scoped-window@kouwen
# 需在实际自己的 GNOME Wayland 终端，以下会请求明确 consent
cd "$repo"
/usr/bin/python3 -B -m desktop.qa.native_gnome_owned_vision --confirm-owned-vision-and-seat-risk
```

该入口复用原 `native_gnome_owned_pointer` 的实际 GTK3 虚构按钮子窗口；不打开
任何私人文件，不预设用户任务，不使用原旧固定坐标 `execute_fixture` proposal。
先本人亲自输入 YES + 对虚构窗口的真实目标 + 明确仅本次视觉 Key（非 argv/
env，模型最多每次 1024 输出 token）。真实系统弹窗只选本次鼠标，随后本人切到
自有小窗，在 GNOME 顶栏核对码并批准，鼠标放在窗内任意位置并停住，**不要本人
亲手点击**。模型收到实际窗图，选择当时坐标；原输入回执、GTK子窗真实按钮事件
和第二张同窗新图都匹配才提示三项事实；仍需本人看结果，不冒称自主目标已全部
实现。停止或失败不重试，观察系统共享确已结束。有未知释放，保持原阻塞、先
核对系统共享/鼠标释放，不能删除 marker 伪清退。回退后只禁用/卸载这一独立插件
`gnome-extensions disable gnome-scoped-window@kouwen` /
`gnome-extensions uninstall gnome-scoped-window@kouwen`，不动原正式 DSH 或配置。

## 实际软件证据

云内只生成虚构像素/虚构目标、原真实 Host 对象和临时 SQLite；只连接自有数字
127 TLS，真正原 provider HTTP parser 和原 Native GVariant/dispatch/receipt 方法。
设备、选窗、GNOME/Portal OS 回执为明确的替身；无用户屏幕、设备、真实模型/API。

- 父 52240d4 的 10 path exact 实测：Node 7/7（scoped actor source + native
  permission policy）；Python 18/18（动态目标、同原 Scope、两次不同像素位置、
  Stop 前 veto、错落点、hover changed、unknown release、旧 readback）。
- 新实际同入口 `desktop.dsh_visual.test_gnome_live`：5/5 5.772s，两个不同
  动态假图点、实际原 Host 同 Task、两次真实 owned TLS model calls、原位移/按键
  双收据、一次真实替身 DOWN/UP 及新图；拒绝未许可/错选窗、Stop 到真实 write
  gate 前 veto、unknown Close 不复活。最初 fixture 漏初始化虚构 portal drain/lost
  导致两项红；补测试替身实际 cleanup 属性后五项全部实际绿，并再次冻结重复验证。
  未放宽生产 gate。
- 实际 CLI `--help` exit 0；无 Wayland/会话总线 `--confirm-owned-vision-and-seat-risk`
  exit 2，未打开窗口或连接设备。未运行真实 GNOME/GJS/Desktop 或外部 API。

```sh
node --test desktop/native/gnome-scoped-window@kouwen/scoped.test.mjs
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS /usr/bin/python3 -B -m unittest -v \
 desktop.dsh_visual.test_gnome_motion desktop.native.test_linux_owned_pointer_portal \
 desktop.qa.test_gnome_owned_click desktop.dsh_visual.test_gnome_scoped \
 desktop.dsh_visual.test_gnome_live
```

## 原普通独立 Root 的能力接缝（下一候选）

`desktop.dsh_visual.root_visual.present_native_visual_capability(app)`
在现有 GTK main thread 信任入口被显式调用，只做实际本地 GNOME helper v3
元数据检查（GetVersion，无 Request、Capture、Pointer）→本人单独视觉收件方/
鼠标设备风险确认及不回显 Key。取消/不适用则保持普通键盘/麦照常，
不启用任何视觉后台。明确不能使用原 DSH 已登录账号的 Key 或暗中替代收件方。

配置对象 `NativeRootVisualCapability.available()` 表示实际受信配置当前活，
非已授权窥屏。现同一 RootOwner 创建实际本地 Task（原 CAS/原 owner，非 DSH
Session）后，才从锁外 worker `visual.run(app,task,stop,progress=...)`。首次
有界视觉输入仍须实际 GTK main thread 的本目标低风险确认（GLib.idle_add，
旧目标/Stop/晚回执拒）；随后实际 OS/选窗许可。没有新 UI 工作台、选窗期间不
创建虚构窗口；真正由本人选择自己当前正常应用中无敏感/低风险操作的窗口。
这是首期能力，不是正式产品永久逐动作确认；未来明确持续授权的目的是在本架构
延长合法当前 scope，绝不由根模型 proposal 自发给设备权限。

原气泡在同 Task current 时回显固定 `confirming/os_consent/select_window(code)/
selected/waiting_model/reviewing/reading_back/waiting_after_observation`。
没有实际 Task code 投影回执则立刻停止选窗，不能采/送图。这不是权限信号，只是
确保本人能核对正确选择。后四状态来自原 `run_linked` 已记录真实 stage；
无伪造进展。结果增加 `readback_changed`、`model_done` 两个独立事实；只有实际
原 loop 见同源新帧变化后才为真，模型终态+全部 submitted+known release 最多提示
`needs_user_verification`，绝非 user_verified。原 `Stop` 包装实际 root Event；
正常 OS 清退不误设外层 root Stop。进程退出 `close()` 立即否决，`join(4)`
仅在 Host 锁外确认原 worker 已退出；超时/unknown 不声称释放成功。

本追加的实际云端 `test_gnome_live` 9/9 11.707s（原5＋原 root worker实际
projection、拒 native确认、缺真 code 投影、无Wayland metadata setup）。
实际原 Host/独立 Task/TLS/新图/SQLite 无改授权；GTK/OS 真 native 对话框及
正式普通 UI ingress 仍需与 RootOwner 的 visual route/launcher 合并后实机核验。

最终原 claim 收紧：只有 startup 回读到本次同一独占 run/serial 才能投影其
action 收据；同一已经 claim 的 task/revision，即使新 native grant/Stop 也在打开任何
设备前拒绝。末态仅真实原记录 `stopped`（本轮不冒 human done）且同 run 已知
release、submitted、实际同源新图及当前模型 done 时提示人工核对。新9/9 10.288s
实际再验（正例另断言一个新 consent 不能再次打开相同原 task 的 source）。
真实10d正式文字/语音源码隔离联合此前版本新9＋原动态8共17/17 30.472s，
Node7/7 .203s；实际 --help 新开关、离线资产核验混实际授权拒绝，无窗口或服务。
根 worker visual kind/正式 launcher 最后共享代码由原 RootOwner 实施者合。
