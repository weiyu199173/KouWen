# KouWen · 公开开发库迁移交接

- 日期：2026-12-22。唯一开发库：`weiyu199173/KouWen`，原 `weiyu199173/xukong-kouwen` 为只读存档。
- 原 main：`e90c7e03498f7c0e38b5c3c621a07ffbe65ffce9`，文件树 `28893a2c89c6cf49ef8fcef38a4d23e677278376`。
- 公开库基线提交：[19fcfb2e87ff1c73a2e93cd9bf17b41d92b1b9ce](https://github.com/weiyu199173/KouWen/commit/19fcfb2e87ff1c73a2e93cd9bf17b41d92b1b9ce)。704 个文件路径、内容哈希、文件模式及根树 SHA 与原快照完全一致。已删除 5 个废弃开发分支，main 文件树完整替代旧内容；未创建额外备份分支、标签或发布。原库历史未导入，目标原有 main 历史仍属于目标 Git 提交历史。
- 迁入前已对 681 个独立内容对象做常见凭据模式筛查，图像元数据无 EXIF/XMP 等文本标注；已识别命中是测试占位或第三方版权声明。不是绝对无秘密保证；不导入 Git 全历史和个人数据。
- 负责人授权本仓库全部原创源码、文档、角色素材、渲染器及动效以 [MIT](../LICENSE) 开源；保留 [第三方声明](THIRD-PARTY.md) 与各自许可，不替第三方重新授权。
- 本次仅更新公开开发入口、仓库链接和许可声明，不改变 CORE、架构、视觉素材、交互、验收标准及历史发布安全保护。原库固定历史提交与工作流链接保留原出处；后续开发从当前 KouWen main 起步。
- Freefall 对照版本 [67d3757](https://github.com/walidboulanouar/freefall/tree/67d375713405aab12cea4bc5eadab121d822af71)。优先借鉴原生平台采集与执行、流式去重、指示零输入、停止前反例及延迟测量；不引入另一个 Agent 运行时、场景专用脚本或将 AX 成果冒充纯视觉实测。尚未引入此版本代码。
- 当前实际阶段：V1–V5 的真实纵向闭环未验收。下一步按 [TASKS.md](../TASKS.md) 先解决 V1 同一次委托的身份与改口失效，再推进感知、DSH 接线、读回与记忆。分开报告模拟、真实服务、真实设备。未授权不发布。
- 验证环境：Dot 云端 Linux、Python 3.12.16、Node 24.24.0；从公开库 `git clone --depth 1 --branch main` 读回快照，`git rev-parse HEAD HEAD^{tree}` 与基线一致，`git ls-files` 为 704。
- 本次文档和入口修订后，`python3 -m unittest discover -s site -p 'test_*.py'` 12/12 通过；`python3 -m unittest desktop.test_host desktop.test_timeline desktop.voice.test_partials scripts.test_agent_task desktop.assistant.test_dsh desktop.test_visual_progress desktop.dsh_visual.test_loop` 共 94 项，86 通过、8 跳过（设备、SDK 或可选环境）。`git diff --check` 通过；CORE、ARCHITECTURE、角色文件、原生执行与工作流均未变。未运行真实模型、真人语音、原生桌面或打包发布。
- 回滚：只在 KouWen 回退本次后续提交，保留原始基线与第三方声明。原存档永远不写入。
