# 独立普通云语音长档：原源、自动封口与实际软件验证

精确 C 源 `116dc297c84de164ef787eca8f9496836218a974`/tree 7486c89ebb35de865fe0e2491a225ea79e4dcd86，本机同树 781bb96ba2be05f0c5e182bddc9ae2ce2addf8d8；含 A 初期依赖 443aade6，不是最终真人联合启动候选。原首验 f523 只获第一次1.02秒前缀，完整未提交，真人原因仍未知；前次两条实际软件同汇总复现与诊断参见 `7b869e5cf22c87cbc4110c1d9f1f90a48358f70b`。

本片仅新明确 long profile：实际原麦源上限60s、整批150s，新本人许可（不沿旧30s/旧文字或本地90s），单完整 retained PCM ≤666×30ms=19.98s（包括前滚/段内停顿与有界尾部支持，并非保证20秒纯发声）；可选唯一34帧=1.02s前缀；若恰到首次34帧有效原 voiced 未满足原最小4，则不送暂稿，不在后续更长帧重新尝试。累计最多700帧21s，逐次计整秒至多22（未选暂稿至多666/20）；真正模型调用和实际收费另验。原 Capture 真实新 cap 只由 exact reserved source/owner/token/reader thread/deadline/one-use latch 与真实或明确 fixture approval 证明，且 ordered-only，不用 local wake 许可，不扩大旧路径。真实使用另须本人风险确认和点击开麦；回调顺序绝不证明物理初始样本在点击后。

真实原 VAD 对新长档<50 quiet 的暂停继续同ordinal完整连续PCM；真实50帧安静（约1.5秒）才硬封完整。上限附近只裁实际尾quiet，若恢复发声全部中间帧计入 cap，超限不截断提交。硬封后仍读有效音帧以确认设备/撤回；之后原PCM直接丢弃，不形成第二语段、不上传，原唯一选段仍可交付。显式原关麦/Stop、期限、源真实故障仍直接撤权，不能重试；这仅本次单句QA，不是正式连续改口/语义停止。UI hard seal 为语音已收处理中，不冒充聆听/任务完成，实际麦仍开，准确文案以最终联合候选为准。真实麦正常结束与已接纳任务的独立生命周期仍须后续安全切片；当前明确60s不能保证更长模型延时完成。

## 实际受控证据

- 原 long 5 项最终 `PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.qa.test_native_ordinary_long_source -v` **5/5 4.537s**。真实软件原 Capture、44.1/16k 合成 PortAudio、原 Host/OrdinaryAudioWorker、真实官方接口守护代码，两个官方HTTPS连接符号在连接前固定映射自有数字127 TLS、合成native-shaped approval/key。原DSH _exchange 合成交换，不启动锁SDK真实模型。实际设备/真账户Key/真实API/屏/输入0。
- 44.1k约10秒语段，实际分类34 quiet (1.02s)继续同ordinal、原49仍未封、第50才封；prefix真实34帧且为最终bytes完全前缀，最终>245；hold actual final TLS response，后续40有声不生成新ordinal/不送第二语段，原唯一同task1 Messages。content-free actual quiet50及相对 last voiced/hard final stamps；非物理ADC或合成实时墙钟延迟。
- 16k exact retained666真实尾quiet裁剪不丢有声、1 ASR/20计整秒；语音超cap已验证prefix1但无完整/0DSH；首34不足4 voiced 不再补发前缀，真实完整1ASR/1DSH；held final 原关麦即时撤/实际known release/0DSH。
- 初轮原测试4发现1通过3失败（raw-zero 后FIR隐含旧支持，不能凭原输入宣称50实际quiet；后真实定位另有旧 final snapshot publication 常量仍245）。第二轮纠正fixture为actual quiet后3仍因 frame_invalid旧245而真实拒绝，1超限正确通过。仅新long实际 final cap 修正后4/4 4.005s。新增相对观察与prefix不足条目后终5/5。保失败记录，无假装首轮成功。
- 中间生产修后原临界回归 `python3 -B -m unittest desktop.qa.test_native_ordinary_long_source desktop.qa.test_native_ordinary_retirement desktop.qa.test_native_ordinary_direct_official.DirectOfficialGate desktop.qa.test_native_ordinary_direct_audio.NativeDirectAudio desktop.voice.test_continuous desktop.voice.test_mic -q` 73发现71过2旧skip (8.808s，含当时4 long，不重复加最终5)。原两JS模块 `node --test desktop/pet/tests/test_pet_split.cjs desktop/pet/tests/test_task_briefing.cjs` 87/87 (1.046s，含新1)。
- B独立同树实际长新5/5 4.653s，数字127连接9、非回环0；新原DOM长档1/1 .159s。

不宣称真人长句、实际VAD可靠性、真实服务响应时间/收费或原生UI体验已通过。正式产品连续唤醒、打断、后续任务和电脑操控仍有独立安全门。
