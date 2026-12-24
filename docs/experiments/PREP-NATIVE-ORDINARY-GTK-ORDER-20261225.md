# 真实直开QA首次原生启动阻断：先配置Gtk3/X11再引入Gtk（2026-12-25）

在本人明确同意本次新原音范围后，主控在已准备的本人机器运行精确 `c32303815b551686b56e49b84d803d6d1e02b108/tree d9d8d82b04b1606004c803904687edea192ac1b4`。实际 `--check-assets` 成功；随后新flag启动约0.8s exit2，`native_ordinary_cloud_dsh.py:171 from gi.repository import Gtk,GLib` 先载Gtk4（PyGI警告），旧原生 `_prepare_native` 必须先选Linux GDK_BACKEND=x11及Gtk/Gdk3/WebKit2。未出现新本机风险确认/小球，未打印 scope_confirmed；未见实际麦/ASR/API已启动，不猜测为声音/模型问题。旧公开候选真实启动红保持不改。

A 独立旧精确代码以fake GI module模拟真实顺序：`{"order":["import_Gtk"],"no_device":true,"failed_before_risk":true}`。修仅新launcher先 `runner=_prepare_native()` 再 `from gi.repository import Gtk,GLib` 与旧单独native text launcher一致，加一个实际无GUI的顺序/取消测试。不改真音频scope、ASR/DSH code、源/原Host、金额或30s麦/150s展示、旧flags/其他权限。

最终公开 **f523e4392ca48fca3ecec0c5b888fa56f7ca3edd / tree bd909b5df021e66a2f817fccfa369b7902bfb900**，parent旧 c323038，独立branch prep/native-ordinary-gtk-order-20261225，本机94df80763db6326e131056c3459061d09dd97ad9等树，两blob远端逐项核：
- desktop/qa/native_ordinary_cloud_dsh.py ee948597a7f857b84786c0fbdee78eb39ae61ed5
- desktop/qa/test_native_ordinary_cloud_launcher.py b29314dbb364c5ee2e8d634b1658b989821fe5ae

`env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.qa.test_native_ordinary_cloud_launcher -q`: A5/5 .513s，B同精确tree5/5 .439s；新的测试在fake GI且风险窗被模拟取消时观测 `prepare_native, import_Gtk, import_GLib, risk_cancel`，旧asset-only/退出/150s保留均通过，无真实GUI/Key/麦/API。实际修后原生启动/真实语音结果由主控在本人自己的已批准条件另档，此软件测试不能替代实际体验。
