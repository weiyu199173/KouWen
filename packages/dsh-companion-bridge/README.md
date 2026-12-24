# KouWen · 官方 DSH 桌面连接插件

MIT 独立预览组件，仅针对实际官包 0.4.0-alpha.1。官方完整 Desktop、工作台、会话、凭据及其他插件仍由官方 DSH 所有。本包不是第二 Agent、另一工作台、模型服务或安装器；无依赖/安装脚本，不读 API Key 或 owner cookie。

安装时连接行 disabled，只有专属官方文字 preset 的配置注册。用户在官方 Plugins → Add plugin 选择核验的绝对本地 tarball；无需 npm 发布，不编辑用户主配置。正式原版已在本人机正常安装/登录；本包仍须实际安装/所选任务同会话验证，未批准前不在正常个人档案启用。

## 一次明确文字任务

启用连接行只允许检查本机 XDG_RUNTIME_DIR/kouwen-dsh 的 0700 私有目录。必须由独立可信原 Host 在实际用户选择任务并通过权限后，提供同目录 grant.json（0600、普通文件、非链接）及0600 Unix socket bridge.sock。grant.json 是紧凑 JSON（与 JSON.stringify 等价，无重复字段），包含 nonce(64 hex)、expiresAtMs(≤90秒)、taskId(32 hex)、revision=1、requestId(24 hex)、goalHash(SHA256 UTF8)、provider=deepseek-official、model=deepseek-flash、maxTokens=1024、reasoningEffort=off。socket 首帧是插件 ready；原 Host 只回一次紧凑 JSON kind=goal、nonce/taskId/revision/requestId/goal，且必须真实核自己的官方插件对端以及当前用户授权。固定空工作目录是 XDG_DATA_HOME（缺则 HOME/.local/share）下 kouwen/desktop-text-workspace（0700，用户授权由原 Host 创建）。插件不读工作区文件。

独占marker先耗nonce，不自动重连、重试或退款。原官方 API-key Provider 内部使用用户已配置的 credential service。读取的是非secret路由/配置存在状态而不是 Key；变更观察、精确官方目的地、专属preset零工具、单请求/单stream、仅授权用户文字，不能宣称实际HTTP事务原子绑定已经通过。其他官方会话和用户模型默认设置不改。

实际官方会话create/follow及durable user/rpcId、真实模型公开文字、完整turn/end返回实际sessionId和任务进度；不造进度。未知态本地否决/禁止续任，尽力移除exact仍在队列的项，不用缺turn CAS的宽泛cancel()取消可能已发生的用户另一个回合；已发模型可能继续，须在官方可见任务核对/Stop。原真人SDK成功回退保留，正式逐任务Stop、真人权限、实际provider收据仍待联合验证。此private same-UID连接不是抵抗恶意同UID进程的OS沙箱。

## 本地预览包及测试

从仓库目录执行：
    node --test packages/dsh-companion-bridge/test/contract.test.mjs
    python3 -B packages/dsh-companion-bridge/pack_local.py /absolute/private/output

得到本地可安装tgz和精确SHA256。先在全新隔离官方Desktop安装/检查禁用状态，绝不打开用户真实profile。可明确配置fixtureOrigin为同only-lo的自有数字127模型、真实环境fake Key offline-fixture，仅在外层实际网络隔离中使用；不是正式路由。不发布、不使用实际设备或服务。本包需要可信原Host的用户许可接线，未提供真实NativeHost安装/启用动作。
