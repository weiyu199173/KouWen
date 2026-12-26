# P7 联合准备：原启动拒因、提醒回执与 CORE 导航

独立基 `7f4bbfbaff5ff2937dfd960cd6c8849218f47958` / tree
`4cb98d1daf65ada268ebeccae4dd20f6e9cce5f8`，即此前联合
`f713c21bc6b3b8c43ebe0bda140221fb74bf90ce` 加原 README 顶部 CORE 链接。
再取两条已独审源：

- `049b35a57a8af6051b52a0f8774f373f102dbf28` / tree
  `66b4b7cdc80d19e916af9d142048999522e459c8`：原 P7 启动失败给
  固定中文拒因，不增加启动权限、不换配置、不降级沙箱；原旧 6
  静默拒绝与 2 个实际创建异常的同一测试在旧软件重现，修后
  独审 11/11（2.518s，0 skip）。
- `df099ec3942c2292df700bbfa8ec3464fe162f7f` / tree
  `c1ae0f24c8c14d5d0b358efaa34246abd0015f39`：原已有本机
  提醒关闭等待 Host 回执、在途互斥、未知不自动重发、旧 occurrence
  迟到不替换新卡；不是新的提醒调度或执行能力。

两源 11 个改动路径在此次联合全部 exact blob；各原 base 均与联合
基相同，原 pet.js 的历史、正式文本/语音、回执及 Three 既有 hunk
保留。既有 P7 bridge、默认 WebP/native、锁 SDK、CORE/TASKS/STATUS
不改；无其他候选、无安装、无真实权限增量。

## 实际联合回归（云、虚构 SQLite 与自有回环，模型/设备 0）

Python **7/7，5.251s**（原启动 8 子场景作为一个 test、锁 r180
资产、高档/原 HTTP gate、原历史/渲染联合、实际提醒 CAS、原并发
ack/snooze、旧记忆迟到拒）；Node **6/6，233ms**（新回执三项、原
真实官文本状态形态/未知 Stop/Scope 回执及 X 只撤视觉），全部零 skip。
原 README 顶部真实 CORE.md 链接存在、目标文件存在、偏移 526；
原 CI 串行断言通过 README 后仍在未改 TASKS.md（原第一处 CORE.md
偏移 2798）失败，未改原测试/任务文件，不宣称全绿。

此前 f713 面向 adc6 的完整现有 CI/本地离线回归保原证据；没有
为此重复大矩阵。旧失败不被新功能的定向绿抵消。仍待本人另行
明确允许后实际官设置/真窗口/点击、真实连续语音及视觉操作核验。
