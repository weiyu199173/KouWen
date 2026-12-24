"""In-memory perception substitute -> original explicit complete source gate.

Original Host/SQLite and owned synthetic HTTPS only. Explicit synthetic
ordered source marks and normalized provider input events; no real ASR,
KWS, SDK, provider, audio hardware, screen, input or persisted raw data.
"""
import shutil
import time
import unittest
from unittest.mock import patch

from desktop.assistant.realtime_perception import MemoryRealtimeTransport,RealtimePerception,AudioChunk,InputEvent,FRAME_BYTES
from desktop.assistant.public_search_wire import MODEL_PATH,_dump
from desktop.assistant.test_public_search_wire import wire_body
from desktop.qa import test_native_natural_next_root as fixture


@unittest.skipUnless(shutil.which("openssl"),"owned TLS fixture requires openssl")
class OriginalHostPerception(unittest.TestCase):
    marks=fixture.NextRoot.marks
    wake=fixture.NextRoot.wake
    wait=fixture.NextRoot.wait

    def test_only_explicit_complete_current_input_candidate_enters_original_dsh(self):
        fixture.NextRoot.setUp(self)
        def exchange(owner,request_id,content,admit,*,current,on_progress,**kw):
            self.assertTrue(admit());self.assertTrue(current())
            t=self.access._active
            self.access._relay._request(MODEL_PATH,t.token,_dump(wire_body(content["goal"])))
            return "合成模型创作：落日的短剧。"
        self.enterContext(patch.object(self.h.dsh,"_exchange",side_effect=exchange))
        self.wake()
        self.assertTrue(self.session.view()["awake"])
        n,start,onset,end=self.marks()
        self.assertTrue(self.session.on_onset(self.source,n,onset))
        owner,epoch,receipt,endpoint=object(),object(),object(),object()
        transport=MemoryRealtimeTransport()
        pcm=b"\x22\x00"*(FRAME_BYTES//2)
        def current(src,e):
            return src is self.source and e is epoch and self.live and self.session.view()["awake"]
        def activity(a):
            return a.source is self.source and a.epoch is epoch and a.ordinal==n and self.latest==n
        def frame(c):return c.receipt is receipt and c.pcm==pcm
        # Trusted synthetic original end witness; no provider text may
        # supply its own local endpoint or promote raw input.
        def endpoint_current(a,last,proof):return activity(a) and last==13 and proof is endpoint
        p=RealtimePerception(transport,owner=owner,source=self.source,epoch=epoch,current=current,
             activity_current=activity,frame_current=frame,endpoint_current=endpoint_current,
             retire_ingress=lambda:True,deadline=time.monotonic()+20,max_frames=8)
        self.addCleanup(p.revoke,owner)
        self.assertTrue(p.start(owner,confirmed=True,awake=True))
        a=p.begin(owner,n,10);self.assertIsNotNone(a);transport.take_sent()
        for i in range(10,14):
            self.assertTrue(p.send_audio(owner,AudioChunk(a,i,pcm,receipt)))
            self.assertEqual(transport.take_sent().pcm,pcm)
        self.assertTrue(transport.inject(InputEvent(a,1,"input_partial","写一个")))
        self.assertFalse(p.poll(owner).final)
        self.assertIsNone(p.take_final(owner,a))
        self.assertTrue(p.seal(owner,a,13,endpoint));transport.take_sent()
        self.assertTrue(transport.inject(InputEvent(a,2,"input_final","写一个日落短剧")))
        self.assertIsNone(p.poll(owner))
        self.assertIsNone(self.h._dsh_task)
        self.assertEqual(self.access.report()["bound_turns"],0)
        self.assertEqual(self.srv.model_calls,[])
        final=p.take_final(owner,a)
        self.assertTrue(final.final)
        self.assertTrue(p.candidate_current(owner,final))
        self.assertIsNone(p.take_final(owner,a))
        self.assertEqual(self.srv.model_calls,[]) # receipt itself never dispatches
        # The exact original trusted continuous owner supplies its own
        # genuine fixture onset/final marks, not provider-chosen task ids.
        self.assertTrue(self.session.on_final(self.source,n,start,end,final.text))
        self.wait(lambda:self.session.view()["naturalReplies"]==1)
        self.assertFalse(self.session.on_final(self.source,n,start,end,final.text))
        self.assertEqual(self.h._dsh_task.goal,"写一个日落短剧")
        self.assertEqual(self.h._dsh_task.revision,1)
        self.assertEqual(self.h.snapshot()["replySource"],"dsh_text_reply")
        self.assertEqual((self.access.report()["bound_turns"],self.access.report()["messages_validated"]),(1,1))
        self.assertEqual(len(self.srv.model_calls),1)
        self.assertEqual(self.srv.search_calls,[])
        self.assertIsNone(self.h._pet_preview._platform)
        self.assertEqual(p.report()["completeCandidates"],1)
        p.revoke(owner)
