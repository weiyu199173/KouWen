# 2.5 准备：私有 X11 自有虚构窗真实投递和独立读回

基线：KouWen main `a1b2f3faf594769fe80ff298db1c1892ce9aaee9`；依据 CORE R4、TASKS 2.2/2.5 和已有 P0-3 回执。
此窄切片只在 `desktop/qa`，没有改生产 Platform.open/原宿主授权/DSH 模型入口、也不提升任务编号状态。不是 Wayland 原生接管许可，不是个人应用自动操作能力。

## 路径与取舍

- 复用 `private_fixture_x11.require_private_xvfb`，加载 Xlib 前确认新启用的私有 Xvfb、同用户 wrapper/子进程与私有 Xauthority。失败直接终止；无共享 DISPLAY 或 root 截图回退。测试只接触专门创建的 240×148 虚构窗口。
- `owned_xvfb_window.Window` 是独立测试程序。采样自身 XComposite backing pixmap、真实 XTEST 一次按钮输入。核对原创建窗口身份/进程/本次窗口代数/归属显示/像素几何/原点、前台及按键前原窗口命中。任何观察到的 FocusOut、结构变化或错误永久退休，已尝试即不重试。无键入、剪贴板、任意窗口号或生产适配配置。虚构窗口只在收到自己真实的一对按钮事件后改变标记；Xvfb 的真实 X11 事件不等于实体鼠标或真实外部软件。
- `owned_window_readback.OwnedBoundary` 复用生产 `ForegroundScreen`（输入前重新比对同源新鲜像素；消耗原 Frame）与 `BoundScreen`（同一任务 scope/输入许可/停止）。真实测试包括变化画面、无变化未核实、焦点离开再返拒绝旧帧。Host专项使用原私有委托/授权/逐步确认、原 LoopbackReceiver 与锁 SDK 两次实际 Files/Messages 虚构回环，接收端解码前后标记。只有独立新像素和另一次模拟核对才期待 user_verified。动作账本仍只记 submitted，交互回执不是效果证明。测试确认并非真人授权或完整原宠视觉操作验收。
- 对照：[DSH MIT](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/LICENSE) 与 [computer-use](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/docs/subsystems/computer-use.md)（核心原生平台与进程不等于独占桌面）；[XDG ScreenCast](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html) 和 [RemoteDesktop](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.RemoteDesktop.html) 是未来 Wayland 屏幕/输入独立授权方向。[Cua Driver](https://github.com/trycua/cua/blob/main/libs/cua-driver/docs/action-support.md) GNOME/Wayland 适配须另核组件与系统权限；[OpenAdapt window capture](https://github.com/OpenAdaptAI/openadapt-capture/blob/main/docs/WINDOW_CAPTURE.md) 的固定来源与前后像素思路有价值但不引入广域录屏。这里不安装 helper、不引入 AT-SPI 决策/第二 Agent，自写窄 QA。

## 复测

普通纯合同不访问任何 X 显示：

```sh
python3 -B -m unittest -v desktop.qa.test_owned_window_readback.Boundary
```

经批准且具备独立 Xvfb、xauth、XComposite、XTEST、Pillow 的环境，显式只运行私有 display（失败不绕开认证、不换共享桌面）：

```sh
xvfb-run -a -s '-screen 0 800x600x24 -nolisten tcp' env KW_OWNED_XVFB_QA=1 python3 -B -m unittest -v desktop.qa.test_owned_window_readback.ActualWindow
```

Host+真实锁 SDK 回环需要固定 Node/npm lock 依赖，虚构档案、无真实 key 环境、固定 127.0.0.1。选择同样私有 display：

```sh
xvfb-run -a -s '-screen 0 800x600x24 -nolisten tcp' env KW_OWNED_XVFB_HOST=1 python3 -B -m unittest -v desktop.qa.test_owned_window_readback.ActualHost
```

首轮云端：纯合同 6/6（无设备）。用 Debian 13 官方签名索引临时解包 xvfb/xserver-common 2:21.1.16-1.3+deb13u4，无全局安装；实际云 X server Unix listener 建立失败，原独立 provenance 闸门严格拒绝，无显示访问。不能计真实读回通过。云端未验；本机另跑如下。

## 停止及恢复

独立新增文件，不改生产代码。可 revert 该独立提交；回滚不复生授权。任何非自有 target/共享 display/未知却称完成/重复投递即阻断该 QA 能力。即使全部通过，2.2 仍红，2.5 仍黄；实体设备源/真实授权范围、不同应用和布局、真实模型读回与重规划、Windows/macOS 与 Linux Wayland 均须分开现场验收。当前只准备受控通道，不更改 CORE、验收标准、项目主线或发布。

## 本机限定实证（2026-12-24）

实际 Ubuntu 24.04 本机独立、不可见的 Xvfb（APT 签名索引校验的 `2:21.1.12-1ubuntu1.9`，仅临时解包，不改系统）。本机 Git 代理不能取 `a1b2f3f`（not our ref、main仍旧）；采用已在本机存在的冻结 `b453cdc76208a76ed8cf201076430f50eb677ce6`，到a1b2f3f仅文档差异，相关生产代码相同。新增文件精确 SHA256：

- owned_window_readback.py: `275eb7643304ce4f34ae5b37e72c40e8c7394b685ca4368bd0bd66db1e74080d`
- owned_xvfb_window.py: `9a66359f01499fc8d966ef0056e78e4ac7f7d37bbbf5c012f68d08e4d8b30b3d`
- test_owned_window_readback.py 最终：`27c4ae51c34f2694188059df065bb02027d1e5b9608ab9cabd9d49a927b72d76`

真实私有窗 ActualWindow 3/3，0.885s：同一窗口实际红→一按一放→独立新图绿；原 Frame 再投递拒绝；真实 FocusOut 后再返回永久退休，1旧抓/0新抓/0输入；另一场真实输入已提交但画面不变，状态 unverified，仅1决策1点击，未重发。

Host+锁 SDK 首轮（测试旧文件 SHA256 `fa0129a21ad1f7196af20e32f123f40bf3004698922a99adb9ebf764658a581f`）：官方 Node 24.22.3 Linux x64 已验发行包 SHA256 `4f2b175a6d53a5c617a80dba2676238a0688cef28c6da4eba35c7d844e66fcfb`，仓库 lock SHA256 `9cb0797e7d7cada8a00c20fa135ad9502af15824def99119478d5a66a714c1ab`。安装第一次两空 config 路径同为/dev/null 导致 npm 拒绝（无执行）；改为两个各自空试验 config，npm ci --ignore-scripts --no-audit --no-fund 667包完成。原 Host 首次收件到达私有 click step，确认前实际 posts=0；首次确认后测试过早以旧 phase=step 判下一步就绪，action尚清空，4.422s TypeError。保留该首轮失败，不能推定完成或产品故障。负责人允许一次定向复验：等待同一个 scope 上新且不同的 actionId 与 done，未改生产时限、输入许可、接收方或算法。

最终 ActualHost 1/1，7.573s：原 Host 模拟私页关联委托、明确输入模式准入后实际 posts=0 直到原step单独批准；锁SDK两个模型决策轮皆严格本机虚构接收，真实 2 Files/2 Messages；接收端独立解码红、绿受控帧均匹配。实际 4 个自有 backing pixmap 抓取；同一窗口实际一按一放、一次实体X11点击事件，另一次无输入 done 模拟确认。宿主 outcome=user_verified 仅指此虚构闭环；账本仅一条 submitted。退出 0，测试专属工作树、Node/锁包、APT临时解包、Xvfb临时环境已清，用户真实工作树未修改。无真实API/费用、个人屏幕、麦克风、物理鼠标输入或可操作外部真实程序；不是 Linux Wayland 授权或跨平台/真实模型验证。

这条证据实质进展是“原安全门→真实OS(私有X11)像素→锁SDK本机受控接收→逐步批准→真实OS点击→独立新像素→二次核对→持久最小回执”的窄纵向接缝，不是一般真实电脑执行或首发验收。后续按 2.2 原生许可与 2.4 声明受控图像范围推进，避免重复已核实的这条路径。
