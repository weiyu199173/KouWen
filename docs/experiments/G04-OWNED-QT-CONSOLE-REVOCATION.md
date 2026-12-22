# G04 · 双同名自有窗口：普通本地控制台不再只在预检时检查

**第一核心，只读验收入口。** 直接父：`2b56f5853ad99ca9d0ea788a1bd6fcd11b1912bb`。同期官方主线：`9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。不改主线、原生执行器、旧警戒记事本入口、系统权限、语言模型、官网或桌宠外观。

## 反例与设计

`--two-window-preview --preflight` 已可检查客户端、普通令牌和本地控制台；原正常 `--two-window-preview` 只比较 build。Qt 原生 witness 的当前输入桌面及前台 HWND 检查并不等价于在受支持的普通本地控制台中。以真实入口换入模拟不合格会话，基线仍进入 Qt 初始化；固定合成 A 保持相同正面的 QWidget／原生证据但会话条件丢失，再读取时仍返回 active。两个针对基线的测试均失败。

- 正常两窗入口复用现有客户端矩阵、自己进程的普通主令牌和 WTS 自有控制台探针。运行前失败即停止；Qt 启动后实际后端必须是 Windows，且再次检查当前控制台，才创建窗口或语音模块。只会检查自己的进程、线程、当前会话与借用的输入桌面句柄，不打开任意桌面、切换会话、读取用户标识或启动设备。
- 对已绑定窗口，在原生采样前后、现有 Qt 100 ms 候选状态刷新时检查控制台资格。观察失败产生永久的本来源失效标记，不能发布旧 A、不能由返回同一会话自动复活。状态刷新也停止这一个窗口的麦克风归属，不允许旧 A 的停止或晚回调撤 B。未绑定的 B 不会因为后台刷新被宣告失效；回到合格控制台后，仍需显式点选并通过新前后样本才可发布 B。
- 所有通用写入、安全闸门、手动 Stop、窗口身份、DOM 数据和助手处理保持原约束。前置检查不是授权，也不是 OS 级原子保证。Qt 忙、平台通知或采样间隙仍可能延迟发现会话切换；100 ms 是请求的轮询间隔，不是最大撤销时间。下一步可评估 [Win32 会话变更通知](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-wtsgetactiveconsolesessionid)，正面确认仍需新样本。

## 复现

```sh
python3 -B -m unittest -v desktop.smoke.test_qt_owned_console desktop.smoke.test_qt_candidate_preview \
  desktop.smoke.test_qt_voice_qa desktop.smoke.qt_source_test desktop.native.workflow_qt_foreground_test \
  desktop.native.qa_preflight_test desktop.native.test_owned_preview_preflight desktop.test_timeline \
  desktop.test_host desktop.voice.test_controller desktop.voice.test_partials \
  desktop.grounding.test_order_pet_preview desktop.grounding.test_plan_preview_fixture
node --test desktop/qa/check_order_pet_preview.cjs
```

两个基线反例转绿；新套件另外核对会话探针异常阻断晚读、Qt 初始化期间失去合格会话时不创建窗口或模型、A 的原生凭据及其麦克风归属撤销、B 需新授权、Server/非原生架构/替代 Qt 后端/提升令牌边界。合成新矩阵 < 20 ms／6 例，不代表 Win32 性能。实际 Linux CLI 返回 2，不启动 Qt。Python 159 项中 147 通过，10 项需 opt-in Qt WebEngine、2 项需固定本机模型及官方 WAV，均未运行；Node 35/35，复核 G02 保守时间区间、语音撤旧 A 及 G08 场景。真实 Qt、物理麦克风、各 Windows 客户端本机仍未验收；不构成发布证明。

实机复验用专用 Windows 10/11 x64 Home/Pro 普通账号和本地交互控制台。先跑固定命令的 `--preflight`，再跑双窗入口。不启麦克风时只用自带 A/B 合成记录：A 显示 `QA-ATLAS-01` 后对 A 做真实的只读来源撤销，再显式读 B 获得 `QA-SEEDS-01`。对已授权的会话切换实验，回到本地后应看到 A 的旧候选未恢复；仅新的显式读可绑定尚未失效的 B。只报告基线 SHA、环境够不够格、候选变化、是否要求重开和观察到的延迟；不保留窗口句柄、系统用户、令牌或音频。
