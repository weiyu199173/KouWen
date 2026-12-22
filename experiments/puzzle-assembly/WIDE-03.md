# 广域探索 · 第三批惊喜碎片（2026-12-23）

基线 [59171e6](https://github.com/weiyu199173/KouWen/tree/59171e67ee520556d9580c814b2a7ec160fe3738)，前两批[总索引](README.md)与[第二批](BATCH-02.md)。负责人另增一名探索人员，让主线及预拼不断档。此次不扩大产品范围，只找跨领域可取用代码。

共 **17 个固定文件，15 个前两批未出现的上游项目**。与前两批项目名称逐一去重。16 个 GitHub 文件在归档前由主线程再次完整读回；libei 文件由研究员在 Gitiles 固定版实读，主线程另核官方 API 暂停/恢复契约（主线程的 Web 工具未能直接读该文件）。来源含 GitLab freedesktop/GNOME、KDE、音视频、无障碍、并发测试、许可、更新与文本来源等；Codeberg 未能读源码的结果未计入。无运行/安装/产品代码改动。

## 三个很可能省掉未来研发的发现

- **正常收到一帧不意味着可安全解释。** PipeWire 的帧元数据明确区分断流、损坏、间隙和依赖前帧。可为现有图像时间轴增加无证/无效拒绝状态，而非把它当屏幕不变。
- **插话只应停止小黑洞自己的播报。** Speech Dispatcher 的按客户端停止与取消队列概念，减少干扰用户的屏幕阅读器或者其他应用。仅借行为，不复制 GPL。
- **让偶发竞态可重复。** Loom 对并发交错有界枚举、GStreamer 测试钟把推进时钟与放行回调分离，给停止、改口和迟到回执注入确定性顺序。仍不能代替真实进程、设备和 R7 验收。

## 立即交主线候选

W01/W02 区分旧唯一宿主与新宿主、等待在途回调，不在回调中等自身；W03 系统暂停/恢复不是新授权；W05 确定性时钟测试；W11 递归字段核查用于真实模型端点准入（仅借思想，不启 OTEL）；W16 许可逐文件检查可作独立开发工具。所有候选都须在主线相应目标按接入、许可、适用性与安全验收。

| 碎片 | 固定源码 / 许可线索 | 对应目标 | 可取和不可照搬 |
|---|---|---|---|
| W01 | [glib/gdbusnamewatching.c](https://github.com/GNOME/glib/blob/e712095f35f4f4d6398eece956869268b8c7c17c/gio/gdbusnamewatching.c#L325-L380)；LGPL-2.1-or-later | 1.6、1.7 | 稳定服务名与 unique owner，替换先撤旧新建；断线撤权；仅状态/反例，不用 D-Bus 替代本机授权 |
| W02 | [glib/gcancellable.c](https://github.com/GNOME/glib/blob/e712095f35f4f4d6398eece956869268b8c7c17c/gio/gcancellable.c#L663-L718)；LGPL-2.1-or-later | 1.6、1.8 | 撤订等待在途回调退出，禁止回调内自等待；仅清理/故障用例，非设备已释放 |
| W03 | [libei/libei-device.c](https://chromium.googlesource.com/external/gitlab.freedesktop.org/libinput/libei/+/refs/tags/1.5.0/src/libei-device.c)；MIT file | 1.6、2.2、6.5 | Wayland 合成器可独立暂停每客户端专属设备，paused/resumed；不跨暂停重放；resumed 非新的授权或效果成功 |
| W04 | [loom/model.rs](https://github.com/tokio-rs/loom/blob/d450c264e138d1661721dd194d2dea1bca0e46cb/src/model.rs)；MIT | 1.6、1.8、4.6 | 有界枚举执行交错，路径可复现；不引 Rust、不冒充真实内核 |
| W05 | [gstreamer/gsttestclock.c](https://github.com/GStreamer/gstreamer/blob/1903ec6a5f3c59d06d782f9b021cf6f62ea1af4a/subprojects/gstreamer/libs/gst/check/gsttestclock.c)；LGPL-2.0-or-later | 1.8、2.3、3.3 | 推进时钟与放行具体到期回调分离，确定性迟到/同刻竞争；不代替真实进程，不引整 GStreamer |
| W06 | [gstreamer/gstsegment.c](https://github.com/GStreamer/gstreamer/blob/1903ec6a5f3c59d06d782f9b021cf6f62ea1af4a/subprojects/gstreamer/gst/gstsegment.c)；LGPL-2.0-or-later | 2.3、3.4 | 带速率/方向/基点的分段媒体时间换算，片段外拒；媒体 PTS 不直接作宿主新鲜度 |
| W07 | [pipewire/meta.h](https://github.com/PipeWire/pipewire/blob/fe5ee773e1591429603f9ad2cbcec0e13b4d2c7f/spa/include/spa/buffer/meta.h)；MIT file | 2.3、3.4 | spa_meta_header 断流、损坏、缺口、delta 和 seq/pts；候选无效，不能当画面无变化 |
| W08 | [kpipewire/pipewiresourcestream.cpp](https://github.com/KDE/kpipewire/blob/0241fb3b2e48af3d4be4e1d71766673e7a4eeb8b/src/pipewiresourcestream.cpp#L695-L755)；LGPL-2.1-only OR LGPL-3.0-only OR LicenseRef-KDE-Accepted-LGPL | 2.3、3.4、6.2 | 同帧消费 damage/PTS、光标热点、损坏否决；仅重观候选，不搬 KDE UI，不当效果 |
| W09 | [obs-studio/mac-sck-common.m](https://github.com/obsproject/obs-studio/blob/8057a2e642bd3700d3ace9dce987e12d3c99b0b8/plugins/mac-capture/mac-sck-common.m#L232-L318)；GPL-2.0 root; reference only | 2.3、2.5、6.2 | 屏幕帧 contentRect/contentScale/scaleFactor 三项区分逻辑点与像素；不引 OBS，不复制 GPL；不采用显示回退作输入 |
| W10 | [speechd/speaking.c](https://github.com/brailcom/speechd/blob/6036a5e15bf923cf9d49c33d52d82523149a4cd6/src/server/speaking.c#L505-L608)；GPL-2.0-or-later; reference only | 3.3、6.5 | speaking_stop(uid)/speaking_cancel(uid) 仅停止对应客户端当前播报/排队；不全局静音/打断用户读屏器，不复制 GPL |
| W11 | [opentelemetry-collector-contrib/processor.go](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/9e9def8209402974e43375cf9b0cf9defeccad26/processor/redactionprocessor/processor.go)；Apache-2.0 | 1.7、4.1、7.5 | 分层允字段、递归 map/slice 审核，合成最终收件检查正文头；ignored/skip/摘要字段/标量未自动拒绝，不启用 OTEL，不是已修泄露 |
| W12 | [icu/dictbe.cpp](https://github.com/unicode-org/icu/blob/37111b824325da8a7d0500c7073372d2d65c0334/icu4c/source/common/dictbe.cpp#L1134)；Unicode License v3 + third-party/dictionary notices | 5.3、5.4 | CjkBreakEngine 将中日文归一化范围映回原始字符串；不直接拷贝字典，优先合法随包 ICU，不把分词当事实 |
| W13 | [dom-anchor-text-quote/index.js](https://github.com/tilgovi/dom-anchor-text-quote/blob/b7fa38af4a27c7d3a6e6587bb0ce0ecf0430237f/src/index.js)；MIT dependencies separate | 5.3、5.4 | 纯文本引文 exact+prefix+suffix 版本变化时候选重定位；需核原文唯一性、项目、版本；不读纯视觉 DOM |
| W14 | [meeteval/time_constrained.py](https://github.com/fgnt/meeteval/blob/bd4e1a878dcd40ead241e0e55466315405f85bde/meeteval/wer/wer/time_constrained.py)；MIT | 3.2、3.3、3.8 | 按说话时间、重叠配对计算转写误差，检查旧半句进入新修订；伪词时间非实测，中文分词和否定行动风险单列、不引语料 |
| W15 | [pyannote-metrics/detection.py](https://github.com/pyannote/pyannote-metrics/blob/c0cf211dc4511b0301f4da23be57d8c2969564ea/src/pyannote/metrics/detection.py)；MIT | 3.2、3.3、3.8 | DetectionErrorRate 分别计误触与漏触区间；测试平均分不是授权，不引生物识别或权重 |
| W16 | [reuse-tool/report.py](https://github.com/FSFE/reuse-tool/blob/3dc7613625d82c67505bb846316808f84a84703e/src/reuse/report.py)；GPL-3.0-or-later; separate dev-tool only | 7.1、4.7 | 按文件查缺失许可、未用许可与无效声明；单独开发工具候选，不合入 MIT 产品，不作法律结论 |
| W17 | [ostree/ostree-sysroot-deploy.c](https://github.com/ostreedev/ostree/blob/e98c62b35897510969b6d0317e4526a45807c91f/src/libostree/ostree-sysroot-deploy.c)；LGPL-2.0-or-later | 7.5、7.6 | 创建完整新一代，最后切换可启动指针；只借两阶段发布，非数据/外部副作用回滚，不引系统引导 |

## 预拼接和下一次交接索引

- 1.7 [十类入口授权预备审查、四新反例](https://github.com/weiyu199173/KouWen/commit/1226bc62ca796b0ed93afc84089412f798803e00)，基线 59171e6，72/72 含既有测试。
- [B2/B3 感知预拼接口](https://github.com/weiyu199173/KouWen/commit/9c2186818fc5b4e472c63bdd9e0dd877d489f532)，13/13 标准库合成测试，未接设备或 UI。
- [B5/B6 记忆、桌宠、交付预拼接口](https://github.com/weiyu199173/KouWen/commit/d6337bc2b7be0c5f73e9483a7cf667ea04ddec54)，17 新 + 2 既有合成测试，未接生产档案、升级与实际窗口。
- 本页与 [结构化增量](manifest-wide-03.json) 不参与产品执行。预拼接在各自独立分支，不能直接合并到 main 作为已完成能力。许可区分自家 MIT、第三方声明、GPL/LGPL 的独立工具/概念边界，不复制未授权资产。
- 后续以最新 main 的 TASKS 和 PROJECT-STATUS 为准，主线路径不等待探索。广域探索继续按明确缺口或新高价值机会收集，不以数量驱动。
