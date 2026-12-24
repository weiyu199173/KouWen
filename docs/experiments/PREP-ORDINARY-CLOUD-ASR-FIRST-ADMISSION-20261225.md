# 普通模式云端ASR第一次实际准入：最短路线、现阻塞与验收表

只读研究/无设备软件验证。原代码基准 `e338453379f2d225269e3e5c1933111dba668b1f` / tree `00ffeb962272735c1d660df935c69f27c8927618`。用户明确本版先普通DeepSeek单Key、Live另版本，原DSH唯一任务主控，用户本人开启麦克风，不改变正常Siri式唤醒需求。未打开本机/云设备，未请求任何API、未使用真实key、未下载新资源。这个档不是实际许可，也没有真实启动命令。

## 原实现事实和阻塞

- 原 `desktop/qa/native_continuous_dsh.py::prepare_natural_session` 要求实际原 `LocalASR+LocalKWS`、`ordered_pcm` / `local_wake_preview=True`，本地待命/声学候选仍本地判词；真实masked Key窗口明确以前只提交转写，**不上传原音**。原这条真实语音文本许可不能兑换外部原音识别，本次也不能直接启动旧launcher。
- 原 `native_continuous_local_recognition.py::prepare_local_session(...,direct_local_listen=True)` 在本人本机启麦后以原 `ContinuousFixtureSession.on_open` 进入直接听写，但构造条件明确仅 `local_only`、无KWS、无模型；非local-only direct组合被原构造拒绝。它不是已存在的云端开关。原 `request_capture` 一次动作、预token撤权锁、绝对deadline、单设备/reader、初始静音门和原close known可真正复用。
- 原真实Linux已两次44100定时准入拒绝，尚未证实际驱动报告率、流时间、精度、回调间断还是arm并发故障。真实ordered本地识别曾成功；无权由此声称物理ADC有效。原更细拒因 `270b304`（mic.py blob `1fa5353b578324ae951e6dd6f7a8f724be443b6c`）是历史独立诊断分支，当前e338的mic.py **未含**其 `timed_arm_observation`。若采用严格路线，只移植固定原因观察而不覆盖现模式attempt latch、local_ordered_wake、原失败策略、原释放或点16/48k限制；其 `floor_numeric` 也只代表取值资格，不代表有效ADC帧。已知拒因可区分reader_busy/precheck、rate_read_error/rate_class/mismatch/converter_shape、clock_read_error/invalid/precision、queue_commit等；未知保持unknown。未经本人主动开麦，不另import sounddevice/query/check，因为PortAudio初始化及format probe可触及设备。
- 现独立原 `677741f5`及最终 `9fe14915` 已证的本机虚构原选段快照，包含真正原FIR/前导/尾裁、一次prefix及complete、旧epoch/ordinal/held local decoder闭锁，并不是真正发送权限。独立 `0a15e06` 的4项原软件实际证明：ordered回调floor可接到物理早于wake的旧ADC；甚至原已live strict scope也需后续同流wake cutoff和真实 `support_start_s`（FIR）判据。主线无真实调用。A正准备普通虚构传输联合试验；不能把该试验替换为公网。

## 最短且诚实的首次本人测试选项

**推荐选择一个明确单独的有限试验入口，不改产品默认待命。** 先由本人一次风险确认，在真正原小球明确“本次直接云端听写（非后台待命，不需要重复唤醒）”后，本人主动点麦克风一次。若本人接受，为本次新录音会话返回的有限PCM增加具体DeepSeek原音处理权限：录音源打开之前无应用主动录音，但驱动可能有先前缓存，**无法保证首个实际采样绝对晚于按钮**。初始原安静门和FIR/接收顺序照旧，不能声称它消除了物理旧音。勿在他人讲话/含秘密的环境开启；如果不愿接受可能的初始设备缓存，这个直接有序试验不能外发，不得自动fallback或暗中开待命云音频。

仅在新的明确原音/接受范围事实及真实端点窄门实现、审查后，才进入单此批次：可信窗口同profile/generation和原权限deadline，一次本机masked Key（不进SDK/env/argv、代码、日志、工作区/默认配置），本人点麦后才开唯一新Capture，原有序格式资格与真实quiet gate；gate过并完成可信绑定以后明确显示实际“正在聆听”。不碰系统默认采样率，不扫描别的MIC，不一直占用本地重ASR；原本机初始wake方案作为正常产品另保留。直接试验不是正常产品取消唤醒，也不等于实际看屏、操控、长期外发许可。原全部麦克风关闭/本次授权撤回立即本机否决，旧结果不重发；Stop当前任务保持其原操作语义，没有看屏、文件、输入或其他未授权工具。

