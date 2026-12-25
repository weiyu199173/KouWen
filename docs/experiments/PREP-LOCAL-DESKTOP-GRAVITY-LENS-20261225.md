# 黑洞周围真实桌面背景引力折射：Linux 方案边界（2026-12-25）

用户要求的是小黑洞附近原本真实桌面图像的局部动态弯曲，而不是一整块装饰背景或把黑洞自身的流光称为真实桌面折射。本记录仅审公开源码与接口；没有打开显示、采屏、录屏、安装扩展、修改系统、开麦、输入、模型调用、启用新权限或改生产代码。用户机实际 GNOME/Mutter 版本、扩展兼容性和性能未核，以下 46.2 是固定源码参照，不等于用户当前版本。

## 哪个技术可行

| 路线 | 实际能做 | 本项目选择 |
|---|---|---|
| 原透明 GTK/WebKit/XWayland + WebGL/CSS | 只处理原应用文档、程序生成的纹理和自有绘图；其他窗口最后由桌面合成器合成。透明不供应他应用纹理给 WebGL。 | 现有无采屏黑洞和薄透流光继续可用，不冒称折射真实桌面。 |
| GNOME/Mutter compositor 内局部效果 | 合成器本身已经拥有真实场景目标，在正确的绘制顺序下可就地局部 GPU blit 后重采样。 | 真折射首选研究路线；版本限定、另行明确授权的独立外观后端，默认关闭，暂不开发/安装。 |
| ScreenCast Portal + PipeWire | 用户明确选一个窗口或显示器，应用取得该流的受限 FD。公开通用接口没有“随小球移动的小圆区域”源；局部 crop 仍然先收到了整个已选来源。 | 不能为装饰新开整屏或绕过已有单窗口权限。未来若有明确合规的视觉任务来源，仅在严格来源/用途和当前性证明下共用采集层，不从普通球渲染器读取真实桌面。 |

