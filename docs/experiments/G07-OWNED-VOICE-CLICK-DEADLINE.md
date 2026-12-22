# G07 · 双自有窗语音使用本次手动开启的原截止时间

基线：待审分支 `00ac8fc91855fe4b0e219a738d038579fb1d23cd`，实际远程 main `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。范围仅为 `--two-window-preview --voice-model-dir` 的第一核心只读测试入口，不涉及无麦克风的桌宠观察模式。

以往独立计时器负责本次点击起最多 20 秒；底层录音却只获得进入驱动前的剩余秒数，驱动构造完成后才计算相对结束时间。定时回调还没运行时，耗时返回的驱动可能超过本次点击时限才开始。现在像普通 Host 一样复用 `Capture.start(request_deadline=...)` 的绝对单调截止时间，底层在开始前后都检查。仍保留原计时器、本次来源前台核验、独立 Stop 及等待释放；不扩展麦克风权限、不连接桌宠或执行入口。

现有实际 `Capture`、VoiceController、Host 与原生见证夹具，配固定时钟和无设备的 PortAudio 替身：A 手动开启后，构造恰到原 20 秒边界才返回，未调用定时回调。基线替身记录进入 `start`；候选只关闭未启动的句柄，没有产生语音事件。A 不再有效，B 不会自动开麦，需在 B 重新通过前台见证并明确点击，B 的只读候选仍单独发布。

```sh
python3 -B -m unittest desktop.smoke.test_qt_voice_qa desktop.voice.test_mic desktop.voice.test_mic_clock \
  desktop.smoke.test_qt_candidate_preview desktop.smoke.test_qt_owned_console desktop.smoke.test_qt_owned_evidence
```

74/74 通过。没有新计时器、等待或查询；差异只传递已经计算的截止时间。Linux 环境未接真实输入设备，替身关闭不是硬件释放证明；实际 Windows / Qt 双窗及真人语音仍待验收。
