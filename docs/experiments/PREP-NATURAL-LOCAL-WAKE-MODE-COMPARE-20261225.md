# 真实语音第二批后的同源 local-only / natural DSH 对照（2026-12-25）

依据实际主线 `ce13cf7bda2b4b147a28dca5f75004e1585e423f`、START-HERE、CORE R2 / R5、TASKS、PROJECT-STATUS，正式2.2红/2.3黄、真人话→DSH→真实动作闭环仍未通过。本片不改任何真实权限、原模型、声源阈值、共享代码或用户设备，不重试收费调用。

## 仅已证真人聚合（负责人报告，非本片自行启麦）

- 第二次真实自然批次 `a55c3e8c397c9e436093198d370ad7931b6ee062` / tree `166a90782284079fbe8fe43c31c73a917fa7fa2b`，本人开启麦；exit2，acoustic_wakes=1、idle_returns=1、complete_local_utterances=0、bound_turns=0、Host replies/fails=0、Messages/Search尝试0，源与进程释放已知，原音/屏/输入0。本人说喊4次，只有一次看到正在聆听，随即说任务却无反应；不读/记录任何原音或语句正文，不猜题目，不归因硬件/模型服务。未取得该批内容无关实际source diagnostic，不能区分起声、封段、KWS miss、融合拒、ASR无结果或被更近声段作废。
- 随后本人另授权仅本地无Key原native诊断，同 `a55c3e8` 实际exit0：acoustic_wakes=2 / idle_returns=2，target_wakes=2 / target_idle_returns=2，acoustic_followups=2，local_complete_utterances=5，validFrames=2977，voicedFrames=848，quietFrames=2129，maxConsecutiveQuiet=290，quietGatePasses=1，onsets=16，segments=11，decodeStarted=9 / decodeAccepted=5，incompleteCount=8，last incompleteReason=empty，readerStage=waiting_tail，retireReason/source_reason=expired，attentionAccepted=0，join/release已知，真实模型、图、输入及转写持久0。本人确认看到字幕、进行了再次唤醒，字幕有不准；未评分、不收原文。证明该机同一源本地二次唤醒、五次可完整识别和正常到期能**实际**发生；这两次均弱声学注意力（非ASR与完整唤醒精确一致），只打开注意力、不采用猜测同句尾。阈值有声帧非人声准确率、incomplete末一枚举不是八次完整原因，未证明真实自然模型接收或整体ASR准确，不能由两场内容/时序不同的真人试验证明某个原因。

## 真实代码核对与最小实际软件差分

受影响精确代码在上述实际a55c与最新main（先6aa8d4a、后ce13cf7）相同：`desktop/voice/continuous.py` b8cc5e709099ec86249db78604c1cbfba6e48c42、`desktop/assistant/continuous_voice.py` 963612b88d641059a8d35498f5cd0032e86fb145、`desktop/voice/local_kws.py` c929961f0e48f8cd61f2a49ec1b03e9ba3716bdf、`desktop/voice/local_asr.py` 35d1fbf19aeb4f7e76096d24e7e3b25bfe52d3a6、`desktop/voice/kws_policy.py` 740bbb96d86efe2f7b11bbf8fbce20d8c17ebd12、`desktop/qa/native_continuous_dsh.py` ca54bd3a77895989a1c44c8f6b09e3c929411da1、`desktop/qa/native_continuous_local_recognition.py` 245605412238d7929e7da6ce2d6729f8911b4e4c；实际当前Host blob 0fee8e197376458b9c0e4df8adbd6bd9d3e76372。两factory的本地ordered-only Capture、真实LocalKWS/ASR类、90秒源、5秒无任务idle、声学弱注意力、初始静音 gate、同源start/stop/liveness均相同。每次KWS和ASR都创建新stream；source standby使epoch++、清latest/pending/已封段，不重置单调ordinal或重新开麦。实际onset under source signal gate令Host清idle_due并换同源turn；已观测到的新起声获优先，不能证明未观测的物理声或调度边界。自然模式在真正已醒的turn多原Host pause/witness/准入；首根尚无task时 `_bind_dsh_onset` 只创建本机witness。自然 `localFinals` 在实际源final或精确同句wake tail被Host接受**即时**增加，早于模型任务准入、通信、最终回执；local-only则由原本机caption worker保留后计数。本轮真人自然0不能只由DeepSeek最终回复失败解释。

