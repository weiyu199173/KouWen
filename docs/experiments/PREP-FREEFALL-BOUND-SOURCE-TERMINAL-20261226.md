# Freefall 当前帧槽融合：原私有屏幕来源的终止锁存

基线 `8e91511d3f64ebe3c1a5efa610d3484c7516eba2` / tree `9a473be5973f0e35ec3d6e339d8a70e9362a4e83`。本片只收窄真实既有 `desktop/dsh_visual/pet_scope.py::BoundScreen` 的生命周期；不添加设备、服务、入口、权限、模型、第二 Brain、下发或输入范围。云端纯软件，以虚构 PIL 像素/原 Native 类和既有自有测试夹具执行，无用户显示/麦克风、真实凭据或服务。2.2 仍待真正设备验收。

**上游精确来源。** [Freefall a85dec96](https://github.com/walidboulanouar/freefall/tree/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a) [`clients/linux/src/frames.rs` L176–228](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/clients/linux/src/frames.rs#L176-L228) blob `a3fb4c0508e5d5d2575e80ecfb2080ef1f9f497a`：FrameSlot 在私有帧无效/尺寸或格式重新协商时放弃旧缓存，终止时清旧并拒绝后续 put。Copyright (c) 2026 Freefall contributors，[MIT LICENSE](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/LICENSE) blob `87ad63f884afba7ccea1ef3dade5e8a0885d172f`；本片在原 Python 对象上独立适配该生命周期思想，不复制 Rust 源码、第三方二进制或新增依赖。既有 `desktop/native/linux_window_portal_contract.py` 已具 WINDOW-only、multiple=false、persist_mode=0、同 session/serial 先核再 remote、取消终止无重试、失效 FD 本地清理；其明示并无实际 Portal/帧/进程物理 owner 证明，因此不重写、不启用或声称 Linux 捕获已通。不搬 monitor fallback、自动 restore、全 session RemoteDesktop/input、AT-SPI owner 推断、无真实源时间的缓存 readback 或 tiled GPU 路径。

**实际旧反例。** 原 `BoundScreen.current()` 在采样 generation/owner 变化之后只关可选 References，短路跳过 `ForegroundScreen._current()` 清 frame；同一可见 IDs 恢复后 `current()` 和 `review_target_is_current(old)` 都重新为真，`raw.frame is old`，仅一帧抓取。原 raw 内层 owner 更换也可能只清一次旧帧，外层原来源再次获准；抓图期间已观察 STOP，活动布尔恢复后，原在途抓图仍返回 Frame。不是未经观察切换的证明，不宣称真实用户曾触发。

**最窄实现。** 每个原 BoundScreen 唯一不可复活的本地终止 Event，已观察归属/活性未知或丢失、失败的真实采集/独立本地读回、持有帧内层原生重核观察失效时先锁存再清原 `raw.frame`/`raw.surface`/`raw._review_frame` 和 References；在途反馈/恢复相同 ID 不重开、不再取帧、复核或发新 presence/owner 调用。过期旧 Frame 参数不伤同一未退役来源当前的新 Frame。正常独立新来源仍可开始。保留原 owner/scope/readback 的原生采样、原绝对期限、原动作/效果/未知释放账本，仅将此 Event 作为本地附加 veto，不以它冒充 OS 关闭、效果回执或实时 lease。不能从两个相等的采样证明期间没有变更，也不能收回已送出的请求或保证其他调用者持有的不可变字节已擦除。

**实际验证（本轮隔离云，Python 3.13.5/Pillow 11.1/Gio-GLib 本机包）。** 旧代码装入原模块 + 同一最终 `BoundSourceEpoch` 八项：7 项真实失败、正常新 frame/旧参数一项通过；曾观察 generation 后旧帧同对象恢复仍 true（grabs=1）。修后全组 62/62，2.613s，exit0：

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS /usr/bin/python3 -B -m unittest -q \
  desktop.dsh_visual.test_native_scope \
  desktop.qa.test_owned_window_readback.Boundary \
  desktop.control.test_readback_scope \
  desktop.native.test_linux_window_portal_contract \
  desktop.native.test_takeover_scope_projection
```

第一次广组因只读沙箱无法创建临时虚构 SQLite 出现 19 个 setup error；经允许临时写入的隔离云同命令全部通过，未改测试权限、断言、逻辑。最终运行有既有 SQLite Connection ResourceWarning，exit0。八项跨原消息/图像生命周期的实际 Python 测试包括阻塞中途观测撤退、generation/owner/内层失效、坏 grab/readback、未知 origin 采样、旧 frame 参数正常拒且后续真新来源可以开始。其余 54 项为原定向回归；只使用软件替身和本地 SQLite/GVariant/FD，原 Portal 协议状态和独立捕获时钟门未改。没有开任何实际设备、用户桌面或 provider。

**未验与后续。** GNOME 原真实 Portal/PipeWire source 的物理窗口身份、序列与真实采集时钟、源退役与 OS 已知释放、GPU tiled DMA-BUF、同一真实 DSH 的临时像素入口仍需要分别核实；不可将此 Event、逻辑 SourceWindow 或帧序号冒作那些实际证据。此候选回退为精确父 commit；此变更没有悄悄扩大平台或模式准入。
