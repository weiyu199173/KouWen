# 统一运行时瘦身：实际库存与清退关卡（2026-12-29）

本记录是第六批的前置引用/体积核实，不是清理完成声明。保留已有冻结版本、
历史成败证据、许可证、用户资料、最终 VIS 与原官方完整 DSH 专业任务能力。
不删除用户电脑内容；只在独立优化分支上、替代入口验收通过后移除旧产品入口。

## 1. Git 实际工作树与安装体积是两件事

以 Git tracked blob 字节合计（不是 Git 历史 pack、也不是安装包大小）统计：

| 版本 | 文件数 | tracked bytes |
|---|---:|---:|
| main f327a47 | 1317 | 25,153,189 |
| 独立开发分支本次审计（提交 3f6a9c0） | 1390 | 26,127,519 |

新增代码和回归阶段暂有增加；不能把新增责任边界的测试说成已经瘦身。
旧根 Go/USB、旧 web、两条旧 workflow 分别为 63,962 / 34,697 /
11,105 bytes；两版 tracked GGUF 权重均为 **0**。因此删除这些源码会减少
重复维护/打包入口，但不会凭空减少几十 GB 的 Git 文件。旧 workflow 的
下载模型、编译 llama-server、打包和分发行为才是主要旧路线成本。

当前 Linux 云端测试安装的 `packages/xk-agent/node_modules` 约 **865 MiB
磁盘占用**（本地测试依赖，不是 Git tracked 内容，也不等于正式安装实际体积）。
其中 `@deepseek-ai` 约 541 MiB（libreoffice-kit-linux-x64-glibc 约244 MiB）、
OpenAI SDK 约35 MiB、sherpa-onnx Linux 约32 MiB、TypeScript 约23 MiB、
node-pty 约26 MiB。完整官方 DSH 自带文档、专业执行和工具能力，禁止任意
删其包来获得好看的数字；重点避免同时启动或安装已有官方 AppImage 与旧
SDK/CLI 的第二套完整 DSH runtime。该收益需分别测真正安装目录以及进程 RSS。

site 约9.37 MiB（motion-reel.webm 8,364,064 bytes），
engineering/dsh/final-vis.patch 1,885,104 bytes；它们是展示、最终视觉及回退
证据候选，并不自动加载到 native 工作内存。先保持，正式分发不需要时再按
scope 排查，不把淹没历史当优化。

## 2. 逐项清退表

| 路线/依赖 | 当前真实引用 | 清退条件及范围 |
|---|---|---|
| GGUF/llama-server、根 Go、web | main.go、chat.go、inspect_offline.go、Go 测试、web；scripts/engine-build.py、fetch_model.py、assemble_usb.py、prepare_bundle.py、qualify_*；portable.yml / release-usb.yml | 新版启动、云语音与原 owner 验收后，将旧 Go/USB 和本地模型下载/构建移出新产品发布；冻结历史保留 |
| 旧 local/managed 参数和本地重转写 | desktop/voice/requirements-asr.txt、旧 voice 路径、历史测试 | 动态 VAD + 一次云 ASR 实测后从正式激活入口退出；不得卸载必要轻量 VAD |
| 强制唤醒、手动普通/电脑模式、领取语音草稿 | 原 desktop/assistant/continuous_voice.py、旧 QA/preview UI 与 renderer 路由 | NativeFirstApplication 真实单次多模态 A/C/D 端到端通过后，不再暴露旧开关，历史 QA 留档 |
| 旧 SDK/CLI 和 Hermes | packages/xk-agent 的旧 agent.ts/team-session.mjs/sdk-client、desktop/assistant/dsh.py 及原 QA/experiment | 官方原 Session 的实际专业工作、定向 Stop、独立多任务、恢复验收后停止旧 runtime 启动与重复分发；不删完整 DSH 功能 |
| 重叠视觉控制入口/旧图形 | 原历史 dsh_visual、旧 preview 与渲染器、实验资源 | 唯一 native owner、最终 VIS/27 motions/三槽反馈真实设备验收靠前，移除正式包重复入口，保存原素材与许可证 |
| NumPy、ONNXRuntime、sounddevice/PortAudio | 轻量 VAD/重采样/原 Capture 仍需；mic-requirements* 锁 | **不直接删除**；以实际平台的 production import/context load 和 VAD/AEC 验收判定 |
| devDependencies/构建工具 | TypeScript、@types/node 等旧 SDK 工作区及测试 | 仅开发/CI 安装，确认正式 native 分发不打包；不降低旧回归 |

## 3. 可验收的瘦身指标

基于同平台干净安装的原始可回退版本和新版本分别测：正式产品下载/解包体积、
启动实际进程列表（一个 Host/Brain、一套已授权 DSH、一条采集）、启动时间、
空闲5分钟 CPU/RSS、语段中 CPU/RSS、屏幕编码 CPU/字节/帧龄、完整任务耗时。
区分应用可执行/依赖/用户缓存、开发镜像与历史证据。不得删除用户配置或以
停掉已确认专业功能来换取资源指标；首模型往返次数和连续动作等待仍优先。


### 可选根进程抽样：给“是否电脑太慢”先建立可比证据

