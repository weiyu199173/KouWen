# 虚空叩问 · 受限的系统计算器适配器

> **历史专用适配器，不接当前 Host 默认执行入口。** 以下固定算式/系统计算器接口与原生复现说明只为检索历史代码、回归和独立对照，并非当前旗舰运行或验收命令。现行通用看屏、操作与权限依据 [CORE](../../CORE.md)、[TASKS](../../TASKS.md) 和 [MODEL-FIRST](../../docs/MODEL-FIRST.md)。

这是旧桌面助手的受限执行适配器，不是通用桌面控制器，也不是完整的 Freefall 集成。原生分支只操作新打开的、通过系统身份检查的 Windows Calculator 或 macOS Calculator；不拥有截图、屏幕回传、剪贴板、键盘模拟、任意脚本或后台控制能力。Linux 会明确报不可用，不拿 Python 算式结果替代系统计算器显示。

## 接入同一任务

```python
from desktop.execution import execute
receipt = execute(37, "×", 24, approved=confirmed_by_user,
                  cancelled=stop_requested.is_set, on_event=task_event)
```

业务层在用户看清目标和算式、实际同意后调用，不能从模型输出或请求 JSON 的布尔字段直接构造授权。请把调用放在任务工作线程，不要阻塞用户发出停止请求。每次只接收一项：0–999 的非负整数，加减乘、能整除的除法。不得在任意来源的公式上执行 eval。首次启动或授权失败必须显式报错。已打开的系统计算器不会被清空或接管；用户可手动关闭后另行授权。进入后台、目标变化、控件歧义、读数不明均停止。系统进程可能留在桌面，不会强制关闭。

`on_event` 仅接收真实操作进度：`{phase:"acting",stage:"opened"|"target"|"invoked",control?,screen_x?,screen_y?,space?}` 。只有可定位控件才给出坐标。Windows UIA 屏幕坐标或 macOS AX 全局点不是 DOM 像素，需按目标显示器、缩放与屏幕原点换算后再呈现；没有换算时只显示活动状态，不画猜测轨迹。“已定位”不是“已点击”，“已提交”也不是“已核实结果”。

`status=="verified"` 才带 `result` 整数和 `evidence:"native-calculator-display"`；不是模型预测数值。输入阶段每位核验，终值独立对照预期值。不能唯一解析的语言、分组选项或系统版本记为 `unverified`。其余状态为 `denied, invalid, busy, stopped, unavailable, unverified`。每个收据保留已提交的控件，不含屏幕或文档。停止不回滚，执行方返回前不可报已停；本机系统调用挂起时不会假报停止。并发调用拒绝排队，异常不自动重试。

## 与 Freefall 的边界

查对上游 [0.3.0 发布](https://github.com/walidboulanouar/freefall/releases/tag/v0.3.0) 与 [该版本源代码](https://github.com/walidboulanouar/freefall/tree/8fc22dd0255aebf05d1aa777dd2920ebdcdd472a)，不是整数学版本等价，也没将上游程序当成本产品的一部分。上游 MIT，版本日期 2026-12-17。Mac 上游包要求 macOS 14+ **且为 Apple Silicon**；Windows MSI 是未签名预览。两者不能证明本产品能在 Win10 或 Intel macOS 14 上运行。

上游 [公开协议 v1](https://github.com/walidboulanouar/freefall/blob/8fc22dd0255aebf05d1aa777dd2920ebdcdd472a/protocol/README.md) 为本机单会话，默认 dry-run。上游有独立的 MCP stdio 和本机 WebSocket 服务；并非只暴露“计算器加减乘除”的接口。普通会话不能充当本产品的专用计算器批准，屏幕分享也不能由对一道算式的批准代为开启。当前适配器**未**启动 Freefall、未调用模型、未传输声画。后续使用 Freefall 必须将屏幕/语音授权、应用范围、停止回执和经验证的动作来源与同一任务绑定，独立验收。

## 平台和验收

- Windows：包身份必须是 Microsoft 发布的 `Microsoft.WindowsCalculator_8wekyb3d8bbwe`，只在经验证的控件树中寻找固定按钮和结果框，通过 UIA Invoke 激活。仅宿主窗口列表和进程包身份用于定位；不读取其他应用标题或文本。拒绝由用户切换离开前台后的后续动作。ID 来源：[Microsoft Calculator](https://github.com/microsoft/calculator/blob/main/src/Calculator/Views/Calculator.xaml) / [Microsoft WinAppDriver Calculator 示例](https://github.com/microsoft/WinAppDriver/tree/master/Samples/C%23/CalculatorTest)。
- macOS：只针对系统路径 + Apple Calculator bundle identity；要求辅助功能授权，AXPress 只在 Calculator 已关联的前台窗口、匹配唯一按钮后执行。不请求屏幕录制或自动批准。没有可识别的显示框就不报成功。依赖见 `requirements-native.txt`，源码不自动下载安装。
- Linux 云测试：纯 Python 输入/停止/回执与模拟 UIA/AX 控件边界。没有 Win10/11、macOS14 Intel/Apple Silicon 的运行现场，未确认不同语言/OS 的真实控件名、坐标、授权、唤起性能、签名发行和物理设备停止延迟。正式发行前必须对这四类客户端真实安装测试。同一产品必须留有独立于模型的停止入口。
- 验收命令（从项目根目录）：`python -m unittest desktop.execution.test_calculator -v`。实际系统检查应在空白、已解锁的测试帐号上，保证 Calculator 原本未运行：从黑洞授权启动 `37×24`，验证界面显示 888 后才进入提醒。中途切换应用或人工叫停：不在新窗口发送动作，不自动恢复；授权缺失与不支持版本不能返回成功。

现阶段未达到完整桌面首发验收。不能把测试替身的成功、交叉构建或第三方 README 当作目标系统真机证明。
