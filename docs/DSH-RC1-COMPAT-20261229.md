# DSH 0.4.0-rc.1 官方稳定通道适配（独立候选）

基线：main 269c425401542310295f41239d61f208859db803，承接已发布的真机准备分支 agent/dot/device-test-20261229 的 1da694f5f65e0fe5d0372e0dfba4bc38cf1b0b4a。负责人明确先适配新版，再做真人联调。此次在 agent/dot/dsh-rc1-compat-20261229 独立提交，旧 alpha.1 分支、已配置的旧官方档案、原私有 Stage 9、真机 X11 构建及原测试记录保留；不合 main。

## 官包与实际版本锁

- [官方 rc.1 发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.4.0-rc.1)（候选发布，并非正式 R7）及 [官方 Linux 稳定通道清单](https://download.deepseek.com/dsh-desk/feeds/linux-x64/stable-linux.yml)：2026-12-28 09:11:25Z，0.4.0-rc.1。develop/nightly 也是 rc.1，但不同构建/摘要，不混用。
- [稳定通道官方 AppImage](https://download.deepseek.com/dsh-desk/bin/linux-x64/stable/deepseek-harness-0.4.0-rc.1-linux-x86_64.AppImage) 实际下载并校验 411,676,750 bytes，SHA512 ec1716ae3b53832ffbb05207ea472eb6b65f6e5074ff5560a75a166ad24bc8ae3d066390c2a61ad2b63fea264235345d4afaaea4e3534ef9be76a571eec204c6。原 _image 精确锁已更新，实际包接受，错误小文件拒绝。旧 alpha.1 启动锁仍在原独立分支，不添加任意版本通配。
- 实际官包 CLI 0.4.0-rc.1，Node 24.22.3。实际 app.asar 中原官方 ASR、auth、LLM API key/account provider 及 SessionController 函数、createUserMessage、默认模型选择、账户状态、实际 prepareCall 源码指纹与既有严格锁一致，保留而不是降低校验。语音服务整体源码摘要一致；Cordis/Loader 新包的整体摘要按实际版本复核。
- 新本地插件 0.1.0-preview.8，engines.dsh 精确 0.4.0-rc.1，本轮最终打包 SHA256 bd2108963dbe798c36525935ea2ba788b53ae538b5aa7d64b19be7e4b4026778，不上传官二进制或用户资料。

## 必要实际代码适配

rc.1 公共 WorkspaceRegistry 中每个 Workspace 的 path 已移除，环境由 defaultEnvironmentId、公开 environments.get/mainDirectory 和 resources 表达；官方 Session 创建取对应环境主目录。旧桥的 workspace.path 会失效。集中新增 workspace-scope.mjs，同一 workspace 对象、default Environment ID、原环境 store 身份、环境更新时间及**唯一真实目录**均必须匹配；不允许仅因主目录相同就批准多目录工作区，也不回退已移除的 path 字段。描述、D 提交和观察/停止、旧单次预览都接这一实际边界；跨异步步骤和旧预览实际模型发送前重新验证。多目录授权需要未来的显式完整范围，不是本次 P0。

官方 rc.1 的真实 cancel(request) 仍按 sessionId 调用 agent.cancel(keepInbox:true)，返回 accepted 并非精确 turn/完成回执，故保持既有 exact pending Stop，已经 claimed 的远端任务仍报告 unknown。新适配不增加模型调用、不把 DSH 变成首脑、不改变 Freefall 视觉或用户授权、VIS、CORE/R7。

## 验证（云端的软件/原官模块，非真机）

目标 Linux 电脑断开连接后，以独立云电脑继续公开包软件适配。没有读取或迁移用户本机资料。只用假的任务、假凭据、合成语段、本机数值环回及原官包实际模块；真实服务、鼠标、原音、屏幕、计费均未调用。

- Python Host/真实入口联合软件复验 55/55（原 P0、V2 与选屏、持续源及官方入口，固定准备源码）。一次初始导入缺 freefall，按 CI 流程锁定准备 Freefall/MiniSkydive 后通过，未剔除失败测试。
- Node 24 项，23 通过，1 既有环境依赖跳过。新增 rc.1 环境同目录、变更、multi-folder 拒绝、旧 path-only 拒绝。
- 5 个实际官模块 fixture 全通过：真实 rc.1 Session 消息日志、D single/new/continue/revise/unknown 防重复，实际观察、精确 pending Stop 与不取消其他任务、API key/account 元数据、历史首脑 carrier 仅测试兼容性，实际生产首脑仍官方直连。另覆盖环境在 create 后被扩张时 unknown/零新派发、观察/Stop 范围变化时拒绝。
- 5 个实际 ASR 软件场景通过：原正常完成、撤回、限定 API key 完成、限定撤回、错误接收方零 POST。最终 preview.8 解包后，实际 rc.1 Cordis Loader 加载官 ASR row 的完成/撤回/错误接收方 3/3，原官方正常 provider 不受影响，卸载后不再接受旧 provider，外部网络 0、真实设备 0。此处不是在真实用户 profile 安装插件的证明。
- 官 CLI 版本、原包 _image、Node 版本校验通过；试图仅在云端构造虚构 X11 测试屏的 Xorg socket 启动失败，未证明真实 GUI 安装、真实官工作台配对或真人体验；不绕过 OS/Sandbox。

复跑实际官包模块（使用已 SHA512 校验并解包的官方 AppImage 的 resources 目录），从本分支仓库根执行：

    export ELECTRON_RUN_AS_NODE=1
    export XK_DSH_RC1_ASAR_MODULES=<absolute-appdir>/resources/app.asar/dsh/node_modules
    for f in packages/dsh-companion-bridge/test/official-*rc4.fixture.mjs; do
      <absolute-appdir>/deepseek-harness --expose-internals "$f" || break
    done
    node --test packages/dsh-companion-bridge/test/*.test.mjs

历史 rc4 文件名保留方便既有调用；实际 rc.1 fixture 严格校验各包版本与 lib/index.js 摘要，不仅根据版本号通过；仅真实软件模块与替身任务服务。ASR probe 读取合成 WAV stdin，无用户音频。完整真机按主控 [DOT-DEVICE-PLAN](DOT-DEVICE-PLAN.md) 仍从第0轮开始。

## 下一步本机

目标机连接后先核实新版本机下载是否完成（不得把云下载视作本机安装），安全同步该独立分支、验证新版包摘要、独立安装 preview.8 bridge、验证真机启动/退出及原配对，不读取或迁移密钥到首脑。旧 alpha.1 用户档案仍保存。测试 DSH 原模型配置与显式首脑 Key 由本人本机管理。随后 P0 A 只看、D 禁用、不开麦；用户确认选屏、接收方与费用后再真实提交。A 实测、语音与 D/C 各独立按序放行，实际时延、性能及 R7 还未验收。

## 2026-12-29 本机续接：预备验证（未进入真人测试）

- Linux 目标机重新在线后，实际同步候选 ec71136（tree c9b362e），main 仍为 269c425。在另一个干净工作树安装，保留旧测试和用户恢复的 Stage 9 原目录。
- 官包从断线的部分文件续传，目标机最终按同一 411,676,750 bytes 和 SHA512 实测完整性通过；实际解包 CLI 0.4.0-rc.1、Node v24.22.3。使用新独立档案隔离网络启动官方工作台，成功初始化 desktop profile，35 秒限时结束；不是已通过正式配对或用户服务验证。
- 目标机实际 CLI 离线安装 preview.8，包 SHA256 与上文一致；17 个已安装文件与仓库源字节一致，CLI list 显示精确插件版本。五项官方 SDK 软件 fixture 在目标设备实际官包上全部通过（合成/隔离数据）。
- 复用已校验 X11 原生执行器与现有 Python 环境，验证 import、独立 Assistant 档案、单显示器元数据（1440×900、scale 1）及新启动入口。P0 依旧只看、禁 D、默认不开麦；实际配对、模型配置、屏幕、语音、坐标/输入、真实反馈与性能尚未验收。
- 不读取旧档案密钥，不采集屏幕和原始音频，不迁移用户资料，不合 main。下一步由本人配置独立新官方工作台并正常退出，再确认选屏和真实首脑模型测试；先键盘 A，再逐步启用其余能力。
