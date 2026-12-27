# 2026-12-27 DSH rc.1 联合预览：七项整改

负责人要求一次完整验收，不把诊断版当作交付版。下表区分已落地、软件证据与真人验收；最终用户确认才算完整通过。

| 项目 | 根因/整改 | 当前软件证据 | 真人验收 |
| --- | --- | --- | --- |
| 1. 浮球主体 | Horizon 原98×96改118×115 CSS px，紧凑79×59；保持透明与比例 | [视觉源码](../../desktop/pet/web/visual-refresh.css)，[VIS](../VIS.md)；定位及输入区域回归 | 待确认大小观感 |
| 2. 语音按钮及输入 | rc.1 自带官方 voice-input bundle 但新 profile 默认缺；本机清理旧环境后录音依赖缺失、诊断为0帧。补官方套件与锁定的 sounddevice/CFFI/pycparser；用独立系统站点 venv 保持 GTK | 官方提供者实际 ready；默认输入格式枚举成功，19项语音回归通过；全新离线 venv 安装通过。[语音安装记录](../DSH-RC1-VOICE-SETUP.md)、[安装脚本](../../scripts/prepare_linux_voice_runtime.py) | 用户真实点击说话、转写与DSH任务待验 |
| 3. 退出与启动 | 一次退出经用户确认系主动退出，非闪退；另一次关闭工作台后旧后台实例残留，新配对不能就绪。正常退出旧 DSH 后重新启动，原新会话就绪；持续记录正常退出信号与异常，不自动重启 | 新实例配对实证；此前自退出原因未定 | 连续运行、主动退出及正常再次启动待验 |
| 4. 设置动画室 | 将最终 docs/motion 的27项控件和原模型嵌入已有设置页，保留独立四项偏好配置 | [生成器](../../packages/dsh-appearance-settings/build_motion_studio.py)、[现行插件界面](../../packages/dsh-appearance-settings/client.js)，27动作/216边缘帧/181角度/5过渡/3旋转通过；rc.1新预览插件已构建 | 实际工作台设置页待新联合包安装 |
| 5. DSH 首页标语与背景 | 最终标语「指给它看。随时改口。」；原 Horizon idle 透明 Canvas 动画，不再静态光带 | [当前 GitHub Actions 构建](https://github.com/weiyu199173/KouWen/actions/runs/52132906937)（`8f39a75`）：源码范围校验、29 个测试文件 310/310 回归、官方 AppImage 预检、10/10 正式构建门及上传均成功；候选尚未在负责人电脑验收。上一 [构建](https://github.com/weiyu199173/KouWen/actions/runs/52132333385) 因 client bundle 未包含原 Horizon JS 模块而失败，当前版本将该模块纳入 TypeScript 构建链 | 新对话页实际显示待验 |
| 6. 气泡遮住黑洞 | 昨日旧 Three 原生避让仅针对 Three，新 Horizon 没进入该分支；复用原气泡定位支架、按实际浮球外轮廓排布；同一简报生命周期和导航不改 | 本机 Horizon/历史Three、拖拽和点击区域共33项回归通过；新版运行时 public main 迁移尚未完成 | 实际语句气泡、状态与点击跳转待验 |
| 7. 应用图标 | 叩问桌宠图标改为最终透明黑洞主体，DSH工作台品牌 K 保持独立 | 本机桌面入口已改，[VIS](../VIS.md)，直接使用最终素材 [透明黑洞主体](../../docs/media/black-hole.png)（不是官网 K 标志） | 桌面菜单图标实际显示待确认 |

## 安装与回归要求

- 新启动必须调用同一个正常应用入口，新 DSH 会话就绪后才显示浮球。
- 首次独立初始化的新 desktop profile 必须包含官方 DSH voice bundle，Linux 安装必须包含本机原生语音运行环境，不要求重复输入 API；既有用户配置和已主动关闭的扩展不自动重置。
- Linux x64 CPython 3.12: 安装 libportaudio2、python3-venv、GTK/WebKit 原依赖；执行 `python3 scripts/prepare_linux_voice_runtime.py --runtime <installation>/voice-runtime`，使用该 venv 的 Python 启动叩问。
- 每次视觉切换要同时跑实际边框、浮球、拖拽、气泡、设置与状态回归。不用旧 Three 的限定测试替代 Horizon 真实布局。
- 不把输入设备元数据、模拟回归或未打开麦克风的安装检查冒充真实语音验收。不读取/保存用户 API，不在启动时录音。

## 当前工程候选（CI 52132906937，已成功）

- 工作流源：`8f39a75faf9719b5e8dd5d45d227c54d33f8a43f`；官方 DSH rc.1 Linux x64 源 `a27af8b2726eccfcbdbffc1c79b5100248bb81bc`；CI 内最终 DSH 提交 `12771b607aea2ca7f26a364d04bb531ffc72699b`。
- [临时工程构建产物](https://github.com/weiyu199173/KouWen/actions/runs/52132906937/artifacts/17985841609)：artifact ID `17985841609`，名称 `kouwen-dsh-final-vis-linux-x64-unsigned`，ZIP 大小 409,934,980 字节；ZIP SHA256 `b66a8a7263ef789bf47e3ee0c682d47428f68416c49e4873a0d0f26f0cf54d52`，截至 2026-12-30 15:58:02 UTC。如过期，按固定源重新构建，不混用旧文件。
- 包内 `deepseek-harness-0.4.0-rc.1-linux-x86_64-unsigned.AppImage`、`SHA256SUMS`、`SHA512SUMS`、`BUILD-SOURCE.txt`。下载后先核对 ZIP 哈希；解包后核对源回执与两份校验清单。VIS patch SHA256 `b706c4bdf35b741cc4c1401d419ee723e2796ee18428baa9e34bd9e41500c1a6`。
- 这是未签名、非正式发行的工程构建，并非叩问桌面宿主的全量成品；不能把构建通过、真实语音输入或真实电脑操作混同。用户实机联合测试仍需后续单独记录。

## 2026-12-28 00:05 UTC+08 本机联合部署

新版 CI 归档完整核验，AppImage 411,225,417 bytes / SHA256 `ff6b98b5c868127114e64a3878e6e71a5d9862ef7a90a0fde745265607f35cdd`。同一 DSH desktop profile 经正常 CLI 升级外观插件至 `0.1.0-preview.5-rc1.1`（17,844 bytes / SHA256 `f487e82d0e708d8ee665861933ccf69d1ed6e7dfd5eaef4f2a9dc007793f3c56`），保留普通插件 `0.1.0-preview.11-navigation.1.rc1.1` 及官方语音 bundle。干净独立语音 venv 由哈希锁定轮包安装，实际 PortAudio 默认输入格式可用。

同一个新联合候选通过 140 项界面回归、63 项本机 Python 回归、27 动作/216 边缘帧/181 角度/5 过渡/3 旋转；310 项 DSH CI 回归与10项构建门通过。叩问启动入口指向本次新联合包，图标取 `docs/media/black-hole.png`，DSH工作台品牌仍为 K。实际联合启动返回普通服务就绪、官方语音提供者随后 `ready:true`，启动时未开启录音。七项真人联合验收尚待负责人确认。

00:06 UTC+08 真人自行开麦，录音阶段已由实际聚合诊断确认（3个完整语段、2次转写接收；关麦后正常停止，无采集异常），与旧版0帧故障形成对照。不记录用户原音或转写内容，不把阶段接收冒充最终 DSH 答复验收。其余界面和完整答复待负责人反馈。


## 2026-12-28 01:24 UTC+08 实机反馈修订（r2，本地工程候选）

- 原 DSH AppImage 不变，经原 SHA256/SHA512 和字节数复核；原 desktop profile、语音 bundle 与模型配置保留。
- 普通任务插件升级为 `0.1.0-preview.14-navigation-resume-rc1.1`（45,829 bytes，SHA256 `a7e2090b62aeab5fcaee10a73c85bb6639a8fd73826674b6faf905fe21011df9`）。
- 外观插件升级为 `0.1.0-preview.7-rc1.1`（18,666 bytes，SHA256 `095a08934a709d6ea0617739b4093478b6a8becf02c4a7521f4f6ef0b8ca59ac`）。
- 将动作实验室的主体大小、光强、流速、动作幅度、播放速度与实际桌面外观偏好连接；保存后同步真实浮球，不将预览动作当真实任务。默认主体视觉尺寸放大，大小可调。
- 统一入口至 DSH 的叩问设置页；普通语音静息及已停止的任务恢复待机光场。继续之前中断的委托时关联原 DSH 会话，使用新执行轮次；未确认停止的旧执行不能冒称成功或悄悄创建新的会话。
- 本地隔离软件回归：23 项界面、11 项 Python 普通联动与外观、2 项原生停止/可续办夹具、22 项已打包插件软件测试及 3 个本地 socket 模式通过。正式原生 DSH 会话与真实交互仍需真人验收。
- 本机正常启动入口已切至 r2；实际 DSH 本地普通联动服务返回 ready。启动不主动开麦。此项仅说明安装和启动通过，不意味着四项真人验收已完成。
- 电脑操作新引擎独立并行开发，27 种动作预览全保留；实际桌面操作专用动作待真实事件源连接，不添加虚假的工作状态。