当前原VAD仍30ms PCM16、RMS≥320记有声、最少4帧有声、连续30低能帧（0.9秒）封段，MAX_FRAMES245，短暂/无端点/超长不送。KWS不是逐帧立刻确认：在standby完整封口的窗口内查唯一实际声学hit，重复hit多于1拒，start≤.35s、跨度.26–2.65s等原守卫；首次醒之前的新onset可以使慢旧识别作废（保旧音不复活），未封句不推定查询。近邻连续喊名字可能聚成重复候选、同句若仅弱声学注意力其尾不猜，或低能/未足够尾静音/ASR为空；这些是已知可能软件条件而非上述真人已证归因。不要据此放宽阈值。

**实际软件差分 1/1 PASS，11.286s exit0**，云使用A原公开 `git archive f4a1ade24553163aa3651011751a59f31f5071df` / tree `980d7ec1fbdd3d1387a83092fd43ba74e27dacec` 隔离临时目录，与当前上述受影响原blob完全相同（中间仅文档进度）。原真实 `desktop.voice.test_continuous.Driver` 44100脚本PortAudio→实际Capture ordered/FIR→实际 `ContinuousSpeechSource`→两个实际 `prepare_*_session` 原Host；两个唤醒及一次随后完整查询的 **KWS/ASR为固定合成替身**，原5秒idle实际等待并保持脚本quiet，原natural真实形状内部cap/Host预约，仅在SDK exchange边界返回明确虚构结果；外部socket/HTTPS均被断言禁止。没有SDK或模型权重安装、不读真实用户语音、设备或原用户档案。
- local_only: wakes2, idle1, onsets3, segments3, kws_calls2, asr_calls3, local_final1, mock_dsh_boundary0, local_host_reply0。
- natural: wakes2, idle1, onsets3, segments3, kws_calls2, asr_calls3, local_final1, mock_dsh_boundary1, local_host_reply1（虚构边界结果）。
- 两场同一实际脚本source open1/close1, release_known true；Messages attempted=0（没有实际真假HTTP调用）、real socket/HTTPS0、真麦/API0。**没有复现确定的mode丢句缺陷**，不能将本机替身正例当真人、实际ASR质量、实际DSH真实服务或原生视觉验收。

复现关键实际脚本（同锁公开archive内运行；下例与本次实际同样逻辑，import的原Driver及fixture均精确锁定）：

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from contextlib import nullcontext
import time,json,unittest
from desktop.assistant import Assistant
from desktop.assistant.dsh import DshGateway
from desktop.host import Host
from desktop.qa.native_continuous_local_recognition import prepare_local_session
from desktop.qa.native_continuous_dsh import prepare_natural_session
from desktop.qa.test_native_live_multi_root import access
from desktop.voice.local_asr import LocalASR
from desktop.voice.local_kws import LocalKWS
from desktop.voice.kws_policy import AcousticWake
from desktop.voice.test_continuous import Driver,wait
from desktop.voice.controller import FOLLOW_SILENT_END

