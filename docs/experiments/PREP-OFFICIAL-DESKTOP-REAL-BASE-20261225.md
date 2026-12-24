# 本人机官方 DSH 原版桌面可见/登录基础证据（2026-12-25 05:52 UTC+08）

独立原版安装基础验收，不是叩问插件联调、真人委托闭环或全功能验收。

- 官包来源：官方 develop/nightly feed 实际 HTTP200；Linux x64 **DeepSeek Harness 0.4.0-alpha.1** AppImage，411320769B，官feed SHA512 Base64 `CAFqdnhiWgK2kc3AyopoNbNhp0RpfJhr3eZT35i9WPnNhTOGW0/y5cyw4o7jgvZoKzpeaI7vHujshUgEdvAU4A==`，云只读下载验证与本人机下载核对一致。实际包内 build commit `30555dc7f7cc1e0e88573621ef7839e155cd7deb`、dirty=false，不能替换为同版本公开tag/e018ed8源码证明；官包官方feed完整性不等于独立签名验收。见[实物核验](https://github.com/weiyu199173/KouWen/tree/1cae02d7712409e67b26bf0756410484a12f8831)及[正式底座](PREP-OFFICIAL-DESKTOP-BASE-DECISION-20261225.md)。
- 05:47 首次独立隔离原版启动：原AppImage extract-and-run，Linux bwrap只有lo、无默认路由、普通uid、保原 Chromium sandbox（nested user namespace 实测可用、无 --no-sandbox）；私有新profile、Wayland实际应用窗口。本人问及中文界面，确认确实实际看到**官方原版桌面**，不是临时GTK/Web载体，也未看到原叩问合成任务会话。180s时限命令 exit124；主控观察无sandbox fallback/no_display/Wayland/Host failure，不能从生存期推出全部功能可用。此临时profile后来由本人输入凭据，**禁止读取、复制、归档或复用该profile/Key**；没有本机真实模型返回实证。
- 本人明确要求正常真机官方应用而非临时沙箱。随后主控在本人机新独立持久profile实际安装并正常启动同exact官包（SHA512再次核对），不继承旧试验凭据、不关闭真实网络、不禁用官方原Electron sandbox。05:52本人明确反馈已用API Key登录/配置。仅记录本人已在实际官方应用看到并完成该操作；未读 Key、profile、真实对话、用量、账单、服务器认证回执，未代本人输入凭据或发任何实际模型请求。该持久profile和凭据由本人保有，不用于后续合成QA。
- 独立开发继续使用新的私/tmp profile、固定虚构Key、严格同runtime自身127、无实际设备/外部模型；生产将通过受信 MIT 官方插件接同一任务与官方完整工作台，不改原官方壳、不另起Agent、不读官方owner cookie或用户Key。实际 alpha1 插件任务与原小黑洞的同会话接线、授权、Stop、用户实际任务/答复仍待验；旧rc4普通真人声音→文字答复结果不混为新版/Desktop。官方原版已可见登录是明确里程碑；2.2–2.7 与 CORE R7 不降低，正式 Live 下一版。
