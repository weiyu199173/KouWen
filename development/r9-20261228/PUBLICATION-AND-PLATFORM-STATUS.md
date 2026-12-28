# Stage 9 公开源码与三平台构建状态（2026-12-28）

本记录补充 [Stage 9 冻结记录](CHANGELOG.md)。限定 Linux 实机首次操作成功的工作版本仍是 Stage 9 冻结候选；本记录仅说明之后哪些独立组件已真实公开、哪些托管构建完成。**不代表已提交完整旗舰版可运行安装包。**

## 已合入公开 main

| 组件 | 可核验代码与证据 |
|---|---|
| 最终 Horizon 共享视觉渲染器与动作合同、DSH 八字段外观模型和 UI | [PR #1](https://github.com/weiyu199173/KouWen/pull/1)，[共享 VIS 审查及复测](../cross-platform-vis/README.md)。现有公开 Host 入口仍未替换，不能把已保存 renderer 当已启用原生桌宠。 |
| 独立本地语音投影、Speech Dispatcher、Freefall MIT 文本回声 | [独立源与测试说明](../computer-engine-next/computer_engine/runtime/LOCAL-SPEECH-REVIEW.md)；Windows 实际软件发现的 POSIX 路径问题已通过 [PR #3](https://github.com/weiyu199173/KouWen/pull/3) 修复。 |
| 离线依赖核验 | [独立 SHA256/兼容性工具](../computer-engine-next/computer_engine/ci/OFFLINE-WHEEL-LOCK.md) 及 [46 项实际 Stage9 依赖校验](offline-wheel-receipt.json)，实际 wheel 46/46 无缺失；非完整运行包下载。 |
| Windows 原生适配 | [独立源码与范围](../computer-engine-next/WINDOWS-STAGE9-SYNC.md)；源码 17 文件已合入，正式软件 CI 也已合入 [PR #5](https://github.com/weiyu199173/KouWen/pull/5)。 |
| macOS 原生适配 | [独立 Swift 补丁与固定上游](../stage9-macos-review/REVIEW.md)，源 [PR #2](https://github.com/weiyu199173/KouWen/pull/2)、实际 SDK 工作流 [PR #4](https://github.com/weiyu199173/KouWen/pull/4)。 |
| DSH 官方 rc.1 VIS / Linux 标题栏正常退出 | [PR #6](https://github.com/weiyu199173/KouWen/pull/6)，固定上游 a27af8b2726eccfcbdbffc1c79b5100248bb81bc；已合入 `engineering/dsh/` 视觉及退出补丁和独立真实构建工作流。 |
| DSH 官方 Session 接口示例 | [官方同 Session queue/steer/stop 独立接口](../dsh-official-selected-session-example/README.md)，实际固定官源码软件 fixture 9/9。已进一步发布 [独立官方工作台扩展](../dsh-official-workbench-extension-example/REVIEW.md)：[真实官方 CI 52226230431](https://github.com/weiyu199173/KouWen/actions/runs/52226230431) 的 13/13 fixture、类型检查、官方 Host 库与 ClientBundle 编译和真实 module 注册捕获均通过。只供已认证官方工作台内显式调用，不是外部桌宠完整接线或私有 Host 替代。 |

## 三个平台真实托管软件/构建结果

- **Linux DSH**：[Actions 52223503588](https://github.com/weiyu199173/KouWen/actions/runs/52223503588)，实际官方源码、固定视觉与退出补丁、527/527 (30 suites) 完整聚焦回归、unsigned AppImage preflight/build 成功。GitHub Artifact 18021761275，409,938,345 bytes 压缩包；到期日 2026-12-31 UTC，之后应按已公开的工作流重新构建，不误称旧本机派生包逐字节同一。初次 run 52220631182 的 11 项品牌期望及 pending-close fixture 问题已保留并真实修复复验。
- **Windows**：[Actions 52224275403](https://github.com/weiyu199173/KouWen/actions/runs/52224275403)，真实 Windows-2025/MSVC：242/242 Python，51/51 Windows native Rust，4/4 同owner speech，3/3 app-wire；原生 DLL、owner EXE 实际编译链接成功，3/3 已链接入口的负例；12/12 定向共享语音 fixture。初次 run 52223503394 发现的 POSIX SSIP 路径问题已在真实 Windows runner 修复复验。实际用户设备、原生 DSH 联合运行及正式包未验。
- **macOS ARM64**：[Actions 52224037702](https://github.com/weiyu199173/KouWen/actions/runs/52224037702)，真实 Swift 6.1.2/Xcode 16.4/macOS SDK 15.5；原生 freefall-client 编译链接成功、所有 8 个具名 Swift fixtures 实际通过、10 个精确源文件 hash 复核。Intel SDK 及真实 TCC/桌面/键鼠/语音/产品包未验。

## 尚未解决：完整公共运行入口

先前冻结候选的完整桌宠 Host 与 DSH/Freefall 运行入口仍未通过正常公开发布审查。即便从当前公开版本新写的、只新增两个固定静态资源路由的独立视觉入口在实际 loopback 软件回归通过，整个混合 Host 文件的公开审核仍被拒绝；未发布该候选，也没有通过改名、拆分、换传输途径或替换权限逻辑绕过审核。公网 main 有最新独立 renderer 和可复现组件，但旧公开启动入口尚未切换为整个 Stage9。不要将 README、组件测试或三个托管软件构建冒称完整产品恢复成功。

后继 AI 先读本文件、[START-HERE](../../START-HERE.md)、[冻结清单](CHANGELOG.md)、[最终VIS](../../docs/VIS.md)，以前的代码/演示仅作历史。正式恢复须以用户授权取得的真实冻结运行归档和已核源码为基线，并通过清晰正常的公开入口审查、真实产品闭环和独立平台设备验证。严禁将真实凭据、账户、用户历史或屏幕/原音写入公开仓库。
