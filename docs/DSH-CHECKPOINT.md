# 旗舰版开发交接 · DSH 视觉监督实验

> **历史/固定证据，不是当前状态或排期。** 本文原有结论与命令只在所述基线和配置下成立。新会话请先读[现行实证状态](PROJECT-STATUS.md)、[开发计划](../TASKS.md)及[仓库索引](REPOSITORY-MAP.md)；以 [CORE](../CORE.md) 为产品契约。

从 [CORE](../CORE.md) 和 [架构边界](DSH.md) 开始。先用 `git fetch origin`、`git status -sb`、`git log --oneline 9bc324d..origin/main` 核实已合入内容。以下记录对应基线 9bc324d5389c01047d55b3a9bf0a4cfcce7a160e 至代码 b45bd8f。后续按实际提交追加。对话中没有留下代码或任务记录的意图无法通过 Git 还原。

## 断点与恢复

| 提交 | 已接通 | 限制 |
|---|---|---|
| 5e2aedb | packages/xk-agent/{agent,pet}.ts 和 desktop/dsh_visual/ 复用官方 SDK、独立视觉进程、每帧新会话，送目标、缩小后的整屏、单调时间与有限动作历史，坐标映回原图 | 与桌宠多轮文字分开。只支持单屏监督实验，输入限点击、Tab、方向、空格、Escape、BackSpace |
| 2e55e07、05ee967 | desktop/assistant/dsh_project.py 和 desktop/host.py 按档案与项目保存一条用户进度，跨进程改动后拒用旧上下文和迟到回复 | 无自动长期记忆、技能学习或权限恢复 |
| 9b9a5c1 | desktop/qa/dsh_probe.py 复用合成图评分器。模型明确等待时最多再做六次本机轮询 | 未接持续采集和语音时间对齐 |
| 19b3654 | desktop/assistant/visual_progress.py、desktop/host.py 和视觉入口接通本机进度与按编号停止，旧编号不能停止新任务 | 只能请求停止。核对终态，已发出的操作或远端请求可能生效 |
| 82b0b60 | 旧快照失效时标记 replyRefreshPending，轮询测试等到真正答复。文字和视觉共用显式 Node 路径 | 未证明远端取消或多机体验一致 |

平台采用 desktop/dsh_visual/{windows,macos,native}.py 前台适配和原 X11 驱动。固定上游 [computer-use](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/computer-use) 的 cua-windows、cua-macos 入口是 Cordis 插件，依赖工具和宿主服务。窗口采集和后台投递路径不能直接证明用户实际看见的整屏和前台输入。本轮未启用这些插件。Win32 截图与 SendInput、macOS 14 ScreenCaptureKit 和 Quartz 均待原生验证。保留官方插件逐动作对照任务。

## 复测顺序

1. 按 [xk-agent](../packages/xk-agent/README.md) 安装锁定依赖，在其目录运行 `node cli.ts --check-install` 和 `npm test`。回到根目录，在独立 Python 环境安装 `python3 -m pip install -r desktop/dsh_visual/requirements.txt`，另需 Tk。Windows 可用 python 代替 python3。
2. 无密钥运行下列测试。确认回环模型测试实际运行。Linux 有 Xvfb 时额外设置 XK_TEST_VISUAL_X11=1。回环使用真实 SDK 和模拟模型，评分不能用作云端模型成绩。

```sh
python3 desktop/qa/source_check.py
python3 -m unittest -v desktop.dsh_visual.test_loop desktop.dsh_visual.test_platforms desktop.assistant.test_dsh desktop.assistant.test_dsh_feedback desktop.test_visual_progress
python3 -m unittest desktop.smoke.native_test scripts.test_check_qa_wheelhouse
```