可以先只做一条不含敏感信息的任意自然完整语句，约2–4秒以观察暂稿，随后普通DSH文本回答。用户可以临时换主题或自然改口；不固定天气/口令之外任务。产品的完整句确认仍由原VAD真实完整段及当前源，不把暂稿当用户动作或新任务。若本次批准的上限沿用A窄方案，整个批次最多3个已接纳完整段、最多1次累计暂稿、最多4个ASR尝试（失败/未知不退款不盲重试），原245×30ms=7.35s/段，最多980个原帧=29.4s PCM（约0.94MB，另少量WAV封装）。原DSH预算另按本人批准，至多6 Messages/可选Search3只是上一批文字方案，不能暗中复用；第一次建议仅模型文本，无外部工具。计时上限和真实ASR预算要明确由新增真实门实现，不能只依赖UI计数。实际网络超时/中断的已送内容无法保证远端撤销；本机只停止进一步发送/采用结果。

若坚持**只允许物理唤醒之后的采样**：先完成用户另批准的有限无Key strict实际时钟诊断。本人主动开一次指定原设备，采样设置和实际stream报告不变，读取原arm拒因固定枚举，成功后收少量（无需本地ASR）原 `TimedFrame` 证真正ADC有效/连续/实际FIR支持与释放。失败不盲重试、不乱改系统默认；有效floor不是最终物理时钟证据。然后同实际已验证流的接受wake后新cutoff及完整selected frames `support_start_s>cutoff`（含前导/FIR），须真实同源/epoch当前，方可另请求清晰原音外发许可。旧有序源不能升strict、重新开流/close成功也不是物理证据。同句wake后的音频尾不能从无可信物理词边界自动发送；正常产品若要待命期音频在云处理则必须另明示同意，不是本轮更换模型的默许。

## 官方接收方、限额及合规资料（仅查公开网页）

