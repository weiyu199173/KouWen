# G04 + G08 · 原生只读候选与桌宠过期任务撤销

**第一核心的双窗候选与第二核心的同会话状态。** 最新核对的 `origin/main` 是 `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`，此补丁的直接父是双窗语音与前置检查候选 `1dedc5e45e93f4cf85e54e44cb1da77864826976`。本轮不修改桌宠设计、麦克风授权、原生采样、G02 时间区间、候选 ID 白名单、识别词或规划入口。原生候选不会进入规划。

## 现场反例与改变

测试由一个真实回环 Host 提供状态：桌宠的一次旧读已经截取 A 的任务审批，但在收集后续展示内容时，另一面板撤销 A 并创建 B，原生夹具也关闭 A 并展示独立的 `QA-SEEDS-01`。这次旧读最终真的含「任务 A + 只读候选 B」。用不执行任何系统操作的虚构任务点击旧 Stop／否决，Host 返回 409。

- 原父上 3 个场景均失败。旧 Stop、丢失旧 Stop 回包都清除了新的 B。旧否决没有在 Host 里清 B，但页面把 B 当成已撤并且隐藏了独立停止。
- 合并后 Host 先验证 scoped 任务 ID 和生命周期，才按之前的契约撤销。两类候选走同一已有的作用域、版本、水位和 1200 ms 读时限。页面立即遮挡候选；若明确收到 Host 的 409，且随后新的认证读仍报告当前作用域和一个有效、未过期候选，才可重显。不重置时限、不自动重试。
- 状态可读但响应未知时，原已显示的 B 仍遮挡，用户可以用独立 Stop 真正撤观察；B 的新任务不受影响。有效任务 Stop 与原生／无编号全局 Stop 原样生效。原生 `owned_qt_fixture` 与内置试指的展示标签和白名单保留，验收路径没有执行器调用、模型请求、录制或音频设备读写。

## 验证与限制

```sh
python3 -B -m unittest -v desktop.grounding.test_order_pet_preview desktop.test_host \
  desktop.smoke.test_qt_candidate_preview desktop.smoke.test_qt_voice_qa \
  desktop.smoke.qt_source_test desktop.native.qa_preflight_test \
  desktop.voice.test_controller desktop.grounding.test_plan_preview_fixture
node --test desktop/qa/check_order_pet_preview.cjs
```

独立 Linux x86_64 测试台，Python 3.12.16 / Node 24.24.0。对照两版都使用真实 Host、认证回环 HTTP 和生产 `pet.js` / `bridge.js`。Qt 窗口证据对象、DOM、时间安排及用于已有语音用例的 PCM/识别文本为固定 QA 输入。Python 110 项中 100 通过、10 个真实 Qt WebEngine opt-in 用例跳过（本测试台未安装对应运行时）；Node 35/35。新组合的三种子场景在候选版全部通过；单独跑约 2.8 秒，不是端到端交互性能。保留的组合回归还通过语音改口撤 A、较晚终稿不能撤 B、帧／指针位于保守区间内不得选目标；未验收 Windows / macOS 本机窗口、真实麦克风或 Hermes。要做下一步验收，仍需同一台合作测试机的普通账号/本地控制台、预检合格后手动切换两个自有窗口，并记录改口、独立撤销、下一次明确指向和桌宠的新候选。
