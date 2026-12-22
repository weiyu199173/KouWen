# 第二次预拼交接：同库事务、遗忘与交付证据

**状态：仅独立实验分支** `assembly/memory-delivery-contract`。接在 [第一次预拼 d6337bc](https://github.com/weiyu199173/KouWen/commit/d6337bc2b7be0c5f73e9483a7cf667ea04ddec54) 后；同时将同一批实验文件覆盖到 [主线 6d421c2](https://github.com/weiyu199173/KouWen/commit/6d421c246c341f9dc9ce85ea16622c883e1b91d2) 的独立、仅合成档案副本复测，没有将实验或其他改动合并主线。主线限定的 1.6 已签，当前是 1.7。本实验为 5.2 / 5.4 / 5.5 / 5.7 和 7.1 / 7.5 / 7.6 准备材料，不改变 7×8 或 R7 验收。

## 结果与边界

1. **保存和更正用真 SQLite 事务，不再只模拟回调。** 在测试自己新建的临时 `Assistant` 档案内，使用同一连接、同一次 `BEGIN IMMEDIATE`。宿主单库中实验表只存一条来源键、版本、状态和用户补充，不重复保存实际回执、目标正文或全量历史。新端口没有文件选择器、路径参数、联网、输入或 SDK 入口。直接用 [delegation.current_in](../../../desktop/assistant/delegation.py)、[dsh_project.validate](../../../desktop/assistant/dsh_project.py)、[visual_effects.receipts](../../../desktop/assistant/visual_effects.py) 检查归属、修订及原始回执，再用原文案供第一次预拼的只读气泡投影。**已提交输入 ≠ 应用确实完成**。
2. **迟到不会覆盖新意图。** 读到同一版本的两个编辑，后来的一个不能覆盖先提交的结果；锁争用、回执改变、项目手写续办改变、改口、1.6 宿主生命周期失效都会拒绝修改。失败命令的占位行和半途写入分别由保存点和外层事务撤回。已保存历史项仍可由在同一档案/项目中明确选中它的用户忘记，即使原委托已失效；忘记不是另一个委托的执行授权。**实验没有接生产用户认证**，上层不得把 `selected_project`、旧模型回复或缓存当作用户同意。
3. **忘记能压过旧备份中的条目。** 合成用例实际用 SQLite 在线备份创建旧副本，再在当前权威库遗忘；从旧副本读出的旧行不得显示、导入或写回，源回执后来更新也不得复活旧行。遗忘只清实验记忆正文，不动防重投 hold。**这不是整档替换/全量备份导入器**；在新机器只剩旧备份、或者整份权威库也被旧内容替换时，目前没有可信删除水位，不能承诺恢复时不复活。删除远端副本、物理擦除及旧活跃上下文撤回均未实现。
4. **实验 schema v1→v2 只允许逐代升级。** 事务内迁移保留 `saved/forgotten` 及原版号，先准备列再切换实验元数据。切换前的故障不会留下半套列，即使调用者捕获异常再提交也仍是 v1；去掉故障后可重试。部分 schema、未知版本或降级都拒绝猜修。迁移不使用宿主 `PRAGMA user_version`，不改其他表；这不证明进程断电或真实用户升级已通过。
5. **Windows/macOS 清单先能暴露空白，再谈打包。** `release_inventory.json` 是逐文件填写的**空模板**，不是仓库或制品已有的 SBOM。代码/原角色素材、Python/Node/DSH、原生库、可选模型权重/投影、插件各自列来源与不可变版本、摘要、许可正文、声明及分发复查。宿主系统自带的库应列先决条件，不冒充已打包文件。`inventory_review.py` 比较外部独立枚举的 staged 路径与材料表，标出缺许可文件、漏件、重复、大小写或 Unicode 路径歧义、未复核权利等。两个空模板各有 10 类未填；即使虚构样例字段齐全，仍固定 `bytesVerified=false`、`releaseApproved=false`。没有进行真实打包、字节验证、签名或系统安装。

## 主线取用接口

| 位置 | 单一权威与接入约束 |
|---|---|
| `sqlite_port.HostTx` | 仅已认证的宿主用户命令，在宿主自己新开的私有档案事务中构造；不要接网络、模型工具或任意传入 DB 句柄。写前/提交前检查档案实例、当前项目与委托所有权和预览的证据。CAS 检查原键、版本、状态、补充；提交成功后才可回复用户。仍需生产 Host 序列化 UI 请求、临界区/veto 与事务提交协调、容量/保留策略及重启恢复。 |
| `cached_projection` | 每次向当前权威库重读；缓存只作可丢弃副本，不可当作权威。使用第一次预拼已经匹配的原有 `visual_progress` 只读槽，不覆盖进行中的确认/停止。没有运行生产 UI，也没有改变视觉。 |
| `migrate(db, target)` | 实验命名空间而非产品 schema；必须由调用方持有事务，拒绝未知/倒退。真实交付须保持新旧程序和数据格式兼容，更新失败不得以旧档覆盖新数据或撤销外部效果。 |
| `inventory_review.review` | 只核两组独立提供的元数据。真实发布须由构建系统枚举制品、实测摘要、人工逐文件/依赖复查许可证，Windows 和 macOS 分别签名、干净系统安装和验收；不得仅凭自报字段推荐发布。 |

### 参考依据（无新增依赖、无外部代码移植）

- 首批：本实验延用 [阶段一清单](https://github.com/weiyu199173/KouWen/blob/2c5cb9d8e7e2ac833f0aa27c55aacb7da5ed48d8/experiments/puzzle-assembly/manifest.json) 已锁回执与宿主权威边界。第二批的[退役账本](https://github.com/drscrewdriver/dsh-prime-memory/blob/85345f8ee53c17d9b4617fd52b806b73b1727783/src/store/retire-journal.ts)（MIT）和 [sqlite-utils 的副本迁移](https://github.com/simonw/sqlite-utils/blob/ede1f8ff4d8b0c3de3559bebe92ee57c2d2bc564/sqlite_utils/migrations.py)（Apache-2.0）用于选取“来源重建”和失败迁移反例，不复制其存储。
- [第三批 W16/W17 固定清单](https://github.com/weiyu199173/KouWen/blob/68b4a7c0e0022944a7e88415ed7fdee8fad68a0f/experiments/puzzle-assembly/manifest-wide-03.json)：[FSFE REUSE](https://github.com/FSFE/reuse-tool/blob/3dc7613625d82c67505bb846316808f84a84703e/src/reuse/report.py)（GPL-3.0-or-later）只借“逐文件列缺口”，不复制源码、不作为 MIT 运行依赖，也不把模板称作 REUSE 合规认证。[OSTree](https://github.com/ostreedev/ostree/blob/e98c62b35897510969b6d0317e4526a45807c91f/src/libostree/ostree-sysroot-deploy.c)（LGPL-2.0-or-later）只借“先准备新代、最后切换、失败仍用旧代”；没有系统引导、平台更新器或外部依赖。

## 复测与下一步

从项目根目录（仅新建并清理测试专用临时目录，勿传入真实档案）：

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s experiments/preassembly/memory_delivery -v
PYTHONDONTWRITEBYTECODE=1 python3 experiments/preassembly/memory_delivery/inventory_review.py
node --test --test-name-pattern='a saved or missing previous result|query presentation cannot replace' desktop/pet/tests/test_review_text_feedback.cjs
```

- 6d421c2 核对副本：Python 36/36（本批新增 19：10 个同库事务与归属、1 个真实 SQLite 旧备份、3 个迁移、5 个制品清点用例）；另 2 个原有 Node 伪 DOM 用例通过，不重复计入。隔离 Linux，Python 3.12、Node 24。
- 原分支的较早产品基线 59171e6：同一实验测试 35 过、1 个 1.6 专属所有者关闭用例明确跳过。若需要复现完整 36 个，把**本实验目录**叠到 6d421c2 的另一个干净临时副本再运行；不要改 main。
- 下一步由主线择时审查“用户确认来源 → 宿主选中真实私有档案 → 独占事务 → 独立效果读回”的边界；不能绕过 1.7 自行启用。生产认证、同路径文件替换/提交瞬间失联的原生压力测试、跨设备删除水位、崩溃断电、真实安装与签核均待做。可单独拿走开清单的问题表，不必把实验表/代码接入运行时。
- 回退只需在实验分支撤回本批提交；测试不会写用户档案。不存在“撤回代码即撤回已发出的外部操作”的保证。
