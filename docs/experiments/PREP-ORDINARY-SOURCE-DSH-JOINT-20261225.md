# 普通云 ASR 原连续源到同一原 Host（受控本机软件联调）

## 精确候选、范围

用户已选普通云端优先：外部提供听/理解能力，原 DeepSeek/DSH 仍唯一主控；Live 下一版。没有本轮实际送声、实际模型请求或电脑操作许可。本候选**只**允许显式原生进程内 fixture、原 text-only 私有 loopback NaturalDshAccess (real=False)、原 ContinuousSpeechSource / ContinuousFixtureSession exact 同一 source/token/session/profile/project/selection/epoch/turn。无默认启动、CLI/HTTP action、Key/URL、真实 ASR 网络客户端、录音持久化、真实 SDK 或自动执行权限。普通 ASR 替身单次全 WAV multipart，非流式；仅实际本地 PCM 支持区间及原完整端点后，可显式交一次候选给原 Host 私有 receipt 门，继续使用原 task/turn/admission，不另建 Agent。原 KWS standby decoder 保持，显式绑定 epoch 的 awake speech 不进入旧本地 final decoder。

- 先前 A 中立适配 12927b50203b2252115b68e22a229d0fcca16e87，普通 mock 08d88547a3568ec7a04808ec69be6a9bf08a85f1 / tree4a277e81c743e651dae45342655177d7e60a4806；[普通单片档](https://github.com/weiyu199173/KouWen/blob/30d9b046ad5a3a4be05c78feab1acbfa18398dcf/docs/experiments/PREP-ORDINARY-CLOUD-ASR-FIXTURE-20261225.md)。
- C 原快照切换旧 677741f5bb589622cc3e9d25aea7eec85e5f8531 曾允许旧本地 held decoder 跨绑定返回（B 真软件负例，非同段重复）；C 最终 9fe1491526530455e6cea4651ae7a3c75cf31053 / tree3e36a66aef622c5fc38bfa84cda796e97e80717c，已实际修复旧/新 epoch held local decoder、仅首 awake onset 前、强 wake 合法锚，不用前版运行。
- 首联合历史 **9445648874fb439cf027512b60963e01588f4b51 / tree4da77c425e2b0734042b36d20acaf5739cfe0f28**（本机886cbbc）44/44 自测，但随后 B 真反例：actual source 完整、mock ASR 回执刚通过 candidate_current，另一线程明确撤 fixture lane 后旧调用仍 deliver true，bound1、私有127模型替身1。不能合；[B 首红档与不改断言独立脚本](https://github.com/weiyu199173/KouWen/blob/c6e71c06aa3455380ea169d304ae43f2ad3c5c5c/docs/experiments/PREP-ORDINARY-SNAPSHOT-JOINT-INDEPENDENT-20261225.md)。
- 修后最终 **2d6cf0aa11e2bbcfca1e3f407d61537cf5218535 / tree865e9b04fbc78efa952be2b4a22ec00be72a2342**，原首红为parent，本机 9aaf68db0eff12f3eda8b0988d2e6a133df32b93 等树。以下7个关键最终blob均远端逐项读取核对：
  - desktop/voice/continuous.py `93a3e5bf6890389c82c86c6777001c41e55a9c23` / desktop/voice/test_ordered_utterance_fixture.py `63a2d0fecae4ae98712a18d8bd1ae7f759b06d06`（C最终原样）
  - desktop/assistant/ordinary_asr.py `2798abb24b136589523249b771a8a830b536b2c1` / desktop/assistant/test_ordinary_asr.py `375c5ede7856823acf2aa2c63b20a8757df11082`（较原A加 exact packet count 和 trusted callback后重核绝对截止）
  - desktop/assistant/continuous_voice.py `f3d410567865c2d3a8e61f5fe31b33adfc4a943c` / desktop/assistant/ordinary_source_fixture.py `67dcad76126f155651d61875670e2c47b7ec457f` / desktop/qa/test_ordinary_source_fixture.py `8298c53f517ad43b6d2afaf74f0836e7c64ca434`。

修复真实撤回竞态不是仅加一次 candidate check：bridge local veto Event先锁存再退lane（不等待原 Host/worker），原 natural_dsh fake-only 私有 final入口与原 on_final 共用同一个 _accept_final / session lock / exact original mark matcher。原 _Turn 在 final发布前附独立不可重开 Event 和本次绝对deadline，原 _valid_locked/_live/voice_current (包括原 Host 任务受理/模型入场/回执) 同时查该凭证。onset/source withdrawal仍原 freshness；原已发送请求不能撤回、不退款或不明重试。私有 receipt 已本地排队但未受理，退役明确 incomplete，不伪造旧任务成功/停止，不误改其他根；普通非fixture turn默认没有此字段语义（None），不扩大真实配置。已有 DSH 授权和真正任务生命周期仍独立，不能把该受控fixture proof当真正授权。

## A 精确实际测试

命令（无公开声音/权重，SDK 未重装，DISPLAY/Wayland等撤掉）：

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u XK_POINT_ASR_MODEL PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.assistant.test_ordinary_asr desktop.qa.test_ordinary_asr_host desktop.qa.test_ordinary_source_fixture desktop.assistant.test_realtime_perception desktop.qa.test_realtime_perception_host desktop.voice.test_ordered_utterance_fixture desktop.voice.test_ordered_audio_fixture desktop.assistant.test_continuous_voice -q
```

最终发现57：47通过，10原本的 SDK 资源条件 skip，6.822s exit0。独立实际 joint 新5/5，2.512s：
1. 原 44.1k **脚本假PortAudio** → 真 original Capture/FIR/VAD → 原强wake融合（fake本地KWS/ASR，只wake decode1） → C实际保留34+frame prefix/完整裁尾快照，波形及原mark非provider提供 → mock精确 WAV prefix/final两次，一次原完整语段受理，原同Host task rev1，1私有TLS模型回执 validated、0 search/实际设备/SDK，源open/close1/1。
2. 原 16k 同源实际新起声替换尚在途旧完整ASR回执，晚旧只计本机validated、0旧委托；当前new final恰一次原Host回执。无重复本地decode。
3. B 原红时序：held candidate已check true后明确 retire lane，source仍活，原私有receipt入口拒，deliver False、bound0、fake Model0。
4. 原 Host 既有mutex阻住任务受理，先已排队的完整fixture final再Event撤回，exact原turn gate不放行、0bound/0wire；首此新测试等状态超时，实际无wire，但发现旧worker会留下无效queued caption，修仅该fake receipt失效消费为incomplete，再过。
5. 实际原Capture退出并验证release，旧receipt不可delivery，0bound/0wire。

B 最终精确同树独立7/7：原冻结红脚本原样保持同一真实停点，1/1 .705s，known revoke→delivery False/0fake M/0bound；原实际两正、新已排队撤回、原关麦撤收件、range/截止 6/6 2.212s，exit0。独立只能证明同一真实本机软件/替身。

以上只验证脚本驱动和合成PCM的数据/归属/撤回逻辑，非真人声学质量、实时字幕延迟、真实DeepSeek/API/SDK、屏幕操作或接管。过往中立适配仍fake-only；此普通方案不实现Live，也不声称普通ASR原生streaming。每次中央累计 WAV 请求有独立ceil预算，最多3活动/4尝试/980帧29.4s上传量/32逐请求进位秒（前缀最多一次，留本段最终额度）；具体真实费用、上传许可、跨wake批次预算与真实duration tolerance另验，不能重启fixture增加真实预算。
 
## 真实下一步的必要条件

当前 ordered_pcm 只证 callback-order/FIR支持逻辑先后，**不证物理设备待命前音完全未混入**，44.1k真实设备严格TimedScope曾拒。真正云端入口要保原可验证strict post-wake 时间界限或经本人另明示、独立无待命测试的开麦即时外发范围，并实证合理设备边界；不能只把MemoryAsrHTTP改成网络URL。原真实旧Key风险窗明示不上传原音，必须另行经本人知情批准音频接收方/用途/收费/短期时限及官方开放平台隐私条款，Key仍仅本机掩码。然后用固定官方DeepSeek HTTPS ASR、不代理/重定向/自动重试、单文件完整数据/有限预算，原DSH同Key独立许可和预算，真实服务明确单批验证。用户的正常产品待命/唤醒/语音连续性与实际操作闭环不由本片宣称完成。
