# 同一次有效语音授权内的新委托（独立隔离准备，2026-12-24）

父基线为已在 main 合入的原生自然 DSH 首验入口 3ffa659（后续文档进展保持）。**该真实首验仍是一根至多3轮；未变更、不回退、不另启真人/API。** 这次单独补具备完整产品生命周期所需的原 Host 多根准入。新增显式 `NaturalDshAccess(..., fixture=owned_tls, allow_new_roots=True)` 只接受独立本机 TLS 替身与假 Key；真实端点构造拒此开关，默认现有候选仍保持单根。须经主控复审与用户以新范围另行许可才可准备真正多根真人试验。

## 原任务生命周期与权限

- 用户最初明确授权、同一 voice source/epoch 和已有 scope/时限均保留。真实进行中的旧任务在语音起声先即时 veto；后续完整改口仍是旧 root 的下一 revision。普通安静或未完成语段不能被猜测为新任务或终态。
- 仅当前原 Host 已接受终态、且同一 source 的 standby CAS 实际提交，或原 Stop 对当前确切委托返回确认，封存该根的发送准入。完成保留历史终态及其原 task identity、Stop 未确认不开放下一根。新的完整真实声学唤醒之后才允许新 root rev1；备用点球、仍在 awake、旧唤醒/转写/票、过期 scope 都不能创建新 root。闲置裸唤醒仍可回待命且保留旧完成；老任务不会被为了新任务硬伪造「暂停」。如果只有新唤醒注意力而没有活动任务，口头 Stop 保持已有完成记录，仅返回待命。同句严格融合唤醒后缀与随后完整一语句均走原语音路径；弱候选不能带后缀或赋权。
- 原连续 owner 获得仅在进程内的单次 successor proof，原 Host 同 profile/session/current 所有者校验，创建委托的 SQLite 原子写事务核对必须是确切完成 predecessor 或 Stop 后空 slot。截住另一个 Host 在两次检查间换根的竞争；不撤回独立任务、不刷新旧票、不将旧 goal 夹带到全新的 root。原网关/私有 worker group 退出门仍在，旧请求可能已达远端但其迟到回执不可呈现或寄给新根。
- NaturalDshAccess 同一次授权共用3完整 admitted bindings，epoch 只跟真新根（不可重用旧 root）计数。真实官方 relay 额外核 scope/根 epoch/同根下一 revision、不同 request ID/token，预算仍总6M3S，不重置；已消耗/未知不退款。新根与旧根不共享历史或上下文，仅同根改口现有原始目标/当前有效目标约束依旧。第4句可留在本地识别/注意力，但不会新增外发，原短状态显示「本批额度已到」，已有历史和任务面板不动；外露语音泡仍只显示用户文字。Stop 不关麦或撤整次权限；退出/关语音才阻断相关源和当前 root，不影响无关任务。

## 实际隔离验收

云环境重新配备后旧临时公开 ASR/KWS/PCM 缓存已丢失。恢复原公开精确 main、Node24.24.0、原锁667包，不重造声学样音。以下是**可信合成 SequenceScope/OrderedSpeechMark 与原融合 WakeDecision 的源事件**，不是实际声学识别、真实人声、真实麦克风或 ADC 时钟。原 Host 和锁官方 DSH SDK、原 web_search、私有本机 HTTPS model/Search 替身及原 SQLite 账本真实运行。

1. A 直接文字完成（1M0S），同 source 真正 standby，裸唤醒后闲置返回、旧唤醒/旧语句/备用点球均不能分根；只有注意力时口头「停止」不改已有完成结果、不额外送模。下一新唤醒 B 实际新 root rev1 并进入官方 Search，在途超过测试特设1秒 idle 阈值仍保持任务且不重分；完整修订为 B rev2，旧 B 的真实持有末回执释放后不返；只显示新来源。3 bindings、5M/2S 尝试，旧 A 历史始终实际 reply；同源单次开关（合成 source fixture）。第4完整发言及同句唤醒后缀被拒额，无新增 wire，当前已完成任务不被覆盖。已封根的旧 revision、新根未带 proof、伪造 proof 和旧票直接局部拒。
2. A 的真实官方 Search 已收件未返回时原 Host 精确 Stop，same source 待命，旧 token 无效；严格融合同句喊名后缀实际进入 B 新根 rev1，第三新 wake→C 新根 rev1。总3绑定、3M/1S，旧 Search 未验证，迟到结果不采用；已停止 A 的后来 stale Stop 不撤 B。
3. 原 Host 内部可信测试注入独立新任务，旧语音关闭只清自身，不撤独立任务/不外发；另原 SQLite 写入前刻意将另一个 Host 的独立委托插入，确切 predecessor CAS 拒覆盖且该外部任务仍 current（合成测试档案）。无真实第三方网络、电脑动作、屏幕、文件工具或新增许可。
4. 初轮隔离测试误引用不存在的 snapshot 键 `dshHistory`，同实际账本 `dshTaskHistory` 修测试后全流程通过。原 JS 受影响三组 78/78：额尽状态只显示短 chip、不增命令、语音泡纯原文、旧完成任务保留。
5. 额外实际SDK关闭竞争：原Host A terminal已接受，但原source standby CAS受控尚未提交，新起声抢在确认前使旧CAS失败；同一A根 rev2、root epoch仍1，实际3M/1S，单条1/1。新最小实际 SDK/Host/SQLite/TLS 主集4/4及此定向1/1；旧联合受影响回归之前39项38过、1公开ASR资源跳过。最终原 Host、SQLite delegation/history、锁 SDK 及 relay 组合66项：65通过、1公开ASR资源跳过；原 JS 78/78。

独立B原真实锁SDK+自有TLS再验：Stop场及原JS实际快照 1/1（4.846s），A 末 Messages 已发送→原止→B 新醒 rev1→B真实终态→C 新醒 rev1，三不同根历史，6M3S尝试、5M3S验证，旧本机票真实403、伪造新采用无证拒，第4同句唤醒后缀额度提示→自然idle且零追加 wire，source1/1/SDK组清退。原pet DOM旧固定Stop保留，旧详情不泄当前正文，X零命令，当前C详情准确，≤3。另 complete场实际旧Search在途改口及B2来源验证（4M2S尝试/4M1S验证），两个独立QA断言红仅因旧URL是新URL前缀及额度chip出即错误要求立即awake=false，实测证据中真实旧URL未出现、预期idle等待，未再重复整场。上述仍仅可信合成声源、非真人/KWS实际音频。本次不降低三固定不自动驱逐规则。

本片不签正式2.x/4.x或真实自由任务/跨根上线，不改变既定语音控制、视觉/操作权限、主线首验 Key/成本或现有 P0 停止规则。实际真人语音、多根真实模型和其他工具能力需独立下一验收。既有纯识别真人3句/字幕可见、原真实文字和上次完整自然 DSH 合成证据并不等同本轮真人验收。
