# Linux 首发联调记录 · 从 4097c51 到 fdd7b13

本批 32 个远端分支头全部保留在主线历史。它们包含上下游提交，不能按 32 项独立功能计算。以下按可验证能力归类。表中短提交号可直接用 `git show` 复核。

| 能力 | 本批团队提交 | 接入结果和边界 |
|---|---|---|
| 桌宠查监看、按任务停止 | 0aceb33、42145b1、37efd5b、ed62c38、0996fb7 | 同一私有档案按项目、运行、监看任务和版本确认。旧手势不能停止新任务。可选记录原工作进程处理结束。关闭桌宠不会停止独立监看 |
| 采样和调度 | d9cb3d3、154e45c、d5c9122、aad1bb8 | 本地 X11 配置预检和启动试抓。识别期间过期的像素作废，仍允许已到期的简报生成。档案忙时释放调度锁后再尝试 |
| 历史和续办 | ac9ad44、7fbc472、3225c4a、0415f6b、2d2bd62、77563c0 | 保存失败采样摘要，删除或换档后清理旧查询。对跳过的时段限时补算本地凭据，不重放旧录入。缺少到期证据显示未知 |
| Linux 双窗读回 | c603c11、a9b0b89、5a1547b、3b2f21c | 私有 Xvfb 身份、保存按钮归属、焦点、单次点击、重启后同帧行数和内容核对。只用于自有测试窗口 |
| 实时语音与监督反馈 | f977314、b91e466、8bf3c12、f65706d、67ab159、cf9546c、65a0915 | 折叠状态提示、启动失败说明、手势版本与监督过期处理。区分页面共享停止和同会话麦克风释放 |
| Hermes | 208c1e4、fa25cfd、e1e2f66、8f916c9、99a5f5c、c7536ea | 指名路由不转普通聊天，发请求前检查撤回，区分等待、响应、文字与操作。撤回后可另查本地历史，未证明服务端取消 |

## 哪些必须组合验证

- 监看停止、处理结束和简报是三条独立证据。真实 CLI 子进程在隔离 X11 采样，经本地 HTTP Host 查询并停止。重复请求被拒绝，原进程确认处理结束，简报计划仍为活动状态。此次试验随后主动结束子进程，未等候一小时。
- 双窗实测发现锁文件后缀应为 `-lock`，模拟测试曾忽略完整路径。去掉记录窗口跳过窗口管理的设置后，实际焦点可归属到目标。保存之前失去路由直接阻断，按下之后结果不明则禁止重发。仅屏蔽确认提示的试验中，四次重启均从同帧取得匹配行数和内容。
- 调度补算和重连查询使用同一套时间依据。对历史样本显式传入模拟时钟，避免主机当天时间把未来测试段误判为过期。真实查询仍结合系统时间和调度时钟。
- Hermes 同时保留发送前撤回校验和响应头到达提示，文字回复不能变成操作回执。此处使用本地测试服务，未调用付费模型。

## 可重复验证

按 [Linux 依赖](LINUX-FIRST.md) 配置好 X11 环境，在仓库根目录执行。图形验收自行启动隔离显示。只需测本机能力时无需提供 API 密钥。

```sh
python3 -m desktop.qa.linux_record_trial --preflight
OMP_THREAD_LIMIT=1 python3 -m desktop.qa.linux_record_trial
XK_RUN_PRIVATE_X11_TRIAL=1 XK_TEST_SAVE_ROUTE_X11=1 OMP_THREAD_LIMIT=1 \
  python3 -m unittest desktop.qa.test_linux_monitor_control desktop.qa.test_linux_record_target \
  desktop.qa.test_linux_record_receipt desktop.qa.test_private_fixture_x11 desktop.qa.test_linux_record_preflight
python3 -m desktop.pet.tests.check_linux_voice_dock
python3 -m desktop.pet.tests.check_supervised_mic_release
node --test desktop/pet/tests/test*.cjs desktop/qa/check_qt_pet_observer.cjs desktop/qa/check_order_pet_preview.cjs
```

### 本轮在 Linux 的结果

Python 在开启两项私有 X11 测试开关后运行 899 项，888 通过、11 跳过。Node 上述组合 180 项全部通过。源码专项检查 36 项通过。两个语音脚本分别通过，使用合成音频与模拟页面。双窗常规试验和屏蔽保存提示的试验各读回四条。各测试集合有重叠，不累计为独立功能数量。

## 首发仍缺的证据

最先交付用户能从正式 Host 发起的单次跨窗录入，并能从桌宠中途停止。随后验证真实语音改口、被遮挡时补查、多个任务抢占同一套键鼠、离席委托到期与四小时实跑。详见[开放任务](../TASKS.md)。当前加速时钟、固定版式、合成语音或本地模拟服务均不能替代这些验收。
