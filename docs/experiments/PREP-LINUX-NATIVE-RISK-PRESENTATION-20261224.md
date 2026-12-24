# 原 Linux GTK 风险确认呈现接缝（未接入、非物理身份认证）

锁 main fc07bc11d3ee47919db55178d770b7f6c8c519fe/treeac37965ffc45048f431c90c952fe19353f02d494；CORE R2/R5 用户07:07–07:12确认、TASKS 2.2/2.7，[已合父风险内存事实](PREP-NATIVE-PARENT-RISK-CONFIRMATION-20261224.md)及原Scope。保留3ffa真实自然语音入口、V5黑金视觉、原小球、原私页，不改Host/现有风险门，不开设备/真实模型/本机用户桌面。

## 原实际入口

- `desktop/native/linux_overlay.py:_run` 由真实GTK 3、GdkX11、WebKitGTK 4.1及原唯一Host构造本机浮球，真实Gdk按压用于取得WM用户事件timestamp、原GTK本机菜单关闭语音/退出；WebKit只注册move/layout，禁媒体/新窗口/外部导航、下载/浏览器权限。
- 原 `bind_voice_lifecycle` 对本机窗口unmap和原WebView load/失败/退出执行独立撤回；不能用JS `context-menu`、任意HTTP字段、DSH模型的权限请求或普通开麦铸父。旧原生QA `desktop/qa/native_continuous_dsh.py` 确有本机标准Gtk.Dialog直接向本人显示风险+受控键输入；本次不复用其密钥/真实自然服务启动逻辑，不改3ffa。
- [Gtk.Button](https://docs.gtk.org/gtk3/class.Button.html) 的clicked/activate是可程序触发的信号，不能单独作为风险确认。官方 [Gtk.get_current_event](https://docs.gtk.org/gtk3/func.get_current_event.html) 提供当前处理事件的副本；[Gdk.EventButton](https://docs.gtk.org/gdk3/struct.EventButton.html) 的send_event仅指显式发送事件。**[XTEST 协议](https://www.x.org/docs/Xext/xtest.pdf) 模拟输入可像实际设备动作传播；X11/XWayland无可靠物理人手vs其他进程XTEST分类**。即使拥有同窗口、时间、按键事件也不能声称已证明真实本人身份/物理手势。现在仅准备当前可信进程native呈现/本机回调接口；未来真正授权必须在本人在场、原Host自己的自动输入先停止/不允许操作本风险窗口及系统安全面板、已核前台/工作区且原权限完整时现场独立验。其他不受信进程注入不能被此小片证明不存在。
- 云仅用于研发，本轮无DISPLAY、无Xvfb/xvfb-run、无WebKitGTK 4.1 typelib；系统/usr/bin/python3 GI GTK3/GdkX11可无窗 introspection（Gtk.get_current_event、Gtk.Button.get_event_window、Gdk事件方法、显示器/工作区与X11Window等存在），实际Gdk.Monitor在该版本无is_valid，不依赖它。没有可安全实际开窗条件，禁止反复装包/接本人电脑，最终只作代码/无窗契约证据。

## 最小独立适配计划

仅新独立父风险GTK呈现器，当前没有任何callsite或默认按钮/CLI/HTTP，不替换原风险页。未来原生owner的显式请求才构建并显示普通本机GTK transient modal风险对话框，保持系统控件/原产品轻量语义，不创造新美术或强制最上。不承诺安全界面可覆盖。先验实际原小球Gtk.Window、原本地WebView、真实GdkX11Window/同display、单可核monitor与原工作区范围/scale，后续变化拒；工作区是呈现范围，绝不是已获准采屏/输入的driver proof。若不能取得/绑定真实工作区，默认无offer；绝不允许任意用户/模型字符串决定scope。

真正风险卡必须明示：本项目、选定工作区、原实际配置recipient/path、已冻结RiskOffer固定风险说明、用户明确选择本次有限期限后从选择时起固定绝对cap。**无产品默认时长、不能自动替用户选、不从测试短时限写死长期待命政策**；未来选择列表及真实产品期限由可信应用/用户明确决定。任意选择变换、取消、窗口失焦/unmap/destroy/重载、显示器/工作区变化、到期/撤权作废旧offer。只允许独立owner线程当前native风险卡的真实GTK primary press/release同事件窗口/设备/当前事件副本/可见focus和exact offer匹配后交现有ParentRiskConfirmation，拒直接clicked/response与失效旧事件；先得可核完整卡再确认，否决含糊/不可见/溢出。原confirm后的卡正常消失不是父物理释放或任务停止。该结果仅原风险内存事实，无实际grant或执行消费者。普通麦、唤醒、模型提议、原scope grant仍不生父。
 
未接source start、权限、输入排除、Scope/veto、真实工作区driver、原黑洞状态，禁止将其当完整实际授权或首发验收。后续只有经过现场本人许可和原系统资源/安全窗口边界实证后，才由唯一Host消费可信parent事实。 
