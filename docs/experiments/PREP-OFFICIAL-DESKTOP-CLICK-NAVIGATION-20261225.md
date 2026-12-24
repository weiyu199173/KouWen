# 官方 Desktop 原任务点击导航接缝（尚未接真实界面）

基于已记录真人文字成功的 4d882d64ee88312186515fe03abd6a154d64b90a。本人确认看见正式 DSH 工作区/会话；本切片不重复实际请求、不改原工作台布局、不给小球再做一套历史详情。任务按钮未来走 canonical 官方应用显示（原独立 profile、单实例，若已关闭可正常冷启动显示，不提交任务），对应气泡仅在明确本人点击时导航到其已核对的当前 Session。没有准确对应任务时不能挑最近会话。

## 现有官接口与边界

官方公开 0.4.0-alpha.1 tag e018ed8b99eca2bef24dcd5299146e4e9ab002c4 的源码（实际 AppImage build30555dc7… 并非同 commit；本轮云已无先前已核 ASAR，未重新下载/运行）：
- `packages/client/ui-workspace/src/client/navigation.ts` blob 4a13fecee4a792a535327d4272fe0178ce764f81 L352–354，`uiWorkspace.openSession(id)` 原生调用 replaceMain/reveal，不新建/发 prompt。README.zh L32–34 明确未选中的空白 Session 隐藏。官方已有正常的会话列表/状态刷新。
- `apps/desktop/src/main.ts` blob 5d5d267fdd8912ca3c462c32945da082ba741050 L1731–1733，`dsh://open` 仅聚焦主窗口，不接受 session 参数；不能把协议冷启动宣称为已激活现有窗口。正式 canonical 启动同已配置 profile 是单独用户交互，不使用任务授予和外部服务。
- `packages/client/connection/src/rpc.ts` blob d86a6c58f07da6654fadb20322c03ce8ca6817fb L129–134、L183–186、L269–274，官方原 Connection handler/caller 提供实际 admitted Peer。官方的 `api-session/added`/activity 事件可以刷新列表，**不能直接触发导航**（用户未点时保持选择）。
- `packages/host/authentication-desktop/src/index.ts` blob 5b06244dfe61753dfb7752a52c8bd5a91544d8e3 L24–38，Desktop private auth 创建自己的 Peer；`connection/rpc-host.ts` L81 browserPeer 是另一可信 in-process Peer，L124–130 createPeer 使用传入调用方 Context。`packages/client/connection/src/peer.ts` blob 397839980e0c8086465176babb65958a061c7a0f 构造原 Peer 的 ctx/scope; `packages/core/scope/src/index.ts` L137–146/154–155 scope 在真正父 fiber 下建立；Cordis registry.get(plugin) L222–239 以实际 apply 函数身份查 runtime，Fiber L257–271 有真实 parent/runtime。用这些原身份做收窄，不能凭 'owner'、名称、客户端自报或 首次任意RPC mint；未证明官方实际包加载同一模块函数时必须拒，不读取/导出私密 cookie/Key。

## 已实现（未挂默认 caller）

- 在原 `OfficialDesktopLink.ask` 的实际已鉴权私管收据路径，收到 exact session 帧 + input_accepted 才留同 owner / task / revision / request / session 的只读内存事实。真实已确认 completion 仅保留该对应关系，原 _cancel 仍置位并关闭任务管道；未知/失败/显式 reset/Stop/已退出的原leader 退役，不能二次提交。本地显示 ID 不成为权限。
- `current_official_navigation()` 只读已有 Host exact task/turn/profile/project/selection/serial 与上述实际收据，检查原 delegation identity、profile file current、original request accepted、活动或真实已完成边界、实际 current；fixture_only 明确独立。无 HTTP/renderer command、新任务或权限。
- `navigation.mjs` 薄原官方 peer/短单次导航合同，**未在当版 companion package manifest/Host/Client apply 中安装，0默认调用**。需要未来官方同运行时实际 DesktopAuthentication.apply、scopeOf、原已核 Peer 活体与同任务可信 Native click。只接受 exact 内部 owner 当前 immutable fact/gesture，一次无目标参数的 claim、短5秒 TTL，读原 list 已有快照与 remoteAccess/current generation，然后调用原 openSession(sessionId)；不新建、恢复任务或外发。无默认监听/轮询，RPC/客户端调用不是新网络服务的证据。保留独立撤权边界，claims 与 client open 之间有传输时间，不宣称跨进程原子；真实接入须将 Native 选择/Stop/窗口生命周期 cancellation 同此事实绑定。
- 原 UI 合同：任务键未来 `official_workbench_focus` 仅 canonical 官 App（无 arbitrary target）；气泡未来 `official_workbench_open_task` 只带原本机 taskId/revision/turn，Host 重取实际对象，永远不把任意 SessionId 当导航参数。未接 actual native owner/official browser module，不能把这些未实现命令宣称 ready，也不依赖重启、猜测列表或原自研详情作为产品功能。官方 client bundle 需要原 `dsh.client.platform:web` + `./client` compiled module，并实际证明 exact Desktop auth fiber/owner，现保持独立备件。

## 测试与未证

首原实际 Unix Socket 软件夹具 2 项均在收到 ready 前失败；一次仅虚构任务诊断给出 PermissionError EPERM（cloud socket/系统策略，未定位到具体 syscall，不绕过）。随后以明确内存 private carrier 替身测试原实际 Host/Assistant SQLite/原 ask HMAC 和收据解析、明确替换 OS socket / peer/leader proof，不冒充真实官端。原 Host 真实完成/失败、wrong task/serial/selection/request、原明确 reset、只读对应保留、fixture 不能成为真实导航。初次 2+原4 共6/6；最终只新2/2 .087s。原 JS 5/5（.189s）实际 fixture 调原 openSession 合同，假 owner/browserPeer、旧/重放/过期/撤回、错误/归档/不可读、新 generation/close 晚回拒，未安装真实客户端。没有真实官方 App/实际 GUI / actual official peer / 本机用户设备 / 真 API / 用户内容。不是用户已经可点跳转的验收；需真实原 UI 纯虚构/隔离端到端确认后才启入口。
