"""Genuine early ordinary speech over the original ordered Capture and
CompanionHost, with a separate owned signed provider-peer stand-in.
No real audio, device or API. Never converts an unsealed preview to a task.
"""
import hashlib,json,threading,socket
from unittest.mock import patch
from desktop.native.test_ordinary_mic_click import NativeClickActualHost
from desktop.assistant.test_official_ordinary_voice_host import _Multiplex
from desktop.assistant.test_official_ordinary_voice import Listener,Peer
from desktop.assistant.test_official_ordinary_link import OrdinaryPeer
from desktop.assistant.official_desktop_link import _json,_mac
from desktop.voice.test_continuous import wait

class PreviewPeer(Peer):
    def __init__(self,case):
        self.g=json.loads((case.link.root/"speech-preview-grant.json").read_bytes())
        self.link,self.case,self.hold=case.link,case,case.hold;self.closed=False
        g=self.g
        self.reply=_json(dict(kind="speech-ready",nonce=g["nonce"],requestId=g["requestId"],protocol="kouwen-speech-v1",
            proof=_mac(self.link.secret,["kouwen-speech-ready-v1",g["nonce"],g["requestId"],g["epoch"],g["ordinal"],g["audioHash"]])))+b"\n"
        # Different authenticated grant domain, not old P7/full channel.
        fields=("nonce","expiresAtMs","requestId","epoch","ordinal","frames","audioHash")
        case.assertEqual(g["mac"],_mac(case.link.secret,["kouwen-speech-preview-grant-v1",*(g[k] for k in fields)]))
    def sendall(self,audio):
        self.case.preview_uploads.append(self.g)
        if self.case.unknown_preview:
            self.case.uploads.append(self.g);raise OSError("fictional unknown response")
        return super().sendall(audio)

class PreviewListener(Listener):
    def accept(self):return PreviewPeer(self.case),None

class PreviewMultiplex(_Multiplex):
    def bind(self,path):
        from pathlib import Path
        if Path(path).name=="speech-preview.sock":
            self.inner=PreviewListener(self.case.link,self.case);self.inner.bind(path)
        else:super().bind(path)

