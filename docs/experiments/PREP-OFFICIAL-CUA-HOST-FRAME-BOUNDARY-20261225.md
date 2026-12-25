# 官方 DSH 电脑使用接缝：先复用原有授权、实际效果和独立新帧门（2026-12-25）

状态：独立软件实验，不改变 CORE、TASKS、主线、正式插件、P7 单句或用户设备。基于正式 main `73bd047c3f4b1edd66eeb71df967dcd92d8e620b`。真实单句语音已接官方桌面，下一双句仍需隔离实机验收；本实验独立推进下一“看 → 操作 → 核验”，不把语音或软件替身算作 R7。

## 已有成熟部件，不再开发自己的 Brain 或重复授权系统

| 接缝 | 现有真实代码 | 本次边界 |
|---|---|---|
| 官任务/工具入口 | 原官方 Desktop 同 Agent / Session，公开 `ctx.tools.guard()`、每次 tool execution caller signal、scope；正式官方工具 UI 保留 | 新叩问专属委托使用 exact Agent/Session、原 root/task/revision/本地 scope。不得将全官 owner 或用户配置的 Key、文本/音频许可当作屏幕与输入权限；无关官任务原路不受影响。 |
| 设备准入和本地 Stop | 原 `desktop/dsh_visual/pet_scope.py` 的 Platform / ScopeAccess / BoundScreen / original Attempt，以及原 `dsh_visual/linked.py` | 已有 `request_desktop_scope` 提议，不等于授予。原 Host 唯一权限签发者；明确范围、接收方、期限、动作；Stop、撤权、目标变化、未知退场使当前 scope 失效。保留“暂时静音”与停止操作区别。 |
| 实际输入效果 | 原 `desktop/control/effect_boundary.py` DispatchReceipt、`desktop/control/loop.py`、ForegroundScreen 的新帧/命中/owner 等末端核验 | 一次具体动作只能在真正 dispatch 边界校验现权，记录提交或未知，不将 callback/工具返回当操作确认；未知不重试、不续授权。 |
| 实际结果核验 | 原 `desktop/control/readback.py::shows_after_dispatch`（真实 capture timestamp > dispatch bound，且同 HOST_MONOTONIC）、原 `capture_for_review` + scope/target current | 新采集必须属于同一个真实目标、几何/进程 generation、现权限及可信时钟，独立核验真实新帧。不能把收到图的时间、改变像素、或 CUA 报告替代 capture 事实/结果。 |
| 复用而非新造底层 | [Freefall 融合档](../FREEFALL-FUSION.md)、[NOCA 复用档](../NOCA-REUSE-ASSESSMENT-20261224.md)、[原父任务视觉请求接缝](PREP-NATIVE-VISUAL-REQUEST-PARENT-SEAM-INDEPENDENT-20261224.md)、[受控新帧实验](PREP-NOCA-OWNED-REPAINT-READBACK-20261224.md) | Freefall 传感器、执行器、frame/geometry 组件可按真实允许目标复用，不启另一 Agent/MCP Brain；NOCA 未知输入释放等原适配不改。原有纯视觉独立路径仍保留。 |

## 官公开源码定位（0.4.0-alpha.1 tag e018ed8b99eca2bef24dcd5299146e4e9ab002c4）

**不是已安装原官 AppImage 的准确构建源码认证。** 已证官方 Linux 实物为同版本、构建标识 30555dc7…；与公开 tag 不同。此处只用公开 MIT 原文件和已按 npm lock 校验的官服务依赖实际软件，不以公开文件内容冒认实物二进制兼容；后续需核实物实际接口。