[DeepSeek ASR官方指南](https://api-docs.deepseek.com/guides/asr/) 与 [接口规范](https://api-docs.deepseek.com/api/asr/) 确认 POST `https://api.deepseek.com/v1/tools/asr`、multipart `file`、PCM16 WAV（可用本机原16k mono，无额外provider重采样），原API上限8MiB/120s；完整文件请求而非流式，JSON返回文本、请求标识和音频毫秒数。没有因此开其他provider/API。原窄本批最多4次，每次计费向上整秒，最大32计费秒。公开指南当天标价$0.116/小时，限时$0.058/小时，则仅此ASR计量按当前标价约$0.00103（促销$0.00052）；不保证实际价格、账户策略、促销或总模型费用。真实服务不得自动重试503/504等，未知请求仍占本次尝试。

[DeepSeek开放平台隐私政策（中文境内适用版本，2026-11-11生效）](https://cdn.deepseek.com/policies/zh-CN/deepseek-open-platform-privacy-policy.html) §6/7/9 说明API原音、输入/输出、元数据可处理；除其他书面约定，加密和去标识后可能用于训练与评估，保存期限依实际所需目的，境内适用个人信息为境内存储。具体用户账户地区和条款实际适用另核。不可把“只本地不存原音”误说成云服务不处理/不保留；本机停止不能保证远端删。批准风险卡需含实际原音接收方、处理范围、预算、可能保留与训练、禁口述密码/私人内容或他人未获准声音，保退出。

## 可验证低延迟分项（都是宿主 monotonic 相对差值，不输出原音/原文/API key/绝对时间）

原端点 FOLLOW_SILENT_END=30帧，真实quiet约900ms才封整句，原MAX245。本普通服务不能真正边发边接模型流；只可一次≥34个真实保留帧的累计prefix（约1.02秒PCM、可能含原最多5帧前导；不能把这当绝对首字幕时延），其和真实完整final分开。prefix已封口失效/被final替代则不展示，短句可没有prefix；不把prefix晚回当失败、也绝不从它建立DSH任务。

真机后第一次测点（新增测量仍须与原actual callbacks绑定；当前未测真值）：

1. 本人按钮接受→原source on_open→初始quiet门通过。若open/format/clock/fault/quiet失败，返回实际分层固定原因，不称模型慢。
2. 原onset→原prefix ready→实际ASR预算reserve/首次合法body handoff→当前prefix response被验证→**原UI字幕可见**。区分未生成、已发送未知、真实已回但旧epoch拒、UI尚未可见。前缀未显示无证则不称首字幕完成。
3. 原VAD实际最后响声的reader观察→真实final ready（非用户声波物理时间；不声称跨模态ADC）→最后完整WAV发送→真实完整结果验证→原current session.on_final接受。分别报告端点等待、ASR传送/网络处理、UI真正末稿可见；用户评价准确性，不收私人音频或评分原文。
4. 原DSH首次受理→sdk_received→model_step→真实上游首有效公开文字→当前任务同身份首反馈/固定结论；原sdk_received/model_step是本地SDK步骤，不代表云首token。若原wire仅能观察 `text_formed`，就标“首次公开文字确知”，不能称首次token或真正客户端可见。记录各段p50需多次真实批准测量，本轮仅一次不冒统计指标。实际用户看感由本人确认，0截图追踪。
5. taskStop/关麦→本机veto时刻、最末合法发送尝试及原release known、worker已退；必须核旧响应不建立新task/简报。任何晚回或未知不盲重发，不夸大硬件停/云端删除。

## 本轮已实际软件验证

原基准确源四项（无设备、无模型、无SDK新依赖）4/4、.801s，exit0：

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest \
 desktop.voice.test_continuous.VoiceSource.test_explicit_ordered_chat_non_numeric_marks_no_timed_fallback \
 desktop.voice.test_continuous.VoiceSource.test_ordered_early_backup_attention_cannot_skip_actual_initial_quiet \
 desktop.voice.test_continuous.VoiceSource.test_pre_token_withdrawal_permanently_refuses_later_start \
 desktop.voice.test_mic.Scope.test_no_automatic_ordered_fallback_after_timed_or_legacy_attempt -v
```

另实际原Host及原direct本地入口测试1/1、.234s，exit0（原云公开ASR资源目录已无，不重装，因此只有ASR替身判词）。原Host真实命令进原source、实际原FIR/有序判定、虚构SQLite、脚本44.1k/stream.time=0/missingADC。非local-only direct组合被原构造拒；真实软件开麦动作前0驱动调用；打开后前12响帧不能跳初始静音门，静音后1完整本地final，原DSH/视觉0；关麦样式命令后1open/1close/releaseKnown true。这个正负例仅显示原本地入口可以复用的实际时序，不证明真实本人体感、物理采样时间或已有云入口。复现脚本（在上述精确基准，本机临时虚构profile，不是用户数据）：

```python
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from desktop.assistant import Assistant
from desktop.assistant.continuous_voice import ContinuousFixtureSession
from desktop.host import Host
from desktop.qa.native_continuous_local_recognition import prepare_local_session
from desktop.voice.local_asr import LocalASR
from desktop.voice.test_continuous import Driver,wait
from desktop.voice.controller import FOLLOW_SILENT_END
from desktop.voice.mic import SequenceScope

class DirectConsentCurrentBaseline(unittest.TestCase):
    def test_actual_direct_local_does_not_authorize_cloud(self):
        d=Driver(self,rate=44100,ordered=True);d.device.time=0
        with TemporaryDirectory() as folder:
            core=Host(Assistant(Path(folder)/"fake.sqlite3"))
            self.addCleanup(core.begin_shutdown)
            starts=[]
            with self.assertRaises(ValueError):
                ContinuousFixtureSession(core,mode="chat",authorized=True,
                    decide=None,allows=lambda *_:False,source_current=lambda *_:False,
                    start_source=lambda *a:starts.append(True),
                    evidence="ordered_pcm",local_only=False,kws_ready=False,
                    ordered_scope_current=lambda *_:False,direct_local_listen=True)
            self.assertEqual(starts,[]);self.assertEqual(d.device.names(),[])
            asr=LocalASR(Path(folder)/"synthetic-unused")
            with patch.object(LocalASR,"validate",return_value=True),patch.object(LocalASR,"decode_pcm16",return_value="虚构公开测试") as decode:
                session,src=prepare_local_session(core,asr,direct_local_listen=True)
                try:
                    self.assertEqual(d.device.names(),[]);self.assertIsNone(core.dsh)
                    self.assertTrue(core.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
                    self.assertTrue(wait(lambda:session.view()["sourceOpened"] and session.view()["awake"]))
                    self.assertTrue(session.view()["directLocalListen"])
                    self.assertIs(type(src._scope),SequenceScope)
                    for _ in range(12):d.push(d.frame(3500),missing=True)
                    self.assertTrue(wait(lambda:d.index==d.scheduled))
                    self.assertTrue(src.diagnostic_view()["gatePending"])
                    self.assertEqual(src.diagnostic_view()["onsets"],0)
                    self.assertEqual(decode.call_count,0)
                    for _ in range(FOLLOW_SILENT_END+3):d.push(d.frame(0),missing=True)
                    self.assertTrue(wait(lambda:not src.diagnostic_view()["gatePending"]))
                    for _ in range(30):d.push(d.frame(3500),missing=True)
                    for _ in range(FOLLOW_SILENT_END+3):d.push(d.frame(0),missing=True)
                    self.assertTrue(wait(lambda:session.view()["localFinals"]==1))
                    self.assertEqual(decode.call_count,1)
                    self.assertIsNone(core.dsh);self.assertFalse(core._pet_preview.enabled)
                    self.assertIsNone(core._dsh_task)
                    self.assertTrue(core.command(dict(kind="voice_capture",enabled=False,captureRevision=core.snapshot()["voice"]["captureRevision"])))
                    self.assertTrue(session.shutdown_confirmed(3))
                    self.assertIs(src.release_known,True)
                    self.assertEqual((d.device.names().count("open"),d.device.names().count("close")),(1,1))
                finally:
                    session.withdraw();session.shutdown_confirmed(3);src.join(3)
unittest.main(verbosity=2)
```

不再测试真实录音直到具体接收范围、本人明确风险选择、独立实际端点准入完成。无需新模型/依赖，本轮不动正式代码、默认醒词或真实操控安全门。
