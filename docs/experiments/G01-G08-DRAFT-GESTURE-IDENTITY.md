# G01 + G08 · 「填入听写」按下时绑定当前草稿

属于第一核心听写交付及第二核心桌宠状态。开发树是远程 `74bfa15bc37c4307f1c5a3214d4154979fa8e6ec` 加原样应用的精确撤回补丁 `98f282af79dc14f3650c4522b4affab767f39065`，未改动共同主线 `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。本补丁只改桌宠按键入口和 QA；Host、语音控制器及网络协议未改。

## 已能／不足

Host 已核对 `take_voice_draft` 的确切 ID，不会用 A 的旧 ID 通融 B。缺口在更早的手势：用户按在 A 上，MouseUp／SpaceUp 前收到新状态，原界面让同一按钮的 click 读取全局最新草稿 B，给 Host 发的是一个正确但用户并未选中的 B ID。同步刷新到相同文字也会命中此问题。

本补丁记录按钮按下时当前显示的草稿代次。收到重画后，只允许同一 ID 和同一文本的按下继续；语音撤回后新稿、撤回遭拒但稿已经替换、重复键、取消的指针以及编辑或切换面板造成的无效手势均不会领取。直接的可信辅助激活仍可明确领取正在显示的卡；真正的新鼠标或键盘动作也可重新领取。拒绝不会读取最新稿、重新发送请求、接管手动输入、或改动面板外的任务和执行。

## Space 松键时序

被失焦、隐藏或手写输入撤销的 Space 仍可能在 `keyup` 之后得到一个可信的无指针 click。被取消的记录保留到该 click 消耗或一次真实新按压，同一阶段不能改当为直接辅助激活；Enter 的记录仍在释放后结束。无起始指针记录的指针 click 不能先消费 Space；较迟的键盘 click 不能替一次新指针操作完成手势。若取消的 Space 根本未产生 click，只接收到无法区分其来源的直接辅助激活，先保守拒绝一次；下一次直接激活或明确的新指针／键盘操作可领取当前卡。这个取舍不使用猜测的计时阈值，真实读屏组合仍需实测。

## 验证

先应用 `98f282a` 的原样补丁。新测试私有 stdin 驱动已有的撤回 QA，再通过实际认证回环 Host、现成 Capture/VAD 和生产 `pet.js` / `bridge.js` 验两种竞态。PortAudio、PCM、ASR 返回、DOM 和调度是固定测试输入。A 撤回成功的指针动作，以及 A 撤回迟到且被拒的空格动作，父树均错误地对 B 发一条 HTTP 200 领取；新代码两例均不发领取，B 保留，随后一条明确新手势只填同一 B 一次，不自动发送。Node 单元另验同稿回包不丢、辅助直接激活、取消／外来指针、Enter 自动重复和用户手写。首版仅比较草稿代次，新增的真实 Host 回环再用「Space 按下 A → 失焦 → B → 恢复焦点 → keyup → click」，仍重现付给 B 的 HTTP 200；本版这个动作不请求领取。单元覆盖隐藏、失焦、编辑、混合输入及缺失迟到 click 后的保守拒绝。无真实浏览器辅助功能、驱动或麦克风验收。

```sh
python3 -B -m unittest desktop.voice.test_passive_draft_withdrawal desktop.voice.test_controller \
  desktop.grounding.test_order_pet_preview desktop.test_host desktop.smoke.test_qt_owned_console
node --test desktop/pet/tests/test_draft_handoff_feedback.cjs desktop/pet/tests/test_voice_close_status.cjs \
  desktop/pet/tests/test_review_text_feedback.cjs
node --test desktop/qa/check_order_pet_preview.cjs
```

组合 Python 69/69，桌宠草稿和关麦 Node 19/19，真实回环 Host/生产脚本 Node 39/39。另外跑的待审文字反馈测试 16/17，唯一失败是在精确父重跑同样发生的旧 Stop 提示措辞断言（期望「未能确认」，已有文字是「未被确认」），本补丁不改这个路径。

下一步只需在有授权的普通 Linux／Windows 或 macOS 桌面真实重复一次鼠标长按、空格、读屏激活与同稿换稿；不应使用已经完成一次的 synthetic DOM 试验来声称真实人机手势时序或产品验收。