class EarlyOrdinary(NativeClickActualHost):
    def setUp(self):
        super().setUp()
        self.preview_uploads=[];self.unknown_preview=False
        p=self.root/"speech-preview-status.json"
        p.write_bytes(_json(dict(kind="speech-preview-status",ready=True,
            proof=_mac(self.link.secret,["kouwen-speech-preview-status-v1",True]))));p.chmod(0o600)
        self.enterContext(patch.object(self.link,"_same_peer",side_effect=lambda p:type(p) in (Peer,PreviewPeer,OrdinaryPeer)))
        self.enterContext(patch.object(socket,"socket",side_effect=lambda *_:PreviewMultiplex(self)))
    def prefix(self):
        for _ in range(12):self.driver.push(self.driver.frame(3500))
        for _ in range(20):self.driver.push(self.driver.frame(0))
        self.assertTrue(wait(lambda:len(self.preview_uploads)==1))
    def finish_tail(self):
        for _ in range(20):self.driver.push(self.driver.frame(0))

    def test_real_pre_endpoint_preview_is_not_task_until_exact_same_pcm_hard_final(self):
        self.open();self.prefix()
        self.assertTrue(wait(lambda:self.c.capture_view().get("partial") is not None))
        self.assertEqual(self.tasks,[])
        self.assertFalse((self.root/"speech-preview-seal.json").exists())
        self.assertEqual(self.c._source.diagnostic_view()["segments"],0)
        partial=self.c.capture_view()["partial"]
        self.finish_tail();self.settled(1)
        self.assertEqual(len(self.uploads),1)
        seal=json.loads((self.root/"speech-preview-seal.json").read_bytes())
        g=self.preview_uploads[0]
        self.assertEqual(seal["audioHash"],g["audioHash"])
        fields=("kind","nonce","requestId","epoch","ordinal","frames","audioHash","goalHash")
        self.assertEqual(seal["mac"],_mac(self.link.secret,["kouwen-speech-preview-seal-v1",*(seal[k] for k in fields)]))
        self.assertEqual(seal["goalHash"],hashlib.sha256(partial.encode()).hexdigest())
        self.assertEqual(self.tasks[0].peer.goal,partial)
        self.assertNotIn("partial",self.c.capture_view())

    def test_resumed_speech_invalidates_preview_and_sends_distinct_complete_once(self):
        self.open();self.prefix();self.assertTrue(wait(lambda:self.c.capture_view().get("partial") is not None))
        self.assertEqual(self.tasks,[])
        for _ in range(12):self.driver.push(self.driver.frame(5000))
        self.assertTrue(wait(lambda:self.c.capture_view().get("partial") is None))
        for _ in range(40):self.driver.push(self.driver.frame(0))
        self.settled(1)
        self.assertEqual(len(self.preview_uploads),1);self.assertEqual(len(self.uploads),2)
        self.assertNotEqual(self.uploads[0]["audioHash"],self.uploads[1]["audioHash"])
        self.assertFalse((self.root/"speech-preview-seal.json").exists())
        self.assertEqual(self.tasks[0].peer.arm["speech"]["requestId"],self.uploads[1]["requestId"])

    def test_unknown_same_pcm_preview_no_automatic_retry_or_task(self):
        self.open();self.unknown_preview=True;self.prefix()
        self.assertTrue(wait(lambda:self.c._preview_result is not None))
        self.finish_tail()
        self.assertTrue(wait(lambda:self.c.capture_view()["ordinaryStage"]=="asr_unconfirmed"))
        self.assertEqual(len(self.uploads),1);self.assertEqual(self.tasks,[])
        self.assertFalse((self.root/"speech-preview-seal.json").exists())

    def test_explicit_mute_during_preview_stops_source_no_seal_or_task(self):
        self.open();self.hold=threading.Event();self.prefix()
        self.assertTrue(wait(lambda:len(self.uploads)==1))
        self.assertTrue(self.c.request_capture(False,self.c.capture_view()["captureRevision"]))
        self.hold.set();self.assertTrue(self.c.join(2));self.assertTrue(self.c._source.release_known)
        self.assertEqual(len(self.uploads),1);self.assertEqual(self.tasks,[])
        self.assertFalse((self.root/"speech-preview-seal.json").exists())

    def test_actual_complete_120_second_pcm_not_old_20_second_truncation(self):
        self.open()
        for _ in range(3995):self.driver.push(self.driver.frame(3500))
        for _ in range(42):self.driver.push(self.driver.frame(0))
        self.settled(1)
        self.assertEqual(len(self.uploads),1)
        self.assertEqual(self.uploads[0]["frames"],4000)
        self.assertEqual(self.driver.device.names().count("open"),1)

    def test_actual_over_limit_never_submits_half_sentence_later_fresh_input_works(self):
        self.open()
        for _ in range(4010):self.driver.push(self.driver.frame(3500))
        self.assertTrue(wait(lambda:self.c.capture_view()["ordinaryStage"]=="too_long",seconds=8))
        self.assertEqual(self.uploads,[]);self.assertEqual(self.tasks,[])
        for _ in range(50):self.driver.push(self.driver.frame(0))
        self.assertTrue(wait(lambda:self.driver.index==self.driver.scheduled,seconds=3))
        self.assertEqual(self.tasks,[]);self.assertEqual(self.uploads,[])
        self.prefix();self.finish_tail();self.settled(1)
        self.assertEqual(len(self.uploads),1)
        self.assertLess(self.uploads[0]["frames"],4000)
        self.assertEqual(self.driver.device.names().count("open"),1)

    def test_diagnostic_ring_only_fixed_counts_not_partial_or_goal_or_pcm(self):
        self.open();self.prefix()
        self.assertTrue(wait(lambda:self.c.capture_view().get("partial") is not None))
        partial=self.c.capture_view()["partial"]
        self.finish_tail();self.settled(1)
        self.assertTrue(self.c.request_capture(False,self.c.capture_view()["captureRevision"]))
        self.assertTrue(self.c.join(2))
        x=self.c.diagnostic_history();raw=json.dumps(x,ensure_ascii=False)
        self.assertNotIn(partial,raw);self.assertNotIn(self.link.secret,raw)
        self.assertNotIn("audioHash",raw);self.assertNotIn("requestId",raw)
        self.assertLessEqual(len(x["events"]),48)
        self.assertEqual(x["current"]["stage"],"off")
        self.assertTrue(any(e["ordinaryDiagnostic"].get("onsets",0)>=1 for e in x["events"]))
        self.assertTrue(any(e["ordinaryDiagnostic"].get("decodeAccepted",0)==1 for e in x["events"]))
        x["current"]["ordinaryDiagnostic"]["onsets"]=-1
        self.assertNotEqual(self.c.diagnostic_history()["current"]["ordinaryDiagnostic"]["onsets"],-1)

    def test_actual_hard_final_survives_isolated_post_endpoint_noise(self):
        # Previously a single loud click after a complete utterance withdrew
        # that actual pending ASR, though the click could never be a new turn.
        (self.root/"speech-preview-status.json").unlink()
        self.open();self.hold=threading.Event();self.say()
        self.assertTrue(wait(lambda:len(self.uploads)==1))
        self.driver.push(self.driver.frame(5000))
        for _ in range(45):self.driver.push(self.driver.frame(0))
        try:
            self.assertTrue(wait(lambda:self.driver.index==self.driver.scheduled))
            self.assertEqual(self.c._source.diagnostic_view()["onsets"],1)
        finally:self.hold.set()
        self.settled(1);self.assertEqual(len(self.uploads),1)

    def test_actual_credible_new_utterance_retires_old_inflight_final(self):
        (self.root/"speech-preview-status.json").unlink()
        self.open();self.hold=threading.Event();self.say()
        self.assertTrue(wait(lambda:len(self.uploads)==1))
        old=self.uploads[0]
        try:
            for _ in range(10):self.driver.push(self.driver.frame(5100))
            self.assertTrue(wait(lambda:self.c._source.diagnostic_view()["onsets"]==2))
            self.assertEqual(self.tasks,[])
        finally:self.hold.set()
        for _ in range(45):self.driver.push(self.driver.frame(0))
        self.settled(1)
        self.assertEqual(len(self.uploads),2)
        self.assertNotEqual(old["audioHash"],self.uploads[1]["audioHash"])
        self.assertEqual(self.tasks[0].peer.arm["speech"]["requestId"],self.uploads[1]["requestId"])