3. `python3 -m desktop.host --profile ./qa-profile --dsh-project 项目甲`。用「保存 DSH 进度 下一项是校对」「查看 DSH 进度」「删除 DSH 进度」测试本机覆盖、重启和项目乙隔离。联网时另加 --dsh。只有显式「DSH 续办 新目标」会取出备注并随目标发送，在新会话继续使用。保存进度不会保存对话全文或截图。
4. Windows 11 和 macOS 分别在无敏感内容的独立单屏环境运行 `python3 -m desktop.dsh_visual --probe`，三秒内切到测试窗。再运行 `python3 -m desktop.dsh_visual --probe-owned-input`，按提示在自有窗验证一次点击及新画面。分别记录系统、架构、缩放、权限拒绝和撤销、失焦、遮挡、停止、按键释放和新图。失败时保留失败记录，禁止自动重发。
5. 联网验收只在本机环境变量配置 DEEPSEEK_API_KEY。先运行 `python3 -m desktop.qa.dsh_probe --send-synthetic`，三张合成图，不读桌面。核对动作、坐标和延迟。可能计费。禁止把密钥写入日志、提交或聊天。
6. 仅在同意发送整屏、目标和动作历史后运行 `python3 -m desktop.host --visual --dsh --upload-screen-to-files --steps 2 --progress-profile ./qa-profile`。输入目标后三秒开始。Files 可能留存图像，失败可能改以内联发送，见 [上传边界](../packages/xk-agent/README.md)。默认仅预览。另加 --allow-input 才允许逐步确认输入。用同档案桌宠输入「查看看屏进度」，按真实编号发送如「停止 DSH 看屏 1」，再次查询终态。也可 Ctrl+C。退出码 0 包含等待用户和停止，不能据此判成功。

## 本批新增分支复核

按原提交短号追溯，采用项用 cherry-pick -x 并做冲突适配。仅统计本批新增的 27 个分支头。

| 处理 | 原提交 | 原因 |
|---|---|---|
| 采用 | 89af029、755e93d、1e45607、a744a7d、f2cb5ab、27b6279 | 失效快照、结束命令、档案替换、进程退出恢复、错误脱敏、近期对话撤回。视觉轮次单独校验请求编号 |
| 采用 | d753882、c817b7d、557c940、6ab8840 | 新画面核实、过期字幕、空听写反馈、时钟回拨时的停止。后面三项仍属现有语音和调度层 |
| 采用 | 5e4b6cf、96f60cc、ad5aa0f、b714588、217b99c、f75cac2 | 禁止上传失败自动清理旧文件、离线自检、显式 Node、资源预检、拆开原生加载与旧演示验收、目标平台依赖校验 |
| 拆取思路，整支暂缓 | 1ad4abb、281e678、336ee7c、55c33e5、1d452a2 | 离线组装、签名检查和安装前校验有价值。共享 payload.py 的 AGENT_FILES 漏 install-check.ts，启动参数和真实依赖还需与当前 DSH 入口对齐。先测解包运行再做安装器 |
| 先保留分支 | 0f5861b、b69e301、9b326bd | 原生配置、进度和澄清呈现涉及现有交互，需另核设计与双平台录屏 |
| 本轮不并 | aac02e9、60b5778、a5dbae5 | 旧图片审核、监测停止回执、观察快照时间各有独立用途，不能用这些入口证明 DSH 看屏任务已打通 |

## 下一个断点

- 离线可做。D06/D07 将实时语音改口与当前视觉请求绑定到同一代次，在等待模型、确认和提交前分别注入撤回，证明旧动作零投递。D08 在同一输入租约下验证抢占、未知回执和重新观察。D09 验证记录迁移与回滚。D11 补齐分发清单并在无开发目录时运行自检。
- 必须实测。双重点平台完成上面第 4 步后再测整屏。真实模型先过第 5 步，再测两个陌生界面。分别记录成功、未知、错点、停止延迟和新图核实。没有证据前不开放无人值守或宣称旗舰版可发布。

## 本轮本地记录

代码 b45bd8f 在 Linux 跑 Python 控制、视觉、助手、调度、宿主、语音和分发相关选择集 524 项，518 通过，6 跳过。其中 5 项 Qt 用系统 Python、QT_QPA_PLATFORM=offscreen 补跑两个对应模块共 14 项全通过。旧 test_runtime.test_real_local 缺固定本地模型文件，仍跳过。source_check 39 项、xk-agent 的 npm test 8 项通过。隔离 Xvfb 完成回环模型、真实点击和新帧复查。未请求真实 DeepSeek 服务，未在 Windows 11 或 macOS 操作。对比 9bc324d，桌宠网页、两套原生 overlay、官网和 .github 无改动。
