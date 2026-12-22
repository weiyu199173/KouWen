# G09 × G01 × G07：观察停止、只读计划与听写链路联合验收

## 版本和范围

- 补丁直接应用基线 d28f27f216597c2d681a67307a8d677b1535abe2，树
  277b164f934ce41e9f9cb814c32c8022f3f427de。保留暖启绝对截止、听写撤回和桌宠的手势凭据。
- 计划回执及观察页 Stop 来自 ebb0b626b75082c4953c2725a96d19ea6b21a221，相对于两支共同的
  74bfa15bc37c4307f1c5a3214d4154979fa8e6ec；三处产品源码与 ebb0b62 的 blob 完全一致。
- 唯一共同修改的是 QA 驱动，两个原测试组都保留。本次只为既有私有测试入口增加内置
  流式计划替身的显式开关，并增加同一 Host 跨链回放。没有加入新 HTTP 入口、权限、外发、
  模型服务、系统操作或新的产品功能。测试副本的 170 个父基线文件均核对远端 blob；
  未声称已克隆或运行整个远程树。

## 同一 Host 场景

1. 合成语音经实际 Capture、VAD 和 Host 先产生合法听写草稿。实际观察页脚本 P 取内置订单
   A-017，验证 Shift+P 可显示完整只读替身计划。
2. 延迟本页面的关闭请求。用户按 Stop 后本地立即撤下 A 候选及计划，虽新轮询仍见 Host 旧
   A，也不可重新显示。独立草稿仍保留。释放请求但扣住回执，确认 Host 确已清除 A，而草稿
   仍可独立撤回。固定词与合成 PCM 产生同文新稿，旧按下释放不得消费它；新手势才将其填入
   编辑框。全程未自动发送。
3. 明确重开观察并重新指向 B-025。扣住这次提交回执时，Host 虽已有 B，本页面不得开始
   计划。当前回执到达加上新的 Shift+P 才显示完整 B；迟到的 A 关闭回执不改 B 或编辑框。
   未创建任务、执行或操作回执；唯一向本机命令接口的请求是显式取用新听写。

## 复跑

```sh
node --test --test-name-pattern='combined acceptance:' desktop/qa/check_order_pet_preview.cjs
node --test desktop/qa/check_order_pet_preview.cjs
node --test desktop/pet/tests/test_draft_handoff_feedback.cjs desktop/pet/tests/test_voice_close_status.cjs
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest desktop.voice.test_passive_warmup desktop.voice.test_passive_draft_withdrawal desktop.grounding.test_order_pet_preview desktop.grounding.test_plan_preview_fixture desktop.test_host desktop.smoke.test_qt_candidate_preview
PYTHONDONTWRITEBYTECODE=1 python3 -m desktop.pet.tests.check_timeline_drawn_frame
```

共同烟测两次通过（单跑、全套内各一次）；Host + 生产脚本 48/48，桌宠独立状态 19/19，
Python 65/65，时钟和帧回放通过。Python 测试同时核对非目标环境拒绝启动实际 Windows
双窗诊断；这一拒绝本身不是实机测试通过。

## 环境边界

Linux 检查运行真实回环 HTTP、生产 JS 和 Python Host/语音状态；桌宠 DOM、指针坐标、
PortAudio 驱动、识别文本和 NDJSON 规划使用明确的本机替身。独立帧或原生窗口的其他
用例也使用替身，未使用实际屏幕、麦克风、鼠标、浏览器或系统安装包。未验证 Linux
X11/Wayland 真实桌面联动，也未验证 Windows 普通权限下同标题双窗/麦克风的
原生整链；macOS 同样未验证。真实音视频模型的效果和时延仍未知。当前只读计划还只
针对内置虚构订单，不支持把原生窗候选转成可执行任务。
