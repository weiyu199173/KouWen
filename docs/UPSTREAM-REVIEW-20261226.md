# 上游集中复核与采用决策 · 2026-12-26

> 本页是本轮上游审计和实施选择，不替代 CORE、TASKS 或 PROJECT-STATUS，不宣布阶段验收通过。保持官方 DeepSeek Harness（DSH）唯一任务主控、小黑洞同一人格/委托、同一桌面、纯视觉独立路径、明确范围、即时停止和独立验效。普通云端模式先行；Live 留下一版。更新均按独立分支、精确版本、许可、兼容、回滚与真实验收分开记录。

## 基线和选择方法

- 正式主线：`adc6d0f090c6f2b12340bdcf4a32fe7b38f22a60`；已交叉验证的云端组合：`8e91511d3f64ebe3c1a5efa610d3484c7516eba2`。当前 2.2 待实际准入，2.3 局部工程，CORE R7 未签。
- 区分正式发布、开发提交、实际依赖和仅参考候选。版本变化不等同功能完成，不自动升级用户运行时，不部署官网或删除旧版本。
- 优先复用已经满足目标的官方组件，仅对缺失的任务归属、源见证、时序、撤销、独立核验做最小适配；不引入重复 Agent、工作台、语音服务或记忆权威。

## 1. DSH 官方：升级候选，保留已验 alpha.1

