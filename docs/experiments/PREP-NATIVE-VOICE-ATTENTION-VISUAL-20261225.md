# 原小球待命、聆听与转写可读性 · 2026-12-25

## 真实用户反馈与边界

02:19 本人看到原生浮球待命与聆听动画近乎相同，仅小字幕变化，难以辨认；希望实际唤醒后短回应。02:21 补充当前语音转写泡及字体可更大。02:25 明确实际操控未结束时不能因语音停顿回待命。按 CORE 保留同一角色、当前原始 19 层黑金 WebP、原桌面输入区和任务简报共同上升/固定三泡规则。声音不在本片：公开项目无已授权可播放短回应素材、生产 TTS 或 AEC，旧隐藏 speech-reply/装饰 pose 不是音频播放证明；原连续声学 on_wake 事件也不是自声隔离。只给真实已就绪注意力状态一处文字短回应，不合成或播放任何声音。

基线 `5f7c9c701a3ad9bf928ee45d41cfd2bcd1f58721` / tree `9cc51ee704e3cf51482e7fd7331906fee666553b`。初读此前真实主线的相同 UI blob：Host 在未接单时自然语音/本地识别待命和聆听的顶层 task phase 均为 idle，pet.js 只投影小字；black-hole.js 与 layered-orb.js 按原 task pose 渲染。不是把 task phase 改成 speaking/listening，不能以动画当真实接管。

## 这次窄改

- pet.js 从实际同一连续 Host 的 voice view（available/active/captureRevision/stage）及 continuousVoice（exact 本地识别或原生 DSH 聊天 receiver、ordered_pcm、无控制授权、真实 requested/sourceOpened/listening、未过期、明确 awake/status）互证。实际 diagnostic 有效音帧及静音门已过才进入 awake 聆听；缺失、矛盾、准备、关闭未知、失联、用户本页关麦及旧轮回执不亮。此数据仅是视觉事实，不是授权、屏幕状态或安全凭证。原真实作用/停止资料与 thinking/acting/approval/error/paused/stop 状态优先；正常侦听不能点亮 V5 屏缘。
- 独立 data-voice-attention 仅在变化时更新，原 task phase 不变。原参考层仍使用同一 19 层素材、原 ring 采样、原身体和动画。待命金环低亮约 5.4 秒呼吸；醒后实际可继续自然说话时，原金环约 1.9 秒平滑宽度/亮度变化、无频闪；减动效固定不同环厚/明暗，禁强色/positioned 时保原路径，拖拽沿原几何。原 WebGL fallback 维持现角色，原紧凑标签约 13px（矮窗 11px），真实 listening chip 可显示「我在·正在聆听」，任务进行中原反馈优先。不新增任务泡、不添加定时模拟或麦克风信号强度声称。
- 仅同一当前真实声源转写所用原 voice-card：16px 本地状态文字/正文（矮窗 14px）、最大宽324px、非交互、长文本按 5/3 行限制；已有任务泡同时可见时 2/1 行，原 DOM 仍保已有至320字符内容，不冒称全部长语句可见或新持久化。原普通提示、三条任务泡、详情、X和授权/停止均不改；native LAYOUT_BODY 未新增 voice-card 命中区，Canvas仍 pointer-events:none。实际工作区字号、可见完整长度/灰阶、层级和拖动体验须本人真实原窗口再验。

## 精确冻结与软件证据

代码候选 `c75c949a1c4c5dce56a732f38ff016d2284ba807` / tree `f126d79cc44a12ff199d91ae24fd442816e56478`，7 blobs：
- `desktop/pet/web/pet.js` `f836700ad322be2885ecf32ff4daaf5ae08301a4`
- `desktop/pet/web/black-hole.js` `a43e9a4f73415e382531eda7bc72b462e6b42fc1`
- `desktop/pet/web/layered-orb.js` `e26f293b79372edcc227c94af44da854dc84aa86`
- `desktop/pet/web/pet-interaction.css` `ce79a8013de1af04f2dabc033ae1eb940589bb42`
- `desktop/pet/web/visual-refresh.css` `a997c9a94fb26b244dad8589292f85539b405039`
- `desktop/pet/tests/test_pet_split.cjs` `13fd27275c873ca4e0f43125113ceac323297fcf`
- `desktop/pet/tests/test_voice_attention_visual.cjs` `7c740ccae561992527d243fd4cfb93f8d553d951`

