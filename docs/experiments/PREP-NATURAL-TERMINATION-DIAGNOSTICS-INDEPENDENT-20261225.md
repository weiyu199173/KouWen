# 原自然语音终态诊断：独立精确验证与无内容边界

仅受控软件证据。真人新版 a55c 第二次试验有一次本地声学唤醒及一次回待命、
0 完整语段 / 0 API；不能由新的诊断代码倒推出前次真人实际原因。原真人候选、
权限与本地费用边界不改，未启新真实试验。

B 精确独立源码远端
`28c14cbace076185b268f3ad480bc5db4d7d52ba` /
tree `7950771d4a9eea625785188c05b50e823c074907`，
本机同树 `1c132d01a479066eece2c703cbc53db3714c6874`。A 从该本机
提交的 immutable git archive 独立副本中，逐一核对全部五 blob：
- `desktop/assistant/natural_dsh.py` 3b960dcc5852e24fc8eae27ee661e4ca506b16ae
- `desktop/assistant/public_search_wire.py` 5334e06ef170df98113683e72a57780b91f861c4
- `desktop/host.py` 4de36534229868c452d7be1e879da1e7a778e1da
- `desktop/qa/native_continuous_dsh.py` 7dadf156dda1b3b34b0b7231d138d35b52eff5c7
- `desktop/assistant/test_natural_termination_diagnostics.py` 3644e6a042bd17806592f6edf6f62de8aca53ed3

实际复现：

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u XK_POINT_ASR_MODEL \
  PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest \
  desktop.assistant.test_natural_termination_diagnostics -v
```

**独立 7/7，1.758s，0 skip**，不重复 B 原联合其它回归。实际原 Host、
虚构临时 SQLite、受信合成声源信号、真实原 capability / relay 逻辑，
实际自有 localhost TLS 与明确 HTTPS transport 替身；无真人原音、屏幕、
实际系统输入、真实 Key/API/模型/SDK、用户档案或外部请求。

- 裸唤醒/无完整语句回待命：Host accepted 0、slots 空、本机 wire0。
  完整本地接受但原绑定不可用：无 worker、无 wire，固定 failure；不因
  没有实际请求假称已经成功。
- 真实原 Host 同根间隙三已接受：位置 1/2/3，2 已绑定但未 claim、
  没有 wire；原前两轮 discarded，只有第三轮 Host 接受最终答复。
  worker 完成之后独立能力撤回：尚未接受的原答复被 discard，不能作为
  用户可见成功。
- 真实自有 TLS 的首 Messages 工具选择/实际 Search 验证、第 2 Messages
  最终验证，及另一轮直接文字，真实协议计数 3M1S；旧票 HTTP 403，
  不改既有 slot 或追加请求。typed 本机 timeout：既有首 M/S 验证保留，
  第二 M 已预留但未获确认，只有一次 transport 尝试，不自动重试。
  请求拒绝在预留前（0 attempt），协议 invalid response 在尝试后
  （1 attempt、0 validated）。固定 stage 不是远端费用、完成、服务器接收
  或退出清退保证。

## 独立无内容审查

`_termination_summary` 仅在原明确真实 QA 入口最终摘要构造已存在的
声源/数量/清退有限标量和原真实 M/S `report()`，并加入独立诊断投影。
没有把原 state 对象、转写、局部诊断原结构、原异常或回执正文整个外发/
持久化。新 `_Observation` 至多三条，只有本地已耗绑定 ordinal（或 null）、
领取/准入/结束/撤权布尔值、封闭 worker/Host/failure 枚举。
原 relay `termination_observations()` 仅在原锁内按已经受信建立的
ordinal 读取尝试/核验次数、首结果类型、末模型协议已核与固定失败 stage。
原 goal、scope、taskId、requestId、票/Key、绝对文件路径、wall/monotonic
时间、原音、图片、正文或原始异常字符串均未作为投影字段。Host 失败类别
限定白名单，未知只给 unconfirmed 或准确的本地有限阶段，未用异常文本。
实际 7 项测试中的合成 goal/答复、Key/token、task id、本机路径、Search
query/URL sentinel 均未进入实际 JSON。诊断锁分别取样，不是全局事务，
在途值可以仍未观察；不应当作原能力、真实费用或完成回执。

原 `report()` 和准入/原协议净化不因诊断而改，旧票、未知、不重投策略仍
由原逻辑确定；没有添加用户请求/可见气泡或授权控件。A 独立 4.4 当前详情
候选 fba2fb6 读取同原累计 attempt/validated，不依赖这些诊断槽，
合并时仅各自确切方法。主控后续按最新完成的实际源码独立组合并核实，
真正真人终态、语音唤醒/操作、费用及其它能力仍需另外授权与验收。
