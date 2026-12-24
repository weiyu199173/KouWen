# macOS 单窗参考图的局部几何合同（2.2 / 2.3 / 2.5 工程准备）

锁 main `d924c157f87a1013aaaf256014d25dcc9b519717` / tree `415643b327930baf2ca99274c803aed742bf83e1`。按 START-HERE、CORE R2/R7、TASKS、PROJECT-STATUS 现阶段不变。上一轮 macOS 指针归属收窄已合；本轮不是扩大输入、不增加运行时或另一控制器，也不是把已认可的 UI/3ffa 真实测试替换。

## 原生产授权不能兑换单窗背后像素

实际 [Mac.grab](../../desktop/dsh_visual/macos.py) 使用 `SCContentFilter.initWithDisplay_excludingWindows_` 的整屏 one-shot SCScreenshotManager；原 [ScopeAccess/Scope/BoundScreen](../../desktop/dsh_visual/pet_scope.py) 的 local / point / send / input、private offer/grant及fresh presence分别保留。原 `Scope.detail` 的 local 只标明显示器尺寸及前台窗口，不表示本人已经同意独立单窗捕获的不可见内容。原 `ReferenceWindow` 的 Origin.surface 及指针逻辑范围对应完整显示器；直接把单窗图送 `ReferenceWindow.frame` / `Frame` / `ForegroundScreen` 会伪造整屏几何或改原操作映射，严禁。

**本轮唯一成果是局部几何/元数据合同，无任何 SCK/Quartz/AX调用入口**（即使已有整屏local原真实scope，也没有独立单窗授权），不读图、不导出模型图、不自动降级整屏、不产生 grant、不挂CLI/Host/renderer。原单窗权限须未来明确说明内容边界、有本人知悉选择、真实native来源和原Scope确切当前性；合成测试不能证明过去已授权。已知或未知异步系统callback退出不等于源实际释放；未来若有一次真实单窗调用超时，丢弃迟到画面、不重用许可、不承诺远端/系统完成。本轮不触实际设备。

## 可复用原生公开 API / 上游来源

