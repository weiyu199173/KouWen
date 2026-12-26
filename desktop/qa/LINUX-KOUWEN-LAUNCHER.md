# Linux 正式普通入口：叩问自己的应用启动项与系统沙箱

本页适用于 **当前 rc.1 + 原 Freefall 普通模式联合工程候选**，不是发行安装包。已经配置的官方 Desktop、私有档案、工作区、原 Freefall 锁定源码和依赖、实际构建并核验的 worker、原界面资产仍沿用同一套。本页不增加第二个控制引擎、第二个 DSH 配置或自动发起任务。

## 1. 在普通用户图形会话准备菜单入口

保留本人已经核准的正式入口参数，替换所有占位符为实际绝对路径。需要原官方应用先正常退出；生成器和桌面文件都不证明另一个 DSH 现在是否已退出，也不会自动结束它。普通退出叩问可能保留原官方应用供本人使用，下一次完整配对启动前仍应正常退出该旧实例。已有启动项不同则先人工核对，不覆盖。

从当前完整联合源码根目录执行（仅生成两个本机用户文件，没有安装系统依赖或启动应用）：

```sh
/usr/bin/python3 -B -m desktop.qa.linux_kouwen_launcher --create-user-entry \
  --python /absolute/selected/python3 --checkout /absolute/combined-checkout -- \
  --appimage /absolute/verified/rc1.AppImage \
  --official-desktop-version 0.4.0-rc.1 \
  --official-dsh-home /absolute/existing/official/home \
  --confirmed-ordinary --existing-official-app-normally-exited \
  --confirmed-independent-root --existing-memory-state /absolute/existing/private/archive \
  --enable-computer-control --remember-desktop-permission \
  --original-freefall-source /absolute/locked/a85/source \
  --original-freefall-deps /absolute/locked/runtime \
  --original-freefall-desktop-policy portal-original \
  --desktop-worker /absolute/verified/native/worker \
  --desktop-worker-sha256 <exact-worker-sha256> \
  --enable-ordinary-voice
```

电脑视图必须明确选择。`portal-original` 使用原 Freefall 的真实系统完整屏幕共享：该屏幕可能含敏感窗口，画面会发送至已配置模型；不再叠加旧 GNOME 产品许可或遮挡。系统真实初次同意、真实恢复、原停止机制仍有效，启动时不开屏。若用户选择旧可选 GNOME 遮挡保护，改用 `gnome-protected`；更新不会默默改变共享范围。原额外 GNOME 注册应用及绘图能力不是普通键鼠操作的前置条件。

可沿用上一次批准的原有普通预设、已有工作区、记忆、查询、长期任务、原朗读、原提前转写、Three.js 外观和点击区域等参数；不要把旧一次性释放记录或固定提交参数持久化。没有明确选择记住桌面许可时，去掉 `--remember-desktop-permission`；启动参数不代替本机实际屏幕/键鼠或麦克风许可。

生成结果：

- `$HOME/.local/bin/kouwen-launch`（普通用户拥有，0700）：仅切到同一完整代码、`exec` 原正式 Python 模块以及实际已选参数。
- `$HOME/.local/share/applications/io.github.weiyu199173.KouWen.desktop`（普通用户拥有，0644）：真实叩问自己的反向域名 ID，`Terminal=false`。不改 DSH 的启动项。

生成器不向系统安装任何 profile，不执行管理员程序；相同文件可重复核对，不同文件、链接或不同归属将拒绝覆盖。已经手工安装的真实叩问脚本可继续使用；若需要显示图形启动失败，核对其原正式参数并增加 `--desktop-entry-launch`，该选项不授予任何权限。保持原文件和原选择，勿自动删除旧文件。

在实际 GNOME 菜单点击 **虚空叩问**。亦可使用正常 `gtk-launch io.github.weiyu199173.KouWen`，但只有真正落在自身系统应用 scope 时才支持已选的恢复功能。不要通过其他应用的范围、浏览器、开发工具或 DSH 启动项冒充真实叩问身份。

## 2. 只读身份与真实恢复确认

使用已确认是本程序的实际 PID；不扫描所有进程，不输出命令行、Key、用户目录、屏幕或 token：

```sh
python3 -B -m desktop.qa.linux_kouwen_launcher --check --pid <actual-kouwen-pid>
```

`kouwen_app_scope`、`cgroup_match`、`desktop_entry` 三项同时为 true 时身份核验才成功（退出码 0）。Ubuntu 专属配置下 `own_apparmor_profile=true` 另为本机固定元数据，其他正常 Linux 不要求该项。实际 worker 创建后还会独立核当前自己的 systemd unit、cgroup 和真实桌面条目；未证实身份走正常 OS chooser，不保存或借用别的应用 token。在终端直接运行检查没有未来菜单程序的身份。

