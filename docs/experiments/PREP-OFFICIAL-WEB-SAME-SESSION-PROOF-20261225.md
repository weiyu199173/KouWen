# 官方完整 DSH Web 工作台——同一运行时、同一真实 Session 首次受控证明（2026-12-25）

本人最新明确要原官方 DSH 工作台、完整功能和官方升级/扩展，不另造任务界面，
最多后续调整皮肤。Linux原生小球仍保持黑金、短简报与原Host权限；任务界面选官方。
本片没有改造原官方安装包、复制工作台、另建代理或以裁剪版替代完整 DSH。

**真实软件受控已通过：** 独立提交 `3410a48571f85a0acd8dfd333ed0e660b1126afc`，
父基线 `3102c753d05f1aef0c7a6a0be9f605d87764f168`，仅三个新 QA 文件；
原锁版 @deepseek-ai/dsh、Web App、Frontend、Session Controller
均 0.3.0-rc.4，沿项目既有锁依赖。在主控已准备的真实本机锁运行时执行，
未安装新软件，全部目标与模型答案是固定合成数据，未调用真实服务/设备。
本人设备路径、实际身份、密码/Key、语音、真正历史或私人内容均不进入档案。

## 为什么不在现 SDK 边上另外启动 DSH GUI

原已真人成功的 SDK 路是每轮 private stdio + 独立临存 HOME 的
`sdk-minimal`；SDK Client spawn 持有子进程，结束清理，实际该 profile 不含
Web 工作台。官方 rc4 发布 SDK-app README 明示不启动 Web server，
官方 Web 是独立完整 profile。仅共享 HOME/日志或另启 Web 不能证明当前
同一运行中 Session；不得凭文件或另一个 Agent 假冒原任务。
本轮正常真人 SDK 成功版本保留为已验证回退，不算官方工作台已合体。

已实际按锁文件 resolved/integrity SHA-512读取官方发布 tar，而不是仅凭上游
master 中相同 version。锁版 Web-app patch Git blob
`6fbbf62728e2f6fe9f924aaac084b9837a25399b`，
SessionController `src/index.ts` `0b923b13b96dedc999588b7af88dcde28fe87b57`。
对应实际 Web `--profile web --no-open --host 127.0.0.1 --port 0`、真实
webserver/官方内建前端；Controller create、prompt、follow、cancel、
实际 workspace attach/官方 list；prompt.accepted 只表示 inbox受理，cancel
keepInbox 只申请停止当次，不是权限释放。以真实发布包及原始函数为准。
官方已有原 Client `uiWorkspace.openSession(actualSessionId)` 导航、
light theme/font 和收束完成过程选项；完整原UI应保留，无需重画。
相关官方原源码/说明：
[Web bundle](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/bundle/web-app/README.md)、
[Session Controller](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/api/session-controller/README.md)、
[SDK profile](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/bundle/sdk-app/README.md)。
实际 tar hash 不必与某源码快照相同，以发布锁为实运行证据。

## 实际一次 proof

- 仅独立私有临存HOME/workspace；**官方完整 Web profile** 本身及原有前端、
  preset、Controller 均由正式 CLI/锁依赖 boot；不启动第二 SDK。QA 临时 overlay
  禁遥测/历史上送、辅助 title 模型、重试、工具执行；原应用功能安装包不动。
  固定 synthetic provider 接收端，自有127、原 loopback guard 加子进程/
  UDP/非127 DNS 防线（应用层，不冒充 OS 沙箱）；stderr/stdout不采原日志，
  不导出 owner token。此QA不是正式产品权限预设。
- 受信 inproc 插件通过官方 workspaceRegistry 和 SessionController create，
  验证 **真实返回 sessionId** 与 workspace attach；官方 list 实际有且仅该行；
  同官方 follow opening snapshot 后，exact requestId 的 durable user/message，
  实际 assistant/message 及同回合 completed turn/end。不是单看idle/模型自述。
- 同一个 controller 及 same Web runtime，通过官方 readResource 和内部
  browserPeer 读到实际原前端 HTML；同时真实 numeric127 HTTP匿名 GET /
  被拒（401）。不向球、模型或owner以外发放官方工作台cookie/token，不将
  owner身份伪称只读权限。没有启动浏览器或渲染GUI。

主控在实际锁环境、本人机的软件合成复验获 **exit0**：

```
lockedWebAssets: true
officialFrontendRead: true
officialUnauthenticatedListenerRejected: true
exactOfficialSession:
  stage: completed
  failed: false
  officialHtml: true
  workspaceAttached: true
  officialListed: true
  followOpened: true
  inputAccepted: true
  matchedInput: true
  matchedAnswer: true
  completedTerminal: true
  streams: 1
  deniedStreams: 0
  deniedTools: 0
localModelAttempts: 1
localModelValidated: 1
localModelRejected: 0
ownedGroupInactive: true
realProvider: 0
device: 0
guiRendered: false
```

代码 blob：
- `packages/xk-agent/experiments/native-workbench/official-web-proof.mjs`
  `222909027c85c8146cb08696fda11fc15b1c0c10`
- `packages/xk-agent/experiments/native-workbench/official-web-proof-guard.mjs`
  `4beeaa5a96258aab64052480ff43e8e852607dbd`
- `desktop/qa/native_dsh_official_web_probe.py`
  `96389b7fa2236f235ef8ea616bcd8c57b9f856c2`

云只验语法、既有锁资产缺失入口0启动/0请求退出以及5/5真实本地拒绝
（非127 fetch/TCP、子进程、UDP、非127 DNS）；B 静核实际三个blob，
未见阻合安全项。实际完整 Web runtime 结果是以上主控本机软件实测，并非
云伪SDK/DOM。只在已有锁版资产环境、无真实Key/设备/用户应用历史中复现：

```sh
env -u DEEPSEEK_API_KEY -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY \
 PYTHONDONTWRITEBYTECODE=1 python3 -B -m desktop.qa.native_dsh_official_web_probe \
 --node-root <已准备官方锁Node绝对根>
```

缺 Web 锁资产时拒绝启动，不自行下载安装；未知结果 exit2，不恢复或自动重试。
当前 probe 没有把原 Host 的真实语音权限接入完整 Web，也没有实际 GUI
渲染与导航，没有真任务或电脑操控，没有改原真人SDK成功入口或正式权限。

## 下一条真正有用的接缝

在**同一个**正式 DSH Web runtime 内安装最窄叩问连接插件（官方配置/插件扩展，
非fork）。原小球/Host的已受理完整语段和exact task/rev/turn通过受限近端认证
交官方真实SessionController；保存实际 returnedSessionId 一对一证据，
官方原UI直接读同一Session/事件、通过原官方openSession导航（不发prompt）。
正式用时本人的完整官方工作台仍自己掌控全部既有功能；叩问不获得 owner
Cookie 或把官方账号总权交给模型，也不把叩问一张voice relay票设为整个官方
Web runtime的真实模型环境。仅叩问授权的Session用原任务、工具/模型范围、
成本/current/veto/Stop门，其他官方本人Session不误伤；官方普通工具、插件、
模型设置和升级不被改为自研分叉版。原sdk-minimal真人成功可回退直到真实同根
接线另验。实际原语音/Host→正式Web同Session、导航/原生显示、并发、屏幕/
操作/独立读回、真实服务和留存范围均待各自明确许可及实证。
