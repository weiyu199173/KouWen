# Freefall 提取与 DSH 融合记录

## 边界与基线

- KouWen 基线：`8177682c1a06b52df408f05aa280922cfac941c1`，仅在公开 KouWen 开发。原 xukong-kouwen 只读。
- 上游固定版本：[Freefall 67d375713405aab12cea4bc5eadab121d822af71](https://github.com/walidboulanouar/freefall/tree/67d375713405aab12cea4bc5eadab121d822af71)，[原 MIT 声明](licenses/Freefall-MIT.txt)。
- 以 [CORE](../CORE.md) 与 [任务](../TASKS.md) 为准，提取通用组件而非整套 Brain/界面。DSH 是唯一主智能体，不让第二运行时或已知应用脚本代替模型判断。不扩大权限；不改桌宠视觉；纯视觉与混合工具分开验收。

## 第 1 个接点：V1 请求、回执与档案隔离

| 原问题 | 复用或改编 | 产品接入 |
| --- | --- | --- |
| 同一私有请求编号可再次进入 DSH；畸形 envelope 也可能调用模型 | Freefall [SeenCommands](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/app/Sources/FreefallCore/SeenCommands.swift) 同会话去重；改为固定 4096 上限、满即退役而不遗忘旧编号，不把编号当授权 | `packages/xk-agent/pet.ts`，文字和视觉真实 stdin 入口在 SDK 调用前拒绝重复/非法请求。Python `desktop/assistant/dsh.py` 还拒绝重复 JSON 字段以及额外字段的建议回执 |
| 同路径新档案碰巧使用相同编号，旧桌宠可能误停新任务；恢复旧备份会再现相同 nonce | 参考 Freefall [ProcessIdentity](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/app/Sources/FreefallClient/ProcessIdentity%2BDarwin.swift) 的归属绑定与用时复核；复用本项目 Assistant 文件实例身份及私有 nonce | `desktop/assistant/visual_progress.py`：绑定实际打开的档案，在写连接前、事务内及提交前复核，变更则回滚；迟到进度及恢复副本不沿用旧运行。停令零等待，结果未知仍需复核 |

- 对应 CORE R1/R2、TASKS V1 的组件缺口；已增加真正 Host/stdio/Node、SQLite 隔离测试，旧代码的重复请求、异常字段、跨档案/备份恢复等反例先失败，修复后通过。
- Root 云端 Linux / Python 3.12.16 / Node 24.24.0 复测：`python3 -m unittest desktop.assistant.test_dsh_feedback desktop.test_visual_progress desktop.assistant.test_dsh desktop.dsh_visual.test_loop` 共 57 项，56 通过、1 跳过（隔离 X11）。锁定依赖按 `npm ci --ignore-scripts --no-fund --no-audit --cache /tmp/kouwen-npm-cache-8177682` 安装；`npm test` 8/8（含 TypeScript 检查与真实 DSH SDK + 本地回环模拟服务）。模拟服务不是云端模型。初次默认 npm 缓存目录不可写导致安装不完整，切换可写缓存后完整通过，未改锁文件。
- 边界：去重只覆盖同一个本机 worker 的完整请求，不等于跨重启 actionId 幂等；未调用真实服务或真实用户设备。档案身份遵循已有文件标识，未声称检测同一文件的原地内容回滚或极端 ABA 竞态。停止请求不能撤销已发送的输入。语音草稿仍必须手动确认后发送。

## 下一接点

- V2/V4：独立核实动作后的捕获时序，迟到帧不得计作结果、不得进入下一轮。
- R3：对照 Freefall 原生滚轮通道与本项目动作协议的能力差异（先限定监督入口、合成测试）。
- V1 尚须由宿主统一语音、文字、视觉的长期 taskId/修订、限制与原话；接着按 V2–V5 贯通 DSH 真实任务。不得用若干组件测试宣称旗舰完成或双鼠标通过。
- 回滚：只回退 KouWen 此接点的提交，不触碰原始库或用户档案；软件回退不能撤销外部已发生的副作用。