class Compare(TestCase):
    def one(self,natural):
        with TemporaryDirectory() as td:
            texts=iter(("你好口问","你好口问","虚构完整查询内容"))
            kws_calls=[]; asr_calls=[]; boundary=[]
            def decode(_self,pcm):
                asr_calls.append(len(pcm)); return next(texts)
            def detect(_self,pcm):
                kws_calls.append(len(pcm))
                return AcousticWake("你好叩问",.14,.75,.93) if len(kws_calls)<=2 else None
            with patch.object(LocalASR,"validate",return_value=None),patch.object(LocalKWS,"validate",return_value=None),patch.object(LocalASR,"decode_pcm16",decode),patch.object(LocalKWS,"find_pcm16",detect),patch("socket.socket",side_effect=AssertionError("no network")) as forbidden,patch("desktop.assistant.public_search_wire.HTTPSConnection",side_effect=AssertionError("no real service")) as https:
                driver=Driver(self,44100,ordered=True)
                asr=LocalASR(Path(td)/"synthetic-asr");kws=LocalKWS(Path(td)/"synthetic-kws")
                app=Assistant(Path(td)/"fiction.sqlite3")
                cap=access(confirmed=True,search_allowed=True) if natural else None
                if cap is not None:
                    cap._relay.port=12345
                    g=DshGateway("offline-fixture",fixture_port=cap.port,native_text_only=True,natural_access=cap)
                    def mock_exchange(owner,request_id,content,admit,*,current,on_progress,revision,**kwargs):
                        self.assertTrue(current());self.assertTrue(admit())
                        boundary.append((content["goal"],revision))
                        if on_progress:on_progress("handoff")
                        return "虚构本机边界替身答复"
                    exchange=patch.object(g,"_exchange",side_effect=mock_exchange)
                else:g=None;exchange=nullcontext()
                host=Host(app,dsh=g,dsh_text_only=natural)
                with exchange:
                    session,src=(prepare_natural_session(host,asr,kws) if natural else prepare_local_session(host,asr,kws))
                    try:
                        self.assertTrue(host.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
                        self.assertTrue(wait(lambda:session.view()["sourceOpened"],3))
                        for _ in range(FOLLOW_SILENT_END+10):driver.push(driver.frame(0),missing=True)
                        self.assertTrue(wait(lambda:src.diagnostic_view()["quietGatePasses"]==1,3))
                        for cycle in (1,2):
                            driver.utterance(2500,voiced=10,quiet=FOLLOW_SILENT_END+8)
                            self.assertTrue(wait(lambda:session.view()["acousticWakes"]==cycle and session.view()["awake"],3))
                            if cycle==1:
                                deadline=time.monotonic()+6
                                while session.view()["idleReturns"]<1 and time.monotonic()<deadline:
                                    for _ in range(4):driver.push(driver.frame(0),missing=True)
                                    time.sleep(.10)
                                self.assertEqual(session.view()["idleReturns"],1)
                                self.assertFalse(session.view()["awake"])
                        driver.utterance(3500,voiced=18,quiet=FOLLOW_SILENT_END+8)
                        self.assertTrue(wait(lambda:session.view()["localFinals"]>=1,3))
                        if natural:self.assertTrue(wait(lambda:session.view()["naturalReplies"]==1,3))
                        state=session.view()
                        self.assertEqual((state["acousticWakes"],state["targetWakes"],state["acousticFollowups"],state["localFinals"]),(2,2,2,1))
                        self.assertEqual(len(kws_calls),2);self.assertEqual(len(asr_calls),3)
                        self.assertEqual(boundary,[("虚构完整查询内容",1)] if natural else [])
                        self.assertEqual(driver.device.names().count("open"),1)
                        d=src.diagnostic_view()
                        print(json.dumps({"natural":natural,"wakes":state["acousticWakes"],"idle":state["idleReturns"],
                          "local_final":state["localFinals"],"segments":d["segments"],"onsets":d["onsets"],
                          "mock_dsh_boundary":len(boundary),"local_host_reply":state["naturalReplies"],
                          "messages_attempted":cap.report()["messages_attempted"] if cap else 0}),flush=True)
                    finally:
                        session.withdraw();host.begin_shutdown(wait_for_voice=True)
                        joined=session.shutdown_confirmed(3)
                        if natural:g.natural_shutdown_confirmed(3)
                    self.assertTrue(joined);self.assertTrue(src.release_known)
                    self.assertEqual(driver.device.names().count("close"),1)
                    self.assertFalse(forbidden.called);self.assertFalse(https.called)
    def test_same_source(self):
        self.one(False);self.doCleanups();self.one(True)

result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Compare))
raise SystemExit(not result.wasSuccessful())
```

实际运行 `PYTHONDONTWRITEBYTECODE=1 env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u DBUS_SESSION_BUS_ADDRESS python3 -B -`；所有输出仅聚合和虚构值。

## 下一步观察（未改生产代码）

已存在本机无Key `native_continuous_local_recognition.py --local-preview --wake-model-dir ...` 的实际同Capture入口与聚合source diagnostic。原其wake-preview exit0只验目标唤醒≥2、idle≥1、无手动attention，另需明确实际后一完整语句、本人看见正确字幕，不能以退出码代替。原真实natural launcher最后summary漏该source诊断，因此B拟另最窄白名单：source_reason、valid/voiced/quiet/maxConsecutiveQuiet、onsets/segments/quiet gate、decode started/accepted、incomplete计数/原因（如果进一步细分可固定枚举分KWS候选/弱注意力、wake miss/ASR格式/empty/stale/awake final等，不记内容），Host acousticFollowups/目标wake/idle，source join/release。不记PCM、原转写、题目、个人标识、原始异常、路径或时戳。真人只在本人明确开启且批准相应范围才验，当前真实批第二次已结束，不再次收费；本地ASR准确率与KWS鲁棒性须另以合法公开样音和可复现额外候选比较，禁止因一次实际失准盲调VAD/弱wake、添加猜测尾句、或声称真实闭环通过。
