"""Real locked SDK + real local ASR, one original Host/task; scripted audio only.

The production native text/voice/Team ceilings are unchanged. This test
constructs the original general Host with an explicitly loopback-only
gateway and fictional profile, never a real provider or device.
"""
from contextlib import closing
import hashlib
import json
import os
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave

from desktop.assistant import Assistant, delegation
from desktop.assistant.dsh import DshGateway
from desktop.assistant.test_dsh import Messages, SDK
from desktop.host import Host, make_server
from desktop.voice import mic
from desktop.voice.controller import SILENT_END, FOLLOW_SILENT_END, Utterances, voiced_pcm
from desktop.voice.local_asr import LocalASR
from desktop.voice.test_mic import PortAudio
from desktop.voice.test_controller import wait

PUBLIC_SHA = "668bf8df51a10027b84d5d8816a1ce11ae93545538dc05cfe2aa6811d399c250"
QUIET, LOUD = bytes(960), b"\x00\x04"*480


class WitnessedMessages(Messages):
    """Know that the real old loopback handler completed its attempted reply."""
    def do_POST(self):
        with self.server.call_order:
            self.server.started += 1
            index=self.server.started-1
        try:
            super().do_POST()
        finally:
            if index<len(self.server.finished):
                self.server.finished[index].set()


class ObservedLocalGateway(DshGateway):
    """Observe the real gateway's private request identity, not a replacement."""
    def __init__(self, port):
        super().__init__("offline-fixture", fixture_port=port)
        self.turns, self.children = [], []

    def _start(self):
        proc=super()._start()
        self.children.append(proc)
        return proc

    def ask(self, owner, request_id, text, admit, **scope):
        self.turns.append((request_id, scope["task_id"], scope["revision"], scope["current"]))
        return super().ask(owner, request_id, text, admit, **scope)


@unittest.skipUnless(os.environ.get("XK_POINT_ASR_MODEL") and SDK.is_dir() and shutil.which("node"),
                     "provide pinned public model and installed locked DSH SDK")
