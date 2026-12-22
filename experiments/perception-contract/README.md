# B2/B3 预拼接：说话当时看到了什么，打断后哪段不能再响

基线 [59171e6](https://github.com/weiyu199173/KouWen/commit/59171e67ee520556d9580c814b2a7ec160fe3738)。服务 TASKS **2.3、3.3、3.4**，给 6.2/6.5/6.6 留本机观察接缝。主线实际断点仍是 **1.6**。这不是 P0-4 实现、运行时权限、第三方安装或任何阶段通过。

## 能直接试什么

一段话可能指的是两秒前的位置，而不是发送完才截的图。实验保留有限数量的**元数据**，同时返回说话区间里出现的候选帧/指针样本，以及区间结束后独立取得的新帧。找不到某一边就返回未知，不用到达先后猜。用户插话后，旧的一段播报即使迟到也不应再播；这与是否改了任务、是否停了真实设备是三件事。

```sh
python3 -B -m unittest discover -s experiments/perception-contract -v
```

无需依赖安装。13 项合成测试，已在云端隔离 Python 解释器将相同两个源码文件载入内存执行，13/13 通过。验证的是时间、隔离和失效逻辑，不是真人说话、捕屏、播放、鼠标或时延表现。两个 .py 文件只用 Python 标准库。本目录不应从正式模块、配置、启动脚本或 CI 真设备任务引用。

## 主线接入契约（未来；尚未接线）

| 来自现有代码 | 给实验模块的输入 / 输出 | 主线仍须负责 |
|---|---|---|
| `desktop/assistant/delegation.py::Delegation` 与宿主的当前归属检查 | 每个**已验证**的档案实例、项目、委托单独创建 `Perception(revision, surface, start)`（关键字参数）；当前采集/播报各有不可串用的本机代际。合法修订后 `revise(old_capture_epoch, revision=old+1, surface=…, now=…)` 同时换代。 | 实验不读取或核准任务身份。切换委托/档案/项目、设备重连、撤权或控制环失联：关闭旧对象；仅在重新取得宿主许可后新建。模型、插件、定时回调不能调用换代来自行获准。 |
| `desktop/voice/mic.py::TimedFrame/TimedScope`、`desktop/timeline.py::Timeline` | **先在适配器**用原设备/采集代际将 ADC/DAC/截图时刻映射到宿主同一单调域，才交 `Mark("host-monotonic", ns)`。没有可靠换算即未知。`observe(epoch, surface, kind, ref, observed, now)`（后五项关键字）：只收整数不透明引用；同种观察的引用和源时间递增。 | 不是拿设备秒数乘十亿改名。校准间隔、误差边界、漂移、流重启仍待工程实证；不要把诊断 Event 的 receivedUs、无源时戳时的回填、或 PCM/截图塞进来。指针引用只有宿主可解引用，实验不保存轨迹内容。 |
| `desktop/dsh_visual/native.py::Surface.witness/ForegroundScreen`，`desktop/control/readback.py` | 仅在窗口、所属进程及代际、显示目标、逻辑/像素尺寸均可见证时形成实验 `Surface`。当前来源报告目标改变或见证缺失时 `observe` 将观察对象永久关闭。 | 实验比老路径更严；仅有 X11 焦点、进程代际缺失、被遮挡或映射不明时不能谎报。传入虚构代际来接通是错误做法。两次相同见证也不能排除期间换窗又切回。真正动作后读回继续走原生独立核实，不复用旧观察。 |
| 正式控制器的语音区间/输出汇集处 | `select(epoch, speech_start, speech_end, now)`（时间为关键字）→ `SpeechView` 或 `None`；结果使用前 `still_current(epoch,view,now=…)` 再验。播放开始合成时保留 `playback_epoch`；已判定插话后 `interrupt_playback(old)` 作废旧代。交付音频给播放器前 `playback_current(old)` 为假即丢。 | 调用必须在**同一宿主串行事件循环**。检查与提交之间不能再异步等待，须重新核授权；本检查不是输入租约。真实 sink 要另做停播、已下发缓冲清空及硬件确认；旧语音可能已经被听到，不能假称追回。插话不是改口确认，改口不是撤销已发外部副作用。 |

`SpeechView` 用本机对象身份隔离，非可序列化授权。采样 TTL、最多 256 项（默认 32）只是实验上限；同一时刻的不同来源按类别稳定展示，不推断因果。超出期限、区间可能被驱逐、只有旧画面、不同钟域或单流乱序一律不拼。返回的是**保留下来的观察**，不是发言区间逐样本无缺的数据；不能从不存在的事件反推用户没移动。画面变化也不等于任务成功。

## 6.x 暂时只交接静态接口

未来输入请求至少要经过：**当前宿主委托/授权 + 独占租约** → 分清只指示（零输入）/获准后台/明确前台 → 在同一桌面重新核见证、遮挡和真人是否正用输入 → 不满足就退出，等待后重新检查 → 新帧 + 人与助手两份独立结果。没有兼容后端就报告不支持；不能偷偷置前、查 AX/UIA 混充纯视觉或新开隐藏桌面。实验没有 dispatch、设备、播放、模型或授权 API。

## 来源、缺口与交班

两份 Python 文件为本仓原创契约及测试，**没有复制第三方实现、权重或素材**。设计对照：[DSH 社区按代取消旧播报](https://github.com/haoku123/dsh-voice/blob/b153438a1238b3f81a95faccf4c0cfd981a04e2e/src/tts-queue.ts)（MIT）、[PortAudio 源/播时刻](https://github.com/PortAudio/portaudio/blob/628552cae0e9fefc3d035cc86ad93fa7574928cf/include/portaudio.h)（MIT 条款）、[官方 DSH 等待后重新准入](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/computer-use/cua-windows/native/entry/DesktopExecutor.InputGap.cs)（MIT）。不安装它们，不接第三方默认服务，不改现有小黑洞 UI 或 DSH 核心。

合成覆盖：跨流按观测时间排序、区间/新帧缺一、结束边界误认当前帧、无证时钟/未来/超时、跨任务回调、修订与插话、换窗换 PID 或缩放、历史溢出、重复/倒序、最终使用前再验、重复关闭、错误容量/绑定。**未测**：真实设备时钟对齐、回声/误打断、已排队硬件音频的释放、真实屏幕与鼠标、跨进程停令、应用效果、三平台 R7。

下一步：P0-4 和原联合准入完成后，由主线选择是否写一个单方向、无设备的宿主观察适配器，先验证校准/时钟误差、事件所有权、同一委托改口时两路换代与已返回引用作废，再谈部署。回退：只 revert 本实验提交，无正式代码/配置/数据迁移需要恢复。