同一原生启动器的 `--local-aggregate-timings` 附带每2秒一次本地只读
CPU 与 RSS 观测，只测当前 Host 及它实际持有的 official AppImage 根、
真实已启动的 Brain 根和 Native 根。通过现有进程句柄、同uid/真实父进程与
启动时刻核对，使用原 parse_proc_stat，不遍历 /proc、不读 cmdline/environ/
私有路径，不 poll/reap 官方组长。不可读/重启/未知句柄为 null，非零；不让采样
排队在 Stop/宿主锁后面，不持锁读 procfs。最后256个样本输出 P50/P95/max 与各自 n，
CPU 百分数按一个核归一；RSS 为每个根独立的驻留内存，不相加冒充物理内存。
主机汇总在原 owner 清退后本地输出，不将诊断当控制回执。

分组为“采样点观测到原首决策忙”“采集开启、无首决策”“未观测到这两者”和未知。
最后一项 **不能推断为整机或 DSH 闲置**；官方 renderer/专业工具的孙进程不在根
抽样内，明确标 `owned-roots-only-not-total`。正式验收的同设备5分钟空闲、
真实任务与整棵应用进程树另测。只在显式实验启用，本方案未宣称正式节省量。

### 真实持续监听的重复本地元数据读取

原 NativeInteractionConsent 的周期权威检查保留 SQLite scope/revision/revoke latch、
本地 Event、原设备所有权、同一个当前授权目标与全部模型接收方。已审查原生
DirectNativeLauncher 的 ready/preflight 一次调用本已涵盖精确当前 scope、官方 ASR
签名和原 owner/OS evidence，故原 Host 重复读取相同的签名文件可合成一次新鲜读取；
无任何正授权缓存，0.25s reader / 0.15s owner monitor 间隔不延长。旧绑定仍走原分项
检查；ASR/模型正式发送和原生输入真实租约仍各自验权。X11 target_signature 不一致、
原进程死亡、接收方改变即失效；仅 D 的暂时元数据过期沿用原独立A/C权限隔离策略。
同一原启动工厂软件夹具对照每轮 active 4 次→1 次、owner continuity 3 次→1 次 signed
ASR receiver 文件读；包括无屏 A/D 与明确 X11 选址。此为本地读取次数减少，不是
真实 CPU/内存/耗时百分比；实测目标不降低。

### 第五批：启动与恢复必须分开测量

已接原已安装 native direct entry 同一 --local-aggregate-timings 本地汇总的 startup
字段；默认关闭。每个阶段固定命名、P50/P95/n、尝试/已实际到达计数，最近128个样本。
直接入口 config 从已识别参数后的实际摘要/显示选择校验至配置验证；companionPreflight
另含官方 AppImage 摘要、原 GTK/WebKit/平台/档案预检（不是应用启动后耗时）。
AppImage Popen 发起至官方配对 D 元数据首次完整成功观测单独测，首次整个已选择 scope
实际观测也单独测（可能在用户点击时才发生，不能把等待点击冒充服务启动）。
scopeAccepted 从原 scope 审查及持久 revision/撤权检查通过、构造精确 Activation 时开始，
已复用原 owner 与新建原 OwnerGeneration 分列；新建返回实际进程代次、真实 typed OS
Gate ready（含真实权限许可耗时）均为不同边界。复用 owner 从当前 exact ready 结束，不
假造新 OS Gate。原 Capture 真正启动、arm ordered source 且原 attend 回调成功时才
记录 captureArmed（仍非安静门、有效语段/ASR 或 UI状态证明）；键盘纯文本准备或开麦
失败不填写 Capture 成功。无额外等待/模型调用；UI已可见没有实际时间戳证据，不报
首屏可见耗时。新代次/复用仅说明原进程是否需要新建，不代表磁盘/OS缓存是否冷暖。
该指标未涉及实际官方程序/用户硬件，正式 Linux 同型号同场景实测仍需单独验收。

### 同一个原模型连接池：起声冷连接仅一次

锁定 Freefall _http.client 按同一 base URL 和 event loop 保留 HTTPX pool，
KEEPALIVE_S=120；原 DeepSeek 首请求、连续动作、核验共用它。官方 rc.4 ASR 原服务
实际使用 global fetch POST 和原 AbortSignal，同一官方进程的原有连接管理，无另建 ASR
客户端或 HEAD。完整有效语段才触发原一次 ASR；拒绝/空段依原门控仍为零 ASR 请求。

实际 reviewed native Gate 后，原 Host exact active VAD hint 沿现有 private owner pipe
及同一 authenticated native WS 继续传递纯本地 generation/ordinal/review revision；
原 burst/帧节奏不变，无屏仍绝不抓帧。仅该 direct Brain 尚无同 URL pool 时尝试一次
上游原 warm(BASE_URL)（固定 HTTPS 根 HEAD、无 Key/音/图/正文，不是 ASR 或模型 POST）。
既有池即跳过，不猜测现有连接已过期、不每句/每次误触发 HEAD、不造第二个 HTTP client；
长期空闲由原真实 POST 自动处理失效连接。总墙钟上限2s，原 Stop/Close/实际首 reservation
或 matching 结束 hint取消，不等待 warm；旧 hint 不触发。失败或取消不重试，后续真实 POST
照常运行。HEAD仍是真实HTTP连接建立请求，接收方可能观察源IP、User-Agent及起声时间，
不得计作零全部network请求或声称已减少模型延迟。未实际访问外网；MockTransport证明同池、
无凭证请求、零ASR/模型POST的hint路径，跨端实际连接节省仍需测。