先对同UI blob的较早本机精确公开档运行 6/6 新专项；旧联合回归首次只读 sandbox 的真实Host虚构SQLite临时目录 mkdtemp EROFS（初始化，无产品失败），独立原96等合并选择纯软件回归 101/101（其中含新6项，不相加重复）；明确临时目录许可后原本机Host测试 1/1 通过。随后在实际精确5f7基线的独立树上原样完整联合 **102/102 PASS**：

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS PYTHONDONTWRITEBYTECODE=1 node --test desktop/pet/tests/test_pet_split.cjs desktop/pet/tests/test_voice_attention_visual.cjs desktop/pet/tests/test_task_briefing.cjs desktop/pet/tests/test_glass_fallback.cjs desktop/pet/tests/test_voice_close_status.cjs desktop/pet/tests/test_voice_unavailable.cjs desktop/pet/tests/test_voice_caption_tail.cjs
```

其中新6：实际原 DOM 投影同 idle 待命/聆听三真实 scope 合法形状及重复 poll 不重复状态写、原真实语句转写且无任务/命令扩展、26 矛盾/未准/unknown/真实任务 phase 关亮检查、唯一原麦关闭事件即时暗及同旧捕获 poll 不复亮；实际 shipped layered-orb.js 在软件绘制桩运行原绘图循环，原材质分支 pose/alpha/width 两态实际差 >.20 alpha、随时间平滑改变、任务保护 pose 不替代，减动效明暗/宽度静态区分且无循环；CSS 原 readout 限宽/行、原 native 选定 hit 节点/三泡结构核验。真实虚构 SQLite/localhost Host unavailable mic 回归保真文字和手动 Stop（成功仅本机 mock text，无真实模型）。软件 Canvas 使用合成数据，只证明绘制参数/调度，不代表最终像素、真实 GPU 帧率或桌面用户体验。用户机、外部API、真实声/屏/输入、实际GTK打开、V5高亮、额外SDK依赖均为 0。

本片不认定完整语音任务/2.2/2.3/2.5/3.3完成，不改变真实授权和停止门。后续原生体验由本人明确开启并可随时关闭，实际操作须真实Scope/结果；普通聆听不是电脑操控。若组合最新主线，局部摘入，独立预算详情与通信诊断不可被覆盖。

## 52156d 最新主线独立组合

实际公开父提交 `52156d119703660b98eec088ccdc89fb5ce946ca` / tree `caec42f4aab83670acdf6112ff90e8098d633e96`，其原预算详情与内容无关的终止诊断已纳入，原视觉7路径中 pet.js 局部三方合并、原 test_pet_split 两边测试均完整保留。其余5视觉路径原blob不变，index、Host、DSH、native geometry、原 CORE/其它档案均不改。原Linux实际窗口尺寸源码取 `min(388,work.width-16),min(540,work.height-16)`；既有本机1440×872工作区走13/16px常态，不是≤350高的11/14px紧凑路径。实机文字与动效可辨程度仍待本人。

首次精确52156组合 **106/106**（原102 + 已并入预算专项4），原代码只识 status=standby 的低亮。A指出已确认原任务 Stop 保留同一声源、`task_stopped` exact task 置 awake=false/status=stopped；原Host在锁内 p=done、实际 standby_source 失败则withdraw，不得把此状态显示成关麦或把未知Stop说成成功。最终极窄调整：原全部同源/有效/awake=false/wake阶段门不变，仅同一个合法真实已确认 `stopped` 能显示待命；`stop_unconfirmed`、释放未知、退役源继续不亮。原任务执行中原phase/原详情/Stop不改变，同源正在处理的实际转写仍可用加大原caption。新增原DOM确定的上述状态专项，最终按同一联合命令 **107/107 PASS**。没有新的实际调用、setup、真实麦、GUI/API、屏/输入；原106保留，不相加重复。A独立审查及本人原窗口尚待。
