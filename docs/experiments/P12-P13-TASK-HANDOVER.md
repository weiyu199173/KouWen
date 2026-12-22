# 本机多任务调度与单项控制

基线 `8f127e2bd648860cd26195b929c06493214008ea`。本模块提供真实本机 SQLite 调度与手动控制入口，不修改现有 Host、桌宠或紧急停止。只能排程读到的来源状态和本机可见性简报，不启动捕获、更不操作目标程序。

## 用户现在能核实什么

在专用项目数据库里创建两个独立任务。查看任务 ID 和控制版本，手动暂停、恢复或停止其中一个；另一项按自己的截止时间推进。每条控制用固定 `projectId/runId/taskId/operationId` 和预期控制版本关联。同一操作的迟到回包表示历史事实，不代表当前状态。丢回包可只读检查同一操作，不另建控制、不猜任务结果。没有回执说明未知；已记录为拒绝和已应用严格分开。控制响应只说明 SQLite 调度状态，不替设备、应用、模型或外部执行出具回执。任何响应的 `authority` 都为 `none`。

一次调用至多处理两类任务各自的预算，以最早到期为先，同点依优先级；积压不补造旧批次，明确记录跳过次数。暂停/结束不影响别的任务。恢复后只接受本轮新观察；重启持久计划和历史，不能重新打开设备或沿用任何旧权限。输入仅接收指定 `projectId/runId` 的来源编号、来源类型、同秒观察时刻和证据编号，不读屏、不读目标应用、不联网。缺失、不可见、可见与混合覆盖分开，不能把没观察到说成零事件。允许人工和替身上游提供仅元数据的检查结果；命令行不能证明这些元数据来自哪个真实画面。测试全部用 synthetic。

## 可复验入口

以下示例时间为可重复的本机测试时钟，SQLite 必须是专用文件。生产或桌宠接入前不可把任意输入变成后台权限。

```sh
# 每条命令的 --db 和 --project 必须一致。--run 预先指定、只允许与该库绑定的同一个值。
DB="$(mktemp -d)/scheduler.sqlite"
printf '%s\n' '{"kind":"monitor","sources":["feed"],"period":5,"expires":500}' |
  python3 -B -m desktop.scheduler --db "$DB" --project fixture --run local-qa --now 100 create
printf '%s\n' '{"kind":"summary","sources":["feed"],"period":10,"expires":500}' |
  python3 -B -m desktop.scheduler --db "$DB" --project fixture --run local-qa --now 100 create
printf '%s\n' '{"run_id":"local-qa","observations":[{"projectId":"fixture","runId":"local-qa","sourceId":"feed","sourceKind":"synthetic","observedAt":110,"evidenceId":"sample-110","state":"visible"}]}' |
  python3 -B -m desktop.scheduler --db "$DB" --project fixture --now 110 tick
```

在 `control` 的 JSON 输入选择 `run_id`、`task_id`、`operation_id`、`expected_revision` 和 `action`（`pause`、`resume`、`stop`）。`receipt` 只传同一运行、任务和操作 ID，不会再执行控制。`snapshot`、`history` 查本机记录；`identity` 显示数据库绑定。落下的旧时段不会被补写成已完成。

## 验证、风险与接入

`python3 -B -m unittest -v desktop.scheduler.test_scheduler desktop.scheduler.test_rebind_identity`：18 项通过。真实 CLI 独立进程使用同一项目档案和运行编号，验证回包丢失、单项暂停且另一任务继续、重启查询、恢复时旧证据拒绝、旧回执不冒充当前结果、最终停止。改用其他项目或同项目另一运行编号时，查询和控制均拒绝，数据库不变。SQLite 同槽 24 路并发只生成一条投影，18 路重复控制只改变一次版本。实验使用合成可见性元数据，不运行原生桌面动作。

已有进程每次重新打开数据库，都在同一事务内重新核对数据库种类、项目编号和运行编号；相同路径上的不同项目或运行备份不可继续读写，文件消失时也不会自动创建空文件。数据库应始终放在用户私有目录。相同项目及运行编号的较旧备份回滚不能由此判出；恢复可信度不明时应停止使用旧工作区，按已知来源重新建立，不沿用历史状态或权限。

本实现最多 128 项本地计划，每项最近 64 次投影，控制收据不回收，达到 2048 项后不再接受普通控制；仍允许每项最后一次有效停止，最多额外 128 个回执。时钟粒度一秒，故恢复当秒的帧一律拒绝；没有守护进程或后台设备权限。单 SQLite 写锁争用可能导致某次控制回执未知，应按原 ID 核实而非改 ID 重发。本机 CLI 不替代桌宠和真实并发前台验收。`lastResult` 只是历史快照，不参与下一轮判断；新调用没有合格的新样本时输出未知。接入端必须保留真实采样时间，不能为缓存补写当前时间来冒充新样本；该 CLI 不证明上游元数据真实、也不会自行恢复权限。

接入保持现有全局紧急停止与授权原状。由有权限的预览转换层生成明确标注来源的 `projectId/runId/sourceId/sourceKind`；独立观测账本的 `eventId/revision` 不等于本地 `taskRevision`，区间、覆盖范围、证据引用才是链接。不把读取覆盖、调度完成、请求受理或扫描到元数据计为记录已写；需要原生动作的方案另行设计独立输入仲裁和新画面核验。
