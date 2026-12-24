# macOS 单窗局部几何：独立定向证据（无设备）

2026-12-24。审查 [83cd519cd5318df1f6b4a9f35c9bce604c4673e9](https://github.com/weiyu199173/KouWen/tree/83cd519cd5318df1f6b4a9f35c9bce604c4673e9) / tree ac29e68f3220e16eca3742f6cea56706da755434，原 main d924c157。云 Linux checkout干净、精确HEAD/tree与远端，三个实际blob一致：macos_window_reference.py d6630409570794c9799bbf7dc37d16c0903e8709；test_macos_window_reference.py 012e243068223d77b655c067072a4a7292d6eae4；原 reference_evidence.py 9ca56b3d1208a9c680bc0c9f125bfeb9da3404de。

仅新增六项独立定向实际 **6/6 PASS，0.003 秒**。不复跑C其它原Host测试（C已实际13/13，首次只读临时文件错误另记）。
```
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS \
  python3 -B -m unittest desktop.dsh_visual.test_macos_window_reference -v
```

静审与实测六项一致：
- 原ReferenceWindow未关闭、exact Origin对象和原Surface有效代次是局部元数据关联条件；严格 before/support/after 互不重叠，错误owner/窗口号/代次、替换Origin、未知时间均拒。Quartz与唯一SCK候选同窗同owner、layer=0、on_screen字面True、完整逻辑rect一致；空/多个/同ID不同记录、移动、屏外、错filter/内容尺寸或前后origin漂移拒。
- 归一化整数/有限数值合同；坏scale/NaN/Inf/Bool、坏raster、无法精确乘积、16M像素超限拒；接受自洽的1、1.25、2等有理尺寸关系。不猜裁剪、图像或输入坐标。[Apple SCContentFilter](https://developer.apple.com/documentation/screencapturekit/sccontentfilter)、[pointPixelScale](https://developer.apple.com/documentation/screencapturekit/sccontentfilter/pointpixelscale) 的公开真实接口支持单窗过滤与点像素比例；本轮未调用，未验证实际filter内容原点、SCK阴影、遮挡、缩放/出图格式。纯数值正finite scale及16M限制不是某台设备的物理scale证据。
- **特意不调用原ReferenceWindow._live/current/Host grant**（Mock若调用即fail），不插原frame/point/ordinal；即使真实scope/current未证，只要给定元数据一致，纯WindowLocalGeometry仍可返回，这仅是数学事实、不是实际采集许可/证据。闭合/旧Origin拒并不等于此对象证明当前owner、代次或授权；后续独立真实单窗选择、scope/current/真实捕获与释放另证。输出无PNG/Frame/全局desktop origin或输入映射/api。
- 原Scope依然定位整显示器，不能兑换独立单窗filter可能读到的遮挡内容，不改变原Mac.grab或Frame/ForegroundScreen，原权限调用路径/真实用户首验保持不动。

本轮实际macOS、窗口选择、SCK/Quartz/AX、输入、屏幕、麦克风、真实API、用户电脑均为零；不签收2.2/2.3/2.5正式平台验收，不称真实Mac原生采集。
