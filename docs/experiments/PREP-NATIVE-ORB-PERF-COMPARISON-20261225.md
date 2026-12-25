# Linux 单渲染实际对照准备：原降载 2D / Three.js WebGL2

用户明确要求尝试轻量 Three.js。此独立小片不改生产渲染/native 几何/语音/DSH。基准为正式官方 DSH 保持已打开且闲置的同一主机环境，不读取官账号/历史/密钥，不用 GPU 风扇单独推断 CPU/GPU 归属。原16ms虚拟时钟测试17/63次只说明调度，并非任何实机FPS。

## 如何真正测量（待 C 的只读候选及本人机明确许可）

同一候选代码、同一原 GTK/WebKit（透明 ARGB、native hit shape 保持）、显示器/亮度/电源模式/原外观，其他任务尽量停稳。官 DSH 单独开启且没有正在运行的模型任务、不重新登录。先确认没有之前实验的小球；逐条运行，不同时开启两个 renderer。独立测试启动器必须是 C 的真实只读 native desktop.qa.native_three_orb_preview，不是网页/Chromium 替代，不读取真实 profile、不提交命令（POST 仅固定指标，业务一律拒）。

从合入两件独立 QA 代码的同一个精确候选 checkout，主控按顺序执行：

    python3 -B -m desktop.qa.native_orb_perf_measure --variant baseline --warmup 60 --seconds 60
    python3 -B -m desktop.qa.native_orb_perf_measure --variant canvas2d --warmup 60 --seconds 60
    python3 -B -m desktop.qa.native_orb_perf_measure --variant three --three-archive <已经审定并下载的官方锁版公开tgz> --warmup 60 --seconds 60

显式新建的 QA 子进程继承必要本机显示/桌面会话连接变量，临时 HOME/XDG 数据目录、固定启动模块和其参数、无真实 Key/provider 配置、无输入重放；不安装第三方、不要 sudo。父 observer 不在任何官进程中注入、不读其他窗口、进程环境或命令行、不扫描全机 /proc；其数据仅为新 own Popen private session 的 descendant identity + CPU/RSS/PSS 内核计数，并仅读 DRM device 下已有 hwmon GPU temperature/fan 数值（无则 null；不是整机 CPU fan，不以新装工具补齐）。这不是 OS sandbox。此前用户机只读检查有 Mesa/Intel HD 6000 direct GLX accelerated，并不能证明 WebKit WebGL2 renderer 真走硬件；后者必须由本次真实 context 的候选固定分类证明。

- 同一60s预热/60s稳态：旧球可能在43s后进入原休眠，因此该组含休眠表现；要比较常态 calm idle，另运行相同5s预热/20s采样（不得为测试强制状态、禁用待机优化，分组不要混均值）。
- 本人可另行自然拖动/展开/收起（不输入任务、不点麦），相同前提下两原生版各一轮。不要自动鼠标输入，不以非等价活动比较功耗；另将本人肉眼流畅度、透明区、球居中/边缘拖动、按钮命中记录为定性结果。若用户机极小屏/实际透明几何门未过，停止该轮，不放宽。
- 子进程只在同一真实 WebKit 视图采两次内容无关聚合指标：{"kind":"orb_metrics","stage":"baseline"|"final","schema":1,"status":"ready","renderer":"canvas2d"|"hardware"|"software"|"unknown","webgl2":boolean,"draws":int,"callbacks":int,"elapsedMs":int}。C 的 QA 明确只在本地预览加载指标，不能实物未启时假造；父进程靠指标到达作为 CPU 采样边界，夹具需 flush，最终正常退出。偏差超过2s/缺失/类型错/旧重复/renderer mismatch/下界不单调/异常清退皆报告 unknown；不以 Three 软件 fallback 冒硬件。
- drawsPerSecond 是原 Canvas2D 完整绘制/Three 实际 render 成功计数每秒，callbacks 单列；不是显示器实际呈现 FPS（presentationFPS:null），不读取屏幕/截图/合成器全局用户内容。真正硬件/软件未知即 unknown。仅可通过真实新窗口观测或本机可用呈现调试工具另外验收，后者本轮不启。
- CPU 是 owned subtree 每个可证相同 (pid,starttime) 的 utime+stime 增量 / elapsed，100%表示占一个逻辑核；不按核心数掩盖采样。只逐 own parent 各线程的 Linux children 表枚举、核 PPID/UID/private session/starttime；不纳入其它普遍名为 WebKit 的进程。生灭/权限缺口不能当零，ownCpuOneCorePctLowerBound 只计可测增量，ownObservedStableCpuOneCorePct 仅相邻采样观察到稳定树；即使稳定观察亦不保证短命进程全计入。不存在 per-thread children 的系统则实际树覆盖 unknown，不全机扫描或升权；仅保已观察数下界。
- RSS 仅所有有归属读取的进程页计数相加（共享重复，不是物理独占），用 median/peak；PSS 仅进程自身 smaps_rollup 的 Pss 数值全部可读才算。官空闲基线的 ownPet:null 是没有新宠物进程，不是官 CPU=0；官独立开着产生背景 GPU 温度。GPU 是开头/结尾所有可读 DRM GPU hwmon 通道 min/max 与通道计数，非该进程归属，温度/风扇随系统、热惯性、频率和环境而变，若无通道只记 null。若要比较热/风扇，等待相同温度回稳，必要时反序复测；不能凭单轮升降断言节能。
- observedDescendantsRetired 只代表已观察过的身份，不声称不存在所有逃逸进程；正常子进程退出/观测身份退役且实际只有一个窗口才进入下一轮，unknown则停止，主控据实际自行观察安全清理；不按名称杀其他 WebKit/官进程。父 wrapper 最多在自己直接创建的 Popen 未正常退出时直接请求该子进程退出，不发业务 Stop、不触其他进程。

## 软件证据（未实际开启任何窗口）

新 Python QA desktop.qa.native_orb_perf_measure 和 desktop.qa.test_native_orb_perf_measure。隔离云：

    PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.qa.test_native_orb_perf_measure -v

实跑6/6，1.104s。首轮5中4过1红：实际 cloud 内核/容器没有 /proc/<owned child>/task/<tid>/children 文件，直接读取失败导致连 root 丢失；修后保可证 root 计数、覆盖 unknown，不读取通用 process table。实际两短命合成 Python 进程测试只核该环境保守失败和非自己 private session 拒，未声称实核完整树。另专属虚构proc树确定验证相同父/session/starttime、PID世代改变及外来拒、PSS汇总和CPU下界；数值解析、GPU缺失、固定帧指标格式与monotonic验证。未运行 native_three_orb_preview，C 正独立实施；其最终实际输出/原GTK安装条件须先对准上述固定合同。没有启动真实DSH/麦/屏/输入、没有真API、没有GPU渲染/温度实测，未改主线。此代码不能替代本人真正对照体验。
