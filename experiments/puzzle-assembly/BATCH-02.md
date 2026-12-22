# 融合线 · 第二批具体源码碎片（2026-12-23）

冻结主线基准：[59171e6](https://github.com/weiyu199173/KouWen/tree/59171e67ee520556d9580c814b2a7ec160fe3738)（1.5/P0-3 限定通过；当前 1.6/P0-4）。本页只负责收集和交接，**不改 CORE、TASKS、视觉设计和验收标准**。首批 [索引与目标缺口地图](README.md) 不被替代。

## 增量统计

- **86 条不同固定源码文件记录**：官方 DSH rc.4 32 条；外部 34 个仓库、54 条。
- 本轮具体文件对应 36 个既定小目标；第一批的 56 项地图仍是全景索引。这 86 条与首批 106 个官方包候选不是同一粒度，不等于新增 86 个可安装模块。
- 全部 86/86 路径重新读取成功，按仓库/固定提交/文件去重，编号逐一与原 56 项核对。许可为源码/根或包声明线索，实际拷贝、依赖、权重、资产与分发条款另审。
- 本轮未安装、复制、运行或集成上游代码，也未改动产品执行路径；标为“候选”“参考”“许可待审”均不等于验收。

完整结构化文件：[manifest-batch-02.json](manifest-batch-02.json)。

## 现在即可移交给 1.6 / P0-4

1. DSH 原生受管进程（D2-019、D2-020、D2-021、D2-022、D2-023、D2-026、D2-027）：区分直接进程退出、受管范围清空、设备资源已释放，关准入→收正在创建的子任务→再销毁。Windows Job 有 BREAKAWAY 路径；Linux scope 要真实观察，不降级为强保证。
2. 系统宿主见证（D2-019、D2-028、D2-031、D2-033、D2-040、D2-049）：进程句柄/父管道/代际、超时与心跳是不同证据；存活 PID 不能证明宿主可响应。无确认即禁新输入。
3. 原生输入资源（D2-036、D2-037、D2-038、D2-041、D2-042、D2-043、D2-047、D2-048）：仅本委托持有的键和鼠标才允许清理；取消业务动作而不阻断必要有界清理。强杀、锁退出或变更像素不能证明已经释放；GPL 仅行为对照。
4. 其他主线：声音播放代次和真实采样时间、窗口捕获撤权、目标遮挡、权限预设和 CAS 文件修改、原桌宠只按已核实结果投影、有来源的记忆与迁移、干净安装依赖清单、安全更新、独立状态机与视觉对比测试。

本轮独立合成实验已在 1.5 基准重现：宿主正常关闭阻断输入；原宿主死亡或挂起后旧 runner 却仍可能输入并报已核实。主线负责修复、验证并根据实际证据签核，融合线不以调研结果代替修复。

## 全部新增碎片

| 编号 | 固定源码 | 对应目标 | 可取的部分 / 边界 |
|---|---|---|---|
| D2-001 | [deepseek-harness/task-board.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/team/agent-team/src/task-board.ts) | 4.2、4.3、4.6 | 同一 Team Lead 日志、expectedRevision 比对、owner/lead 授权、pending claim CAS；团队 completed 是成员状态，不证明外部效果；不扩大模型对子任务权限 |
| D2-002 | [deepseek-harness/journal.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/team/agent-team/src/journal.ts) | 4.3、4.6 | 串行日志事务与任务投影；作用域、外部动作账本及父子停稳由宿主复核 |
| D2-003 | [deepseek-harness/projection.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/interaction/action-cards/src/projection.ts) | 1.7、2.2、4.7 | proposal/decision 结构分离，继承事件不生成新卡，子会话不发用户卡；保持原气泡设计，模型提议不是许可；明确授权后宿主执行 |
| D2-004 | [deepseek-harness/index.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/util/atomic-write/src/index.ts) | 1.6、7.5、7.6 | 独占临时文件、限制权限、原子替换、锁接管重读与 ESRCH 复核；不做 fsync，PID 非代际；不可作为用户效果账本或输入租约 |
| D2-005 | [deepseek-harness/index.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/credentials/authorization/src/index.ts) | 1.7、4.1、7.4 | 发起 surface 绑定交互、取消/错误分流、存储成功后才 authorized；不复制凭据、不将模型消息当签入或动作许可、不扩 UI |
| D2-006 | [deepseek-harness/index.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/fs/fs-observation-policy/src/index.ts) | 4.1、4.2 | 按实际 session owner 和 targetKey 记录存在/缺失，版本 CAS 写与编辑；未接插件时 provider 无条件 mutation；未见可 createIfAbsent 并非授权；恢复须重读 |
| D2-007 | [deepseek-harness/search.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/context/file-reference-local/src/search.ts) | 4.1、5.3 | 工作区搜索有界、目录符号链接不跟随、取消与结果排名；不可全机扫描或跨项目，索引路径/内容权限另审 |
| D2-008 | [deepseek-harness/index.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/util/output-retention/src/index.ts) | 3.4、4.1、5.3 | 保留 head/tail 字节窗口、注明省略数、UTF-8 及代理对不截坏；输出截断不是存储删除，不能藏掉未决或实际失败 |
| D2-009 | [deepseek-harness/index.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/interaction/permission-presets/src/index.ts) | 1.7、3.7、4.1 | 权限选择与沙盒/审批独立执行、custom/auto 与当前会话状态；不要照搬其放行配置；撤权、每动作范围和最终守卫仍由 host |
| D2-010 | [deepseek-harness/store.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/core/scope/src/store.ts) | 1.7、4.3、4.7 | 作用域继承、近层覆盖、销毁清除所有属注册贡献；注册可见性不是最终动作授权；MCP 新 scope 单独校验 |
| D2-011 | [deepseek-harness/domain.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/experimental/session-auto-resume/src/domain.ts) | 1.6、4.6 | 运行回合恢复标记、崩溃识别、恢复记录；仅参考；其自动续写普通会话不满足叩问安全要求，不挂载；真实动作不得自动续跑 |
| D2-012 | [deepseek-harness/migration.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/session/session-format-v3-to-v4/src/migration.ts) | 5.5、7.5、7.6 | 旧数据分代转换、引用重映射、拒绝不符源，保留原代；不迁移旧权限和已忘内容；不把会话迁移当设备效果恢复 |
| D2-013 | [deepseek-harness/projection.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/session/session-turn-outline/src/projection.ts) | 2.6、5.2、5.7 | 仅已结束回合显示答复摘要、按序列定位、排除注入上下文和工具结果；不是任务成功证明；原气泡只投影核实效果及未知 |
| D2-014 | [deepseek-harness/index.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/util/timeout/src/index.ts) | 1.6、3.8、4.6 | clampTimeout、deadline、idleWatchdog 区分超时及上游取消、有限流读取；signal 是请求不是停稳证明；还需进程树、原生按键与租约核验 |
| D2-015 | [deepseek-harness/quote-text.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/session/message-quotes/src/client/quote-text.ts) | 5.3、5.7 | 纯文本引用边界解析；引用可追踪不代表来源权威，保持原 UI，不复制 Web 组件 |
| D2-016 | [deepseek-harness/chain.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/session/session-format/src/chain.ts) | 7.5、7.6 | 迁移链必须唯一连续，拒绝重复/缺失版本；只转换 DSH session，不恢复 KouWen 权限或数据 |
| D2-017 | [deepseek-harness/normalize.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/test-support/session-snapshot/src/normalize.ts) | 1.8、7.7 | 固定合成日志归一化比对；归一化消除部分顺序和时间；原始顺序/效果另验 |
| D2-018 | [deepseek-harness/session-files.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/test-support/session-snapshot/src/session-files.ts) | 1.8、7.7 | 合成会话文件、版本与父子清单；不能替代真实验收或记录真实私人内容 |
| D2-019 | [deepseek-harness/managed-owner.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/subprocess/subprocess-local/src/managed-owner.ts#L6-L30) | 1.6 | signal、整范围 waitForExit 与直接进程 outcome 分开；观测失败不可报空或停稳 |
| D2-020 | [deepseek-harness/process.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/subprocess/win32-process/src/process.ts#L414-L517) | 1.6、7.2 | 挂起、加入 Job、恢复，回滚失败分支；L345 BREAKAWAY_OK 不能保证后代全归属 |
| D2-021 | [deepseek-harness/spawn-runner.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/subprocess/subprocess-local/src/spawn-runner.ts#L246-L293) | 1.6 | IPC 断开释放 Job、启动竞争前后重查是否停；通信活着不代表原宿主健康 |
| D2-022 | [deepseek-harness/windows-job.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/subprocess/subprocess-local/src/windows-job.ts#L162-L186) | 1.6 | runner 结束与范围为空两项证据拼合；基础设施失败，不当键鼠已释放 |
| D2-023 | [deepseek-harness/linux-scope.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/subprocess/subprocess-local/src/linux-scope.ts#L393-L536) | 1.6 | 瞬态用户 systemd scope 实际整范围检查；状态不可解释则失败，不降级为强保证 |
| D2-024 | [deepseek-harness/manager.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/subagent/subagent/src/manager.ts#L257-L286) | 1.6、4.3 | 先关闭整树准入，等待准备中的创建完成或回滚再销毁；单次 interrupt 不代表整树停止 |
| D2-025 | [deepseek-harness/archive-admission.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/subagent/subagent/src/archive-admission.ts) | 4.3、4.6 | 归档祖先阻断后续步骤、断回调；不当人机许可或持久效果仲裁 |
| D2-026 | [deepseek-harness/native-windows.spec.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/subprocess/subprocess-local/tests/native-windows.spec.ts#L155-L213) | 1.8 | 直接子退出，普通继承孙辈未停的独立反例；测试来源非 KouWen 已通过 |
| D2-027 | [deepseek-harness/native-containment.spec.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/subprocess/subprocess-local/tests/native-containment.spec.ts#L150-L196) | 1.8 | 自建子另建会话的独立用例；测试来源非 KouWen 已通过 |
| D2-028 | [cpython/spawn.py](https://github.com/python/cpython/blob/715add85b11b91022003c201dbc0f91b05de106d/Lib/multiprocessing/spawn.py#L98-L135) | 1.6 | 具体父句柄或 POSIX pipe sentinel；限 multiprocessing 孩子；EOF 不测挂死，不复制 stdlib |
| D2-029 | [filelock/_windows.py](https://github.com/tox-dev/filelock/blob/4e5a605b47f55961a300ce40893a63a351187f63/src/filelock/_native/_windows.py#L52-L109) | 1.6 | 非阻塞排它锁与成功释放；不静默退化软锁，锁不是授权 |
| D2-030 | [filelock/_unix.py](https://github.com/tox-dev/filelock/blob/4e5a605b47f55961a300ce40893a63a351187f63/src/filelock/_native/_unix.py) | 1.6 | Unix 排它锁机制对照；不等于输入锁或任务授权 |
| D2-031 | [filelock/_process.py](https://github.com/tox-dev/filelock/blob/4e5a605b47f55961a300ce40893a63a351187f63/src/filelock/_identity/_process.py#L25-L52) | 1.6 | 进程出生证据、无法证实时拒绝认定旧主消失；无稳定 token 不接管 |
| D2-032 | [libuv/process.c](https://github.com/libuv/libuv/blob/40cb258b5cdb14975cfb97b821213a7b05b6bf62/src/unix/process.c#L1287-L1307) | 1.6、1.8 | kqueue 子退一次性事件，注册前退出 ESRCH 经 waitpid 处理；不观测整个后代或挂死 |
| D2-033 | [go/pidfd_linux.go](https://github.com/golang/go/blob/282cd3283846a96e860bb55599e9c001bf81d226/src/os/pidfd_linux.go#L69-L140) | 1.6 | 按进程句柄等待/信号避免 PID 复用竞态；原生进程描述符等待/信号；Linux 一个进程，不加 Go 运行时；不导入 Go 运行时，不按 PID 盲杀 |
| D2-034 | [hcsshim/iocp.go](https://github.com/microsoft/hcsshim/blob/0004f18842477b9473514005ea727e3306746806/internal/jobobject/iocp.go#L81-L105) | 1.6、1.8 | 受管范围活跃进程归零通知；非全部设备状态，不装容器运行时 |
| D2-035 | [hcsshim/limits.go](https://github.com/microsoft/hcsshim/blob/0004f18842477b9473514005ea727e3306746806/internal/jobobject/limits.go#L67-L75) | 1.6、1.8 | 最后句柄关闭终止限制；不当键鼠释放 |
| D2-036 | [enigo/win_impl.rs](https://github.com/enigo-rs/enigo/blob/24beca2abfd89e2b2b291db90248e1a17e6f84c1/src/win/win_impl.rs#L627-L645) | 1.6、6.5 | 记录本实例按键/扫描码，正常析构释放；无强杀保证、未覆盖鼠标；许可按实际文件检查 |
| D2-037 | [enigo/macos_impl.rs](https://github.com/enigo-rs/enigo/blob/24beca2abfd89e2b2b291db90248e1a17e6f84c1/src/macos/macos_impl.rs#L1315-L1346) | 1.6、6.5 | 记录与释放本实例持有键；无强杀保证不全局释放 |
| D2-038 | [Sunshine/input.cpp](https://github.com/SunshineStream/Sunshine/blob/93cf1bca8637a174084aaa37c15d9f86b8722a66/src/input.cpp#L2355-L2391) | 1.6、6.5 | 按对应 owner 及实际映射清鼠标/按键/重复键；仅行为对照不复制 GPL，不做远端桌面或全局抬键 |
| D2-039 | [execnet/multi.py](https://github.com/pytest-dev/execnet/blob/0bdcb28c205ef8e67fb69670ff4033a0ab82f705/src/execnet/multi.py#L345-L392) | 1.6、1.8 | 优雅停/超时强停/有界等待，未收齐 false；不引远程执行框架，false 非已释放 |
| D2-040 | [go/exec_linux.go](https://github.com/golang/go/blob/282cd3283846a96e860bb55599e9c001bf81d226/src/syscall/exec_linux.go#L569-L586) | 1.6 | 父死信号注册后比对父标识补窗口竞态；信号对应创建线程，非跨平台整树/挂死保证 |
| D2-041 | [deepseek-harness/SharedJob.cs](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/computer-use/cua-windows/native/entry/SharedJob.cs) | 1.6、6.3 | Windows 最后一个持有句柄关闭时 OS 终止归属 Job；不能证明全后代、键鼠释放或其它宿主归属 |
| D2-042 | [deepseek-harness/SharedRuntime.cs](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/computer-use/cua-windows/native/entry/SharedRuntime.cs) | 1.6、6.3、6.5 | connector 与共享服务寿命分别判定，管道 EOF 丢弃旧选择；不杀其它宿主正在使用的共享服务 |
| D2-043 | [deepseek-harness/Runtime.swift](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/computer-use/cua-macos/native/Sources/CuaNative/Runtime.swift) | 1.6、6.4、6.5 | CancellationLatch、forCleanup 允许有界独立清理；强杀可截断清理，不虚报释放 |
| D2-044 | [dsh-voice/tts-queue.ts](https://github.com/haoku123/dsh-voice/blob/b153438a1238b3f81a95faccf4c0cfd981a04e2e/src/tts-queue.ts) | 1.7、3.3 | 会话 epoch 让已在路上旧 TTS 不播放；不整接 Edge TTS 自动提交、云外发、页面 stop |
| D2-045 | [dsh-voice/aec.ts](https://github.com/haoku123/dsh-voice/blob/b153438a1238b3f81a95faccf4c0cfd981a04e2e/src/aec.ts) | 3.3 | 播放参考 NLMS 固定延迟的对照；时钟和延迟盲点需另验 |
| D2-046 | [portaudio/portaudio.h](https://github.com/PortAudio/portaudio/blob/628552cae0e9fefc3d035cc86ad93fa7574928cf/include/portaudio.h) | 2.3、3.3、3.4 | ADC/DAC 首采样时间与流时钟；回调到达时间不当真实播放时间 |
| D2-047 | [deepseek-harness/DesktopExecutor.InputGap.cs](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/computer-use/cua-windows/native/entry/DesktopExecutor.InputGap.cs) | 1.6、6.5、6.6 | 等待人工核对释放 desktop slot，回复后重新准入；不能把回复继承为旧许可，宿主再验 |
| D2-048 | [deepseek-harness/PointerObstruction.swift](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/computer-use/cua-macos/native/Sources/CuaNative/PointerObstruction.swift) | 6.2、6.5、6.6 | 落点实际收件窗口，同进程其它窗可能遮挡；仅作本地安全见证，不向纯视觉模型传控件 |
| D2-049 | [swift-subprocess/Teardown.swift](https://github.com/swiftlang/swift-subprocess/blob/ce9539d90fc02d02964a3b6b063757b12e8b7c32/Sources/Subprocess/Teardown.swift) | 1.6 | 优雅退出有界时间、退出竞争、仅本归属进程组；硬杀不保证释放，不引入第二运行时 |
| D2-050 | [swift-subprocess/ProcessMonitoringTests.swift](https://github.com/swiftlang/swift-subprocess/blob/ce9539d90fc02d02964a3b6b063757b12e8b7c32/Tests/SubprocessTests/ProcessMonitoringTests.swift) | 1.6、1.8 | 退出监测故障测试对照；只用假设备和已归属子进程 |
| D2-051 | [libuv/process.c](https://github.com/libuv/libuv/blob/40cb258b5cdb14975cfb97b821213a7b05b6bf62/src/win/process.c) | 1.6 | 非 detached 子进程绑定 Job 失败、早退、句柄关闭路径；独立故障对照，不另装 supervisor |
| D2-052 | [webrtc/audio_processing.h](https://github.com/webrtc-mirror/webrtc/blob/3710345e71ad3a7c1f4ed4efef152fd4fc24869a/api/audio/audio_processing.h) | 3.3 | 扬声器反向参考、采集流、stream_delay_ms；作为单一 AEC 候选不串联，不默认引浏览器/网络 |
| D2-053 | [py-webrtcvad/webrtcvad.py](https://github.com/wiseman/py-webrtcvad/blob/e283ca41df3a84b0e87fb1f5cb9b21580a286b09/webrtcvad.py) | 3.2、3.3 | 帧长/采样率校验、人声标记；VAD 不是说话人认证或许可 |
| D2-054 | [whisper_streaming/whisper_online.py](https://github.com/ufal/whisper_streaming/blob/6da90b44b7e50d79695e68166d2a2c7609c75abb/whisper_online.py) | 3.2、3.5 | 连续转写稳定前缀和待修订尾部；不另引 ASR，不把稳定文本当授权 |
| D2-055 | [Windows-classic-samples/DuplicationManager.cpp](https://github.com/microsoft/Windows-classic-samples/blob/434f6002bdf9cf9829406c3ff2b33387982d6168/Samples/DXGIDesktopDuplication/cpp/DuplicationManager.cpp) | 3.4 | 变化/移动区域、鼠标位置、帧释放与等待超时；单窗授权不能悄悄改用整屏 |
| D2-056 | [ashpd/screencast.rs](https://github.com/bilelmoussaoui/ashpd/blob/0691f90d75c3718e61e3026e7815074e83508b86/client/src/desktop/screencast.rs) | 2.2、6.2 | 可选流位置/合成器尺寸；合成器坐标不等于像素，位置仅可能存在 |
| D2-057 | [ashpd/session.rs](https://github.com/bilelmoussaoui/ashpd/blob/0691f90d75c3718e61e3026e7815074e83508b86/client/src/desktop/session.rs) | 1.6、2.2、6.2 | receive_closed 系统撤权事件；撤权立即使授权和帧失效 |
| D2-058 | [scap/pixel_buffer.rs](https://github.com/CapSoftware/scap/blob/c03f15a4631f40cd8d2e36807befb83b314cfeb7/src/capturer/engine/mac/pixel_buffer.rs) | 2.3、3.4 | 帧生产断开/失败退出短等待，保留不同 Y/UV 行跨度；SystemTime 不当 P0 因果时钟 |
| D2-059 | [scap/video.rs](https://github.com/CapSoftware/scap/blob/c03f15a4631f40cd8d2e36807befb83b314cfeb7/src/frame/video.rs) | 2.3、3.4 | 帧尺度和格式；收到图片不等于确定目标归属 |
| D2-060 | [pixelmatch/index.js](https://github.com/mapbox/pixelmatch/blob/40558aa7a835ce822771b564c88b644b455627df/index.js) | 2.5、3.4、5.7、7.7 | 同身份同几何帧变化掩码挑选重看候选；同平台同素材确定帧的像素差与人工核对；动画变化不等于效果，无变化也可能有副作用；跨平台不混比，像素相同不等于交互成功 |
| D2-061 | [dsh-auto-memory/source-context.ts](https://github.com/AskTheWay/dsh-auto-memory/blob/5e2e39a891c513d8b9511438b6e854f805ec80b8/src/source-context.ts) | 5.2、5.3 | 来源上下文：跨工作区/找不到/歧义拒绝认领；只读宿主本项目证据，不接 cross-project |
| D2-062 | [dsh-auto-memory/memory-history.ts](https://github.com/AskTheWay/dsh-auto-memory/blob/5e2e39a891c513d8b9511438b6e854f805ec80b8/src/memory-history.ts) | 5.4、5.5 | 双向版本链、冲突和缺口；不保留第二权威，忘却须传播 |
| D2-063 | [dsh-auto-memory/procedure.ts](https://github.com/AskTheWay/dsh-auto-memory/blob/5e2e39a891c513d8b9511438b6e854f805ec80b8/src/procedure.ts) | 5.6 | 前提/步骤/验证/来源与特定版本复核；不把旧授权或固定操作脚本自动复放 |
| D2-064 | [dsh-prime-memory/retire-journal.ts](https://github.com/drscrewdriver/dsh-prime-memory/blob/85345f8ee53c17d9b4617fd52b806b73b1727783/src/store/retire-journal.ts) | 5.4、5.5、7.5 | 重建时应用已忘条目；墓碑不等于物理擦除，不永久留原始日志 |
| D2-065 | [dsh-prime-memory/evidence-source.ts](https://github.com/drscrewdriver/dsh-prime-memory/blob/85345f8ee53c17d9b4617fd52b806b73b1727783/src/store/evidence-source.ts) | 5.3、5.5 | 原始事件核来源；检索摘要非证据，不接外部库 |
| D2-066 | [dsh-pet-indesktop/agent_event_protocol.py](https://github.com/MerZlin/dsh-pet-indesktop/blob/34d810b1eadd98d00e7cb9b3b51428a45b5bf03e/pet/agent_event_protocol.py) | 5.7 | 统一限制事件长度与分类；不复制角色/UI，事件本身非授权 |
| D2-067 | [dsh-pet-indesktop/agent_event_normalizer.py](https://github.com/MerZlin/dsh-pet-indesktop/blob/34d810b1eadd98d00e7cb9b3b51428a45b5bf03e/pet/agent_event_normalizer.py) | 5.7 | tool/lifecycle/approval/error 归一；宿主核验效果才报告成功 |
| D2-068 | [dsh-pet/host-liveness.js](https://github.com/PC2005-cloud/dsh-pet/blob/41adc398ee51c7cd966e01f8d97a906c7a363199/dsh-pet/runtime/electron-helper/host-liveness.js) | 1.6、5.7 | 断管/消失的纯判定；PID 存在非代际或输入租约，不移植 Electron |
| D2-069 | [dsh-continual-harness/score.ts](https://github.com/jasen215/dsh-continual-harness/blob/a4f8ad6e7690deb46f48d53ac638eec0915e735e/src/score.ts) | 5.6、7.7 | 版本配对比较；失败/缺失配对单列，LLM 打分非 R7 |
| D2-070 | [dsh-continual-harness/rollback.ts](https://github.com/jasen215/dsh-continual-harness/blob/a4f8ad6e7690deb46f48d53ac638eec0915e735e/src/rollback.ts) | 7.6、7.7 | 变更逆序还原建议；不自动回滚外部效果 |
| D2-071 | [dsh-session-tree-extension/session-event-adapter.ts](https://github.com/robiteame/dsh-session-tree-extension/blob/84cab8d7cbb0cfd2a106c9ab5428259ca2773ca9/packages/extensions/pi-agent-session-tree/src/session-event-adapter.ts) | 1.7、5.2 | 真实/合成事件只读投影；不把 SDK session 当委托或权威账本 |
| D2-072 | [dsh-session-tree-extension/session-tree-marker.ts](https://github.com/robiteame/dsh-session-tree-extension/blob/84cab8d7cbb0cfd2a106c9ab5428259ca2773ca9/packages/extensions/pi-agent-session-tree/src/session-tree-marker.ts) | 1.7、5.2 | 识别旧光标恢复伪事件；不能复活旧权限、不允许整库只增不删 |
| D2-073 | [dsh-fish-memory/store-merge.mjs](https://github.com/Yuuyuko-uu/dsh-fish-memory/blob/04e8389f11ec605d63752f7193ca92f8297a2a1e/lib/store-merge.mjs) | 5.4、5.5 | 删除与迟到写竞态对照；仅概念/隔离，不复制 |
| D2-074 | [installer/sources.py](https://github.com/pypa/installer/blob/d8b9c446604811a3e3e3b2eec6d0223f51cd867a/src/installer/sources.py) | 7.1、7.2、7.3 | 离线 staging 前检查 wheel RECORD 路径、大小、摘要；RECORD 非签名，外部锁定摘要；不安装用户环境 |
| D2-075 | [installer/records.py](https://github.com/pypa/installer/blob/d8b9c446604811a3e3e3b2eec6d0223f51cd867a/src/installer/records.py) | 7.1、7.2、7.3 | RECORD 解析；文件许可和签名外部验证 |
| D2-076 | [delvewheel/_dll_utils.py](https://github.com/adang1345/delvewheel/blob/04d8541f6e656a8dfbfe6f4dedf29fdce904ef60/delvewheel/_dll_utils.py) | 7.1、7.2 | PE DLL/架构依赖检查；不自动重写或捆绑系统 DLL；动态依赖另核 |
| D2-077 | [delvewheel/_wheel_repair.py](https://github.com/adang1345/delvewheel/blob/04d8541f6e656a8dfbfe6f4dedf29fdce904ef60/delvewheel/_wheel_repair.py) | 7.1、7.2 | show 只读查看；禁自动 repair 生产包 |
| D2-078 | [delocate/libsana.py](https://github.com/matthew-brett/delocate/blob/9aeae5734ea038a0147c0f0d34b917db6fce2a53/delocate/libsana.py) | 7.1、7.3 | Mach-O 依赖树、动态路径；轮子非完整 app，单独许可和签名 |
| D2-079 | [delocate/delocating.py](https://github.com/matthew-brett/delocate/blob/9aeae5734ea038a0147c0f0d34b917db6fce2a53/delocate/delocating.py) | 7.1、7.3 | 构建环境路径处理；重写后必须重签，不适用原生权限签核 |
| D2-080 | [sqlite-utils/migrations.py](https://github.com/simonw/sqlite-utils/blob/ede1f8ff4d8b0c3de3559bebe92ee57c2d2bc564/sqlite_utils/migrations.py) | 5.5、7.5、7.6 | 虚构副本分析待执行迁移；不逆转外部副作用，不任意加载生产迁移 |
| D2-081 | [sqlite-utils/test_migrations_dry_run.py](https://github.com/simonw/sqlite-utils/blob/ede1f8ff4d8b0c3de3559bebe92ee57c2d2bc564/tests/test_migrations_dry_run.py) | 5.5、7.5、7.6 | 迁移演练和拒绝无事务步骤；独立数据恢复验证 |
| D2-082 | [Sparkle/SPUUpdater.h](https://github.com/sparkle-project/Sparkle/blob/ffb97ede285cc0da9d5faf9c0ae4b4cfee2fa959/Sparkle/SPUUpdater.h) | 7.3、7.6 | mac 显式检查更新/禁自动下载；不替代公证、备份迁移；同一发行权威 |
| D2-083 | [winsparkle/winsparkle.h](https://github.com/vslavik/winsparkle/blob/cdec04dea81d8595a19c441de41826ffdb4618ad/include/winsparkle.h) | 7.2、7.6 | Windows 更新验证和退出前回调；关闭自动查装，非 Authenticode 或用户许可 |
| D2-084 | [hypothesis/stateful.py](https://github.com/HypothesisWorks/hypothesis/blob/4003edf239e77e9fd5d179fa009e241992173613/hypothesis/src/hypothesis/stateful.py) | 1.6、1.7、1.8、5.5、7.7 | 生成/缩小停止失联重启和删除恢复交错序列；开发依赖，假时钟假设备，非 R7 证据 |
| D2-085 | [prov/records.py](https://github.com/trungdong/prov/blob/fedc6dc0797f21ce7b81523afa4e2babdccba15d/src/prov/model/records.py) | 5.2、5.3、5.4、5.5 | 来源边语义与可选脱敏导出；不另建权威图库，不自动导出来源原文 |
| D2-086 | [RapidFuzz/process_py.py](https://github.com/RapidFuzz/RapidFuzz/blob/41ff869f2ecc9c96b8d5e9234d85bd3046e4dce6/src/rapidfuzz/process_py.py) | 5.3、5.4 | 桶内近似重复候选排名；不自动合并否定、版本、数字、人名 |

## 重要限制

- 第一批 106 是官方包候选，第二批按具体文件，不把两轮记录加和当独立库数量或能力完成度。
- 本轮发现 DSH session-auto-resume（默认实验关闭）会要求继续旧回合；叩问只能借恢复标记、不能挂载自动续跑或恢复原许可。
- Windows Job 存在 breakaway、进程退出不证明整树为空或键鼠已释放；Linux pidfd 单进程，不证明挂起或用户操作安全；失联时阻止新效果而不是猜测成功。
- 旧授权在迟到回复、截图、音频以及子任务创建中不能复活；只许可归属清理。
- GPLv3、自定义鱼记忆许可仅行为/概念对照，不拷贝；其他许可证、运行时依赖、权重及资产逐项查验。
- 不等待大块拼好：主线按 TASKS 当前编号直接取用单片，只有通过接入、效果、安全与原验收才计进度。
- 两轮只读研究源均保存在此独立分支；下一会话锁最新 main，查 PROJECT-STATUS 的固定链接和本批 ID。
