# 2.3 私有自有窗原生指源时钟与 48k 声源支持区间（2026-12-24）

**冻结与恢复：** 基线 main `e50d4c3604675b63a63ab28a6bfd69b4986ad5ca`，
独立 [83f6ee7](https://github.com/weiyu199173/KouWen/commit/83f6ee738cd634633f02ea5eafd81994804b3826)
tree `3fed3c9c3ffb8f6a7a8fa4ce846ec94ebcfcefb4`；针对首次真实拒绝的
最小 ABI 修复 [ae28c29](https://github.com/weiyu199173/KouWen/commit/ae28c2902c790081f98104bff57d5945281e9d53)
tree `d3d04ea48b09f31ee5ea0d4bff7f3f2280448570`，本记录在其后纯文档。
只增加 `desktop/dsh_visual/source_ticks.py`、`test_source_ticks.py`、
`test_point_fir_clock.py` 与私有QA `desktop/qa/owned_x11_point_clock.py`，
不改原Host、PointTurn/B的本地双图组件、生产范围、输入/模型许可、验收。
2.2红、2.3黄、R7未签。

## 复用与时钟来源

已有私有自有测试板浏览器源 `desktop/qa/owned_point_window.py` 使用其
页面 `performance.now` 与原事件时间戳；它不是原生OS指针或全局监听。
本轮原生QA复用现有真正 `Window` 私有 Xvfb 窗、原 `BoardSource/ClockMap`、
原 `PointSpeechReader`、`Capture.read_timed`、原 FIR/VAD/本机ASR。
不从页面JSON、接收时刻、当前指针采样或墙钟反填历史事件，
不增加第二个截图入口、不调用真实操作或外发模块。

[X11官方协议](https://www.x.org/releases/current/doc/xproto/x11protocol.pdf)
定义 32 位毫秒服务器时间戳及 wrap 语义；MotionNotify 的 event-x/y 属于
事件发生时的事件窗。PropertyNotify 的 time 是自有属性变化时的真实
服务器时间。[GTK3官方 GdkX11](https://docs.gtk.org/gdk3-x11/) 也提供
同X服务器时间探针。当前QA用已核验私有 Xvfb/原 Window 的独立事件
connection，只订阅确切**自己创建的窗口**的 Motion、Leave、Focus、
Structure、Property 并在其上写探针属性获取真实 PropertyNotify；
原 Window 的几何/像素 drain 不会取走此 connection 的 Leave/Focus 事件。
不接 root/global、其他窗口、XQueryPointer、键盘/按钮、其他display。
实际 native QA仅用既有自有窗驱动制造其自身指针移动事件，
不意味着真人指针事件来源/真实性已验。

`SourceTick32.mark(raw,Bounds)` 保留两个原实测时钟probe的宿主单调纳秒
前后界限，转换到原 ClockMap；wrap只接受可确认正向间隔，拒重复/反序/
反常时钟跳变、无效域、相同毫秒tick及大于120ms不确定界限；
`inside(event_tick)` 必须严格夹在**本次**两个真实探针之间，
拒旧切片、等于探针、外推及未知。没有全局offset，没有以接收时刻替代。
native `OwnedX11Pointer(window,board)` 仅在原已有效 PointTurn/确切
board.owner==Window 身份才附接；`begin/finish` 是同一有界65ms切片的
一次性私有对象，只有单个确知源事件传原 BoardSource；未知来源、Leave、
FocusOut、改变几何、过期、超量/多事件不详、撤回均退休，不可旧源复活。
此单事件切片为保守QA接缝，不声称适用于真实高速连续用户指针；
未来连续生产者需在同一实际授权下验证更密采样及安全降级。

真实原 `Capture` fake-driver 输入48k，固定公开16k PCM确定性每样本三次扩展，
实际原48→16k FIR运行，不是假装新的48k真人录音。每帧声学证据保留实际
raw ADC 范围，首帧原 support start；后续 support start 是前一已核
raw帧尾历史第1410样本，support end 是本raw帧第1438/48000秒；
独立同实际 PCM 分段的真实 LocalASR 与同源草稿一致。实际原生自有窗
两个真实时间指针事件夹历史自有窗像素取得范围，另取说话后当前frame；
原 Frame 捕获采样前后实际宿主时钟才是 Bounds，PNG编码/返回时刻不作时间依据。
`ReferenceWindow` 原同capture/utterance/origin 得到确切两点+一个说话时
candidate+严格后续current 的关联元数据；公开样音不等于用户指认意图，
原 `read_only_reference` verdict 不自动生成，明确拒绝时无结果图片、
无授权、无系统点击；不能提前推进到外发/执行。

## 验证与首轮失败

- 云端原4个纯tick/源否决 + 真实48k FIR/真实ASR合成时钟通过；原
  PointSpeechReader、原 mic、原私页点指/证据联合73项中71通过，
  2个明确实际私有Xvfb项未跑（不重复云端既有socket受限环境）。
- **本人Linux实际私有Xvfb第一轮（83f6ee7精确tree）两实际项均fail-closed。**
  原窗口验证和fake capture创建完成，但首个 `OwnedX11Pointer.begin()`
  返回None，未发XTest Motion、无指认或后续操作。经主控明确批准一次仅本地
  私有窗口诊断：exact current=True、初始事件队列清，探针后的实际
  XNextEvent调用被 ctypes.ArgumentError 拒绝；旧 Window 已钉原
  _Event* Python类型，新事件union虽C ABI相同但 ctypes nominal pointer
  不接受。绝非时钟或owner条件放松。唯一修复接收原 _WindowEvent storage、
  严格校验 size/alignment 相等，再从相同原buffer复制并解析Motion/Property。
  修复后无窗5纯+真实48k FIR/ASR，6/6（4.496s）。
- **唯一批准实际复验 ae28c29 确切tree，2/2（7.495s）。** 实际同一独立
  私有Xvfb自有窗源、真正 PropertyNotify 服务器probe 与 native MotionNotify
  两点、真实该自有窗 XComposite 像素、原Capture48k实际FIR、真实固定公开
  PCM本地识别、原Source角色/语段证据关联均通过；确切早晚帧和稳定两点，
  仍无自动判词/结果授权。实际同一私有自有窗 FocusOut，返回旧焦点仍退休，
  不能新slice，零button down/up、零click或执行。非真人麦、真人指针、
  真屏/用户文件、真实模型/费用、原生Wayland/Win/mac或产品真实闭环签核。

实际验收从旧公开 b453cdc 的私有临时worktree用已发布候选公共差异（源patch
SHA256 `11ffad53a085e537d8a6b97f3834302dfa3425dddcb9ba063b59ea34de2dd7fe`）
恢复 exact 3fed3c9，再仅 ABI 两文件得到 exact d3d04ea。Git tree 与公开
冻结严格相等。本人Linux临时独立 Ubuntu Xvfb 21.1.12-1ubuntu1.9
及同版 xserver-common（官方apt已签名来源，仅下载解包、不全局装）；
固定公开模型与样音按[同源ASR资产哈希及许可边界](PREP-2.3-TIMED-POINT-SPEECH-20261224.md)
核验。CPython3.12.3官方PyPI临时目标wheel核验（无全局pip）：
- Sherpa-ONNX 2.0.4：5154874 bytes，
  SHA256 7b36dccf08068325026bd5424213c531620a2439b0e3486d8846e21a024d7210
- Sherpa-ONNX-core 2.0.4：11797675 bytes，
  SHA256 085a997fd0d12f1b0dcc98c72dfeed8127be31d88399fb28122c524cb4585698
- NumPy 2.3.5：16606086 bytes，
  SHA256 0d8163f43acde9a73c2a33605353a4f1bc4798745a8b1d73183b28e5b435ae28

原用户工作树、旧公开临时对象库和系统环境未变。实际测试后专用
临时worktree、官方模型/样音/解包依赖和日志/patch均已验证清除，
没有真实麦克风、共享显示/物理输入或真实API调用。不自动重试。

## 复现与下一步

只有明确获准的私有 Xvfb、自有窗、已校验公开模型，才可独立执行：
```sh
XK_POINT_ASR_MODEL=/path/to/verified/model \
python -m unittest -v desktop.dsh_visual.test_source_ticks \
 desktop.dsh_visual.test_point_fir_clock.AudioClock.test_real_48k_fir_and_sampled_fixture_pointer_clocks_no_verdict
# 私有 Xvfb 必须由项目原 require_private_xvfb 认证；
# 在已准备的独立 HOME/TMPDIR 与清洁环境运行以下真实自有窗正、反例：
env -i HOME=/private/temporary/home TMPDIR=/private/temporary/tmp \
 PATH=/path/to/extracted/xvfb/bin:/usr/bin:/bin LANG=C.UTF-8 \
 PYTHONPATH=/path/to/verified/deps:/path/to/checkout \
 XK_POINT_ASR_MODEL=/path/to/verified/model KW_OWNED_XVFB_POINT_CLOCK=1 \
 timeout 40s xvfb-run -a -s '-screen 0 800x600x24 -nolisten tcp' \
 python -B -m unittest -v \
 desktop.dsh_visual.test_point_fir_clock.AudioClock.test_actual_private_x11_motion_source_and_real_48k_fir \
 desktop.dsh_visual.test_point_fir_clock.AudioClock.test_native_focus_away_return_retires_source_not_new_pointer_or_device
```
缺权限/原证据/依赖时应失败或明确跳过，不得切真实桌面、实麦、全局输入。
回滚只撤这四个新增文件及档案；不变已有PointFeed、原范围/pair/helper。

下一工作不再堆独立组件：与原Host、原同一委托及B自有窗双图/执行/独立读回
技术线共同形成「听→看→理解→执行→核验→同一气泡」本机隔离闭环。
同一可信出声owner + 原已获准Capture与原PointFeed/PointSlot/BoardSource
绑定同task/revision/私有轮；原 native pointer clock、原同源两图及ForegroundScreen
同window证据复用。原Host现有 PointTurn.present 是鲜challenge（可等1.25s），
不能每30ms帧反复发challenge；音频源只用独立本机owner当前性与原turn.live/撤回，
原画面鲜challenge及后续发送/输入许可仍保留。原点指结果默认关闭观察，后续
pair_review必须在仍有效同源scope内另获明确批准，不能由旧点指换取发送/动作权。
真人麦只在本人明确选择的已获准音源范围测试；真实模型/外发/系统设备分别另获批准。
