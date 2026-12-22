# 阶段 2.1 → 2.3：只传观察关联，不传操作能力

对照开发基线 [4864d6c](https://github.com/weiyu199173/KouWen/commit/4864d6c590c932d5fd5c49d8c095a975a2ac7dde)。此时主线只开 **2.1**。前一轮预拼见 [bd566c1](https://github.com/weiyu199173/KouWen/commit/bd566c1c212126fefdc9e13253b529a15ca61c04)。本文给未来 2.3 的是宿主进程内格式建议，不是 HTTP/JS/插件/SDK 消息、新订阅入口或已实现的产品功能。

**2.1 不必为此增加任何字段。** 主线拟从原小黑洞已显示的 `dshTask` 发起 prepare/start/cancel（名称以最终代码为准）。原 Host 核它拥有的档案/项目、taskId、revision 和一次性短期票据。这张票**不给**感知适配器。prepare/cancel 不订阅媒体；start 本身不授权麦克风、截图、发给模型或设备输入。2.2 另行核准接收方、共享范围、监督及撤销；只有经过该门且与同一 runner 绑定的**已允许的观察**才有 2.3 消费者。范围不明就没有观察通道，不额外采一帧。

## 最小交接草图（本地，不序列化）

| 从哪里交给谁 | 最少需要的内容 | 明确不代表什么 |
|---|---|---|
| 现有关联 runner → 唯一观察实例 | Host 内部将当前档案实例／项目／委托／修订绑定**新的不透明 `obs_epoch` 对象**；消费者只持对象和本次修订。旧 Host 不能恢复它。 | 不传档案路径、租约句柄、短票、密钥、目标文本；数字 taskId/revision 匹配不能自行注册或恢复。 |
| 已批准的语音源 → 时间关联 | `VoiceBinding(obs_epoch, exact TimedScope, original Timeline, capture_id)` 仅由可信采集所有者在开始时绑定。同一原生产者在发出 speech 事件时把 `utterance_id` 和原始单调 onset 一次写入只读 `VoiceTurn`（不得事后从诊断反推）。另传独立 `task_revision` 和 `VoiceWindow` 的映射时界。 | `task_revision` ≠ `utterance_id` ≠ `capture_id`；数值碰巧相等也不是同一身份。拿录音回调到达时间或 `snapshot.nowUs` 当麦克风起点是错误的。 |
| 已批准的帧／指针源 → 内存小环 | 示意 `(obs_epoch, source_epoch, kind, seq, surface_generation, host_ns_lo, host_ns_hi)`；`kind` 为 frame / user_pointer。坐标如确需使用，只从**原拥有者**的本地有界表解析归一坐标，绑定同一表面和几何版本，缺一拒绝。 | `seq` 只是有类型的引用，不是像素、凭证、模型附件或可执行坐标。不要传 URL、字节、窗口标题；不因引用而请求截图、上传或移动鼠标。现分支的 `FrameLane` 只接帧，不冒称已接用户指针。 |
| 已绑定观察 → 同一任务的本地判断 | `(obs_epoch, voice_span, during_refs, fresh_current_ref)` 或未知；历史引用和当前帧角色分开。须证实候选区间在语音范围内、独立的新帧严格晚于语音结束，在消费前再核代际、时效和范围。 | 本地可展示 ≠ 可外发；选中画面 ≠ 已核实副作用。未来即使另得外发授权，也必须经正式目标见证、接收方许可与最终发送门，不能从历史缓存直送。 |

### 真仓库有三个容易接错的地方

1. [VoiceController](https://github.com/weiyu199173/KouWen/blob/4864d6c590c932d5fd5c49d8c095a975a2ac7dde/desktop/voice/controller.py#L575-L622) 用自己的 `_utterance` 给 `Timeline.record` 编号；[Timeline](https://github.com/weiyu199173/KouWen/blob/4864d6c590c932d5fd5c49d8c095a975a2ac7dde/desktop/timeline.py) 独立生成 capture 号，保留开始时的 `afterSeq`。旧预拼 `note_exact_onset` 曾把任务修订当语音号再次记录；本次**删除该实验写入**。`read_voice_mark` 只读归属匹配的原有 speech 事件（同一来源、当前采集号、起点栅栏之后、唯一语音回合）；无证返回 None，不改变 Timeline 的事件数量或 order fence。精确起点来自已经独立校准的相同来源 span，绝不倒推自诊断相对微秒。当前 Host 尚不发这个联合绑定，不能临时从聊天或两组数字补出来。
2. [Host.pointer](https://github.com/weiyu199173/KouWen/blob/4864d6c590c932d5fd5c49d8c095a975a2ac7dde/desktop/host.py#L630-L635) 返回的是短时动作目标提示，不是真人指针轨迹。[timeline.js](https://github.com/weiyu199173/KouWen/blob/4864d6c590c932d5fd5c49d8c095a975a2ac7dde/desktop/pet/web/timeline.js#L198-L221) 的指针监听局限本观察页；与系统显示或其他窗口不能互换。2.3 真正接用户轨迹前，这一栏留“缺失”，不能把助手光标/网页提示冒充真人。
3. 包含麦克风历史数据的 ADC 支撑区间、帧 PTS、DAC 播放时刻、回调入队与用户看到画面的时刻是不同量。保留 `Bounds(lo,hi)` 和来源代际；超出双锚校准范围、误差交叠、已驱逐、损坏/依赖帧或断流均不得用到达次序补猜。上报日志不保存 PCM、像素、目标名或坐标。

**失效与交班。** 撤权、取消、修订、项目/档案/Host/runner 替换，关闭旧观察并清代。更换音频设备／显示／区域或几何、断流须退役受影响来源。即使还拿着旧引用，之后也只能报不可用；已发动作仍按原账本核验，不重投。2.1 不需要全双工、设备权限、多桌面或双鼠标。

**验证层级。** 合成验证覆盖“任务修订5、采集1、语音41”能找且不写；交换5/41、同源但不同回合的起点、错误/已关闭采集、换音源、跨开始栅栏、重复事件、撤权或时钟不够精确均不生成可用关联。原有用例继续覆盖陈旧帧、丢序/坏帧、时钟误差及迟到播报。从仓库根运行 `python3 -B -m unittest discover -s experiments/perception-contract -v`，本轮共 27 项。未验证真实 2.1 UI/runner、正式授权、真人指针、受控解析、真实时钟、发送或真机。无新依赖/生产 API。阶段 2.3 开工时先以**一个合法 runner、一个受控观察源**做只读影子对照，再补指针来源与独立当前帧；2.1/2.2 的进度、批准以及 R7 均不从本提交推断。回退只 revert 本次实验提交。
