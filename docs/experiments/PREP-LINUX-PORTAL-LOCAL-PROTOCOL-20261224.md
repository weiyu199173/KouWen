# 2.3 准备：Linux 窗口 Portal 协议的本地类型及 FD 所有权（非真实 Portal）

2026-12-24；承接 [真实实现/许可评估 67cd4de](https://github.com/weiyu199173/KouWen/blob/67cd4de43cb9d5e418ef71a1cd140a5439592942/docs/experiments/PREP-LINUX-SINGLE-WINDOW-PORTAL-SOURCE-20261224.md)。仅冻结 `desktop/native/linux_window_portal_contract.py` 与独立无窗测试（commit **6a6173ef104b366743d27a26a342aa6800f02153**）。两实际文件远端回读逐字一致：
- 逻辑 blob `8f8bc2e518189632923005fdc21f2f1888542c08`
- 测试 blob `b9f04d4e928baa92c4548eaaae8a2d1bb51ea2df`

## 实际环境限制

云系统 Python 3.13、PyGObject 3.50.0、Gio/GLib 与 dbus-run-session 存在。曾仅一次去除 DISPLAY、WAYLAND_DISPLAY、DBUS_SESSION_BUS_ADDRESS 后尝试自建私有 bus，**失败（exit 127）**：只读文件系统，且 dbus-daemon 无法打开监听 socket（Operation not permitted）。未改沙盒/权限、不绕过此拒，不接任何桌面/用户 bus。尚无真实 Bus sender、信号/回调、D-Bus FD transport、Session 清退回执；因此不写未经验证的实际 D-Bus 调用层，也不声称 Portal 已接入。

## 这一次实际软件证据

使用系统 Python/Gio 的真实 GVariant 和 Gio.UnixFDList，执行最终 11 个测试（含多子场景）**11/11，0.078 秒，0 skip**。运行直接编译与上述最终公开 blob 逐字一致的源码，显式移除 bus/display 环境；复现方式是在精确源码目录执行：
```
env -u DBUS_SESSION_BUS_ADDRESS -u DISPLAY -u WAYLAND_DISPLAY \
  /usr/bin/python3 -B -m unittest desktop.native.test_linux_window_portal_contract -v
```
首个 in-memory 测试 harness 误将 unittest 发现放到非 main globals，0 test；第二 harness 缺实际 desktop 包路径，11项其中一处 patch module import 错误。纠正仅 runner 的 globals 与公开基线包路径后 11/11，通过后增加本地 fd 重复 reply 与 typed 字段预算等定向强化，最终精确树仍 11/11（未把早期测试夹具失败记成产品绿）。

逐项实际证明：
- 只构造 CreateSession → SelectSources（WINDOW=2，multiple=false，cursor hidden，persist_mode=0）→ Start → 单次 OpenPipeWireRemote 参数，不执行任何 RPC。真实 GLib 类型及路径：预生成 request/session handle；Response 早于方法返回可等，但精确返回 path 才接受；错误 sender/path/session、重复结果、取消/失败均永久退休。
- v6+、明确 WINDOW 与 hidden cursor 能力，要求唯一窗口 stream、有效 node 和明确正 uint64 pipewire-serial、无 restore token。真实 GVariant 重复 serial 字段、多 stream 含重复/异 node、非法/缺字段/型别/零值拒。**真实 GNOME46.2 的已审响应不含 serial，因此本片会正确拒绝该路径；并非本文已支持真实用户 GNOME。** 后续必须在同 restricted FD 的 registry 上独立认证唯一 object.serial（非 node-only）才能安全兼容。
- 使用真实 Gio.UnixFDList.append/steal_fds 与本进程 os.pipe 验证所有权与本地 close 一次，原始 FD 不受影响。错误 FD type（pipe 不是 socket）、额外 FD/错 index/错 sender/撤回后晚到 FD 均先取得实际本地副本、逐个关闭，实际 fstat 检查 EBADF；不再打开或重发。
- 额外使用匿名 **本进程** socketpair（无监听、无服务、无 bus、无 PipeWire）证实 FD 进入纯“fd_held”状态、禁止继承；Stop、service owner 变化、session Closed、重复 FD 回执均关闭已持有及新到副本；没有任何 FD 读取、外联或可用流。该 socket 类型检查**不是证明真实 PipeWire 受限连接**。本地关闭未知不重试可能复用的整数 FD。合成期限/owner/Closed 只能在此本地协议对象中造成永久退休，不能冒称真实系统撤销已到。
- 这里的 StreamObservation 只有协议所报 service/client/session/node/serial；没有实际进程/窗口 owner、代际、capture timestamp、frame、Surface、Scope、输入权或读取接口；没有任何公开入口或默认 Host caller，也没有真正的授权。远端 Close 结果始终未证（remoteCloseVerified=false）。动态请求/session handle 只供以后专属 adapter 清理，不应写入常规诊断。

## 供下一步使用的精确边界

现有原 Platform/ForegroundScreen/BoundScreen/Scope、模型工具、原 native voice、准备好的首次真实语音 API 候选不变。后续需独立真实 private D-Bus fixture：绑定专属 connection、从 bus 认证 service unique sender、先订阅实际预期 path/interface/member、精确异步取消/Close/Closed、真实 UnixFD transport/late reply/清退、服务丢失等；禁止自动读取默认 bus 或模拟 native owner。真实 Portal 和 PipeWire 也须本人另批准，专属实际自有单窗口 OS chooser。只有真实用户选择、受限 FD 及 registry/serial/reader/时间/几何等独立证据通过才考虑本机预览；不能将共享流直接当真实 Surface/PID，更不增加 RemoteDesktop/键鼠/外发。

本片只完成协议/FD 本地预备证据：真实 Portal 调用、窗口像素、麦克风、键鼠、真 API、用户机均零。
