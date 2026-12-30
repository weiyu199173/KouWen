# 叩问电脑操作新引擎（开发分支，非正式发行）

**2026-12-31 现行 Linux C3 联调源：** 该目录已进入 main，仍非正式发行。[真人里程碑](../../docs/C3-LIVE-MILESTONE-20261231.md) 与 [安装回归](../../docs/C3-LINUX-INTEGRATION-20261231.md) 是最新证据；固定参考树通过下方准确 SHA 获取，机上 `upstream/` 临时链接不随仓库提交。C1/C2 仅回归；冻结已通过链路，坐标修复待讨论。

独立工程候选：逐文件对照 Freefall（MIT）与 MiniSkydive（Apache-2.0），以一条原生执行会话为基础，并行开发 Linux / Windows / macOS。保留叩问最终 VIS、普通问答、DSH 独立委托与人格记忆；不另建第二桌面控制器。用户系统原生许可和停止机制继续有效。

## 固定参考源码
- Freefall: https://github.com/walidboulanouar/freefall @ `9c899c04a16f013cac4e5ec325580dcf4c4253e4`
- MiniSkydive: https://github.com/MiG-NJU/MiniSkydive @ `ea8252910bd03098c0fe0563aabea74e0f2f65fd`
两套完整参考树保持原样，将上游许可一并保留。独立代码在 `computer_engine/`，软件回归在 `tests/`。本分支不包含用户本机配置、凭据、录音、截图、任务历史或安装缓存。

## 验证顺序
在本目录放置以上固定提交的 `upstream/freefall` 和 `upstream/miniskydive` 参考树，保持干净。按上游各自依赖锁准备隔离的开发环境。使用 `python -m computer_engine.runtime.prepare_engine <全新临时目录>` 生成独立 Freefall Python 候选，再将其 src 和 MiniSkydive src（以及当前目录）加入 PYTHONPATH，运行 `python -B -m unittest discover -s tests -q`。不要修改 pristine 原源码。Windows 另见原生目录 REVIEW.md 与 prepare_owner_stage.py。实际 Windows 和 macOS 的设备测试仍需对应系统及桌面，Linux 实机优先验证。

2026-12-28 阶段：恢复前后源码锁核对 1663/1663；已实际验证共享 Python 软件候选 128 项回归通过，后续新增测试持续合入。Windows 原生候选通过 MSVC 交叉类型检查和多个原生软件夹具，尚未进行真实 Windows 桌面验收。普通语音与 DSH 本机已安装的 r2 独立验收不因这个开发分支覆盖。逐行对照台账状态明确区分语义审查、机械数据解析以及待完成，不以文件清点或模拟回归冒充所有功能完成。

## 后续阶段（02:00 UTC+08）
统一 prepared 原生启动 factory、单一语音递交与 Stop 已通过真实软件夹具；共享 Python 工程 153 项软件测试通过，Windows native extension 16 项、同原生 Client 的 4 项 MemTransport、原版 Windows 136 项及 MSVC 交叉类型检查通过。两上游锁继续保持完整；对照台账为 518 个完整语义审查、294 个实测结构解析数据文件和其余明确状态（不是全部完成）。三平台手动 CI 候选正在同步，静态验证已通过，尚未运行实际 GitHub 构建或三系统桌面。Linux 常驻原生会话与完整渲染仍在接入。

## 新路径的体积边界

新 Native + 原 Host + 官方 DSH 配对不启动 Go/USB、llama-server 或本地 LLM，不下载
GGUF。已准备的 Freefall 隔离 Brain 使用默认锁定依赖、`--stt=off --only-named-hosted`，
直接模型由受审查的明确配置选择；`--decider=local` 是原本地决策辅助器，不是本地大模型。
不要以 Freefall 上游通用安装器或 `.[local-stt]` 给隔离 Brain 安装旧本地转写的可选权重。
原 Host 的麦克风工程依赖另见 [mic-requirements](../../desktop/voice/mic-requirements.txt)
和现有平台锁，不因移除本地大模型而删除轻量 VAD、ONNXRuntime、NumPy。

本目录已有 `python -m computer_engine.packaging create /path/to/stage linux-x86_64`
与 `verify /path/to/stage /path/to/manifest.json` 同时核对完整文件集合、许可、摘要，
并拒绝旧 Go 可执行、llama 引擎及 GGUF（包括更名的权重头）。这只检查实际 staging
文件，原 USB 历史构建及恢复工具仍独立。它不扫描用户安装或删除私人文件，也不声称
最终旗舰安装包已经建立或完整验收。
