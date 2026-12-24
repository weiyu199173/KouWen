# Linux 单窗 Portal：旧版 node ID 与 restricted FD registry 的初始代际缺口

2026-12-24，基线 578939a82821f977d062d27fe75901abe2f4f800。**源码复核补充／纠正** [原 Portal 单窗评估](https://github.com/weiyu199173/KouWen/blob/67cd4de43cb9d5e418ef71a1cd140a5439592942/docs/experiments/PREP-LINUX-SINGLE-WINDOW-PORTAL-SOURCE-20261224.md) 的旧协议兼容展望。后续在同 restricted FD 上核唯一 object.serial 是必要条件，然而不是旧版对原选择代际的充分证明。实际无人机调用，无 bus、设备、图像、模型或输入；不改现有严格 v6/serial 本地合同。

## 一、版本固定实际源

- 已审 GNOME backend 46.2 [72d01648](https://github.com/GNOME/xdg-desktop-portal-gnome/blob/72d01648ab872c8d849c298fdd9f4d33b5eb820d/src/gnomescreencast.c#L222-L266)：公开 stream response 有 node ID/source_type 等，无 pipewire-serial。实际用户安装版本未核实。
- 官方 frontend xdg-desktop-portal 标签 1.18.3/1.18.4，`src/screen-cast.c` 回读同 blob `21281cb8167a0aa4929bb7a6304d5856ece53d4f`。[618–687](https://github.com/flatpak/xdg-desktop-portal/blob/1.18.4/src/screen-cast.c#L618-L687) 以 `screen_cast_stream_get_pipewire_node_id(stream)` 取 **数值 ID**，给其 PW_PERM_RWX、另给 core 与 node factory 必要权限，再以 PW_ID_ANY=0 隐藏其余节点；[933–1018](https://github.com/flatpak/xdg-desktop-portal/blob/1.18.4/src/screen-cast.c#L933-L1018) 的 OpenPipeWireRemote 按 session 保存 streams 才建立 remote/设置权限，随后 steal core FD→GUnixFDList 返回。这里不是由 Start 直接交付并固定当时的远端 inode，也没有把原 chooser 的真实 serial 随结果绑定给客户端。
- 新 frontend 1.22.1，`src/screen-cast.c` blob `10371379a0183dabc746adaae8677af4d517eb52`：[678–747](https://github.com/flatpak/xdg-desktop-portal/blob/1.22.1/src/screen-cast.c#L678-L747) 权限列表仍按 node ID；[768–789](https://github.com/flatpak/xdg-desktop-portal/blob/1.22.1/src/screen-cast.c#L768-L789) collection 另保留 backend 报出的真实 pipewire-serial。官方 [ScreenCast v6](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html) 与 [backend 接口](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.impl.portal.ScreenCast.html) 明确 node ID 可在节点销毁后重用，推荐实际序号及 PW_KEY_TARGET_OBJECT，而非仅原 ID。版本 6 的存在不证明任意 installed backend 一定返回字段。

因此：**反例模型**旧 backend 先经 chooser 返回 node 123；在 Start 和 OpenPipeWireRemote 首次 registry 核验之间原 producer 销毁；数值 123 重用。旧前端按早先保存的 123 建 remote 权限；客户端在此新 remote 中只观察到唯一 Node=123、serial=新序号，也不能从这一个瞬时事实推出它就是 chooser 原选窗口的那一代。连接建立后监听 remove 可以防范**之后**的重用，却不能追认建立前发生的重用。未收到异步 D-Bus Closed、一次 roundtrip done、窗口标题/尺寸、Node 名、媒体角色均不能排除此跨服务初始间隙。此为从实际源码和官方 ID 生命周期推出的保守反例，**未在真实 GNOME 触发/利用，不声称是已复现漏洞**。

## 二、下一受限 FD reader 的准确绑定及清退契约

参照官方 [PipeWire Core API（1.2）](https://docs.pipewire.org/1.2/group__pw__core.html)、[Registry](https://docs.pipewire.org/group__pw__registry.html)、[global/global_remove events](https://docs.pipewire.org/structpw__registry__events.html)、[roundtrip 教程](https://docs.pipewire.org/page_tutorial3.html)、[native protocol/object serial 唯一性](https://docs.pipewire.org/page_native_protocol.html)：

1. 仍只接受原明确本人单 WINDOW、无 persist/restore、可信 native chooser caller、唯一 session、当前原任务/期限与真正服务 unique sender。v6 的 Start 必须带正值真实 serial，记录同时返回的 node ID。只有实际 OpenPipeWireRemote 返回的 FD 可供下一步骤，不能用 pw_context_connect 默认 socket 再去查；不读任何帧。
2. 一次移交该 FD 给 `pw_context_connect_fd`（按官方约定其失败/断开处理 socket 所有权，不在未知处重关可复用整数）。保持专属 core/registry/connection 世代，先装 core error/done、registry global/global_remove listener，再 `pw_core_get_registry` 和独立 `pw_core_sync(PW_ID_CORE, seq)`；等待精确 core id 与本次 seq 的 done，证明先前请求和事件轮转，不假造全局原子冻结。
3. 初次枚举只核必要 Node type/id/PW_KEY_OBJECT_SERIAL、权限与唯一性，不保存其它对象元数据，不绑定其它 Node。要求实际返回 node ID 与 producer-backed serial 两者在**这一个受限 core**中唯一同一对象，且正值、完整十进制 uint64。重复 serial/同 ID replacement、缺字段、额外未预期可见捕获节点、registry remove、server error、丢帧/未知 link 或过期均退。今后的 reader 实际 target.object 以 serial 连接、node.dont-fallback 与 node.dont-reconnect 启用，不尝试默认 node、重连或自动切换。此前后依然保持 Portal 关闭/当前性监督。
4. Core barrier 不是 D-Bus chooser 屏幕事务，也不是实际 window PID/代际或跨模态时钟。受限 core 的 global serial 只在原服务连接下有意义。旧数值 node 仅单独唯一，无法绑定 Start 时的原 producer，因此不能补齐缺失 serial。仅当未来有另经独立审查的**可信 backend/Portal 对同一次 chooser 原生产对象及序号的关联证明**（不能取用普通客户端自述、标题、属性或绕过用户对话）才考虑兼容旧回复。在此以前对旧 46.2 路径只报告能力缺口、**零实际像素**；不降到 node-only 也不读完图再决定。
5. cleanup 独立检查实际 native/Portal 会话与 restricted core 的释放，失败/未知保守停，不重用 session、FD、node、serial；不将 PW_CORE done/关闭返回称系统实际键鼠释放。RemoteDesktop/EIS、原 ForegroundScreen/BoundScreen/Scope/PID-gate 保持不变。

后续先做实际无 GUI 私有 D-Bus/FD transport 与 typed PipeWire helper 的隔离协议测试；分别覆盖原 v6 serial vs registry 确切一致、错/重复/缺、在 first fence 前旧 ID 复用（无源 serial 必须拒）、绑定后移除与重建、旧 portal 不支持、明确 Stop/失联。现云启动私有 D-Bus 已被 socket 权限拒，不绕或重复，也不通过本次研究操作本人机。真实安装版本及本人选择自有窗的正式测试仍待另行批准。此补充不作任务阶段验收。
