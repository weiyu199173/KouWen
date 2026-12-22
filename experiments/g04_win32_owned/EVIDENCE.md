# G04 · 两个真正的自有 Win32 窗口：工程取证入口

当前基线 `5098c1dcd797168ecbe4d27cdfd3586b2a1062a6`。延续 [POINTING-I](https://github.com/weiyu199173/xukong-kouwen/blob/5098c1dcd797168ecbe4d27cdfd3586b2a1062a6/docs/POINTING-I.md)，但不借浏览器标题关联外部进程，也不把关窗重开冒充两个窗同时存在。**这是待 Windows 运行确认的纯取证程序，不是应用入口或验收通过。**

## 运行（普通用户、仅独占自有实验桌面）

准备已获准的 Windows 10 1809+ / Windows 11 专用测试机或 VM 及其 Python 3.10+。不接个人设备或其它窗口，也不需下载、模型、第三方包、辅助功能权限、网络或管理员权限。关闭无关应用，推荐先把 OS 显示缩放设到 100%。从 checkout 根目录：

```powershell
py -3 -B -m experiments.g04_win32_owned.probe --qa-owned-windows --ack-isolated-session --expect-dpi 96
```

1. 探针创建同标题的 A、B 两个原生顶层 HWND，均为同一测试进程直接创建。两窗正文都有虚构商户 **Fictional Cedar Store**，编号和金额按 A: 813/318、B: 318/813 反序；可看正文第一行的 A/B 和创建代区分窗口。程序只允许显示自有窗口，不会移动指针、自动聚焦、切窗或按键。
2. 手动布置成不重叠，同时保留两窗。手动聚焦 A、按 **F8**，无按键拖曳地移动鼠标到两行中心。对 B 重复。用控制台 JSON 对照画中行、两个不同自有 HWND、同一 PID/线程、实际 DPI、客户区原点、两个坐标轴与各自创建代。不要按数量把几何样本误当成操作通过。
3. 手动拖动一窗使两个外框部分重叠。聚焦、F8 后指向当前行的重叠与非重叠位置：自身窗口外框重叠处应省略行号，非重叠处只能报告几何。即使当前窗在更前，窗口矩形交叠也保守省略，**无完整遮挡结论**。最小化或遮住证据来源时，不允许报告有效预览。未读其它窗口的像素、类名、标题、PID 或矩形。
4. 用 **F9** 撤回一次，不再出行证据；让 A→B→A 切换、手动移动/缩放窗口或关闭再打开，旧观察都不能自动恢复。闭一个窗时存活的窗口内按 **F6**，只创建缺失自有窗的新代，不把它置顶。重新手动聚焦、F8，只有新代显示几何。新手动授权最长 30 秒；到期后即使还有事件也不出旧行。
5. 关闭两个窗结束。再在真实 OS 125% 用启动命令末尾的 `--expect-dpi 120` 重跑。CSS 缩放不是这个实验，不用 DPI 环境替身来填记录。建议每档留：两 HWND/进程与创建代、A/B 各两条间隔样本、撤权后无样本、同名重开新代、双窗重叠省略；实际 HWND 的数值若被系统复用，只按同一运行中的创建代解释。

出口 2 表示未启动/能力不足，3 表示正常退出但没有记录几何，1 表示运行中错误；0 只表示至少有一条几何样本且正常退出，不是一轮验收通过。JSON 最终 `native_pass=false` 固定；保留每项目结果，不从退出码继承结论。两次启动的 `run` 标识不同，即使自有进程 PID、HWND 和编号再次相同也不得复用。若只想跑本地纯契约用例而不开窗：

```sh
python3 -B -m unittest -v experiments.g04_win32_owned.test_probe
```

## 读哪些真实系统证据；哪里仍拒绝预览

- 只有由该程序实际创建并仍注册的两个 HWND 才读取。核对 `GetWindowThreadProcessId` 自己的进程和创建线程、`GetForegroundWindow` 必须等于当前自有 HWND；其它前台句柄只做相等判断、不读取、不输出。在同一个 `WM_MOUSEMOVE` 处理期间前后核 HWND/创建代、窗口客户端矩形、两个轴的 `ClientToScreen` 和窗口 DPI；已收到的激活、变位、变 DPI 和撤权独立使观察代作废。这不是证明 Windows 消息未合并、采样无缺口或整个语音时段当中连续聚焦。
- [设备输入来源](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getcurrentinputmessagesource) 只接受自己收到的正常鼠标/键盘消息来源；[Microsoft 的 IMO_HARDWARE 定义](https://learn.microsoft.com/en-us/windows/win32/api/winuser/ne-winuser-input_message_origin_id) **也可以包含 UIAccess 注入**，不能说是物理鼠标认证。读取 [WM_MOUSEMOVE](https://learn.microsoft.com/en-us/windows/win32/inputdev/wm-mousemove) 时两轴均作有符号解包，从 [GetClientRect](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getclientrect) 经 [ClientToScreen](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-clienttoscreen) 取物理像素，不查询全局鼠标。只有线程及源窗口都为 [Per-Monitor V2](https://learn.microsoft.com/en-us/windows/win32/hidpi/dpi-awareness-context)，且 [GetDpiForWindow](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getdpiforwindow) 与该轮期望的 96/120 一致才取样。
- 相邻窗外框用 [GetWindowRect](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getwindowrect) 作为**保守排除**，可能包含不可见边缘，不能当像素可见证明；当是未知外部遮挡时永远不升格。程序不用全局钩子、不枚举、不截图。输出自有应用绘制的静态行形状与虚构行编号用于几何核对，并没有为外部应用重新取得正文，无 UIA 或可信独立读回、没有滚动/浏览器重载场景。因此 `visual_occlusion=unknown`, `preview_available=false`, `actions_enabled=false`；不传给 Host 的 DOM connector，也不签发“已找到”的预览或任何动作。下一步先在独占 Windows 中实跑，再另外建立授权内的可见性证据与独立读回，保留整段语音对齐限制。

## 本轮验证

Debian 13、Python 3.12：9 项算术/契约测试通过（包括负坐标、底/右边界、100%/125% 分流、两窗别名与代、换代、未知焦点/DPI、同进程句柄验证、遮挡降级）；Linux 显式运行正确退出 2。**实际 Win32 ABI、窗口创建、真实 100/125 缩放、鼠标和显示遮挡均未在 Windows 上运行，实测窗口数 0。**
