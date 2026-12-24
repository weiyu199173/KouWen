# 正式官方 DSH 桌面底座，Linux 准入与同会话接线（2026-12-25 05:38 UTC+08）

负责人确认官方完整桌面版、官方插件优先、Freefall 成熟部件组合。叩问不是重新开发工作台或模型：原黑洞、授权/接管、轻量采集、语音、动作读回与简报是自身产品；正式工作台保完整官方原应用、原生壳、会话、插件、升级。官方标准工具可存在，但不等于叩问获得使用权限；不传桌面 owner 凭据给浮球/模型；同一 DSH 唯一运行时与真实 sessionId/rpcId/task revision，原Stop、旧票、绝对期限、未知释放和权限账本不变。

## 已有实证与边界

- [普通云真人长句成功](PREP-ORDINARY-FIRST-REAL-LONG-VOICE-REPLY-20261225.md)：04:58本人实际获文字答复（原锁rc4 SDK），无屏幕、输入、Search；保过渡回退，不等完整Desktop。
- [官方Web实际同会话/原Host](https://github.com/weiyu199173/KouWen/blob/1dae11f03df984e0fd6a24340abc50a37b1e938b/docs/experiments/PREP-ORIGINAL-HOST-OFFICIAL-WEB-JOINT-20261225.md)：原软件合成真实源码链2/2，本机实际官方Web runtime与原Host同任务，正例真实持久输入/答复/终态、Stop迟到拒绝；旧生产relay0、真实外部服务0、GUI未渲染。是可迁移官方会话API实证，不冒充Desktop。
- [独立展示候选](https://github.com/weiyu199173/KouWen/tree/68ed04908b9a1ca4a74b85ea36a92f25bd8d9901)：一次短期Linux GTK ephemeral载体读取同一模拟任务官方网页，而非自研工作台；纯合同8/8，实际GUI未验；保留内部候选，正式路线不依赖它。

## Linux 下载来源（实际核对）

- [官方产品下载](https://deepseek.com/download/)及[Harness](https://deepseek.com/harness/)在此轮均仅列macOS/Windows。官方GitHub [rc4发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.3.0-rc.4)无公开AppImage附件；官方[rc4固定打包文档](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.3.0-rc.4/apps/desktop/packaging/README.md)明确Linux x64当时仅测试nightly发布；可在Ubuntu x64本地构建官方源码，亦有未签名本地构建。
- [0.4.0-alpha.1 官方发布文档](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.4.0-alpha.1/apps/desktop/publishing/README.md)已定义Linux x64网站固定路径。本人机2026-12-25实际 HTTPS HEAD `https://download.deepseek.com/desktop/dsh-latest-linux-x64.AppImage` HTTP404；开发云一次HEAD未连通。这不是下载成功，也不能从打包功能推断已公开发行。不能混新alpha与已验证rc4锁依赖；不使用未批准的社区二进制、不冒充官方签名。
- 05:39后进一步读取官方实际 [develop-linux.yml](https://download.deepseek.com/dsh-desk/feeds/linux-x64/develop-linux.yml) 与 [nightly-linux.yml](https://download.deepseek.com/dsh-desk/feeds/linux-x64/nightly-linux.yml)，两HTTP200、0.4.0-alpha.1、同大小 411320769 bytes、同 SHA512 base64 `CAFqdnhiWgK2kc3AyopoNbNhp0RpfJhr3eZT35i9WPnNhTOGW0/y5cyw4o7jgvZoKzpeaI7vHujshUgEdvAU4A==`；stable-linux.yml 返回404。真实[官方预览产物URL](https://download.deepseek.com/dsh-desk/bin/linux-x64/develop/deepseek-harness-0.4.0-alpha.1-linux-x86_64.AppImage)由feed提供，尚未下载核完整性或运行。固定网站链接404不等于没有任何官预览包。负责人随即要求暂停rc4重复构建，优先核该独立alpha版本实际官方产物及插件兼容；rc4已有验证冻结，绝不混新旧锁。
- rc4 原版源码开发桌面为可回退备选（本轮暂停构建）。官方[开发要求](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.3.0-rc.4/docs/development.md)：Node ≥24.22.3同24系（或≥26.13.1），pnpm锁版11.28.5，`pnpm install --frozen-lockfile`；官方 `pnpm run dev:desktop` 构建并启动；`pnpm run start:desktop` 为已构建启动；Linux原版 `pnpm run package:desktop:linux:x64:local` 本地不签名AppImage。必须独立HOME、DSH_HOME、Desktop userData；不要开启真Key/provider、更新外发、浏览器登录或用户项目，不直接在本人低配置机进行重型构建。实际依赖、资源、构建、启动、升级回滚另记，不能声称已安装/已可执。
- 原版官方 [Desktop源码说明](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.3.0-rc.4/apps/desktop/README.md)与独立锁包审查：桌面为 Electron 原生壳+完整 Web 客户端，Desktop profile独立官方Host私有连接、原官方资源；已存在官方应用/Host和插件管理、真实SessionController。原 `dsh://open` 聚焦已运行应用，不等价于指定会话；正式通过受信插件（安装、版本、能力明示批准）用实际 `ctx.sessionController.create/prompt/follow`、客户端 `ctx.uiWorkspace.openSession` 真 returned id，球只发有界当前cap/任务事件，绝不获取owner cookie。官方cancel仅请求取消当前turn/保队列，不能替代原撤权/清退。用户直接官方工作台功能保留，叩问委托逐session约束provider、工具、预算与动作。

下一验收：独立官预览包版本/完整性核对、真实原版完整Desktop启动与正常退出→原球/原Host合成完整目标通过最小受信插件进入同实际会话→官方真实UI列表、对话、原回执及旧Stop否决→另获本人明示服务/数据/设备范围批准后真人同委托闭环。原CORE 56项/R7、2.2/2.3、Live延期与原视觉均不降。

## 05:43 开源与实际官包补证

负责人确认叩问为开源项目：先实现独立 MIT DSH 插件，使用官方公开扩展接口，避免长期维护 DSH fork 或替代官方更新机制。通用成熟能力将来经独立复现、安全/兼容审查后可考虑官方 PR（不是本轮提交外部PR或授权变更官方仓库）。产品自身能力及个性角色仍由叩问维护。

C实际从前述官方develop地址只下载一次 AppImage，60.62s，411320769 bytes，SHA512 hex `08016a7678625a02b691cdc0ca8a6835b361a744697c986bdde653df98bd58f9cd8533865b4ff2e5ccb0e28ee382f6682b3a5e688eef1ee8ec85480476f014e0` 与官方公开feed完全匹配；HEAD develop/nightly 均200，无重定向、同长度/ETag。此为官方0.4.0-alpha.1 Linux x64预览包来源与传输完整性，不是已实际启动、OS签名或正式稳定下载，也未涉及用户机安装。后续仅隔离检查包内确切版本与官方profile，再做同版本合成插件联调。

实际同版本官方源码 [desktop-host](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.4.0-alpha.1/apps/desktop-host/src/index.ts) e38d10c84a0e01672371b20ed9d50c6990a06208：通过Electron IPC接受私密启动凭据，从官方安装runtime及外部desktop profile运行原Host；[profile.ts](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.4.0-alpha.1/packages/boot/app-boot/src/profile.ts) 11cc5d711a233d5211eb796e5c5ddcaca2967331：保留现有 `cordis.patch.yml` 并在原官方 bundle 后加载。独立插件首验按新版本实际包，不修改原版壳或复用私人凭据；云端有真实rc4源码checkout但未安装依赖、未构建，重构建已暂停。