依据：Wayland [协议与模型](https://wayland.freedesktop.org/docs/book/Protocol.html) 的 Surfaces 与 [合成架构](https://wayland.freedesktop.org/docs/book/Architecture.html)；[W3C Filter Effects §2.1、§3](https://drafts.csswg.org/filter-effects-2/#BackdropRoot) 的输入来自同文档的绘制内容（现为工作草案）。CSS backdrop-filter、透明 GTK、X11/XWayland root 访问、WebGL 或伪造一张深色星空均不是原生 Wayland 桌面像素折射的权限来源。

## 具体官方源码参照，不复制受限代码

- [GNOME Shell 46.2 shell-blur-effect.c](https://github.com/GNOME/gnome-shell/blob/46.2/src/shell-blur-effect.c)（文件为 GPL-3.0-or-later）：`update_actor_box` L301–344 从 actor 的实际变换尺寸及 stage view 的偏移、缩放计算矩形；`paint_background` L406–448 从当前 paint framebuffer 用 Clutter blit node 向对应离屏纹理复制真实底层区域；`shell_blur_effect_paint_node` L562–638 在背景处理后绘制 actor，失败退化为原 actor。它实际支持背景模糊和亮度，不提供自由 UV 位移。背景更新的 repaint 成本不能直接缓存/忽略（L539–559）。这是合成器内 GPU 局部读取、正确绘制顺序和清退的真实机制参照。
- [GNOME Shell 46.2 shell-glsl-effect.c](https://github.com/GNOME/gnome-shell/blob/46.2/src/shell-glsl-effect.c) L15–74、L124–134 的 `Shell.GLSLEffect` 操作 ClutterOffscreenEffect 提供给它的 texture；[Mutter 46.2 ClutterShaderEffect](https://github.com/GNOME/mutter/blob/46.2/clutter/clutter/clutter-shader-effect.c) 也是离屏 actor/GLSL effect（LGPL-2.0-or-later 文件声明）。给透明应用或空 actor 加 shader，不会自动得到其后的整桌面；把 blur effect 和 GLSL effect 随意叠加也未证明可获取正确 backdrop。必须实证一个正确合成阶段、局部区域纹理和自有球排除，不能把全 stage offscreen 后再裁当局部。
- [KWin v6.0.5 MagnifierEffect](https://github.com/KDE/kwin/blob/v6.0.5/src/plugins/magnifier/magnifier.cpp) L63–65、L80–128（GPL-2.0-or-later）：官方放大镜选择局部区域、以现 render target blit 到 FBO 再绘 texture，证明同合成器局部重采样是实际可用技术思想。它不是 GNOME API，也不是黑洞本身；KWin [桌面特效](https://develop.kde.org/docs/plasma/) 可作为另一个独立后端的将来参照，不能通过换桌面或安装 KWin 解决当前 GNOME。 [KWin blur](https://github.com/KDE/kwin/blob/v6.0.5/src/plugins/blur/blur.cpp) 实际发布 X11 blur region property/Wayland blur manager，不能泛称所有 X11/Wayland compositor 都支持此协议。
- Wayland 官方 [ext-background-effect-v1 暂行协议 XML](https://gitlab.freedesktop.org/wayland/wayland-protocols/-/blob/main/staging/ext-background-effect/ext-background-effect-v1.xml)（[可读镜像](https://github.com/wayland-mirror/wayland-protocols/blob/main/staging/ext-background-effect/ext-background-effect-v1.xml)）capabilities 唯一目前为 blur，作用于客户自己 surface-local region，没有自定义位移 shader 或回传背景像素。[现代 Mutter main](https://github.com/GNOME/mutter/blob/main/src/wayland/meta-wayland-background-effect.c) 确实有相应实现；固定 [46.2 注册源码](https://github.com/GNOME/mutter/blob/46.2/src/wayland/meta-wayland.c) 不见该接口。当前本机是否有相应能力未知；不可把新协议或 XWayland property 当作已支持。
- GNOME [扩展架构](https://gjs.guide/extensions/overview/anatomy.html)、[兼容变化](https://gjs.guide/extensions/overview/updates-and-breakage.html) 和 [review guidelines](https://gjs.guide/extensions/review-guidelines/review-guidelines.html)：扩展执行于桌面 Shell 同一进程，具有远大于普通 app 的能力，错误会影响桌面，并需版本匹配及 GPL 兼容许可/归属。当前仅技术选择，绝不未经同意安装、自动启用、修改 Mutter 系统包或把 GPL 实现直接拷入 MIT 核心。若后续确需 compositor 内原生小效果/单独扩展，需另行评审实现、分发许可和最小生命周期；没有已证可直接调用的 GNOME 任意 backdrop refraction 插件。嵌套 GNOME Shell 也不是完整隔离环境，应先用明确隔离的合成测试桌面/虚构格线，不连接现用户会话。

## 最小实际设计方向

当前 ed9b322 视觉保持默认无任何屏幕采集。若后续用户明确愿意选择只在本地合成器内渲染、且指定 GNOME 版本的可选效果，可按以下狭窄合同评估；并不是现在获得任何权限。

1. 权威只接受当前实际浮球的 owner/generation、已核球中心、渲染大小/实际显示器逻辑矩形及可见状态。复用已有 Linux native orb box/placement 接缝（B 独立拖动修复 0d162a24），不轮询全局鼠标或把屏幕中线变成球位置约束。只传有限视觉几何/开关与撤回，不设接收像素、输入或模型接口；失去实际 owner/current 则直接关。首片限制单显示器，屏边裁切，混合缩放/跨屏/尺寸不明即退，禁止读邻近显示器。
2. 先在完全虚构的格线/滚动文字测试素材证明一个外半径约 120–160 逻辑像素、中心黑洞遮挡、边缘连续恢复原图的 radial UV displacement；位移例如最多 8–12 逻辑像素，预留同等有限 guard band，绝不 full-screen shader。真实效果仅在合成阶段已知底层 framebuffer 的局部矩形被拷到本地 GPU FBO 后做一次有界纹理重采样，球/自己的气泡与系统保护 UI 不进入该背景纹理再画，精确排除自身反馈/旧图残留。具体光学算法为建议、尚无生产代码和画质证明。
3. 无 CPU pixel readback、截图文件、缓存历史、剪贴板、IPC texture export、OCR、外发、模型调用或额外采屏权限；不把这种本地显示能力兑换为任何视觉/输入许可。实际底层任意可见窗口依然涉及敏感信息，应向用户明确风险，不声称能识别所有网页密码框/私密 app。锁屏、安全/权限面板、系统场景未知、owner 失效、隐身、关、切桌面、捕获上下文丢失或超性能预算就停止、释放纹理与信号，重开不悄悄恢复。
4. 外围 effect actor 不可拾取、不拿焦点，不新增透明载体大矩形或修改当前原生 XShape；球按钮和气泡原区域不扩大。图像被弯曲，但真实输入坐标仍然属于底层应用；不做弯曲后的坐标映射，不拦截或生成键鼠。在用户要点击外缘真实控件时应先回到 identity 或临时关闭该视觉（不装全局抓键/接管）。如果无法在实际 compositor 确认保护层、点击不误导、球与其它内容正确绘制顺序，即不启用。
5. 真正屏幕视觉任务的图像必须是原未变形画面。若 ScreenCast/其它视觉 source 可能采到合成后的折射，必须在视觉读取、操作验证期间禁用该装饰，除非已独立证明 capture 必然取其前级原图。不得把扭曲后的图当独立核验或误导 DSH 的坐标。普通用户界面、同官任务、原单权威保持原样。

性能只给设计预算、非实测：选 R=140、guard=12 的矩形约 304×304 逻辑像素；1× RGBA8 一纹理约 0.35 MiB，2× 约 1.41 MiB，两纹理约 0.71/2.82 MiB（未计 GPU 对齐、读写/混合、其它资源）。局部 damage 驱动，运动参数动画另设低频上限（起始 12–18 callbacks/s），没有独立持续全屏采样；背景变化时不能用旧桌面帧冒实时，应根据实际合成负荷关掉效果而非维持错误缓存。优先硬件、无读回；软件/unknown、continuous repaint、卡顿超预算落回原透明装饰。现已知 WebKit 黑洞硬件 draw counter 17.6/s 不是显示器 FPS 或合成器性能，新后端需比较原球、球+局部效果，自己的 GTK/WebKit CPU/PSS，compositor 增量 frame time/掉帧、可用只读 GPU 热数据；现未测。不创建两份球渲染器，不把低分辨率整体桌面误称低风险局部采样。

## 与现有未来视觉链关系（不得借装饰提权）

[ScreenCast v6](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html) 公布 MONITOR=1、WINDOW=2、VIRTUAL=4，CreateSession/SelectSources/Start/OpenPipeWireRemote 生命周期；明确的源/会话、受限 FD、撤销/Closed、`pipewire-serial` 才是必要绑定。窗口流通常缺全局 position，不提供该窗口之下的完整合成场景、更不是原生窗口 PID/owner。旧后端仅给 numeric node ID 时存在复用代际歧义，仍保原拒绝/未知，不为了装饰退级。已有项目 `desktop/native/linux_window_portal_contract.py` blob 8f8bc2e5 只是离线 D-Bus/UnixFD 协议和唯一 stream 观察契约（没有真实 transport、pixel source、Surface 或控制）；`desktop/dsh_visual/x11_client_metadata.py` b7255a10 只 XRes 元数据，不证 owner generation；`desktop/dsh_visual/__main__.py` 76a6f654 的 Linux open_screen 仍返回旧 `desktop/control/x11.py` root grab（不同于 Wayland 合成器），绝非本片可复用背景像素入口。未来可复用当前视觉的只读生命周期/true owner/撤权/FD 清理概念，但用途仍须单独明确；不为装饰开启任何 portal、不挪用已批准单窗口源、不放宽原 ActionGate 或 Scope。

Freefall 固定公开 5b2430（[MIT](https://github.com/walidboulanouar/freefall/blob/5b2430/LICENSE)）[Linux client docs](https://github.com/walidboulanouar/freefall/blob/5b2430/clients/README.md)、[portal.rs](https://github.com/walidboulanouar/freefall/blob/5b2430/clients/linux/src/portal.rs) L47–137、[portal_dbus.rs](https://github.com/walidboulanouar/freefall/blob/5b2430/clients/linux/src/portal_dbus.rs) 与 [x11.rs](https://github.com/walidboulanouar/freefall/blob/5b2430/clients/linux/src/x11.rs) 证其单窗口/整屏分别用 Portal 或 X11 Composite/root，当前 Wayland 不能枚举/遮挡密码管理器窗口。其局部来源识别、失败清退思路可用于未来任务视觉，但旧 portal `link_target` 容许无 Start serial 的 node 匹配/从当前 registry 推 serial，不能修补之前本项目已记录的同 FD 代际证明缺失；`private_window` 也明确依靠用户选窗、不证明实际 PID。Freefall 捕屏–Brain–model/RemoteDesktop 运行不是装饰后端，绝不启用。

验收首先无真实采屏：虚构格线只测局部连续弯折、区域外不变、边缘裁切、自己的 UI/下层内容无反馈拖影、取消后一帧恢复及无额外 IPC/输入。之后才由本人另行授权的真实原生合成器演示；在敏感场景、连续背景变化、锁屏和拖动中分别验证清退、画质/延迟/穿透。此研究不改变正式 R7/7×8 验收结论。