- Apple [ScreenCaptureKit frame](https://developer.apple.com/documentation/screencapturekit/scwindow/frame) / [SCContentFilter](https://developer.apple.com/documentation/screencapturekit/sccontentfilter) / [desktopIndependentWindow](https://developer.apple.com/documentation/screencapturekit/sccontentfilter/init%28desktopindependentwindow%3A%29) / [contentRect](https://developer.apple.com/documentation/screencapturekit/sccontentfilter/contentrect) / [pointPixelScale](https://developer.apple.com/documentation/screencapturekit/sccontentfilter/pointpixelscale)；公开 window filter 与 display filter不同，可跟随窗口移动，不等同一张屏幕可见像素的裁剪；contentRect为逻辑点、pointPixelScale为比例。过滤框实际原点、坐标、输出缩放/阴影/裁剪在受信设备未证，不能假设绝对桌面映射。
- 固定 MIT Freefall `67d375713405aab12cea4bc5eadab121d822af71` [Capture.swift:102–171](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/app/Sources/FreefallClient/Capture.swift#L102-L171) 按目标应用及实际 process identity 限制捕获、无目标不降级全屏；[MIT](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/LICENSE)。固定 Apache-2.0 NOCA `0807956d52a0da2664259973ceb5d1e9122dd00f` [macos/native.py:401–445](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/platforms/macos/native.py#L401-L445) 使用真实独立窗 filter；[native.py:840–920](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/platforms/macos/native.py#L840-L920) 区分当前owner/逻辑几何，另建图像与桌面仿射。读取其[LICENSE](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/LICENSE)及[NOTICE](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/NOTICE)。仅借来源核验和单窗与整屏分离思想，不复制第三方文件、运行时或修改本库MIT/安装依赖。因本轮输出是局部观察，**不移入其 cursor合成、桌面仿射、后台输入/窗口控制、抓屏或权限入口**。

本轮准备的元数据输入必须明示仅来自外层未来已获许可的真实原生来源；任何纯数据值（包括正确WindowID/owner/scale）不代表许可、前台原子锁、截图或物理事件。本轮不造假native owner，测试仅原真实 `ReferenceWindow`/Origin/Surface 纯内存与虚构 CG/SCK元数据。

## 开工、回退

按最小合同实现前后同一 Origin、原Surface记录的进程代次及同一窗口的两端独立元数据一致；单主屏、全在已知逻辑区域、同owner/编号、同普通可见窗口、SCK候选唯一且不借其他窗，filter局部尺寸/点像素scale/实际输出尺度及16M像素限定。若原点、变更、源时序、截取结果不明确则无结果。局部结果不含整屏映射、不喂旧Frame/ReferenceWindow轨迹。没有原实际明确单窗 grant 就不提供 SCK调用函数或生产接线。回退只撤本局部纯组件与测试/此档；main、权限、原视觉和阶段验收不改。真实 macOS 测试另期本人明确批准。

### 冻结纯实现

`desktop/dsh_visual/macos_window_reference.py` 不调用任何 OS API：复用原 ReferenceWindow/Origin 对象恒等、原 Surface 编号/进程代次/显示器/尺寸见证和原 Bounds 单调钟域；严格三相 before→support→after 互不重叠、同源前后不漂移，缺少已供给的采集支持区间或时间不可证、原纯元数据容器关闭则无结果。Quartz 与唯一同ID的 SCK 候选 Owner/Layer/OnScreen/完整逻辑矩形相等，bounds 位于当前已知单主屏内；这里 on_screen 不是无覆盖像素证明。filter-kind 必须是独立单窗元数据而非 display，contentRect尺寸与窗口逻辑尺寸相等，原点仅允许自窗坐标零原点或同一已知窗口逻辑原点两种自洽表示且前后相等（两者均不转为全局坐标，实际原生语义尚待验证）。原生归一化整数/finite数值由未来有明确许可的实际 adapter 承担，不接受任意用户/HTTP数据作证。精确有理数乘积等于调用方提供的实际测量所得整数像素宽高才给局部尺寸关系，16M cap沿用原 native 前台屏幕限制；不四舍五入、不猜比例。局部类不含 PNG/Frame/桌面原点/点按/执行入口、不写原 `ReferenceWindow.frame`；只读其内存关闭及 Bounds 合同，绝不调用原Host活性函数或将原 Origin 当成有效授权、源当前或抓取实际像素的凭证。输出仅说明**给入的纯元数据自洽**，未来需由原真实scope、真正本机单窗许可、真实native选择、权限和退出另证。

## 精确证据、局限与下一实际验法

独立代码冻结 `83cd519cd5318df1f6b4a9f35c9bce604c4673e9` / tree `ac29e68f3220e16eca3742f6cea56706da755434`。仅新增两源：`desktop/dsh_visual/macos_window_reference.py` blob `d6630409570794c9799bbf7dc37d16c0903e8709` 与 `desktop/dsh_visual/test_macos_window_reference.py` blob `012e243068223d77b655c067072a4a7292d6eae4`；旧 Mac/Scope/ReferenceWindow/Host/UI 全原样，没有新的实际采集或许可调用。
- 实际Linux云隔离公开checkout `PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.dsh_visual.test_macos_window_reference desktop.dsh_visual.test_reference_evidence -v` 首次10通过（新6纯＋原Evidence4），3既有合成Host用例在 TemporaryDirectory 前失败（No usable temporary directory，未触其测试体）；仅一次获准临时写入，相同原代码 `-q` **13/13通过**（12.039s，无skip）。`git diff --check d924c157f87a1013aaaf256014d25dcc9b519717 HEAD` 通过，工作树干净。6组真实Python纯元数据验证：正常比例1/1.25/2和两明确原点表现、拒旧Origin/owner/PID/窗口/代次/候选缺失或歧义/旧容器关闭/时钟倒序重叠与未知、拒移动/屏外/不符的SCK及contentRect、错误filter、非整像素比例/错误raster/超限。均不调用Host活性回调、无新增原参考帧或指针。原7包含原ReferenceWindow合同及实际原Host的虚构页面/作用域验证，全部仅软件/本机回环，未接真实模型或真实设备。
- **不是授权判定。** 纯函数刻意不读原 `_live`、Scope.current、实时前台或单窗批准；当历史元数据仍在未关闭的 ReferenceWindow 中且彼此自洽时，即使外部任务/真实Scope已失效，仍可能返回局部geometry。此返回无原始图、当前状态、许可或可花费的权，禁止用它替代原真实 current/presence/原Scope与未来明确单窗grant。比例只验证有限正值、用户态提供的整数像素大小与精确数学一致、cap限制；不证明真实硬件 scale、ABI、实际点阵内容、阴影/遮挡/颜色、真正捕获或实际callback释放。供给的Quartz/SCK身份及Bounds来自未来可信生产者是前提，不由纯数据构造证明。
- 真实macOS下一次隔离验收：本人在独立自有虚构窗显示一块明显标记、窗口之外/另一窗显示不同标记；在明确不同于整屏的窗口内容范围授权并核原exact task/rev/current之后，真实SCK唯一窗口独立filter、当前窗口与应用代次/同scope边界，取得实际原生frame/point-pixel-scale/输出像素尺寸；同一来源的前后支持时间及同窗口稳定性必须有真实记录。只允许实际获准窗内容作为观察，窗外/其他主人画面不能出现在获准图，不为获取局部先截整屏。移动、跨屏、失焦、关闭、权限撤回或native回调不明须拒或丢结果；实际独立窗可能透过遮挡，必须如实提示且有本人对应范围同意。这里仍不做任何图上点按；真正视觉输入仍只走独立验证的当前可见屏幕/实际输入scope/最终owner及独立读回，不能用局部图坐标执行。API版本/PyObjC包装/真实Mac ABI适用性待验，不作正向宣称。真实设备、用户GUI/API/授权、外发或麦全0；本次仅工程备件，不改变阶段状态。

独立同三blob及干净tree核对后，取消 DISPLAY/WAYLAND_DISPLAY/DBUS_SESSION_BUS_ADDRESS，`python3 -B -m unittest desktop.dsh_visual.test_macos_window_reference -v` **6/6通过**（0.003s，与联合组重叠不相加）；静审同样确认原Host _live/ring无新增、纯数学自洽非实际current/permission/native ABI/Frame/全局映射。未启真实设备或真实界面。
