# 联合真实验收准备：原官方配对浮球的 GDK 输入区域与连续拖动

父 `787835b6323229fe32527917b464b46a3a017d07` / tree `77a1902c738c5ba0f77b9d7a8a6842cb32dca16a`。本人最新明确真实基线仍会点不到，要求停止单项实机 A/B、统一准备当前所有可联通体验及原动画。此次独立云端软件改动；不运行本人电脑、实际原生窗口、鼠标/录音/屏幕或 API，不新建工作台、不改变官方 P7/Stop/音频 consent 或真实权限和预算。**真实用户曾见 baseline 失败；GDK 及本联合新版本尚未真实验收，不能推定是已修实机故障。**

## 精确生产迁移

* 既有正式 `desktop/native/linux_overlay.py` 在该父为 `63c3e8e9e10d3d0c7cf01f223715c385b3ba693e`，尚未含先前独立 b437 的几何修补。真实原 `_run` 原测试同一像素跨中线的旧失败仍实证：实际载体先跳 **332px**（要求 ≤2），不是用新的假几何来证明旧红。复用已独审 [b4375d289e0774e2980b81df1294d5c3ba6cb7a1](https://github.com/weiyu199173/KouWen/commit/b4375d289e0774e2980b81df1294d5c3ba6cb7a1) 原生产 overlay blob `cff45ea12137f546f9c4017f51c9ed3ee68613fc` 的全部实际几何差量（并非从旧预览重置当前 WebKit/Host/语音/焦点）：真实 WM origin / local pin 先后、单 placement epoch、真实 ACK 与同 pin 有限保留第一 orb 区、旧控件/不明 scale/allocation/origin 清旧形、定点恢复 report、严拒旧 gesture serial。同步原三项新增几何测试以及原 anchor 测试的可靠 pin 界面夹具，原断言不削弱；与当前原 `LAYOUT_BODY`、点击/玻璃条、三泡、Stop 共用同 WebView，形状不扩大。默认原 XShape writer 保留，但几何使用已验证 b437 修补。
* 复用 [2812f187a49bd071bba6570fa254e1d63599886b](https://github.com/weiyu199173/KouWen/commit/2812f187a49bd071bba6570fa254e1d63599886b) 已独审自有 GDK3 部件 `gdk_input_region_trial.py`（3cb0d222…，仅修改说明为此次显式正式模式），以及 `x11_pet_shape.py` 的 `own_region_rows` 严格本窗口只读矩形 ABI；不取旧诊断、只读演示 launcher、旧美术/资源。通过原 GDK3 `gdk_window_input_shape_combine_region` 在同一真实 own GdkWindow 更新区域并同步，PyGObject 仅锁 3.48.2 / 3.50.0 已核 `__gpointer__` Capsule ABI，查 Python 与 C 双重 own wrapper/display/XID/未销毁，严格 GTK/view/C scale=1，无任选外部窗口。Cairo 精确使用**原** `spans` 像素并集，空为非 NULL 空 Region；每次真实写后用原私有 XShape 连接核**完全相同的并集**，只读不双写，矩形仅在本机内存比较，绝不向 Host/日志披露。X server readback 不是 GNOME/Mutter picking 或真实物理点击 ACK。GDK 模式失败即关闭原浮球走原 `serve_native` cleanup，不能退回宽区域或自动切换 Xext、raise/focus、放宽触发；未知新 scale/owner、失败 readback 拒，即使在正式图形显示后。已有认可材质、高档像素/帧/状态动画、原 renderer 硬件 fallback 独立不变（本轮未加载或重画该资源）。
* 仅正式 `desktop/qa/native_official_companion_text.py` 添加 `--orb-input-region {xshape,gdk}`。默认 `xshape`，不会自行选择 GDK。本人明确下一联合测试时可在原真实配对启动命令**追加** `--orb-input-region gdk`，同时保留已选 `--orb-renderer three --three-archive <已验官方 r180 tar> --orb-quality high` 和原单独正式文字/语音授权模式（本参数不是模型/API/音频授权）。GDK 依赖或 ABI 未核在官方 App spawn 之前明确拒绝，不自动切换；运行中失败关闭原浮球而不宣称活动任务完成。若需回退，应本人明确重新启动原默认 XShape（但其此前真实基线有失灵），不是自动重起官 App、重发任务或弱化透明穿透。offline `--verify-local-assets` 不接受 GDK 实际模式，不自启 GUI；预览脚本未改，也不需要再进行只读单项 A/B。

## 实际软件证据

原生产 787 的精确旧模块 + 原 b437 `NativeDragStability.test_actual_runner_no_middle_line_jump_or_queue_of_stale_reflows` 在实际 `_run` 软件夹具 **1/1 预期红**：`332 not less than or equal to 2`，无设备。初次新增 GDK 联合夹具遗漏真正 placement serial ACK（几何一致不等 ACK，第二次已缓冲拖动还未消费）；修正夹具实际送当前 serial 并保第二手势、旧 end、中心不跳、消费先于真实 ACK 拒等断言，不改变被测生产几何。其后最终实际原 native/Host 定向 **49/49**，3.359s，exit0，无 skip：含既有软件真实 C libcairo 非 NULL 空以及精确 union、实际本地 CPython/PyGObject capsule（未开真实 Gdk Window），原真实 `_run` 单 writer、连续 drag/edge/retained pin 当前 ACK、失效 scale/readback 的清旧/关窗、实际原 `serve_native` 本机临时 SQLite Host 退出并不生成 DSH task；原真实 P7 Host+127.0.0.1 提交/回执软件夹具；高画质与语音选择的实际 CLI 顺序以虚构 AppImage/r180 验证未知 GDK 先于 official process、无 fallback。未使用真官方应用、人物音频、Desktop 配置、Key 或 GUI。

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS /usr/bin/python3 -B -m unittest -q \
 desktop.native.test_gdk_input_region_trial desktop.native.test_linux_orb_anchor \
 desktop.native.test_linux_drag_stability desktop.native.test_linux_native_pin \
 desktop.native.test_linux_repeat_drag_recovery desktop.native.test_linux_overlay \
 desktop.qa.test_native_official_companion_text
```

额外原本机离线/配对启动闭锁四项 **4/4**、0.072s（`desktop.qa.test_official_local_assets.OfficialAssetCheck` 的 `test_actual_offline_original_webp_and_explicit_failure_messages`, `test_check_only_refuses_launch_profile_task_and_mixed_visual_options`, `test_actual_paired_launch_reports_existing_admission_blockers_without_starting`, `test_explicit_alpha2_offline_lock_and_no_pairing`）。本轮云未重新获取实际 r180 tar、不假称重验材质/帧率/实际 GTK input shape。原 `three_renderer.py` b0457ec0、`pet.js` 6fbe0a9e、`three-orb-scene.mjs` c6c3ff29 精确父原样，B 后续组合其他既有功能但只需摘本候选实际 native 路径及原 launcher 的三小 hunk、保持 A 的最新生产语音/文字。下一次仍需经本人一次联合真实点击/多次拖动/切 DSH 前后/空白区域/各态及真实规模在场核验，不能将正常区域读回、软件信号或 GTK 计数作真实输入路由成功。
