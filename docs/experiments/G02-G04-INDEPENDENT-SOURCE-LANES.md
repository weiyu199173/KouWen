# G02 + G04 · 同一个 Host，两种证据独立撤销

**第一核心，组合验证，不是统一桌面身份。** GitHub 主线核对 `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`；直接父是原生控制台撤销 `087a9689ee8317cfc6637d0786892d788a579e4d`。逐文件接入独立 G02 `9b03d97d0a5466f569ca6b990ead997e6e6fdddd` 的原样版。组合没有新产品协议、没有改原生控制台/语音权限，也不会把浏览器锚点当作 Qt 记录 ID。

- 观察页自己的媒体轨及几何代次决定能否画浏览器参考图；Qt 工程夹具独立用原生来源身份、本地控制台检查和 Host 候选 scope。二者仅消费同一 Host 给的可核对 typed 语音事件；失去某条来源不会让另一条证据变成同一身份、获得权限或被误撤。
- 在同一实际 Host 启用已有的 `OwnedVoiceQA`，仅测试替换麦克风数据源和识别返回，本机 VAD/typed 时间轴与语音闸门仍用实际实现。手动开启浏览器窗口选择后，由生产脚本显示只读参考；同一轮再显式采集 Qt 自有 A。模拟本地控制台失格后，实际原生撤销路径使 A 的合成麦克风归属收到取消、清原生候选；独立且仍活的浏览器来源没有被停止。恢复控制台不自动续麦；新显式读才显示 Native B，迟到 A 提交作废。
- 仅让浏览器轨静默 ended，不送新帧或新语音。直接父的生产观察页仍保留 400 px 锚点；组合降为 1 px 清空位图并只停这条媒体轨一次，同时 Host 的 Native B scope 与 revision 均不变。实际 HTTP 只访问 `/api/state` 与 `/api/timeline`，未提交任何新任务、草稿或执行，也没有可交给启用的只读规划夹具的原生/浏览器证据。

```sh
node --test desktop/pet/tests/test_timeline_resize_decode.cjs
python3 -B -m desktop.pet.tests.check_timeline_drawn_frame
python3 -B -m unittest desktop.smoke.test_qt_owned_console desktop.smoke.test_qt_candidate_preview \
  desktop.smoke.test_qt_voice_qa desktop.native.test_owned_preview_preflight \
  desktop.grounding.test_order_pet_preview desktop.test_host desktop.voice.test_controller
node --test desktop/qa/check_order_pet_preview.cjs
```

G02 Node 8/8；画面/合成 PCM 的原有本机 Host 回放通过；Python 85/85，组合 Node 36/36。组合反例在直接父失败、接入后通过；专跑约 1.4 秒，包括本机 QA 子进程和模拟音频，不是实际撤销延迟。没有真实浏览器选择器、Windows 图形、驱动或语音模型。实机需要普通本地交互的 Win10/11 Home/Pro x64，Qt 6.8 和明确授权的固定语音素材/硬件；运行现有预检后分别操作两个自有同名窗，核对真实失焦、改尺寸、停轨、重新授权及 B 的新确认。现有真实双窗 CLI 不开启 HTTP；两条实机测试分别通过也不能冒充同一个生产界面的端到端实测。
