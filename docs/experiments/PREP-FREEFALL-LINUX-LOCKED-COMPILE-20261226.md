# 2.2：完整 Freefall Linux 库锁定编译及本机捕获接缝

基线 `a58eee211af6f73db6e8cddabda42166d06fedab` / tree `0359205c603b02c1177090ff4d24bac396acfccc`，含原已独审来源终止锁存和完整上游 gitlink `upstreams/freefall`。用户要求保留完整上游，按需复用现成成熟模块，不重造第二 Brain/工作台。仅隔离云编译，真实上游完整源码已一次 materialize；不改 gitlink / 上游文件、用户桌面、DSH/语音/权限、主线，不开启真实 Portal、PipeWire 会话、屏幕、输入、模型或 CLI。**编译、API 类型接缝成功；2.2 实际设备闭环仍未验。**

## 一、实物源码和工具链

* 完整 [Freefall HEAD a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a](https://github.com/walidboulanouar/freefall/tree/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a) tree `6769dd6b904392d29df7d05a279672c158c97f16`，1051 tracked entries，0 缺失、0 工作树改动；其正式 v0.3.1 tag 88520b2 与此未标版 HEAD 不同。本次同一上游物料原路径真实编译，无再次抓取。`clients/Cargo.toml` blob `63f1c24e8e96602ba3a520688bd3100d73faa35d`；`clients/linux/Cargo.toml` blob `986965093a38b822f413f7cf8cb1b7da087711b8`；`clients/Cargo.lock` blob `a631ee53c23e887882c9739359e6c2b0f86cb98e`（build 前后相同）。上游 [CI](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/.github/workflows/ci.yml#L160-L172) L22、L160–172 和 release L29、L187–192 固定 Rust **1.98.1**、PipeWire dev、clang，而 Cargo workspace 的 `rust-version=1.85` 仅最低约束。
* [官方 Rust 1.98.1 release manifest](https://static.rust-lang.org/dist/channel-rust-1.98.1.toml)（2026-09-03；使用同官方 `.sha256` 验证 SHA256 `a7c8774a5fd8441c997d94c029776cbc5eb111e9d72ab5d256fa69866644347e`；无第三方镜像/安装脚本）。`x86_64-unknown-linux-gnu` 实际仅以下三个固定组件，逐文件长度/hash 核实后提取 tar 中同名组件目录（rust-std 内组件名 `rust-std-x86_64-unknown-linux-gnu`）至私有共同 sysroot，未运行 `install.sh`：

| 官方 `https://static.rust-lang.org/dist/2026-09-03/` 组件 | 字节 | SHA256 |
|---|---:|---|
| `rustc-1.98.1-x86_64-unknown-linux-gnu.tar.xz` | 79727616 | `e974f036b28565f37c0f3bd92ddefa809bee16c04f9dcf07b9ed96e05aaaf7c4` |
| `rust-std-1.98.1-x86_64-unknown-linux-gnu.tar.xz` | 30715684 | `fa3ff450172a16c026944030230c5069947af93c728d9179971d44e5e0cfb561` |
| `cargo-1.98.1-x86_64-unknown-linux-gnu.tar.xz` | 11662108 | `ea1de9f9e23107d97ee2b41a72c552f34064a593da503789218387aee59f3ba4` |

实际 rustc `1.98.1 (48a229cea 2026-09-01)` LLVM `22.1.8`，Cargo `1.98.1 (797e8a9bc 2026-08-05)`；Debian trixie 13.7 amd64 云环境，GCC 14.2.0、glibc 2.41；已有 libclang19 `libclang-19.so.19` SHA256 `a376ffcb5b1714685f7deec6ba344cf5e1eadde83c7ccb74bd557d75f9096b6d`。初始无Rust/Cargo/clang 命令、PipeWire/SPA pkg-config+dev头，无 Wayland/D-Bus 会话或 Xvfb。已用 [Debian 固定签名 snapshot](https://snapshot.debian.org/archive/debian/20261221T000000Z/dists/trixie/InRelease) InRelease 验当地 Debian archive keyring（GPG verify exit0，三个 VALIDSIG；其中 trixie archive `B8E5F13176D2A7A75220028078DBA3BC47EF2265`、trixie stable `41587F7DB8C774BCCF131416762F67A0B2C39DE4`）。签名覆盖 Debian 13.8 index `main/binary-amd64/Packages.xz` 9679304B、SHA256 `be3d7d96a040eda0505c1808cccc67f183bbc05dff0842c50f88e6c396557412`；仅取索引内以下四个 `Filename` 的 exact SHA256/size，`dpkg-deb -x` 到私有 sysroot；没有全局 apt 或 maintainer 脚本。实际 pkg-config PipeWire 1.4.2、SPA 0.2，已有 GCC/C runtime 和 libclang19 使用云系统现有资源。

| snapshot 下 `Filename` | 版本 | 字节 | SHA256 |
|---|---|---:|---|
| `pool/main/l/llvm-toolchain-19/libclang-common-19-dev_19.1.7-3+b1_amd64.deb` | 1:19.1.7-3+b1 | 739932 | `4018e40e2d4144fe38c45822e68cca63c1bf6c7872c3073ebb262ad4b2f9b8bc` |
| `pool/main/p/pipewire/libpipewire-0.3-0t64_1.4.2-1_amd64.deb` | 1.4.2-1 | 289872 | `68522d7dff91b0f759fe58e685e19422bc2bb43dc8d6fd41f025954da09a3d0f` |
| `pool/main/p/pipewire/libpipewire-0.3-dev_1.4.2-1_amd64.deb` | 1.4.2-1 | 73604 | `6f7f4c555b6ce362ff556e7f063f92e878510564de434d56a0ded73788e83bd1` |
| `pool/main/p/pipewire/libspa-0.2-dev_1.4.2-1_amd64.deb` | 1.4.2-1 | 118724 | `7d8d46d5a98a031373d01eb74c2a1e40152294bbcaf6fb9320f88648cfde44bd` |

## 二、真实锁编译与接口类型检查

在独立私有 `D` 中准备上述 compiler（`D/rust`）、系统头与链接库（`D/sysroot`）、Cargo home/target/home/tmp，不写完整上游源码 `S`。首次 `env -i` 未带云标准代理导致 index DNS 失败 exit101；不从失败推断 crate 版本不兼容。再次使用云常规代理（不带用户/服务 Key），核官方 `https://index.crates.io/config.json` 的 crate 下载源为 `https://static.crates.io/`（无需认证），执行原 `--locked`，仅 Linux lib target，原 lock 未变化。实际 Cargo.lock 173 package records（166 registry packages）；实际下载缓存 136 个 `.crate` 逐 SHA256 与 lock 全数一致，没有不匹配。以下为可复建核心命令（路径为参数，不要求同一临时目录；初次按 lock 获得官方 crates 后，复建可加 `--offline` 以避免联网）：

```sh
# D/S/K 由调用者提供，均为绝对路径；S 是精确上游完整源码，K 是本仓。
export PATH="$D/rust/bin:/usr/bin:/bin"
export HOME="$D/home" TMPDIR="$D/build-tmp"
export CARGO_HOME="$D/cargo-home" CARGO_TARGET_DIR="$D/target"
export CARGO_NET_RETRY=0 CARGO_HTTP_TIMEOUT=60 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0
export PKG_CONFIG_PATH="$D/sysroot/usr/lib/x86_64-linux-gnu/pkgconfig:$D/sysroot/usr/share/pkgconfig"
export PKG_CONFIG_SYSROOT_DIR="$D/sysroot" LIBCLANG_PATH=/usr/lib/x86_64-linux-gnu
export BINDGEN_EXTRA_CLANG_ARGS="-isystem $D/sysroot/usr/lib/llvm-19/lib/clang/19/include"
cargo build --locked --manifest-path "$S/clients/Cargo.toml" -p freefall-linux --features pipewire --lib
# No new Cargo targets/lock, no executing a binary or calling the functions.
set -- "$D/target/debug/deps"/libzbus-*.rlib
test "$#" -eq 1 && test -f "$1" || exit 1
rustc --edition=2024 --crate-name kouwen_freefall_linux_api_types --crate-type lib --emit=metadata \
  -L "dependency=$D/target/debug/deps" \
  --extern "freefall_linux=$D/target/debug/libfreefall_linux.rlib" --extern "zbus=$1" \
  "$K/desktop/qa/freefall_linux_api_types.rs" -o "$D/target/kouwen-freefall-linux-api.rmeta"
```

**结果**：原库实际 compile exit0 3m15s，`libfreefall_linux.rlib` 11,361,526B SHA256 `1714db03b048a58102a462b68cfbc276d94fed662263d9b52962a5b1568a7e57`；实际类型接缝 rustc exit0，metadata 11,342B SHA256 `27595944f3d2c79eecbbe0fb709f5b24d2929bef3b5799981b410ce9aecccf91`。这些是本次环境的编译物证据，不是跨环境可重复物件 hash 承诺，不提交/分发。类型编译是真正链接同一个已编译 `freefall_linux`/`zbus` Rust 元数据的检查，不是手写替身；`desktop/qa/freefall_linux_api_types.rs` 仅函数指针/穷举字段形状无运行时 caller，不可接收 FD、生产 Frame 或触发设备/CLI。源码完整树、gitlink、Cargo.lock 不改。

## 三、正式接点及尚不能解禁的硬门

1. 真正可复用的是 `pw::PipeWireFrames::start(zbus::zvariant::OwnedFd, &portal::Stream, private=true)` + `FrameSource`，不是一套新的采集程序。[`pw.rs` L474–545](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/clients/linux/src/pw.rs#L474-L545) blob `405d360fc5f26af49d56aa9c4bc267bce71790ab` 实际 `connect_fd_rc`、restricted remote registry、stream serial、`node.dont-fallback`、`node.dont-reconnect`；其原 CPU shm/linear 和 GPU tiled DMA-BUF raw readback（`gpu.rs` blob `79979c96a218f12b73c91a9b09201f31a5432261`）均随 feature 真实编译，不代表实际显卡/import 已运行。KouWen 既有 `WindowPortalContract`（不重写）已要求 WINDOW single/persist0/cursor hidden/serial v6，取消不重试，未知/失效及时清本地 FD；但真实 bus/session/FD 消费尚未接。最短下一实际设备 adapter 只从该原真实获准的私有 owner scope 一次持有 restricted FD+exact Stream，拒 older node-only fallback，无法证 owner 时不取得/送像素。不能暴露任意FD/路径、用户 Window ID 的新 RPC。
2. **不走** 原 `Portal::start`（[`portal_dbus.rs` L163–184](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/clients/linux/src/portal_dbus.rs#L163-L184), blob `c1e84f0bb38e038c20ab9bd317b57ea6977a9796` 默认 restore）、`lib.rs::real_backends` L397–418（blob `0a61cb0fdfdbf76c69951b708677df06cda8b144` private target 无法解析会退 monitor、还可启 RemoteDesktop/AX）、`PortalCapture::windows/grab` L510–556（以 user-pick 赋予事先 TargetBinding、JPEG 缩放，不是物理 owner/clock 证据）。`portal.rs` L70–80,107–118 blob `0e7f6b8711396703509c7eaade546365031996a4` 的 Stream 字段只有 node/position/size/source_type/serial，用户选择的窗口不是可证 PID/generation；禁止 AT-SPI/title 猜测或伪造现有 `Surface` 让正式 ForegroundScreen 通过。实际同桌面可信窗口身份仍需明确真实设备来源 proof，之后复用原 BoundScreen 终止/Scope/独立 readback，不创造第二执行主体。
3. **新帧与时钟**：[`frames.rs` L24–30,245–276](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/clients/linux/src/frames.rs#L24-L30) blob `a3fb4c0508e5d5d2575e80ecfb2080ef1f9f497a` RawFrame 只有 width/height/stride/format/data；`wait_frame` 可以返回旧缓存。真正接入必须在上游现有 buffer→FrameSlot 单条路径保存同一取样的可信源时钟/序列与源 epoch，格式、尺寸、断流、撤权时清旧并拒晚回；顺序或到达时间不等采集证据。PipeWire [SPA header 官方文档](https://docs.pipewire.org/structspa__meta__header.html) 的 `pts` 是 presentation timestamp、`seq` 是 media-specific sequence，尚需实际 compositor 来源时钟和 host monotonic 的不可混淆关系及拒缺失/错误/不连续 buffer；不能只加 `Instant::now()` 或序号就把它冒作 `desktop/control/readback.py::HOST_MONOTONIC` 的严格 post-dispatch witness。这里明确不接 Frame / 读回/模型，既有读回不放宽。
4. **已知停止**：`pw.rs` L88–90 Drop 仅发送 stop，L786 `ready_rx.recv` 无绝对 wait，未提供 worker join 证明；`portal_dbus.rs` L409–411 Drop `Close` 无远端确认。真实 minimum adapter 需要 bounded start/stop、确切同 scope 的已知线程退出及实际 Portal Session/FD 完成闭锁，未知停止仍拒再次使用。不得把局部 FrameSlot 清旧/本次编译成功当 OS 释放。先扩原完整模块的小接口与实际源验证，再接本机唯一 Host；不另开测试/工作台，引入第二 Brain 或远程输入能力。
5. **许可及回退**：[MIT Freefall LICENSE](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/LICENSE)（Copyright (c) 2026 Freefall contributors）原完整 gitlink 保留，Rust 正式 tar 原 MIT/Apache 许可和 Debian 内各包 copyright 不移除；本片只提交类型证据/文档、不分发任一二进制、系统包、安装脚本、Cargo cache 或用户内容。若不能证明上述硬门保持原 2.2 红及现有 WebP/P7/授权入口，回退仅移除此 compile-only 两路径，不动 gitlink 和独立 97166 原来源防复活修复。
