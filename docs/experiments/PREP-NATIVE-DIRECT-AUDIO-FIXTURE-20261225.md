# 新直开音频范围：原真正源、原Host与自有ASR/DSH软件闭环

当前基准 `871be7d40e1b1a7e640519c57a482c807ba17cd3/tree478f11db12501e53162be6a00d5ca7d3c6a254e3`。A 同owner明确新音频范围精确依赖文件 `desktop/assistant/ordinary_audio_consent.py` blob `fcf45c1acead646fddda304925b99589d2dfa73d`（A本机d25e1b，**原样纳入以使本独立树可测，不属于C修改**）。用户批准普通模式优先、本次1个完整句+可选1个累计暂稿，真实原音范围、可能设备缓存和具体接收方另获本人允许。此提交所有caller/factory/source主动拒real=True，只fake approval、owned loopback DSH、原软件内部调用。尚无真launcher/真设备/API/Key。

- 新独立factory `desktop/qa/native_ordinary_direct_audio.py::prepare_direct_audio_session(core,approval,owner)` 继续原Host/ContinuousFixtureSession，真实软件原请求 `voice_capture` 一次才调用source.start；原直接local-only入口与3ffa自然文本旧许可不放宽。限一fake current root/one turn/no Search/no scope，30s源为原非local-wake限额（不偷用90s待命），deadline不延150s父。
- 明确独占原direct source `ordinary_audio=(approval,owner)`、no decode/KWS/decoder thread，原唯一Capture和原FIR/VAD/segment retained frames继续走。source.start原条件锁内before token执行exact A reserve一次；A lockfree Event/截止与原cancel组合用于真实原Capture开前/每次读/回调，原迟许可安全清退。原Host关麦_退役事务先 `approval.veto` 本地Event/key latch，source.stop外锁full revoke/清输送callback；release unknown不宣称释放或新开。没有新增真输出/工具。
- 原真实新source on_open后原实际受信direct attention、原30帧安静门完成才生成独有 `DirectAudioSourceProof(approval,owner,source,token,scope,epoch,quiet_floor,deadline)`，无原音前置发送；仅一个精确owner take/A reserve_source→bind_capture，一旦VADevent/epoch/源/期限/撤回不符便拒旧。quiet floor只是本次新流接收序号，非物理ADC；原FIR第一post-gate帧支持可包含同一已明确本次新源末安静帧（start≥quiet_floor、first>quiet_floor），无物理隔离主张，旧真实44.1 timed_arm拒因未知。
- 用原已经验证的快照边界算法（未用旧fake `open_fixture_utterances` 充真权限）产生独立精确 `DirectAudioSnapshot(proof,ordinal,start,end,pcm,complete,first_sequence,last_sequence)`。必须A capture_is_bound才可领取，实际原whole final与可选prefix原字节，当次origin真实原VAD，1个完成且仅1个可选prefix；新起声/过期/stop/无完整句后的旧收据不复活，禁本地fallback。原fake lane未改变默认的exact type。
- 只有私有 `session._on_ordinary_direct_fixture_final(grant,snapshot,text,veto=Event)` 接当前A授权实际已领取complete；原普通on_final/旧fixture末门拒该新mode，原Host当前同source/turn/选择/DSH预算与同事件veto及不可延期proof截止。演练状态directOrdinaryAudioFixture明确；当前没有真公网、真ASR实际结果。

## 实际软件证据

初版目标3项过程中试验接收器错误原样保留（inspect()误解tuple；旧Search测试上游强制web schema；最后虚构真实接收地址误用local path），并非真实服务失败或设备。修正对应test receiver，且A最终精确新consent（短本地veto、完整撤回）使用后实际3/3、1.905s。最后补三个实际负例，联合41发现、39通过、2旧可选公开ASR资源skip，exit0、6.417s：

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS PYTHONDONTWRITEBYTECODE=1 \
 python3 -B -m unittest desktop.qa.test_native_ordinary_direct_audio \
 desktop.voice.test_ordered_audio_fixture desktop.voice.test_ordered_utterance_fixture \
 desktop.voice.test_continuous desktop.voice.test_capture_failure_observation -q
```

新6：原Host实际一次mic命令→原44.1/缺ADC/clock0 script PortAudio→前12实际响帧仍拒（无ASR/无任务）→原quiet门→唯一实际proof与A bind→原真实selected prefix/final逐字WAV由原in-memory ASR fixture收取两次（假文字）→仅完整final调用原Host、原NaturalDshAccess自有127实际TLS Messages **1次、0 Search、同根rev1**→同原真Host结果；无本地ASR/KWS/decoder。另原final-only无prefix且已撤旧快照不提交、未开前撤0源、新起声不能第二快照/旧final、late fake driver open本地veto后0 start/close1及回调清退、真实软件unknown close保slot/不冒release或重新开。完全无实际麦/真实用户声学/真实网络、无实际SDK模型（原DSH exchange由合成文字private TLS替身），不取用户档案。真许可和受理需要独立native与真实端点审核/本人现场明示，不应将本fake许可改标true。
