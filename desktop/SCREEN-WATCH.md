# 旗舰 Beta · 从可见播报到桌宠简报

本轮把本机调度、指定区域采样、像素变化检测、Tesseract、[观察账本](OBSERVATION-LEDGER.md)与桌宠查询连起来。适用于能持续显示下列固定格式的测试窗口。全程无需读取目标程序接口。该进程独立于浏览器时间轴和桌宠 Host，默认不启动。

此入口保留作固定格式监看与只读查询。桌宠不再将附近事件按预设流程录入 Mousepad。已有独立记录文件保留在原档案目录，清除观察账本不会清除这些文件。

## 试跑

在装有 Pillow 和 Tesseract（含 eng 数据）的图形桌面上，从仓库根目录运行。先在测试窗口显示以下虚构样例，时间改为任务开始后、当前时间之前的北京时间。第一行必须与 `--source` 完全一致。下面每行依次为数字编号、正整数修订、日期、时间、纬度、经度、震级、深度（公里）。最后四个数必须含小数点。每帧支持 1 至 32 行事件。

```text
QUAKE
12345 1 2026-01-01 14:32:17 31.2356 103.5621 3.2 12.0
```

将 `--box` 改为测试区域的左、上、右、下像素坐标。命令启动后立即开始采样。请选择只含播报的可见区域，避免遮挡。Pillow 在部分平台可能先在内存中截取整个屏幕再裁剪。只把裁剪后的图像通过本机管道交给 OCR。程序不保存截图或 OCR 原文。终端输出和本地档案含位置、编号、事件详情，请按敏感数据管理。

```sh
python3 -m desktop.screen_watch --preflight
PROFILE="$(mktemp -d)"
echo "$PROFILE"
python3 -m desktop.screen_watch --profile "$PROFILE" --project lab --run watch-1 \
  --source QUAKE --box 15 20 1265 155 --center 31.2 103.5 --radius 50 --hours 4 --interval 3 --worker-drain-evidence
```

首行给出两项任务编号。监看任务默认每 3 秒采样，可选 1 到 60 秒。每两小时输出一段 JSON，支持 1 小时试跑或 2 至 24 小时的偶数时长。观察截止后不再截图，调度器单独保留 60 秒处理末段简报。积压时只向下游交付最近到期段。同一轮合并的旧时段在时间预算内尝试补算到本地，不重放外部录入。未找到凭据的已到期时段按未知处理。用 Ctrl+C 结束整个进程，提前退出不会生成剩余定时输出。再次启动请使用新 run。

在另一终端用上面打印的路径作为 PROFILE。启动 `python3 -m desktop.host --profile "$PROFILE" --monitor-stop`，在桌宠输入「查看观察简报 lab watch-1 1」。也可直接读取：

```sh
python3 -m desktop.observation_ledger --profile "$PROFILE" --project lab report watch-1 1
python3 -m desktop.scheduler --db "$PROFILE/watch-watch-1.sqlite3" --project lab --run watch-1 snapshot
```

### 在 Linux 桌宠停止单项监看

先在桌宠输入「查看监看状态 lab watch-1 TASK_ID」，将 TASK_ID 替换为启动首行 monitor.taskId 的 32 位编号。启用 `--monitor-stop` 后，有效的活动或暂停任务显示「停止这项监看」。核对项目与任务后点击。操作凭据 45 秒内有效，页面或焦点变化可能使手势失效。结果不明时先重新查询，勿反复点击。

再次查询可区分调度器接收停止和原工作进程完成在途处理。后者需要启动时启用 `--worker-drain-evidence`。两者均不能证明进程已经退出或采屏设备已释放。监看停止后，独立简报计划仍可运行。用「查看观察续办 lab watch-1」核对分段生成情况。采样失败只保留次数及首末记录时点，缺少失败凭据不能证明没有漏采。

Linux 正式监看要求本地 X11、Pillow XCB、Tesseract 和私有档案。预检不抓屏，实际启动还会试抓一次，Wayland 暂不支持。本地测试窗口的隔离要求详见 [Linux 验收](https://github.com/weiyu199173/KouWen/blob/54e2aece3c264460c35c49fd105273a4bf97a04c/docs/LINUX-FIRST.md)。

独立控制沿用 [调度器命令](https://github.com/weiyu199173/KouWen/blob/54e2aece3c264460c35c49fd105273a4bf97a04c/docs/experiments/P12-P13-TASK-HANDOVER.md)。例如将下面 TASK_ID 替换为第一行 monitor.taskId，按 snapshot 的 taskRevision 填入版本。恢复用 resume，终止用 stop，每次新操作换新 operation_id。暂停监看时仍能出简报。暂停简报时仍会采样。普通停止按钮和关闭桌宠都不会终止独立进程。

```sh
echo '{"run_id":"watch-1","task_id":"TASK_ID","operation_id":"pause1","action":"pause","expected_revision":1}' |
  python3 -m desktop.scheduler --db "$PROFILE/watch-watch-1.sqlite3" --project lab --run watch-1 control
```

## 怎么判断结果

- `sources_visible` 表示画面符合预期格式。像素不变时复用上一帧的解析状态，恢复监看后重新识别。标题错误、行截断、时间或数值越界会使整帧不可用。即使格式正确，OCR 仍可能读错数字。
- 新增候选按编号和修订去重。附近事件的详情随 `nearbyCandidates` 立即输出。跨档修订后重新查询以最新账本为准。简报中的 `known` 与 `bands` 仅统计已识别且无冲突的候选。离散采样不能证明连续覆盖，故 `total` 为空。浏览器采样间隔和独立进程的时钟不可混用。
- 调度历史与账本分别存于两个 SQLite 文件。暂停或停止与落账串行校验。进程在调度完成后、账本提交前崩溃，可能留下可见性记录但没有事件。不能凭调度状态推断事件已入账。
- 没有后台遮挡窗口读取、任意版式识别、地震预警、自动外写、抄送、抢占键鼠或对局托管。下一步要验证来源滚动历史补查，再接目标记录窗口的输入和读回。

## 复验与反例

```sh
python3 -m unittest desktop.test_screen_watch
xvfb-run -a -s "-screen 0 1400x650x24" python3 -m desktop.qa.screen_watch_trial
```

图形试验另需 Tk、ImageTk、DejaVu Sans Mono 与隔离 X 显示。脚本将[旗舰样本](../docs/FLAGSHIP-SCENARIO.md)转成数字编号 12300 至 12309，显示在 Tk 窗口，再通过真实抓屏和 OCR 读取。使用加速时钟，未实跑四小时。E00 在启动时显示，E01 发生在左边界并保留到下一秒，E09 到期后不再抓取。两段分档分别为 [1, 2, 2, 1] 和 [0, 1, 1, 0]，附近为 E02、E07。E02 重播不重复入账，E03 修订后计入 4 级至不足 7 级档。

首次试验让 E00 和 E01 在同一秒依次独占画面，下一次采样前 E01 已消失，第一段仅识别 5 条。单元测试保留了采样间隔内没有第二次抓屏的断言。目标程序若只闪现一条消息且没有可补查历史，当前方案会漏报。
