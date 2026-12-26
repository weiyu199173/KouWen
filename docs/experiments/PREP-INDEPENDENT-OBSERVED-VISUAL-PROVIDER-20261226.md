# 独立叩问的可撤视觉能力：原任务、原本机作用域和直接内联模型

本片保留现正式正常 DSH/语音/记忆候选与旧视觉入口。基于已公开 e81fbce、32b2bdc 的实际原代码；只新增独立受控选择，不修改 CORE/TASKS、正式启动器、P7、DSH 账号、键麦/桌宠/官方 UI 或默认权限。没有真实用户机、屏、麦、输入、密钥、模型调用；**软件候选不是 2.2 实机通过，也不是已开通云视觉。**

## 最短原接缝

- 现 `desktop/control/model.py::VisionModel` 已有图片→JSON动作建议的独立接口，但旧 `__call__` 是单独 CLI 用法，没有原 Host `cancellable(...)` 的 `decide_observed(..., target)` 与 Stop 清退。只提取原 serializer/严格 HTTP framing/parser 为私有共用方法；旧调用体内容、模型选择、默认 token、错误、无 redirect/重试语义不变。
- 新 `desktop/dsh_visual/observed_vision.py::DirectVisionReceiver(api_key, max_tokens, effort)` 是受信进程显式配给既有 `Platform.destination` 的候选。原 `ScopeAccess` 仅多承认这个 exact type，仍需要原受信 ceiling、当前 Host 的原任务/修订、真实选择/独立用户同意、同 scope presence、屏幕 identity/reader。无 CLI/env/页面自动创建，无读取 DSH Key，无自动 fallback，现 P7/text-only 等禁止作用域的入口仍禁止。新 recipient/routePaths 原 scope review 显示实际官方域名、内联图片、费用上限、不用 Files。尚未在现常驻正式启动器开放，不变其他原风险入口/状态高亮投影。
- `ObservedVisionModel` 实际由原 `operate → run_linked → cancellable → BoundScreen → control.loop` 调用。原 `Delegation` task/revision 作为此能力上下文，不以 DSH Session 或模型 ID 作为权限；不是另一个任务/Brain/执行器。没有原生 `_FrameSendCheck`、现页面和 owner、当前有效同来源原 Frame 即拒。沿用 `preview` 对实际像素缩放/清除元数据、`proposal` 与原坐标映射；不取历史 raw media，只允许原 Executor 的受限同轮效果记录。每次连接先明确 TLS，随后新 presence/owner 挑战、原屏幕线程 fresh witness 后才写 HTTP；禁止自动 reconnect。只接受完整当前结果，实际动作授权、输入账本、独立新帧与最终确认完全由原本机逻辑决定。连接/模型失败不复用，Stop 在本机作废并 shutdown 当前 socket；即使 DNS/TLS 尚未返回也不准待会儿写。已经发出去的字节/远端处理不能撤回；不声称远端已取消，不盲重发。
- [官方 DeepSeek 图像理解](https://api-docs.deepseek.com/zh-cn/guides/vision/) 和 [Chat Completions API](https://api-docs.deepseek.com/api/create-chat-completion/) 实际支持 `deepseek-flash`、`/chat/completions`、`image_url` base64 inline、`detail:original`，`reasoning_effort:none/low/high/max` 与显式 `max_tokens`。本次只用现受控官方固定 TLS origin、不经 Files、没有 DSH persistent AttachmentStore、无独立第三方模型/工具路由或 Key 复制。云仍会收到并处理已批准图像，官方 inline 参数并不等于服务端零保留；外发、实际 provider 选择/费用、OS 设备授权仍须用户分别明确同意。本候选的固定 task 步数/手动逐步复核是旧监督试验，不宣称最终流畅产品。

## 实际软件证据（云、无设备外部服务）

自有数字 127 TLS、临时虚构证书、实际 HTTPConnection/验证/封装仍运行；拦截正式目标构造为自有 TLS，socket 只允 127。原 Host/实际 SQLite 任务、原 Scope 命令、原轮次、原 frame owner/freshness、原输入回执/核验链均未替换；虚构第一文本 gateway 和虚构像素/输入 backend、模型 provider 是替身。两个动态红/蓝色块分别由 provider 从收到的**实际**PNG像素算坐标，不是固定预置坐标。每次各 2 个真实受控模型形态请求（第一次建议点击、第二个独立后态图），实际原输入1次，两次独立本人核对手势的测试替身，原任务/修订/账本守恒，`user_verified` 只因真实原监督链接受该虚构人工核对，不冒模型自证实际业务结果。第三例原 Stop 在 TLS connect后/body前触发，0 POST/0输入；第四例首 POST 已发、独立服务器仍不返回时原 Stop，先观察本地 adapter 退役、连接与活跃 worker 均结束，再放迟回，0输入/无新许可；第五例 HTTP 503 只有一次请求、0输入。新定向5/5。此前首次夹具409是原 Host 去掉前缀后的准确 goal 不等测试预置字符串，按原 actual task.goal 校正，不放宽生产验证。

```sh
python3 -B -m unittest -v desktop.dsh_visual.test_observed_vision
python3 -B -m unittest -q desktop.control.test_model_admission \
  desktop.control.test_deepseek.ProviderTests.test_official_formats_and_usage \
  desktop.control.test_deepseek.ProviderTests.test_no_retry_or_provider_fallback \
  desktop.control.test_deepseek.ProviderTests.test_no_input_on_truncated_or_invalid_response \
  desktop.control.test_deepseek.ProviderTests.test_failed_call_does_not_reuse_previous_reply_model_evidence \
  desktop.dsh_visual.test_scope_access.AccessTests.test_no_implicit_provider_or_endpoint \
  desktop.dsh_visual.test_scope_access.AccessTests.test_host_ceiling_blocks_input_even_with_receiver \
  desktop.dsh_visual.test_scope_access.Provisioning.test_other_entries_reject_injection
```

新5及相关15实际通过；旧完整 CLI 组另发现原 `test_cli_isolates_credentials_before_capture` 失败，本云 AF_UNIX socket() EPERM（旧精确 Git blob 重读执行同红、实际没有 HTTP）；旧 `test_only_injected_native_dsh_gets_modes` 使用 `offline-fixture` 进入正式 native DSH，现有真实 gate 拒绝（精确原 Scope blob 亦同红）。不修改夹具来掩盖、不给真实能力放宽门、不绕 socket。未验真实正式 provider、原 GUI、本机 Linux GNOME/Wayland 真实目标/系统输入/已知释放；5a31/809ed 独立原生/实际软件候选不冒为已安装。此前锁定完整 Freefall MIT source/compile、Cua Driver selected actor 与官方 RemoteDesktop 路线作为同一独立能力的可替换平台适配，缺口和实际权限保持原记录。

回退此四代码/测试路径和本文，旧 DSH/正常语音/原控制不改变。当前不默认启用新 receiver，正式一体化取经用户明确选定provider后的同一叩问原Task/权限/停止/结果。
