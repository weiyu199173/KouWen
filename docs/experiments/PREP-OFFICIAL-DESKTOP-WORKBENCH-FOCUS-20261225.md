# 官方原工作台任务键（固定 canonical 启动项）

用户明确要求任务键不再打开小球自研完整任务历史/详情，而打开已安装、本人已配置且单实例的官方应用；若原官 App 已关闭，允许从同一 canonical 启动项正常打开，**不提交或重发任何任务**。主控已确认本人注册的专属 Desktop ID 为 `deepseek-harness-kouwen.desktop`、固定 `/usr/bin/gtk-launch` 存在，登记 wrapper 仅启动原官方 AppImage/同配置，未传 Key 或自动执行。

本片仅在已明确启用的 `CompanionHost` 真入口 + 非fixture的实际 `OfficialDesktopLink` 暴露 `officialWorkbench.available`，要求该固定普通 `$HOME/.local/share/applications/` 下的 user-local .desktop 普通本人所有、其他不可写及固定程序可执行。原认证/Origin Host command 成功接纳 **仅** `{"kind":"official_workbench_focus"}`，同步请求系统 launcher 最多4秒，保原 profile/单实例，不读取 Key/profile，不接收任意 target/argv/session/URL；调用时仅固定 `/usr/bin/gtk-launch deepseek-harness-kouwen` 及所需本机桌面环境白名单，仅该 launcher 子进程设置普通 `XDG_DATA_HOME=$HOME/.local/share` 以找登记入口（原 wrapper 自行重设官方专属 XDG/DSH_HOME，不改变调用进程），不继承模型 Key/配对 secret。默认 Host 无入口，退出/并发或参数注入拒绝，无自动重试；请求返回 true 代表 launcher 成功返回而不是已看到窗口。真实打开/冷启行为需本人现场一次可见验收。

独立测试命令：
```
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.qa.test_official_workbench_focus desktop.qa.test_native_official_companion_text desktop.assistant.test_official_navigation -v
```
首8/8（.340秒），最终9/9（实际见终版命令），其中3个新实际 CompanionHost command 与固定 subprocess 替身；fixture/未显式启用/退出/额外参数拒、失败不自动重发，原任务槽未消费/模型计数0。未执行实际 GTK launcher、未启动本人App、未访问用户资料或模型。视觉文件由 A 独立；气泡点到 exact 官 session 的真实 client 仍属前一未接入备件，任务键不等待它完成。
