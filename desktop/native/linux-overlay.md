# Linux 桌面浮球

在图形会话中从**仓库根目录**运行：

```sh
/usr/bin/python3 -B -m desktop.host --native
```

这是一个独立的透明桌面窗口，不是浏览器标签。不需要 API 密钥。单击小黑洞召唤／收起原面板，按住球拖动定位，右键选择「退出虚空叩问」。可用 `--profile /路径/专用新目录` 验证而不读取旧档案。本入口使用原 Host；输入「DSH 虚构测试板」若没有模型连接，会明确说明收到了文字、未发送给模型，不会显示预设模型答案。

如果**只想演练虚构指认**，可另外启动同一个原生壳的离线测试档案：

```sh
/usr/bin/python3 -B -m desktop.qa.local_point_rehearsal --native
```

在球内输入「DSH 虚构测试板」，参照输入框旁、与当前任务及修订匹配的「核对看屏委托」提示继续。只有虚构声段、指针、两张程序生成的板图和测试回执；不调用真实模型、设备或系统输入。演练最长 120 秒，关闭不影响常规档案。组字中不能发送，需先确认候选字；未确认的文字不自动重发。普通入口不是这个演练。

## 实现与边界

- 首版工程底座为 main [f61cfad](https://github.com/weiyu199173/KouWen/commit/f61cfad316ee71e98f4850c1db708baf362ff86c)。只复用原 `desktop.host`、同一本机回环、`desktop/pet/web` 原角色画布与 19 张已有 WebP、气泡和输入组件。不是新设计，不更换 DSH。屏幕、麦克风、实际系统输入、模型、外发收费不因创建浮球开放。
- 通过 GTK3/WebKitGTK 4.1/X11 系统库工作；本进程选择 X 后端，包括 GNOME Wayland 会话已有的 XWayland，不修改全局系统设置、不开全局键鼠监听。必须有 RGBA 视觉、合成器、X Shape 1.1 原生鼠标穿透和普通桌面窗口置顶能力；不满足时明确拒绝，不退成普通网页。可拖动的是当前窗口，不是代用户操作系统鼠标。
- 窗口状态与授权状态分开：本机视图只能请求调整自己的窗口位置、命中区域；Host 仍独立核收委托。WebKit 只加载当次回环顶层页面，使用临时上下文、拒绝网页设备权限、弹窗和文件选择，不将会话链接写入普通日志。仅在指定显示器工作区，不承诺覆盖锁屏、专属全屏、其他置顶窗或支持所有桌面环境。
- 首版 [5ff2727](https://github.com/weiyu199173/KouWen/commit/5ff2727ec91218b7197d63d6c3dc1b84921940c0) 在实机 failed closed：WM 已确认置顶、普通页面已加载，但 WebKit 忽略了带随机端口的脚本 host 匹配模式，输入区一直为空，12 秒后保护性终止。改为 WebKit 匹配回环主机＋注入前再核对**完整 origin 含端口、路径和顶层页面**；原生层继续核来源/几何与置顶。参见 [代码修复](https://github.com/weiyu199173/KouWen/commit/da39cdb3eccb84f6d70e74ab1d1f269014d5d11d) 和 [WebKitGTK 2.52.6 匹配规则](https://github.com/WebKit/WebKit/blob/webkitgtk-2.52.6/Source/WebCore/page/UserContentURLPattern.cpp#L136-L175)。
- 回退：退出本次进程，切回原代码。未安装系统组件、未自动改动桌面配置；不应为回退清除用户档案。Linux 浮球与阶段 2.2、Win/mac 原生资格、R7 正式发行分开签核。
