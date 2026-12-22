# 虚空叩问 · 全平台离线便携包

这是工程预览，未完成 macOS 12.7、macOS 13 或 Windows 10 真机认证。确保运行符合你所在机构的许可；若系统或单位策略阻止运行，不绕过。

解压整个目录再使用。Mac 在「关于本机」查看芯片；Windows 在「设置 → 系统 → 关于」查看系统类型。

| 系统 | 启动文件 |
| --- | --- |
| Intel Mac | `Mac-Intel.command` |
| Apple 芯片 Mac | `Mac-Apple-Silicon.command` |
| Windows 10 x64（1903 起） / Windows 11 x64 | `Windows-Start.cmd` |
| Linux x64 | `Linux-Start.sh` |

启动终端后，打开屏幕显示的本机地址。第一次载入慢是正常现象。退出请在启动窗口按 Ctrl+C。便携目录只内置一份官方千问 1.5B 量化模型，不需要重复下载；没有账号，也不会向云端回退。

`RELEASE.json` 记录构建提交、平台和权重来源，`SHA256SUMS` 便于在导入物理隔离环境前校验。其他文件不要单独移动。如果介质或文件系统禁止执行，可把整包复制到机构批准的目录后再运行。

若改用联机版，请只在符合数据政策的设备上手动配置供应商地址、模型和环境变量 `VOID_API_KEY`，另起联机模式，并核对每次要发送的内容。离线包的启动脚本不会开启联机选项。

如果离线回复提示「达到生成上限」，已完成的历史和当前问题、引用草稿仍保留，半截回复不会进入对话。请缩短问题或拆成几轮后再手动发送；不会自动重试或切换服务。

## 可选：启动前检查本机文件

在解压目录根打开终端，按系统选择一条：

```sh
# Intel Mac
./platforms/macos-intel/void -inspect-offline -model "$PWD/models/model.gguf"
# Apple 芯片 Mac
./platforms/macos-apple-silicon/void -inspect-offline -model "$PWD/models/model.gguf"
# Linux x64
./platforms/linux-x64/void -inspect-offline -model "$PWD/models/model.gguf"
```

Windows x64 在包根目录用 PowerShell：

```powershell
.\platforms\windows-x64\void.exe -inspect-offline -model (Join-Path (Get-Location).Path 'models\model.gguf')
```

预检不执行引擎、不读 API 密钥、不启动服务或浏览器。它检查本地引擎文件是否可读，并核对 GGUF 文件头；通过不等于文件安全、完整、获准执行或与旧系统兼容，也不能判定挂载是否联网。仅检查你信任、机构允许的直接本地路径。正常双击启动不会自动执行这项预检。

## 旧电脑的可选启动方式

如果包内有 `Low-Load` 文件夹，可双击里面与你的芯片或系统对应的同名启动文件。该文件夹只有两个 Mac 入口与 Windows x64 入口；Linux 使用包根目录的启动器。它仍使用那一份本地模型，但将上下文从 2,048 减到 1,024，并固定 2 个计算线程。这个快捷入口不会改动模型、便携包文件或永久设置，也不会切换到联网模式；下次双击包根目录的普通启动器即可恢复默认。

小上下文适合短问题和短摘录，可能保不住较早的对话。模型权重体积不变，不保证提速、低内存运行或旧系统兼容。仍应使用获准的目录和正常系统权限，不绕过签名或机构限制。

## 核对文档原文

选择 TXT 或 Markdown 后，点「先核对原文」，输入 1–3 个关键词，可以查看同一行、同一句的逐字命中和行号。这一步不调用模型、不需要联网，也不改变本轮引用。只有点「把这句设为引用」才会把该句放入本轮草稿；发送仍需手动操作。词同时出现不代表谈的是同一对象，找不到也不等于原文没有记载。生成式回复不替代原文，重要决定请自行核对。
