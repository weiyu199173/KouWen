# 原小球快捷麦克风按钮：仅图标

用户03:33明确要求麦克风开启按钮简约、不要文字。基准当前main `1e3560e1d2656d923ffe6cbe63086685325754a7` / tree `f2e81bb0f645f04e1204343faaaa265a4e2514b4`。实际原 `#pet-shortcuts #voice` 是49×48按钮，已有原native hit geometry、原可信激活手势、原captureRevision、原权限及关闭逻辑；这一切保持。不是顶部真实电脑操控的临时静音或Stop，也不改变原黑洞角色、其他按钮/气泡、授权说明、语音来源或原实际录音功能。

- 原麦克风SVG直接居中25px，去掉图标内部原小珠形底；按钮仍原珍珠玻璃基底尺幅，静止石墨黑、真开启暖金、关闭/未配置斜杠、准备/关闭待核/未知虚线，forced colors沿系统色。两个原内部宽/窄状态span均HTML hidden、aria-hidden，保留原内容更新/兼容测试但不显示。原SVG decorative且不单独收鼠标。固定外框命中无扩大。原aria-label/pressed、现状态说明卡和真实提示保留，新增同原安全文案动态title。
- 不因点按钮或收到请求ACK冒称真开麦。原可信动作请求后仅pending；真实 source state及现captureRevision确认才金色已开。旧live poll在同次关麦待证时不重新亮，释放未知/错误/失联只显示不确定，未配置仍只原配置提示。原action/payload、revision/gesture/disabled、按钮位置及业务状态/许可条件不改。按钮未知未宣称物理关闭；没有增加自动录音或真实API。
- 初次新模拟DOM两项2/2通过；第一次联合旧DOM替身缺标准getAttribute方法，纯外观保存旧title时TypeError，原结果保留，未把失败当通过。仅对该读取使用可选调用及默认外观回落，重新完整运行下列实际原JS/模拟DOM及自有本机HTTP虚构Host回归：132/132通过、6.378s、exit0、0 skip。原开关字段/可信点击/过期ptr/键盘/助读、错误未知、迟到、原三气泡与任务、原字幕保持。真实native窗口、实际字体/DPI、真实tooltip/辅助技术、触摸/桌面命中与用户主观美术看感均未验，未打开实际麦克风/真实共享桌面/API。

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS NODE_NO_WARNINGS=1 node --test \
 desktop/pet/tests/test_pet_split.cjs desktop/pet/tests/test_task_briefing.cjs \
 desktop/pet/tests/test_voice_attention_visual.cjs desktop/pet/tests/test_voice_close_status.cjs \
 desktop/pet/tests/test_voice_unavailable.cjs desktop/pet/tests/test_voice_caption_tail.cjs \
 desktop/pet/tests/test_capture_coverage.cjs desktop/pet/tests/test_draft_handoff_feedback.cjs
```

定向仅新两项：

```sh
node --test --test-name-pattern='native shortcut microphone|microphone icon cannot' desktop/pet/tests/test_pet_split.cjs
```

### 终版无障碍一致性

前版 `ec126ba9b8e26b0c59e32462667eaf9da3cff1f1` 联合132通过、新2独立通过，但B进一步在实际原DOM用畸形 `active=true,stage=wake,captureRevision=0` 复得真实不一致（glyph unknown/title未知，而ARIA pressed=true、label语音静音）。旧版/独立红保留，不将其升为真实硬件开启。终版仅纯外观/accessibility projection：unknown统一真实未知标签及pressed=mixed（实际释放未知保原含义）；待开、待关、请求在途皆mixed，不告诉辅助技术实际已开或关闭，原正常开启/关闭的action label和可信按钮逻辑保持。真实Host starting仍可按原取消开启标签；本机连接失败时恢复前面已投影的完整图标/title/ARIA，焦点不动。旧Chromium虚构 `VoiceFixture` 仅补合法模拟captureRevision（starting1/wake2），原实机/实际浏览器未跑，未假造真设备。

现终版增加同一新2中的ARIA红例及断桌面服务实际原命令/回滚断言。首新2通过；补回滚后重新实际完整原132/132，5.017s、exit0、0 skip（同上命令）。B独立原红复验另提供。不改变权限、真实录音、原查阅文字卡或设备，真实native/屏幕阅读器仍待本人测试。
