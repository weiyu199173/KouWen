# Stage 9 恢复记录与合入依据

> 当前状态见 [主控复核与 Dot 真机工作单](DOT-DEVICE-PLAN.md)。bc8f141 已作为可选预览合入。下文独立分支状态按记录当时理解，冻结实证和正式签核不变。

**2026-12-29 本机更新（独立 Dot 候选，待主控复核）：** 已在用户目标机找到私有 Stage 9 成功归档并独立保全，原物保留，既有 SHA256SUMS 全部核对通过。该归档未公开、未经再次真实运行，不能用其替换最新 main；恢复材料审查与必要局部补全见 [本机准备记录](DOT-DEVICE-P0-20261229.md)。以下 12-28 公开仓库排查仍为当时历史证据。

**2026-12-28 结论：冻结版本的身份已核对，公开组件可复测，完整可运行版本尚未恢复。** 不用用户再次翻找对话。先按本文定位材料，再按[实施计划](UNIFIED-PLAN.md)推进。后续每次恢复或合入时更新查验范围与缺口。

## 从哪个提交继续

| 位置 | 可用于 | 不能据此断言 |
|---|---|---|
| [公开主线审计点 c81bff3](https://github.com/weiyu199173/KouWen/commit/c81bff33115b0b09de2c9238c081666705a2534d) | 对照正式入口、独立源码和构建记录 | 克隆后就是成功运行的 Host |
| [dev/computer-engine-rewrite-20261228 冻结点](https://github.com/weiyu199173/KouWen/commit/51dcdc26f455e160a7e41aabbdb93a444d1ad490) | 已是上述 main 的祖先。[R9 清单](../development/r9-20261228/CHANGELOG.md)记录 Linux 实际操作和回退哈希 | 重新合并该分支可找回缺失文件 |
| [历史组件 4d99086](https://github.com/weiyu199173/KouWen/commit/4d9908687ba3e68c437ade551340996d7ce92ce6) | 四个 Host 文件同名齐全，可对照旧调用关系 | 该提交已注明不可安装，四处补丁检查均失败 |
| [dev/unified-voice-optimization-20261228](https://github.com/weiyu199173/KouWen/tree/2adb62315ae8dabb88c34401858e7c317fde37c0/development/unified-voice-20261228) | Dot 第一批契约、测试、原方案 | 已保存 Dot 最后描述的第二批接线 |
| [codex/voice-source](https://github.com/weiyu199173/KouWen/tree/253734693d6b91a1b3d8a1eef6deb2d4e5eb164a/development/unified-voice-20261228/candidate) | 本次后续候选，含有序语段、单帧租约、C 首动作及连续两步离线实验 | 已接入正式 Host、真实模型、官方会话或完成速度验收 |

## 查找方法与反证

完整拉取历史后查了 460 个远端分支、0 个标签，6 个 PR head 均已在本地。审计时共 1,089 个可达提交。按内容计算 4,726 个不同 Git blob 的 SHA-256，未找到 R9 表中四件产物的原始字节，也未找到 checkpoint1 的四个既有 Host 文件的 before 或 after 版本。此结论限于可达 Git 内容，不排除其他私有备份、未提交文件或外部存储。

GitHub Releases 列表为空。Actions 列表返回 10 个制品，按名称和来源提交分为 Pages 2 个、旧工程构建 4 个、DSH 准备或外观构建 4 个。未见标明完整 Stage 9 的制品，未逐个解包。Windows、macOS、Linux 独立构建结果见[公开范围](../development/r9-20261228/PUBLICATION-AND-PLATFORM-STATUS.md)。[46 项依赖校验回执](../development/r9-20261228/offline-wheel-receipt.json)只能用于核对依赖。

用户提供的 KouWen-unified-voice-optimization-checkpoint1.zip 共 19 项。manifest 中 wheel、锁和 Linux 引擎的三项哈希与 R9 一致，六个候选源码的内容哈希均符合清单。另有应用差异补丁、测试、日志与许可。补丁依赖以下原文件，不能直接套用到公开 main。

- desktop/voice/ordinary_energy.py
- desktop/voice/continuous.py
- desktop/assistant/official_ordinary_voice.py
- desktop/qa/native_official_companion_text.py

### 复查与恢复步骤

1. 运行 `git fetch origin --tags`，若 `git rev-parse --is-shallow-repository` 为 true，先补全历史。比较 `git ls-remote --heads origin`、`git branch -r`、`git log --all -- <路径>`。用 `git rev-list --objects --all` 枚举对象，按类型筛 blob，比较 `git cat-file blob <OID> | sha256sum` 与清单。Git 对象 ID 和文件 SHA-256 用途不同。
2. 若新发现归档，先在隔离目录按 R9 核验集成 wheel、候选锁、Linux x64 原生引擎、DSH AppImage，再核对资源、许可及实际启动入口。四份底本匹配后用 `git apply --check` 检查私有补丁，在副本应用后核对五份 after 哈希。保留未动的回退副本。私有 Host、凭据、真实语音与截图不进公开 Git。
3. 缺失时优先对照公开实现和接口，记录每段真实调用、替换位置与缺口。新建的可运行基线须另外编号、独立验收，不能冒充冻结版。可并行做公共回归和不涉及私有文件的接口工作。
4. 历史 67 项集成、301 项原生回归与实机证据只归属冻结版。要宣称恢复，还需在对应环境复跑、核对原生输入和新画面读回，留存失败及回退方法。

### 已复跑的范围

在上述 codex 提交的 candidate 目录，使用 Freefall `9c899c04a16f013cac4e5ec325580dcf4c4253e4` 干净检出与依赖，执行下列命令。脚本使用仓库 prepare_engine 补丁，直接使用上游 StreamTiming 会缺 cut_reason。

```bash
UP=/absolute/freefall CHECKPOINT=/absolute/unpacked-checkpoint1 bash verify_offline.sh
```

本次复跑公开旧语音回归 41/41，独立候选 59/59。无 CHECKPOINT 时仅运行旧回归和 48 项公开候选。两套环境分开运行。直接覆盖旧模块仍有 3 项旧用例不兼容，涉及无序号原生回调、默认开麦与暂稿识别。新增测试覆盖新协议，未消除旧接口差异。不得相加后当作整机通过。
