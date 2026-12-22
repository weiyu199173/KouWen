# 历史归档：便携 USB 问答预览

> 下文为上一代便携问答的历史说明。它不是现在的桌面助手，也不代表现行安装、兼容性、API 或模型要求。[返回项目首页](../README.md)。

给旧电脑做的本地优先问答。目标是把应用、CPU 推理引擎和轻量 GGUF 放进同一个可移动目录，在断网环境使用；联机 API 是独立启动选项。

## 当前提供什么

- 内嵌中文界面，使用本机浏览器；不依赖 Electron、Python 或系统安装的 Ollama。
- 本地通过固定版本 llama.cpp CPU 引擎推理，默认只监听本机回环地址，不请求云端、不下载权重、不执行模型生成的指令。
- 在线通过显式配置的 OpenAI 兼容 HTTPS Chat Completions API。每次提交前确认；会发出当前输入和界面列出的近期对话，不自动把本地模式切到线上。不支持所有供应商的原生协议。
- 平台目标：Monterey 12.7、Ventura 13+，Intel 与 Apple 芯片分别构建；Windows 10 x64（1903 起，优先 22H2）与 Windows 11 x64。Windows ARM64 和旧版 32 位 Windows 未纳入本轮。CI 的现代 macOS/Windows 跑通不等于旧系统实机认证。
- 上游是 [Freefall v0.2.0](https://github.com/walidboulanouar/freefall/releases/tag/v0.2.0)。本项目借鉴本地与云端模型切换，重新实现兼容客户端；首版支持按次选择 UTF-8 TXT／Markdown、预览或删改摘录后在本机提问；联机时仅上传你确认的摘录，不上传文件名或剩余正文。首版不包含 Freefall 的录屏、语音、点击代办或系统操作。见[第三方说明](THIRD-PARTY.md)。

- 当前源码提供[核对原文](本机原文核对.md)：在选中文档后按同一句内的 1–3 个关键词查找逐字原文和行号，不调用模型、不发送；只有手动选中才设为本轮引用。下载包以其发行说明为准。生成回答可能说错地点、时间或否定词，重要事项请直接核对原文。

## 给旧设备选模型

| 档位 | 来源 | 权重磁盘大小 | 推荐用途 |
| --- | --- | ---: | --- |
| 默认轻量 | [千问 Qwen2.5 1.5B Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) | 1.12 GB | 旧 Intel Mac / 低内存机先试，短上下文 |
| 可选平衡 | [千问 Qwen3.5 2B Q4_K_M（第三方转档）](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF) | 1.28 GB | 对比速度和中文质量后自行选用 |
| 可选质量 | [千问 Qwen3 4B Q4_K_M](https://huggingface.co/Qwen/Qwen3-4B-GGUF) | 2.50 GB | 有足够空余内存再试 |

文件大小不是运行内存；速度还取决于 CPU、上下文和散热。Google Gemma、DeepSeek 蒸馏版待同一题集实测并确认再分发条款。没有训练或发布本项目的专项蒸馏权重；量化不是蒸馏。

## 准备移动硬盘

1. USB 预览发布后，优先取[私有 Releases](https://github.com/weiyu199173/xukong-kouwen/releases)中的 USB 整包，内置一份默认小模型。也可从 [Actions](https://github.com/weiyu199173/xukong-kouwen/actions/workflows/portable.yml) 下载对应平台构建包；工程包不是已签名发行版。解压后有应用和 CPU 引擎，不在 GitHub 仓库跟踪大权重。
2. USB 整包无需下载模型。如果拿的是不含权重的工程包，在一台允许联网的准备机上，用本仓库的 `python3 scripts/fetch_model.py light /path/to/unpacked-bundle` 下载指定版本和许可证并验证 SHA-256。这一步也可由管理员在白名单内预先准备一次，再分发完整目录。使用方断网时不需要运行脚本。
3. 整目录复制到可移动硬盘，双击 `Start.command`（macOS）或 `Start.cmd`（Windows），打开终端打印的本机地址。CPU 架构不同需取对应的工程包。仅在允许启动此类软件的系统上使用。

## 可选 API

手动设置当前终端环境变量 `VOID_API_KEY`，再运行：

```sh
./void -mode online -endpoint https://YOUR-PROVIDER/v1/chat/completions -remote-model MODEL_ID
```

Windows 将 `./void` 改为 `.\void.exe`。接口、数据范围和费用由你配置的供应商决定。本地模式不会读取 API 令牌，也没有失败后改用云端的逻辑。

## 开发验证

使用 [Go 1.26.12](https://go.dev/dl/#go1.26.12)，关闭自动切换工具链（`GOTOOLCHAIN=local`）。[Go 1.26 是最后支持 macOS 12 的版本系列](https://go.dev/doc/go1.26#darwin)。

```sh
go test ./...
go build -buildvcs=false -trimpath -o void .
python3 scripts/fetch_engine_source.py vendor-src
python3 scripts/engine-build.py vendor-src build
python3 scripts/prepare_bundle.py --app void --engine build/bin/llama-server --engine-license vendor-src/LICENSE --out dist/local
```

CI 验证每个平台构建和本机进程能启动。正式发布门槛还包括：真实 macOS 12.7 Intel 和 Apple 芯片、macOS 13、Win10/11 x64 冷启动；物理断网推理；移动盘换目录；请求中止与进程回收；峰值内存和首字延迟；校验签名和实际 API。见[验收记录](验收.md)。
