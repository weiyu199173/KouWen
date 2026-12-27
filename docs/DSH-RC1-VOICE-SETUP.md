# DSH rc.1 新安装：官方语音输入套件

适用基线：DeepSeek Harness `0.4.0-rc.1`，与虚空叩问最终 VIS 联合预览。

## 新安装必须包含

- `@deepseek-ai/dsh-base`
- `@deepseek-ai/dsh-web-app`
- `@deepseek-ai/dsh-desktop-host`
- `@deepseek-ai/dsh-experimental-voice-input-bundle`（DSH 自带的官方语音输入套件）
- 联合版的叩问普通交互、外观设置扩展

DSH 的新建 desktop profile 可能未启用官方语音套件。即使 API 已配置、叩问扩展已安装，普通语音入口仍可能不可用。安装器应仅在全新 desktop profile 首次初始化时默认启用此官方内置 bundle；已有 profile（包括曾主动禁用该扩展的用户）保留自己的扩展选择与原配置，不自动更改或重新启用；不要另装第三方 ASR 或要求用户重复填写 API。用户仍自行开启麦克风。

## 回归与验收

1. 从全新 desktop profile 初始化，确认官方语音套件在扩展清单中启用。
2. 用户配置 DSH API 后，确认官方语音服务就绪，叩问麦克风按钮正常可用。
3. 用户自行开启一次麦克风，实际转写并发送普通问答与 DSH 任务；关闭麦克风后无持续录音。
4. 再测试已有 profile 迁移，确保原会话、工作区、API 配置和扩展选择（含主动禁用语音扩展）不受影响。

2026-12-27：从新安装的实际 profile 与本地 AppImage 的官方 bundle 清单定位到此缺项；23:34 联合预览本机补齐官方套件后重新启动，官方语音提供者状态实际转为 `ready: true`，未自动开启麦克风或重新填写 API。安装器补丁及真人语音验收仍须独立记录，不将本说明视作已交付给所有新安装的自动修复。

后续官方构建候选：[GitHub Actions 52132906937](https://github.com/weiyu199173/KouWen/actions/runs/52132906937)（`8f39a75`）；将上述首次初始化规则写入官方 desktop profile 初始化入口，并对全新 profile 与主动禁用保持作自动回归。该候选已通过 310/310 针对性回归及官方未签名 AppImage 构建，并上传临时工程产物 [17985841609](https://github.com/weiyu199173/KouWen/actions/runs/52132906937/artifacts/17985841609)。构建通过不等于真人语音操作已验收。