- [CUA 原插件](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/computer-use/cua/src/index.ts#L390-L426)，blob `ef45a235bb241ccc3da700bb98cecb0fbd5683a5`：`operation-submit.finished` 是 finally 中 settle，不能区分成功、取消、失败，更无外部效果。prepare 监听异常被记录但不构成拒绝；可等 pointer 提示的原 native 侧等待有界、非 pointer 不必等待。内部隐含 activate 也不经过该普通提示路径。因此 UI 监听不能当权限、Stop 或物理动作真值；不读取/记录含键入文本等事件正文。
- [NativeClient 原源码](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/computer-use/cua/src/native-client.ts)，blob `e8c8e4dc630d0ab96bfe086f658a8fe91d5c4d87`：每连接 request/cancel/cleanup，迟到响应不复活中断；未知清退会关连接而非自动宣告无效果。NativeChannelFactory 接收 subprocess owner 和配置，未给外部叩问 task/revision/Scope 身份，不能从 helper 连接反推本地授权。
- [CUA 协议](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/computer-use/cua/src/protocol.ts)，blob `4e53d8aeda1ef789f6f32e029d8e51e1e57b609d`：screenshot result 有窗 ID、数据、大小及 bounds；缺原 Host 可核 capture clock 与 owner generation，不足以直接充当原独立后验帧。原流程可保存附件；不默认启原始屏幕/音频持久记录，须另行核准当前实际接收方与数据处理。原 getApp 还可能在授权后启动应用，非无副作用的观察入口。
- [官 ToolsService](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/core/tools/src/index.ts) 与 [实际工具流水线](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/core/tools/src/pipeline.ts)：`tools.guard` 是在官方 pre-execute / approval 之后、异步 around-execute/body 之前的硬拒绝，适合复用为专属任务一次前门。caller signal 原本会与 wrapper signal 合并；原生工具必须传递并在本机效果边界保持 Stop，不能只信 guard 的旧判断。首个验证不开放任意原 `cua_run_code`/程序内工具、任意 AX、任意粘贴或系统全局输入。将来通过实际同 root/内层执行的专属 gate 另验，而非全局变更官方用户的工具设定。
- 公开官 CUA 实际平台实现/权限状态为 Darwin / Windows；当前 Linux 原生无对应官方 CUA provider。因此优先 Win/Mac 原官方 CUA 后端单独验证；Linux 原 Host 的 Platform.open 本来拒不可证目标/系统。本轮绝不把 XWayland 映射、全桌面截屏或无凭据 portal 当作安全回退。可继续从 Freefall 原受限窗口/Linux capture/input 衔接证明，但真实窗口/采样时间/设备效果必须分别验收。

## 实际受控软件证据

新增 [actual-cua-boundary.mjs](../../packages/xk-agent/experiments/official-cua-boundary/actual-cua-boundary.mjs)。没有引入新依赖或复制官 NativeClient 到仓库。云 Node v24.24.0，用已有公开 npm alpha.1 testkit/ToolsService（既有 B 实际软件证据 `b0a268d9f48ef2747982526c9f756a3ce0138a71`）。已复核包版本与已验证依赖图 lock SHA256 `4d0e6c73df9688cf3bf8e2216e75acf7ee6241064406822bedafe987dd5bae66`，上游 NativeClient 文件 git blob 与上述一致、SHA256 `09160247ffa7526fa1b76f723873f825d832e69163a236d6e4065fe198bb8bd2`。仅 memory pipe、官方真实 Services/registry/scoped Agent + testkit 内存 Session，最末动作计数替身（非实际输入）。显式阻 Node fetch、TCP listen/connect、DNS/UDP、子进程；空环境、没有实际 provider/屏幕/真实音频/输入/GUI。

实际命令（已有公开锁依赖目录与精确上游文件为前置；Node 24+，不下载/安装到用户 profile）：

```sh
env -i PATH="$PATH" HOME=/nonexistent \
  KOUWEN_OFFICIAL_ALPHA_KIT="<已核官 alpha1 依赖目录>" \
  KOUWEN_OFFICIAL_CUA_NATIVE_CLIENT="<已核原 native-client.ts>" \
  timeout 15s node --experimental-transform-types --test \
  packages/xk-agent/experiments/official-cua-boundary/actual-cua-boundary.mjs
```

最终 4/4，683.30 ms，exit 0：

1. 实际 NativeClient 遇 prepare（原 installCua 的 observer catch 行为以替身模拟）后依旧发送实际 JSONL dispatch，合成动作1。证明这一路事件**不可作授权门**，不宣称测试了真实 helper 的物理等待。
2. 实际 cancel 后晚来成功回包仍 NATIVE_CANCELLED，但替身在此前已经计动作1（未知效果不能报0）。
3. 无 cancel ack 实际达到 NATIVE_CLEANUP，连接失效且后继请求被拒；请求仍仅1，清退合成已知，不把它冒充操作系统输入已释放。
4. 真实 ToolsService + native registry + 官方 scoped Agent：原预策略 allow 仍拒未授权/另一 agent（0 请求）；guard 已通过而异步 wrapper held，撤 scope 后若只有 guard 仍能进入替身末端1次；同实际 wrapper 中触发原 caller AbortSignal 新增请求0；本机 receiver 检 scope 新增请求0。这里只验证原软件信号/门语义，并不声称实际 OS 效果原子。本测试无第二 Brain、模型调用、Agent loop 或实际应用。

首次两次第四项 fixture 初始化错误分别为不存在 ctx.dispose / 重复注册已挂持久 SessionDataService；前三项原样绿，修为同官 Context fiber 使用真实官方内存 SessionDataService 后最终4/4。没有掩盖前次错误为产品问题。

原项目同 exact main 软件相关回归：

```sh
env -i PATH="$PATH" HOME=/nonexistent python3 -B -m unittest -q \
  desktop.control.test_dispatch_readback desktop.control.test_readback_scope \
  desktop.dsh_visual.test_scope_lifetime_veto
```

最终 **22/22, 4.212 s, exit0, 0 skip**（原模拟 input、合成 PNG、虚构临时 Host/SQLite，未启系统设备/模型）。首次只读环境无可写 temporary directory，22发现、10 setup error；其余12通过，获准创建专用虚构临时目录后按完全同一命令复验通过。

## 下一最短真实软件接线及真实验收界线

1. **单一现有官方 Agent 的一个窄本机操作能力**，沿已验官方 companion pair 同一真实 Session/任务地址（原正式 P7 文本/语音不可自动扩大权限）。正式插件仅专属原 scope，复用官 tools.guard + 原 caller Stop，调用原 Host 的一次 exact 观察 / 待核动作边界，而不是自己运行 Brain 或复制 official registry；普通官任务保持原态。首项软件可用原合成图片/假设备实测，不授权限，不把模型自报作为效果。
2. **末端不重复造**。原 Owner ScopeAccess/BoundScreen + DispatchReceipt 才是实际放行、提交/未知的权威；一次调用在原 scope、当前 revision、精确 target/process/geometry、最新真实采集上核验；撤权先使真实 gate 失效，再发官方 cancel/清退。连接清退与设备物理释放各自确认；未知保留、不复发。官方插件后续可用实际原 native provider 或 Freefall 独立成熟设备层实现这个受限边界，实际 native 工具本身并不替代原 Host scope。
3. **独立读回**。实际事件投影只显示待核/失败/完成的真实用户内容；至少另取同 clock/target 的新帧，独立核对所需结果。官方返回“操作完成”、同样的图片、收包时刻或 UI 状态都不够。原 capture_for_review 与 verifier 可复用，审核过才给同任务真实终态。无屏幕录制默认持久化。
4. 首次真实本人验收需独立明确 **观察与允许操作** 的范围、目标窗口/接收方/预算/时限以及 Stop，使用无敏感信息的专属应用/自有窗口，确保旧源或未知释放不在途；只有当前软件/实物/平台安全门都闭合后再由本人决定。Linux 目前明确缺的是可证目标/显示源/输入/同钟域新帧设备通道，不从该实验获得真资格。现未集成正式 Desktop CUA 插件、未验证其 AppImage 内实际 CUA 软件/Native helper/Unix 或实际显示/采集/操作；没有 R7 真人闭环，只验证两接缝纪律和旧独立读回不回归。旧双句 72c 隔离官 App 候选仍须另真机软件核验。
