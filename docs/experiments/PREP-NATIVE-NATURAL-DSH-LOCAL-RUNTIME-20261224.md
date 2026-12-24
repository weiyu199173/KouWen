# 原生自然语音 DSH：Linux 真机公共运行依赖及本机回环验收

2026-12-24，独立 B 线。这里记录的是同一台实际 Linux 测试机的公共代码/依赖准备和无窗口本机 SDK 回环，不是实人语音测试、真实服务调用或旗舰验收。源码以 `3ffa6594834a3d03839eb7a76a20faacca7cafad` / tree `8e1e88ac7762d0ecdea2f8eb2a8a988b83b5bcb2` 为准，本记录之父为 `25408dad25c3b7b04d18e75d9b7c71ce2bee96fb`。

## 准备检查（只验证公共代码和公开依赖）

- 正常 GitHub 精确 commit fetch 到只用于本次独立测试的临时目录，HEAD 与 tree 均逐字一致。未修改用户正式项目目录、真实档案、系统配置，也未安装全局依赖。唯一额外连接为先前验证过的专用公共 SDK 锁版依赖目录。
- Node 24.22.3 Linux x64 发行包此前依据官方 SHA256 验证；本次实际 Node 二进制 SHA256 为 `a7ec1b37e6ff9d187e4198c5b6df9a4eb1c74dd31804fb3bac55cc4ceca1ac01`，与已固定公共缓存清单一致。候选的 package.json、package-lock.json 与之前的 SDK 缓存清单精确匹配。锁 DSH 0.3.0-rc.4。
- 已固定的三份公开资源清单 SHA256 回读一致（运行依赖 `529ea698a6ab48591eec9349bd29cf0b265e4d4a0afe93bca557cd1f6d97d619`；语音 `69f7928100484562c7e747d3b3d52e514514ee97de2f9cfe21b3b75c586af3e5`；唤醒 `5019f47382bde48bb4c3fb457d3ea048f03488d992ccd5692549a0cc41e2a1d8`）。这是已验证缓存的清单回读、关键二进制/锁版和启动入口检查，不冒称本次再重新逐文件哈希整个缓存。
- 在清空继承环境、独立临时 HOME 下，仅运行精确候选的 `python3 -B -m desktop.qa.native_continuous_dsh --check-assets --model-dir <已核公共ASR目录> --wake-model-dir <已核公共KWS目录> --node-root <已核Node根目录>`，exit 0。实际聚合：

```json
{"asr_verified":true,"kws_verified":true,"locked_runtime":true,"private_tmpfs":true,"window":0,"mic":0,"api":0,"screen":0,"input":0}
```

## 同机器一次原 SDK 本机回环（无窗户、无摄像/麦/键鼠、真实模型为零）

随后在同一个精确公共候选及已核 Node/SDK 依赖上，创建专用临时自有 TLS 接收器，固定 127.0.0.1、自签只用于这次测试的证书和保留虚构凭证。通过原 `NaturalDshAccess`、`DshGateway.ask` 和实际官方锁 SDK worker 完成**一次独立合成文字轮**，不经过音频或真实生产账户。接收器仅允许实际模型协议与公开 Search 协议：第一段合成模型选择官方 `web_search`，一次合成搜索结果，后一段模型只引用该轮真实接收到的合成来源；验证对应的来源回执。无真实用户任务、转写、提示词、答复或凭证被记录在本文档。

- 实际本机接收与守卫验证：2 次 Messages、1 次 Search；同一轮完成 1 个来源回执；receiver 错协议/额外请求 0。原模型进度事件依次为 handoff、sdk_received、model_step、text_formed。
- 原 DshGateway reset 后，自有 worker group 已核实 inactive，退出 0；仅专属临时 HOME/TMP 回读均为空，未残留本次测试档案，候选代码 HEAD/tree 保持不变。
- Python 测试父进程 connect 仅允许 127.0.0.1；原官方 SDK 环境仅有该轮独立假凭证与原 `public-search-loopback.mjs` 私有端点限制（fetch/Socket）。没有读真实凭证、继承其他服务密钥、加载 sounddevice、打开实际设备、用户窗口、共享屏幕、输入执行器或联系互联网模型和搜索服务。以上是应用层边界及本次实际测试事实，不是 OS 沙箱或不可绕过防火墙证明。

```json
{"actual_gui":0,"actual_mic":0,"actual_provider":0,"explicit_sdk_stages":["handoff","sdk_received","model_step","text_formed"],"model_loopback":2,"owner_worker_group_inactive":true,"rejected":0,"screen":0,"search_loopback":1,"sounddevice_imported":false,"system_input":0}
```

## 仍未验与下一步

这些实证消除了本次 Linux 预览使用现有锁 SDK、依赖链接、实际进程清退这一接缝的未核实部分。无真人唤醒、语音转写质量、自然改口、真 DeepSeek 模型或真公开 Search 服务调用；也不是实际原生界面/任务气泡、全平台或正式无限任务能力的证明。真实服务仍需本人这一独立批次的明确确认与本机掩码凭据，麦克风仍由本人主动开启。本次合成测试不消耗任何真实 API 测试许可；不自动启动预览，不改变一根委托上限、安全边界、CORE/TASKS 或主线验收。
