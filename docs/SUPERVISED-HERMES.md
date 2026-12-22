# M 轮 · 整屏监督操作与 Hermes

> **历史/固定证据，不是当前状态或排期。** 本文原有结论与命令只在所述基线和配置下成立。新会话请先读[现行实证状态](PROJECT-STATUS.md)、[开发计划](../TASKS.md)及[仓库索引](REPOSITORY-MAP.md)；以 [CORE](../CORE.md) 为产品契约。

> 旗舰版已转向 [DSH](DSH.md)，首个独立图文建议入口见 [xk-agent](../packages/xk-agent/)。下文为迁移前基线，不作为当前排期或新接线规范。

从 `8fc5a36` 调整方向。第一优先级是用户在场时，一次启动、一块屏幕、跨窗口连续操作。桌宠提供反馈和接管。长期记忆与工具优先复用 Hermes。邪月是 Hermes 的专业工具，沿用 G13 便于比较历史分支，不再独立立项。

## 在桌宠开始一次监督会话

```sh
python3 -m desktop.host --timeline --voice-model-dir /path/to/validated-model --voice-partials
```

1. 从桌宠打开时间轴。普通观察可选「单窗口观察」或「整屏观察」，都不会自动开麦。需要语音直达时选择「整屏监督操作」，阅读提醒，再点击「授权整屏并启动语音操作」。屏幕通知也可能入画。
2. 在浏览器选择一块完整显示器。切换其中的应用不用反复授权。系统的屏幕录制、麦克风和辅助功能权限仍由系统管理。屏幕和音频不会自动送进 Hermes。
3. 等桌宠准备完成后验证唤醒和听写。本入口不再执行原生计算或编辑器操作。
4. 在时间轴按 Esc、点击停止、结束浏览器共享，或在桌宠关麦。控制器撤销本轮语音任务，已完成的副作用无法回滚。Esc 只在本页生效。关麦后页面在下一次轮询清屏。关闭共享不替代核对任务回执。
5. 普通语音上限仍为 30 秒。监督模式从启动请求起最长 5 分钟，包含设备预热。页面每轮轮询发送一次会话存活信号，超过 3 秒无有效信号即失效，不能迟到续开。后台页节流或失联可能提前结束会话。无新视频帧超过 10 秒也会停止。设备释放失败时检查系统麦克风状态。

[时间轴](../desktop/pet/web/timeline.js)以浏览器显示器轨道维持共享。[语音控制器](../desktop/voice/controller.py)绑定本轮录音版本和页面会话。当前 Host 仅保留计算提案预览，不再绑定计算器执行器。窗口改变需要更新操作目标证据，单纯切窗不收回监督权限。计算不依赖画面内容，任意控件指代、真实多模态决策和通用规划尚未接通。

## 复用 Hermes 实现长期智能体

上游 [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent/tree/e619b11810ea45f66d568fa4b14230d73586a5dc) 本轮核验版本为 `e619b11810ea45f66d568fa4b14230d73586a5dc`。复用其网关、会话和插件 API。插件注册改编自[官方示例](https://github.com/NousResearch/hermes-agent/blob/e619b11810ea45f66d568fa4b14230d73586a5dc/apps/docs/content/en/user-guide/features/plugins.md)，附带[上游许可证及凭据声明](../integrations/hermes/LICENSE.hermes)。无需在主仓库维护另一套 Hermes 源码。

使用独立的 Hermes 档案，按上游说明配置模型、API Server 和 API_SERVER_KEY。将同一密钥通过宿主进程环境变量 XUKONG_HERMES_KEY 提供，不放入命令参数或仓库。网关固定连接 127.0.0.1 的 8642 端口。服务端可能调用工具、使用云模型并保存历史，按用途配置其权限。普通桌面会话的停止动作无法终止远端工具。

```sh
python3 -m desktop.host --timeline --hermes
```

- 在桌宠输入「Hermes 帮我整理今天的工作计划」。只发送前缀后的文字。下一次带前缀的提问沿用桌宠随机生成、网关确认的会话 ID。本机档案、截图和麦克风输入不会作为上下文自动追加。重启宿主、撤回或请求失败后重新建立会话。
- 输入「邪月 对比这两个版本的接口变化」。请求会提示 Hermes 调用 xieyue_compare。模型能否调用由服务端配置决定，检查工具记录。撤回只使本页丢弃迟到答复，服务端仍可能继续运行。答复文字不会交给桌面执行器。

## 启用邪月专业工具

在支持安全目录读取的 POSIX 主机，将下列示例路径换成专用 Hermes 档案和已授权的两个 Python 版本。导出命令拒绝覆盖已有插件。环境变量在启动 Hermes 网关前设置，设置即明确允许该档案对比这两个目录。工具返回的文件相对路径、调用形状和摘要可能发往所配置的模型。不要给共享服务配置私有项目。

```sh
python3 integrations/hermes/install.py "${HERMES_HOME:?请先指定专用档案}/plugins"
export XUKONG_SOURCE_BEFORE=/absolute/project/v1
export XUKONG_SOURCE_AFTER=/absolute/project/v2
hermes plugins enable xukong-xieyue
```

启动或重启该档案的网关，检查 xieyue 工具集已开启。插件复用本项目的离线比较器，不执行被分析程序。每类最多展示 10 条，较大结果退回计数。静态差异不能证明运行兼容性。独立命令行仍可用于离线复核。停用时在 Hermes 禁用插件并重启网关，宿主去掉 --hermes 即回到默认本机路径。

## 开发复核

```sh
python3 -m unittest desktop.assistant.test_hermes_gateway desktop.voice.test_passive_draft_withdrawal
CHROMIUM_BIN=/usr/bin/chromium python3 -m desktop.pet.tests.check_timeline
PYTHONPATH=.:/path/to/hermes-agent python3 integrations/hermes/check_sdk.py
```

最后一项需在安装了上游依赖的环境运行，使用临时档案、上游真实插件加载器、工具注册表和 HTTP 路由。模型推理由脚本代替，两轮请求核对相同会话。独立单元测试另使用本机 HTTP 测试服务。浏览器使用合成画面和模拟音频设备，语音执行测试用可计数的执行替身。尚需 Windows/macOS 实机、物理麦克风、真实模型服务及工具调用的联合验收。

## 本轮集成结果

- 实现提交 70d7b5a。桌面全量 907 项，904 通过，缺少指定推理文件、ASR 音频集与 KWS 模型跳过 3 项。最终调整首句会话标识和不完整答复校验后另跑网关单测 2 项及上游 SDK 联调通过。
- Node 120 项和官网 12 项通过。原有模拟画面补上单窗口来源类型，保留缩放失效断言。浏览器验证了整屏与单窗口、隐私、桌宠跨页撤回、语音改口及临时转写。只读规划提示可见时缩短轮询间隔，避免错过短时预览。
- 下一步首选 G06 与 G09，把当前可执行的语音计算扩展到必须依赖新画面才能判断的目标。G08 需实测服务端工具调用和取消，G13 继续复用同一网关。