原 Freefall 单个真实共享会话中普通任务 Stop 仅停止任务；正常退出关闭原 OS 会话但可保留合法恢复 token；用户明确关闭桌面许可会撤销原授权并清除本机 token。系统撤销和未知释放不因恢复 token 而变成可继续输入。旧身份或不相符的新档案不会恢复旧许可；只有 OS 实际返回许可才可使用。状态 `remembered_token_sent` 只表示把旧 token 送给 OS，不是已免弹的证据。

## 3. 只有实际 Ubuntu namespace 拒绝时：可选应用专属系统配置

原正式入口在同一个实际启动环境执行 `unshare -Ur true` 的短本机前置检查，未通过则**不启动官方应用**或绕过其沙箱。缺少命令、超时、其他发行版拒绝等是不同原因；首次菜单启动失败也显示明确错误（可用 GTK 时为本机错误提示，缺 GTK 时尽力使用已有系统通知）。没有失败的正常 Linux 不做 AppArmor 配置，不要求 sudo，不使用别人的 profile。

Ubuntu 24.04 的 [官方发行说明](https://documentation.ubuntu.com/release-notes/24.04/#unprivileged-user-namespace-restrictions) 与 [AppArmor 官方安全文档](https://documentation.ubuntu.com/security/security-features/privilege-restriction/apparmor/) 说明其对非特权 user namespace 的限制。**仅当从自己的真实菜单启动后原探测确实失败、Ubuntu 全局限制仍开启，并且本人/管理员核对本次系统日志确认为该应用的 user namespace 拒绝**，才考虑官方应用专属配置选项。不要因另一个应用能开 namespace 就将它的身份或许可转接叩问。

以下是管理员审阅用的路径模板，不是默认自动安装命令。仅使用本机实际已核准稳定启动器的**绝对、精确路径**，不要使用通配符、整个 home、系统 Python、通用 shell、浏览器或 DSH。不要照抄占位符：

```text
abi <abi/4.0>,
include <tunables/global>

profile kouwen-launch "/ABSOLUTE/OWN_HOME/.local/bin/kouwen-launch" flags=(unconfined) {
  userns,
}
```

这是 Ubuntu 给需要建立自身沙箱的受信应用提供的兼容选择，不是一个独立完整的 AppArmor 沙箱。它有安全取舍：**只对这条受信启动路径加 user namespace 权限**，因此须审阅其真实源码和启动脚本；用户可写启动器以后被替换也可能继承该许可，最终签名/系统拥有的正式包装与完整约束仍待发行审查。本人不认可该取舍就不安装，原拒绝保持。

只有上述实际条件满足且本人再次批准后，管理员可用原发行版的管理授权方式（例如一次本机系统确认）审阅并安装专属文件 `/etc/apparmor.d/kouwen-launch`，加载该单个文件（管理员使用 `apparmor_parser -r /etc/apparmor.d/kouwen-launch`）。已有同名且不同归属的配置先停、人工核对；生成器绝不触及该文件或执行提权。不要修改全局 `kernel.apparmor_restrict_unprivileged_userns`，不要关闭 AppArmor、不要禁用 DSH/Electron 沙箱，也不要把权限加到其他应用。正常启动一次真实叩问后再次只读核验自身 scope 和 profile；不需要自动重启或注销。

回退：在确认自己持有的专属配置且已正常停止实际应用后，经管理员许可卸载**该专属**规则（`apparmor_parser -R /etc/apparmor.d/kouwen-launch`）及移走对应自己创建的文件，并可移除自己这两个用户菜单文件；不改全局配置、不删用户档案、官配置或旧任务收据。重新启动仍须服从系统原沙箱和许可。

## 4. 真实一次证据 / 软件证据边界

基线 `1858bb3bc3bbf0f4bed8f4ff681499ba08acdf24` 的 Ubuntu 24.04 GNOME 用户现场：

- 第一次正常菜单启动：原 `unshare -Ur true` 失败，系统审计出现 namespace 创建后的 `sys_admin` 能力拒绝，原正式入口拒绝启动。
- 从另一个已许可应用继承的 scope/profile 虽能启动，但自身 scope 不成立，不是合法恢复身份。
- 本人批准并亲自完成仅真实叩问启动路径的专属配置一次后，正常从 GNOME 菜单打开：`kouwen_app_scope=true`、`cgroup_match=true`、`desktop_entry=true`、专属 profile=true、全局 restriction=1，八条本机入口 readiness 为 true。未撤销 DSH 沙箱。此记录仅证实实际启动恢复，不代表所有 Freefall 行为、Portal 免弹续期或整平台测试通过。

本候选另有 `python3 -B -m unittest -v desktop.qa.test_linux_kouwen_launcher` 的实际本机临时文件/固定诊断软件测试；没有在完整 Ubuntu GNOME 新环境安装此生成器、重启、开任何模型/真实设备或修改系统策略。其他 Linux 发行版、桌面环境和签名安装包仍待分别实测。