class VoiceTurn(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.model=Path(os.environ["XK_POINT_ASR_MODEL"])
        path=self.model/"test_wavs"/"0.wav"
        self.assertEqual(path.stat().st_size,179646)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),PUBLIC_SHA)
        with wave.open(str(path)) as audio:
            self.assertEqual((audio.getframerate(),audio.getnchannels(),audio.getsampwidth()),(16000,1,2))
            pcm=audio.readframes(audio.getnframes())
        self.frames=[pcm[i:i+960].ljust(960,b"\0") for i in range(0,len(pcm),960)]+[QUIET]*FOLLOW_SILENT_END
        segmenter=Utterances(followup=True)
        final,= [(i,s) for i,c in enumerate(self.frames) if (s:=segmenter.feed(c)) is not None]
        end,segment=final
        # Stop fixture delivery at the real final endpoint. This permits the
        # negative test to hold final recognition without enqueuing future
        # synthetic tail frames behind a deliberately blocked decoder.
        self.frames=self.frames[:end+1]
        verifier=LocalASR(self.model)
        self.expected=verifier.decode_pcm16(segment)
        self.assertTrue(self.expected)
        self.api=self.server(ThreadingHTTPServer(("127.0.0.1",0),WitnessedMessages))
        self.api.calls,self.api.hold=[],False
        self.api.pending,self.api.release=Event(),Event()
        self.api.call_order,self.api.started,self.api.finished=Lock(),0,[Event(),Event()]
        self.api.answer=lambda body:("合成新轮建议" if "当前有效目标" in json.dumps(body,ensure_ascii=False)
                                     else "合成旧轮建议")
        self.gateway=ObservedLocalGateway(self.api.server_port)
        self.profile=Assistant(self.root/"fictional.sqlite3")
        self.core=Host(self.profile,dsh=self.gateway,dsh_project_name="虚构声学回环")
        self.pet=self.server(make_server(self.core))
        self.driver=PortAudio()
        self.release_decode=Event()
        self.capture_lock=Lock()
        self.enterContext(patch.object(mic.Capture,"_active",self.capture_lock))
        self.addCleanup(self.cleanup_host)

    def server(self,server):
        server=self.enterContext(server)
        thread=Thread(target=server.serve_forever,args=(.01,),daemon=True)
        thread.start()
        def shut():
            server.shutdown()
            thread.join(3)
            self.assertFalse(thread.is_alive())
        self.addCleanup(shut)
        return server

    def cleanup_host(self):
        self.api.release.set()
        self.release_decode.set()
        self.core.begin_shutdown(wait_for_voice=True)
        if "open" in self.driver.names():
            self.assertTrue(self.driver.closed)
            self.assertFalse(self.capture_lock.locked())
            self.assertEqual(self.core.voice.view()["stage"],"off")
        for p in self.gateway.children:
            p.wait(timeout=5)
            self.assertIsNotNone(p.poll())

    def request(self, kind=None, *, expected=200, **fields):
        with closing(HTTPConnection("127.0.0.1",self.pet.server_port,timeout=4)) as client:
            headers={"Origin":self.pet.origin,"X-Xukong-Key":self.pet.token,"Content-Type":"application/json"}
            if kind is None:
                client.request("GET","/api/state",headers=headers)
            else:
                client.request("POST","/api/command",json.dumps({"kind":kind,**fields}),headers)
            res=client.getresponse()
            self.assertEqual(res.status,expected)
            return json.load(res)

    def await_condition(self, check, timeout=12):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            if check():return
            time.sleep(.02)
        self.fail("original Host or local SDK did not settle")

    def finish(self):
        self.await_condition(lambda:self.core.phase in ("done","error") and self.core._local_reply is None)
        s=self.request()
        self.assertEqual(s["phase"],"done")
        self.assertEqual(s.get("replySource"),"dsh_text_reply")
        return s

    def original_goal(self, *, hold=False):
        self.api.hold=hold
        self.request("text",text="DSH 虚构前一目标")
        self.await_condition(lambda:len(self.api.calls)==1)
        if hold:self.assertTrue(self.api.pending.wait(2))
        else:self.finish()
        scope=self.request()["dshTask"]
        return {k:scope[k] for k in ("taskId","revision")}

    def open_voice(self, *, block_after_real_decode=False):
        self.core.configure_voice(self.model,partials=True)
        voice=self.core.voice
        final=voice._decode
        wake=Event()
        self.decoded=Event()
        self.actual_decodes=[]
        def decode(pcm):
            if not wake.is_set():
                wake.set()
                return "你好虚空"  # explicit fixture only, NOT ASR evidence
            text=final(pcm)
            self.actual_decodes.append(text)
            self.decoded.set()
            if block_after_real_decode and not self.release_decode.wait(6):
                raise AssertionError("fixture decoder deadline")
            return text
        voice._decode=decode
        with patch.object(mic,"importlib",SimpleNamespace(import_module=lambda name:self.driver
                                                           if name=="sounddevice" else None)):
            self.request("voice_capture",enabled=True,captureRevision=0)
            self.await_condition(lambda:voice.view()["stage"]=="wake")
        self.feed([LOUD]*20+[QUIET]*SILENT_END,28)
        self.await_condition(lambda:voice.view()["stage"]=="instruction")
        self.assertTrue(wake.is_set())
        self.assertEqual(self.actual_decodes,[])
        return voice

    def feed(self, chunks, start):
        voice=self.core.voice
        for i,chunk in enumerate(chunks):
            cap=voice._capture
            self.assertIsInstance(cap,mic.Capture)
            self.driver.feed(chunk,adc=start+i*.03)
            wait(lambda:not cap._queue)

    def first_onset_then_rest(self, task):
        at=next(i for i,c in enumerate(self.frames) if voiced_pcm(c))
        self.feed(self.frames[:at+1],31)
        self.await_condition(lambda:delegation.state(self.profile, task)=="paused")
        self.assertEqual(len(self.api.calls),1, "VAD/pause must not send model data")
        self.assertIsNone(self.core._voice_draft)
        self.feed(self.frames[at+1:], 31+(at+1)*.03)

    def assert_text_only(self):
        for body in self.api.calls:
            self.assertFalse(body.get("tools"))
            for msg in body.get("messages",[]):
                if isinstance(msg.get("content"),list):
                    self.assertTrue(all(b.get("type")=="text" for b in msg["content"]))

    def test_actual_local_draft_explicit_revision_preserves_same_task_and_new_private_turn(self):
        old=self.original_goal(hold=True)
        task=delegation.latest(self.profile,"虚构声学回环")
        first=self.gateway.turns[0]
        self.open_voice()
        self.assertTrue(delegation.current(self.profile,task))  # fixture wake alone is not authority
        self.first_onset_then_rest(task)
        self.assertTrue(self.decoded.wait(3))
        self.await_condition(lambda:self.core._voice_draft is not None)
        self.assertEqual(self.actual_decodes,[self.expected])
        draft=self.request()["voiceDraft"]
        self.assertEqual((draft["text"],draft["dshTask"]),(self.expected,old))
        self.assertFalse(first[3]())
        self.assertEqual(len(self.api.calls),1)  # final and original paused scope still do not send
        confirm={"text":draft["text"],"voiceDraftId":draft["id"],**old}
        self.request("dsh_revise",expected=409,**confirm)
        self.request("take_voice_draft",draftId=draft["id"])
        self.request("take_voice_draft",expected=409,draftId=draft["id"])
        self.request("dsh_revise",expected=409,**dict(confirm,text="未确认的不同内容"))
        self.request("dsh_revise",expected=409,**dict(confirm,revision=old["revision"]+1))
        self.assertEqual(len(self.api.calls),1)
        # Only this synthetic, exact explicit manual correction reaches the
        # real lock SDK. Public sample text is not claimed to be an order.
        self.api.hold=False
        self.request("dsh_revise",**confirm)
        current=self.finish()
        new=delegation.latest(self.profile,"虚构声学回环")
        self.assertEqual((new.task_id,new.revision,new.source,new.goal),
                         (task.task_id, task.revision+1,"voice",self.expected))
        self.assertEqual(len(self.api.calls),2)
        self.assertEqual(len(self.gateway.turns),2)
        second=self.gateway.turns[1]
        self.assertNotEqual(first[0],second[0])  # original private _LocalReply.id
        self.assertEqual(first[1:3],(task.task_id,task.revision))
        self.assertEqual(second[1:3],(task.task_id,task.revision+1))
        payload=json.dumps(self.api.calls[1]["messages"],ensure_ascii=False)
        self.assertIn(self.expected,payload)
        self.assertIn("当前有效目标",payload)
        self.assertIn("虚构前一目标",payload)
        self.assertNotIn(first[0],payload);self.assertNotIn(task.task_id,payload)
        self.assert_text_only()
        # Release the actual previously blocked response only after the
        # correction settled. It must not replace the new visible state.
        self.api.release.set()
        self.assertTrue(self.api.finished[0].wait(3))
        self.request("dsh_revise",expected=409,**confirm)
        self.request("dsh_stop",expected=409,**old)
        self.assertIn("合成新轮建议",current["detail"])
        self.assertEqual(self.request()["detail"],current["detail"])
        self.assertEqual(len(self.api.calls),2)

    def test_actual_decoded_old_voice_after_stop_cannot_join_same_or_successor_turn(self):
        old=self.original_goal()
        task=delegation.latest(self.profile,"虚构声学回环")
        voice=self.open_voice(block_after_real_decode=True)
        self.first_onset_then_rest(task)
        self.assertTrue(self.decoded.wait(3))
        self.assertEqual(self.actual_decodes,[self.expected])
        self.assertIsNone(self.request()["voiceDraft"])
        self.request("dsh_stop",**old)
        self.assertIsNone(delegation.latest(self.profile,"虚构声学回环"))
        self.assertEqual(len(self.api.calls),1)
        # Explicit different text is allowed to create a successor. The
        # delayed local ASR result is neither its correction nor a new send.
        self.request("text",text="DSH 新任务 虚构后继目标")
        current=self.finish()
        new=delegation.latest(self.profile,"虚构声学回环")
        self.assertNotEqual(new.task_id,task.task_id)
        self.release_decode.set()
        self.await_condition(lambda:voice.view()["stage"]=="wake")
        self.assertIsNone(self.request()["voiceDraft"])
        self.assertEqual(len(self.api.calls),2)
        self.assertEqual(len(self.gateway.turns),2)
        self.assertNotIn(self.expected,json.dumps(self.api.calls[1]["messages"],ensure_ascii=False))
        self.assertEqual(self.request()["detail"],current["detail"])
        self.assert_text_only()
