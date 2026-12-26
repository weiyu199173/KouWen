# 2.2：GNOME 46 轻量单窗口实际观察后端（独立、只读、需显式批准）

父 `dfbc680d521efb58d6c43b1772ee707a2e2f8df5` / `aaf2dfc670e17d85b2657fc4c34f8ab273ac040a`。原 Linux strict Portal + Freefall locked compile 保留，不误把无物理身份/时间的 PipeWire 流送入 ForegroundScreen。此片另选成熟 GNOME actor **单次同步窗口捕获**：有实际可执行 Shell 插件、GDBus client backend、使用原 ForegroundScreen 的显式只读入口；不另造工作台/执行器，不调用 DSH/tools/模型，也不替换当前正式 P7、捕获/输入授权、WebP、语音或其他外观。**仅源码候选，未安装 GNOME 插件、未启真实捕获，未触用户机或任何真实数据；GNOME 实机许可/源身份/采样与Stop仍待合验。**

## 真实复用与许可

* [Cua WinRects extension.js](https://github.com/trycua/cua/blob/18e31c4ac9b7a61ddeedf1d3efe565252be130b8/libs/cua-driver/wayland-helper/winrects%40cua/extension.js#L879-L956) exact `94205de23f81c4326424c45cb4900e17e93c3ef6`：原API9/10直接 `actor.paint_to_content(null)` / frame-buffer-resource scale 裁剪，`Shell.Screenshot.composite_to_stream` + `Gio.MemoryOutputStream`，非桌面裁屏，原源码 L904–956 直接适配。原实现可接受 id+pid=0、暴露 GetRects 全窗口/全stage Capture/Activate/Move/cursor、为覆盖窗口 clone 保活4秒；原 caller 未绑定本次叩问真实授权，不能把整个原插件注册到用户桌面。只摘真实 actor crop/PNG 方法，**不带 stage、clone、光标、全局枚举、任意 window ID、激活/输入或外部服务**。附原 [MIT LICENSE.md](https://github.com/trycua/cua/blob/18e31c4ac9b7a61ddeedf1d3efe565252be130b8/LICENSE.md) blob `b8b198ce3ebaa22c9f59588a80f9f1875d85b34a`，Copyright (c) 2025 Cua AI, Inc.；保留完整许可 notice。
* [Cua same Shell peer attestation](https://github.com/trycua/cua/blob/18e31c4ac9b7a61ddeedf1d3efe565252be130b8/libs/cua-driver/rust/crates/platform-linux/src/wayland/shell_helper.rs#L157-L204) `69442c8bb21148f5083a7c2dbeda82d4cb1ac755`：helper unique owner == 实际 org.gnome.Shell unique owner、实际 bus UID/PID、proc inode及系统 executable pin、版本查询前后复核。原 Cua docs [action-support](https://github.com/trycua/cua/blob/18e31c4ac9b7a61ddeedf1d3efe565252be130b8/libs/cua-driver/docs/action-support.md#L81) `ee9ddbf9f55f41754e8713ed0d8d801e58a78434` L81 报告其实际 GNOME46 GTK3 31/31、48缩放观察（并含其他输入/AX组件，不代表叩问效果验收）；官方 [GNOME Shell 46.2 windowManager.js](https://github.com/GNOME/gnome-shell/blob/46.2/js/ui/windowManager.js#L401) `dd67b8ea30fd7c9d4e4536c13069f0977a5069c2` 的真实窗口对应 actor 获取方式 get_compositor_private。原 [Mutter 46.2 window.c](https://github.com/GNOME/mutter/blob/46.2/src/core/window.c#L608-L692) `d0126b1b2be20ab5732c188a4eb82b6b0e5e6691` 实际 workspace/unmanaged/position/size signals；[Wayland owner](https://github.com/GNOME/mutter/blob/46.2/src/wayland/meta-window-wayland.c#L666-L677) `bd3e40b91d86e51ce19d0d26300faf2ba8a34e5d` 读取实际选定 MetaWindow wl_resource client credentials。但 MetaWindow 通用 PID 文档提醒 spoofing，不能把任意 PID 当应用真身份；故此片限制 native Wayland、同真实当前 actor、显示/进程/生命周期复核，并仍需实机同版本确认。
* Cua 截至本次额外公开 HEAD `67f9183081a18250f845bc7518f11199fb97b783` 比已审锁18e31多2 commits，仅相关 client shell_helper.rs 改195行，原 extension 未变；不升级其他上游/依赖。

## 实际路径和许可/停止边界

[GNOME Shell 插件](../../desktop/native/gnome-scoped-window@kouwen/extension.js) 限定 GNOME Shell **46** native Wayland、一物理 monitor（不自动降级）；插件另需用户明确同意安装、启用、每次授权。没有插件默认启用器。其 D-Bus 窄接口只有 GetVersion、Request(一次6位核对码)、State、Capture、Stop；无指定窗口ID、全屏、激活、输入、历史/磁盘。Request 不是 grant；Shell 顶栏临时显示当前真实调用者的请求码，用户先切到选定窗口，自己打开菜单核对本机 CLI 码，确认显示的实际当前窗口。只有真实 menu activation 才调用 approve（非公开RPC）。由 exact caller unique bus name、同次 Shell selection actual window/actor对象和稳定 sequence+PID+geometry+scale 绑定；没有授权就不给 target/pixel。菜单仅在 pending/active/inflight 可见。窗口失焦、unmanaged、几何/工作区/minimize变化、锁屏、peer消失、到期或Stop锁存退役；新窗口即使ID相同不接。每次至多45秒/8次同步读取、间隔≥100ms、仅一个 in-flight、不自动重试。原已退役 request 只读固定状态，不能复活。

[客户端](../../desktop/dsh_visual/gnome_scoped.py) 真实 GIO 私有连接复用上一片实际 reply sender/serial/type/FD/长度验证。上一片普通传输64KiB cap 保持，只给此固定 PNG 捕获 reply 4MiB+1024 cap。以 bus daemon查专用 helper 与 org.gnome.Shell 同唯一名、同UID/PID、真实根所有不可组/他写 `/usr/bin/gnome-shell` 进程 exe、proc dir inode和starttime pin，所有观测前后复核；不向替代 peer 发请求。选定 actor 的本机 pid 只读真实 /proc inode/starttime，变化即拒；同实际 geometry/scale/focus在 Shell 侧持续检查。注意 paired code 为本人显式知情选择的单次交互确认，非证明 OS 可抵抗已失陷的同一桌面账号/恶意 Shell 扩展；不得假装超出这一威胁模型。

捕获时现成 actor.paint_to_content 同步画当前 texture、内存读取 PNG；实际 source clock `GLib.get_monotonic_time` 包围真实 paint→PNG，并在 client 验 `call_start_ns <= source_start_us*1000 <= source_end_us*1000 <= call_end_ns`、严格递增 source_start、同选定当前 scope，再解码限 3MiB/4096/16MP/png。真实采样完成是“此刻 compositor 窗口像素”，不是应用已经产生正确效果的证明。原 ForegroundScreen._capture 走实际同步 grab 调用前 stamp，并再次核前后 Surface；此 stamp 是捕获时间的保守界而非异步 arrival。实际 renderer 表面和时间仍须 GNOME设备首验确认；不是通用 PipeWire PTS。所有像素只在内存；无 AttachmentStore、模型、工具或 API，也不读取其他窗。此片绝对 read-only，backend.ready恒false、send抛拒绝；不接入原默认 Platform.open。

Stop 本地即时退休、Shell 释放目标，旧 in-flight encode 即使完成也不可公布，未完成时 stop 返回 false/unknown 且拒新 request，实际任务等待不盲重试。客户端先本地撤销，再 exact 原 peer cleanup，已知 Stop ACK＋private disconnect才算此观察连接确认结束；任何未知向 owner 明示，实际屏幕后端/输入设备停止证明不能从这里推定。用户可直接在 Shell 选单Stop而不等待客户端/网络。同步 RPC 最长1.8秒；若只在客户端撤销而 Shell 正编码，该 in-flight 可能短时继续完成内部本地读取，后续不得发布；真正取消不能冒充 compositor 强行停止。真实产品插入未来要沿原 Scope lifetime/veto 和 unknown-stop gate 把同一用户选窗授权从 selection 持有到操作结束，不自动重开、不因本 QA 设置启用权限。

## 明确选择的下次实机入口（仅在根另获授权后）

云无GNOME/GJS/Wayland/Xvfb，前片自有私有总线试验 EPERM，**未再尝试**。
只读检查实际原机版本/单显示符合后，单独考虑用户批准安装这个只读候选（不注册原 Cua WinRects 或其他宽权限扩展，不换桌面，不自动重启）。标准 GNOME `gnome-extensions` 支持安装自有 zip；若当地命令或 Shell 会话不兼容，停止原路，不能替换用户桌面。以下命令为计划，不是已执行：

```sh
# absolute exact candidate source; create temporary zip, exclude test file.
cd desktop/native/gnome-scoped-window@kouwen
zip /tmp/kouwen-scoped-window.zip metadata.json extension.js scoped.mjs CUA-LICENSE.txt
gnome-extensions install /tmp/kouwen-scoped-window.zip
gnome-extensions enable gnome-scoped-window@kouwen
# If Shell needs relogin, stop and ask the operator; never auto restart.
cd ../../..
/usr/bin/python3 -B -m desktop.qa.native_gnome_scoped_window --confirm-read-only-window-share
```
真实 CLI 只发一次请求+打印核对码；用户亲自选定并批准。原 ForegroundScreen 捕获两次独立当前帧，严格在第一帧之后的新观察及同源核验；只打印完成/未确认，不保存/展示原图、不调用模型、不输入。随后确认实际停止。负验收：不选/取消，切窗/锁屏/关闭/移动，旧actor失效，用户 Stop 与 in-flight，同客户端已知停止、陌生 peer 拒绝。需要用户明示授权于自有虚构测试窗口才能验正例（**不要真实个人屏幕**）；之后再视结果沿正式联合程序。卸载回退：正常停止共享，`gnome-extensions disable gnome-scoped-window@kouwen`，`gnome-extensions uninstall gnome-scoped-window@kouwen`；若 unknown，不宣称清退，用户核验原 Shell 状态。没有配置覆盖/自动安装/默认入口修改。若不允 privileged plugin 或实际 GNOME 46 不提供同 actor/source/clock，就放弃此 opt-in，保既有 Windows/macOS 同步正规 ForegroundScreen 路线及上一 Portal研究；不启全屏/XWayland 根图。

## 实际软件证据与限制

```sh
node --input-type=module --check < desktop/native/gnome-scoped-window@kouwen/extension.js
node --test desktop/native/gnome-scoped-window@kouwen/scoped.test.mjs
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS /usr/bin/python3 -B -m unittest -q \
 desktop.dsh_visual.test_gnome_scoped \
 desktop.native.test_linux_window_portal_transport.ActualReplyBoundary \
 desktop.native.test_linux_window_portal_contract desktop.dsh_visual.test_native_scope.BoundSourceEpoch
```

实际 Node **5/5** .174s（真 scoped.mjs 权限/生命周期方法和提取 crop 算法，actor、texture、clock、Gio sink 只是显式软件替身；未在实际 Shell/GJS 运行）。实际 Python **25/25** .066s（新3＋既有22，无skip），含真本地 /proc/self pin、实际 GVariant/PNG 解码/原 ForegroundScreen.capture/capture_for_review、虚构元数据和程序生成测试像素；未模拟声明真实物理 owner 或窗口。首新测试的 transport 替身漏初始化 fictional peer 字段而红，修测试夹具后全绿（不是实际 GNOME 行为修复）。实际 CLI无Wayland时 exit2，缺明确同意 flag exit2，--help正常；没有连接任何总线。原dfbc six private-daemon cases 未重复。原Cua宽接口不足是静态真依据，未安装运行来制造红；本片实机插件正确加载、菜单激活、真实 texture 捕获及来源 clock/process、真实Stop/实际输入/模型仍待核。
