# G01 × G04 × G09 · 去重语音版本撤销自有窗口的旧只读候选

第一核心与桌宠投影。公开 main 固定 `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。本次合成补丁以独立提交 `821a199790047500779a3da3e1f4b720674098ca`（G01/G09 组合）为父，接入已经单独复核的 G04 v2（Qt 自有资料，只读）。未修改官网、README、发布、执行或权限。

## 交叉缺口和修复

- 两项原本各自有效：G01 在宿主读取候选时淘汰旧的语音代次；G04 用原生前台前后证明完成 Qt 读回。但异步读开始和读回间恰好有新语音、且还没来得及查询宿主状态时，直接合并会留下一个窗：旧 Qt 提交自身不检查语音代次。
- 每次**手动读取**在首个 Qt 见证之前记录 Host 已去重的语音 fence。发行票据前必须仍是该 fence；消费票据也重新核对。新语音使未完成票据和已有候选同时失效，不自动撤销仍活着的本窗发布 scope；该窗下次仍要明确点击并两次核验。失焦/关闭本窗会经现有 witness 撤销独占；其他窗得用全新的 scope、显式读取及再次核验。旧重复终态不会推进 G01 fence，旧对象/票据/scope 不能撤下 B。
- 保留网页逐事件 seenSeq 和 G09 的端到端规划废弃语义；只有内置订单来源可生成规划证据。Qt 候选与网页租期不能互相夺权，网页没有新增可请求原生读、改写原生候选或启动设备的端点。不发标题、原生句柄、文本、音频或坐标；无执行、授权、真实模型或持久化。语音版本只是边界，不是原生输入许可，不代表语义理解了哪个窗口。

## 验证及限制

```sh
python3 -B -m unittest desktop.smoke.test_qt_candidate_preview desktop.smoke.qt_source_test desktop.native.workflow_qt_foreground_test desktop.grounding.test_order_pet_preview desktop.grounding.test_plan_preview_fixture desktop.test_timeline desktop.voice.test_partials
node --test desktop/qa/check_order_pet_preview.cjs desktop/pet/tests/order-demo-feedback.cjs desktop/pet/tests/test_timeline_resize_decode.cjs
```

- Linux、CPython 3.12.16 / Node 24.24.0：Python 72 项中 60 通过、12 跳过（10 个真实 Qt WebEngine 可选验收、2 个固定音频模型样本）；Node 44/44。真实回环 HTTP、Host、VoiceController/VAD、G04 的 witness 调用和实际桌宠脚本运行。两个相同标题 **虚拟 Qt 对象**的预检/读回，PCM/解码、DOM 和轮询为替身。重复旧终态另由固定故障注入。没有 Windows 原生桌面、真人麦克风、浏览器真机或生产桌宠验收。
- 同一轮：A 已展示 → 第一份部分稿清候选，旧原生 scope 保留，且另一 Qt 来源和网页都不能抢占其空投影 → 仍活着的 A 发起手动新读取但把 DOM 返回扣住 → 「算了」抵达真实 VAD/Host 后释放旧 DOM，旧票据拒绝（中间没有 GET）→ 同一 A 必须再手动读取 → A 丧失焦点，B 新读后展示 → 重放旧 A callback、重复终态与旧 Stop 均不影响 B。Host 和桌宠均没有生成原生规划；零任务、回执、写入。现有网页规划分别跑过可用、双向 Esc 竞态、语音撤销和显式新 B。只移除原生提交的语音复查时，负对照在无 GET 的窗口接受旧票据，复验特意失败；此前看到单测报夹具缺失，补齐与远程 blob 相同的两份虚构 HTML 后全量通过。
- 已有 Qt 双窗命令仍是独立、默认关闭的工程入口，它不启动 HTTP 或实际麦克风；本回归在同一 Host 合成该路径。下一步是真实 Windows QA 实机对两扇同标题窗口与焦点轨迹验收，另行验证真实语音平台。不得用这份合成验证推断跨应用执行或替代原生窗口身份。