[0.4.0-alpha.2](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.4.0-alpha.2)，固定 `22f5e5ba5fe4990824a6d5101e75d752763d9ac0`（2026-12-26），相对 [alpha.1](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.4.0-alpha.1) `e018ed8b99eca2bef24dcd5299146e4e9ab002c4` ahead 228。公开 release 资产 [列表](https://github.com/deepseek-ai/deepseek-harness/releases/expanded_assets/dsh-v0.4.0-alpha.2) 是源代码与声明；已核官方 npm registry 两包 `@deepseek-ai/dsh`、`@deepseek-ai/dsh-sdk-client` 的 alpha dist-tag = 0.4.0-alpha.2，实际发布元数据存在；官网固定 Win/mac 下载仍需区分旧版本与新预览渠道。官方 Linux x64 [develop feed](https://download.deepseek.com/dsh-desk/feeds/linux-x64/develop-linux.yml) 与 [nightly feed](https://download.deepseek.com/dsh-desk/feeds/linux-x64/nightly-linux.yml) 已读取，均列 0.4.0-alpha.2、411627755 bytes、SHA512 `KN8VvefyhutodPDW5OwND5Mrp95LH7qCVTsyQahnKfxFUsCcu5ADCMxFpxL6UqRSpg279ZZYHgfrPW3uH1NnNw==`；仅元数据不是下载产物校验，真实各平台安装包、模块及完整锁图另验，不凭源码 tag 猜安装包摘要。

| 新增/变化 | 裁决 |
|---|---|
| 长会话性能、子代理当前轮上下文、低像素图片质量改进 | 采用官方能力而非重复实现；实测后再声明收益。 |
| [agent 创建接口](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/docs/upgrade-guide/v0.4.0-alpha.2/agent-loop-create/guide.md) | 精确迁移调用者与生命周期；现有 P7/P8 通过 sessionController/resolveAgent 等接口，并非直接调用已移除的 agentLoop.create。仍需真实官产物兼容回归。 |
| Windows 按实际目标窗口/显示器的混合 DPI 纠正、按需 CUA 技能 | 复用相应官方路径；不能把后台坐标修正套到不同前台输入路径。 |
| 官方 settingsNavigation 的指定 section 打开能力 | 可对接原叩问设置页，保持四项外观设置与真实读回；不冒充原生会话导航。 |
| 新全文搜索及 SQLite 索引 | 保留官方用户入口；隔离验证关注预热、索引范围、资源、删除/重建。不得自动修改现有用户配置，不把全文索引作第二权威记忆。 |
| [Linux CUA 支持](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/packages/bundle/web-app/cua.patch.yml) 与 [图像附件](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/docs/subsystems/attachment.md) | 原生 CUA 仍限 macOS/Windows；官图片走持久附件与模型投影，未发现已支持同一会话非持久临时视觉的现成接口。保持核心边界。 |

迁移：保留 alpha.1 已验精确 P7/外观包及回退版本；alpha.2 另做精确声明、实际产物 SHA 与模块身份核验、语音 provider 指纹、受控虚构 profile 的输入、同会话回执/Stop、外观读回；再做 P8 两完整语段/旧回执、真实联合验收。不扩大旧包 engines、启动白名单或权限范围，不默认启用新索引，不自动安装。官方新二进制尚未实证。

## 2. 视觉与控制：先打通一条实际最小闭环

| 上游 | 旧锁 / 新核查 | 采用决策 |
|---|---|---|
| [Freefall](https://github.com/walidboulanouar/freefall) MIT | 原 `67d375713405aab12cea4bc5eadab121d822af71`；正式 [v0.3.1](https://github.com/walidboulanouar/freefall/releases/tag/v0.3.1) `88520b21c6afdb85ad616d3486ca6cf988a40eeb`；开发 HEAD `a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a`（较原 +27，较 release +15） | **P0 优先吸收窄片**：真实 Wayland window-only 来源确认、取消不重试、缓存帧失效清除、终止通知；见 [portal.rs](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/clients/linux/src/portal.rs) / [frames.rs](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/clients/linux/src/frames.rs)。HEAD [pw.rs](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/clients/linux/src/pw.rs) / [gpu.rs](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/clients/linux/src/gpu.rs) 增加非线性 DMA-BUF 的 GPU 读回，作为后续实测候选。不能直接引入其 monitor 回退、自动恢复 token、全 session RemoteDesktop 输入、第二 Brain 或 UI；保叩问自己的可信窗口、任务、严格新帧及 Stop/独立核验。 |
| [NVIDIA NOCA v0.0.2](https://github.com/NVIDIA/NOCA/releases/tag/v0.0.2) Apache-2.0 | `0807956d52a0da2664259973ceb5d1e9122dd00f` 与旧锁相同 | 维持已验证的机制参考：释放、核验、资源见证，不引入整套 Agent/多目标部署。没有超出旧锁的新版本证据。 |
| [XCap v0.11.0](https://github.com/nashaofu/xcap/releases/tag/v0.11.0) Apache-2.0 | `ca72fdd6cfb6f2ee5bd48a8e806916428000ec8d` 同旧 | 维持参考，不用无身份帧替代原限定源。 |
| [Cua Driver](https://github.com/trycua/cua) | 旧 `dbbf5c769f5103dcdf5b4622a2d573ac9e3e2fa8`；Driver v0.86.0 `c0d4b49c851fc27859d9ecf39e6e3782900fb264`；当前 HEAD `18e31c4ac9b7a61ddeedf1d3efe565252be130b8` | 参考新增保守 Wayland 归属歧义拒绝及 macOS 调度，不凭名称、推测 PID 或 readiness 当实际所选窗口和效果证明。Driver MIT，整仓许可不统一，AGPL 感知/FSL 部件不纳入。 |
| [UI-TARS Desktop v0.3.1](https://github.com/bytedance/UI-TARS-desktop/releases/tag/v0.3.1) Apache-2.0 | main `3ac2cb8d946d78d5ff92ad17b318eaafa18c178c` 与旧锁同；仓库已归档 | 仅保历史 Operator/多 DPI 参考，不作为第二运行时。 |

Linux 路线与 Win/mac 官方 CUA 分别验证，统一使用同一 Host/任务与用户可见浮球。正式阶段验收仍要求实际授权窗口、获准接收方、输入范围、停止与错误路径；观测帧新鲜且输入后独立读回才是有效证据。截图可读不是动作合法或成功。

## 3. 实际运行依赖与可选研究

| 组件 | 当前代码/实验锁 → 官方可用版本 | 裁决 |
|---|---|---|
| [Node 24.24.0](https://nodejs.org/en/blog/release/v24.24.0/) | xk-agent engines ^24.22.3 或 >=26.13.1；此前实际验证 24.24.0；独立 SDK 两包 0.3.0-rc.4，旧 24.22.3 仅独立 QA 证据并非产品硬锁 | 保 24 LTS 已验工具链，独立 SDK 升级需官包完整锁图、实际回环和回退；不替换官方内嵌运行时。 |
| Three.js MIT | 已验 r180；[r188](https://github.com/mrdoob/three.js/releases/tag/r188) | 高画质已选，r180 不默认升。独立同硬件/WebGL2/画质负载测得收益才上。 |
| Sherpa-ONNX Apache-2.0 | [2.0.4](https://pypi.org/project/sherpa-onnx/) = 原锁 | 保持；本地模型与词表许可、SHA 独立。不逼普通官语音走重本地模型。 |
| NumPy BSD3 | 2.3.5 → [2.5.5](https://pypi.org/project/numpy/) | 仅独立本地 ABI/声源回归对照，不因版本号宣称速度改进。 |
| sounddevice MIT / PortAudio | 0.5.6 = [最新](https://github.com/spatialaudio/python-sounddevice/releases/tag/0.5.6)；PortAudio [19.7.0](https://github.com/PortAudio/portaudio/releases/tag/v19.7.0)，各系统库版本不同 | 保现驱动，优先实际 ADC/时序、采样率、端点与释放；不强装系统库。 |
| GTK3 / PyGObject / WebKitGTK | 平台系统依赖非统一安装锁；[GTK](https://download.gnome.org/sources/gtk/3.24/)、[PyGObject](https://pypi.org/project/PyGObject/)、[WebKitGTK](https://webkitgtk.org/releases/) | 发行 P0 需受支持的安全运行时与原本地入口约束；不盲换操作系统底层库，不降低浏览器隔离。 |
| Python 平台适配 | Pillow 现范围>=11.3,<14，最新[13.0.0](https://pypi.org/project/pillow/)；python-xlib 0.33、pywinauto 0.6.9 不需升；PySide6、PyObjC 新版超现范围 | 按实际目标平台和既有输入/像素/窗口/IME/清退验证再锁。 |
| 旧本地推理 | llama.cpp MIT 固定 `15f00d21603db490f0a563b12e85080ae44a91d6`；[新版本](https://github.com/ggml-org/llama.cpp/releases)；Go 固定发行构建 | 仅兼容/可选，不纳入普通云端路径。 |
| LiveKit、Pipecat、Silero VAD | 参考，不是当前普通 P7 运行时依赖 | 不引入第二执行主体或重媒体运行时，Live 下版。优先度量普通模式端点、首反馈、修订、清退延迟。 |

DSH 社区：dsh-reflection 的 workspaceRegistry 环境根查询与 memory-tracks 的最少回忆/更正/删除回执思路有价值；后者自动压缩外发、原始资料保留、独立存储/Key 需要独立许可及选型，不能直接安装或与原权威并行。dsh-submodel、dsh-browser-use、dsh-scheduled 等仍优先采用官原生功能；外部桌宠/工作台不引入。社区新候选不自动安装；第三方许可按原 LICENSE/NOTICE、权重/资产逐项核验。

## 4. 本轮实施顺序与验收

1. **控制/感知线**：检查实用原 Portal/BoundScreen/Readback 的已实现环节，选择尚缺的 Freefall 新机制接入；旧红、新绿、真实 GNOME/Wayland 与取消、旧帧、失败路径未验必须标注。不要再制作无生产接点的独立演示。
2. **官方 DSH 线**：确认实际 alpha.2 发布产物，严格双版本迁移、插件/Settings/Session/语音的定点验证；产物缺失则先采用可验证的公开源码接口，拒猜版本/哈希。旧实际 alpha.1 回退保留。
3. **依赖及跨平台线**：优先实际窗口坐标/图像度量等明确可接的小差量，或已有普通端点性能和锁定工具链改进。版本与现行接口无关则不动。定点及必要全量回归分开报告。
4. 完成独立审查后形成新的完整 7×8 施工表：每项实际实现、未验/阻碍、下一条最短可执行路线、阶段退出与回滚。正式验收编号、CORE、视觉、同一个任务与同一人格不改变，不以测试数替代验收。

本页记录审核决策，实际采用、测试代码与后续计划应由各独立实现提交和联合恢复记录明确更新。