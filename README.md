# KouWen · 虚空叩问

**一个用自然语言与桌面交互的开源助手，正在开发。**

KouWen 的目标是让你用文字、语音和屏幕指向表达意图，由助手理解屏幕、在授权范围内协助操作，并让你随时停止或接管。浮球、气泡和控制面板是 KouWen 自己的桌面界面。

> **当前状态：发布前验证。这个仓库暂未提供可安装的 Beta，也不需要你提交 API Key。**

## 验证进度

| 平台 | 已验证 | 尚未验证 |
| --- | --- | --- |
| macOS · Apple 芯片 | 不填 Key 的 DSH 运行时启动与退出 | KouWen 安装、首次打开与原生界面 |
| macOS · Intel | 不填 Key 的 DSH 运行时启动与退出 | KouWen 安装与首启 |
| Linux · x64 | 不填 Key 的 DSH 运行时启动与退出 | KouWen 桌面功能与分发包 |
| Windows · x64 | Windows Server 构建机上的运行时依赖检查 | Windows 11 上的应用安装与启动 |

运行时验证不代表应用已能操作桌面，也没有调用真实模型。

## Beta 目标

下载安装后直接打开 KouWen，不用另装 Python、Node 或 DSH。需要云端模型时，在应用内填写自己的 DeepSeek API Key，无须在应用里另登录 DeepSeek 账号。应用内首次真实回复仍待验收。

## 进度与许可

- [构建和验证记录](https://github.com/weiyu199173/KouWen/actions)
- [版本发布](https://github.com/weiyu199173/KouWen/releases)（安装包通过验收后，下载入口会放在这里）
- [MIT 许可证](./LICENSE)适用于本仓库的自有代码和自有成品素材；第三方依赖仍遵循各自的许可证。
