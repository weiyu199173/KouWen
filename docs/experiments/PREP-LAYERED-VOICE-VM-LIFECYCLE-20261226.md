# 原待命/聆听视觉 VM 生命周期夹具修补（7.7 / 5.7）

基线 [f713c21](https://github.com/weiyu199173/KouWen/commit/f713c21bc6b3b8c43ebe0bda140221fb74bf90ce) tree `6cdb467c86ac1bb88646bdc9df8c749fb6ac40d7`。只修独立测试夹具，非用户外观调整、生产 renderer 或权限改变。正式 main 原 `adc6d0f090c6f2b12340bdcf4a32fe7b38f22a60` 与此基线的 `desktop/pet/tests/test_voice_attention_visual.cjs` blob `7c740ccae561992527d243fd4cfb93f8d553d951` 和原真实 `desktop/pet/web/layered-orb.js` blob `95e50ea6d5d75fe863f54a0d1a0bcac1b0293507` 均逐一相同。确切 Git fetch 后在全新云端工作树实际复现：3 发现/1过/2红/0 skip，exit1；两原能量/减少动效测试在 renderer 真实 `window.addEventListener('pagehide',...)` 处均 ReferenceError: window is not defined，旧 VM 没有现代窗口生命周期而非视觉断言失败（尚未执行到断言）。不把该旧错误视作本轮统一生产回归。

最小修补只让原测试 VM 提供浏览器已有的 `window` 事件监听、可撤销 RAF 和定时器句柄以及确定性单调钟；继续读取并实际执行原 shipped renderer，显式运行真实排队 callback，而非换假 renderer、避免异常或仅调函数。原待命/awake 同 idle phase 能量、宽度、尺寸、任务 phase 优先、减少动效静态和 CSS/native hit 检查断言体全部不改；原 `queued` 现在同时核 timer/RAF，不把 timer 漏记为零动画。新增一个生命周期测试实际触发注册的 pagehide/pageshow，核取消已有 active RAF、取消稳定待命 timer、away 时实际 state mutation 不产生新安排或绘制、回来只恢复一次安排，并运行原 idle timer→RAF 再撤销。重复预约直接失败；无吞生产错误、删断言或恢复默认行为变化。

实际定向：

```sh
node --test desktop/pet/tests/test_voice_attention_visual.cjs
```

**4/4 1.544s、0 skip、exit0**：原两红的原视觉断言均实际执行通过，原 CSS/原生 hit 断言与新增生命周期均通过。diff --check 过，production renderer、所有美术与原 WebP/Three、Host、权限、设置和原 P7 包均未改。仅 VM 确定性软件检查，无真实 GUI、WebGL/GPU 吞吐、设备/用户屏幕/API 或个人资料；不冒称用户实机动画验收或7.7/5.7全部通过。不重复全套 CI，也不处理其它旧 CI 阻断；后续主控按精确差量整合即可，回退仅本测试及证据。
