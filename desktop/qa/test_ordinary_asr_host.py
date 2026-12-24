"""Ordinary whole-WAV fixture -> original complete-source/DSH acceptance.

This first layer uses trusted synthetic original source marks. It deliberately
does not claim the native Capture-to-snapshot seam, actual ASR, locked SDK,
real device, model, or screen. The next joint test uses the real source
segmentation lane. Existing original Host, SQLite, bounded owned HTTPS.
"""
import shutil
import time
import unittest
from unittest.mock import patch

from desktop.assistant.ordinary_asr import BatchSnapshot,MemoryAsrHTTP,OrdinaryASRFixture
from desktop.assistant.test_ordinary_asr import audio,inspect,reply
from desktop.assistant.public_search_wire import MODEL_PATH,_dump
from desktop.assistant.test_public_search_wire import wire_body
from desktop.qa import test_native_natural_next_root as fixture


@unittest.skipUnless(shutil.which("openssl"),"owned TLS fixture requires openssl")
class OriginalHostOrdinaryASR(unittest.TestCase):
    marks=fixture.NextRoot.marks
    wake=fixture.NextRoot.wake
    wait=fixture.NextRoot.wait

    def test_complete_only_enters_same_original_dsh(self):
        fixture.NextRoot.setUp(self)
        def exchange(owner,request_id,content,admit,*,current,on_progress,**kw):
            self.assertTrue(admit());self.assertTrue(current())
            t=self.access._active
            self.access._relay._request(MODEL_PATH,t.token,_dump(wire_body(content["goal"])))
            return "合成模型创作：落日的短剧。"
        self.enterContext(patch.object(self.h.dsh,"_exchange",side_effect=exchange))
        self.wake()
        n,start,onset,end=self.marks()
        self.assertTrue(self.session.on_onset(self.source,n,onset))
        owner,epoch=object(),object()
        offered=[]
        def receiver(r):
            pcm=inspect(r);offered.append(pcm)
            return reply("fixture-"+str(len(offered)),len(pcm)//960,
                         "写一个" if len(offered)==1 else "写一个日落短剧")
        current=lambda s,e:s is self.source and e is epoch and self.live and self.session.view()["awake"]
        activity_current=lambda a:a.source is self.source and a.epoch is epoch and a.ordinal==n and self.latest==n
        receipt=[None]
        # The witness includes the complete original marks and exact PCM;
        # here it is a trusted synthetic source, not a provider JSON field.
        def snapshot_current(s):return s is receipt[0] and activity_current(s.activity)
        p=OrdinaryASRFixture(MemoryAsrHTTP(receiver),owner=owner,source=self.source,epoch=epoch,
            current=current,activity_current=activity_current,snapshot_current=snapshot_current,
            retire_ingress=lambda:True,deadline=time.monotonic()+20,preview=True)
        self.addCleanup(p.revoke,owner)
        self.assertTrue(p.start(owner,confirmed=True,awake=True))
        a=p.begin(owner,n,10)
        self.assertIsNotNone(a)
        receipt[0]=BatchSnapshot(a,False,10,43,audio(34),object())
        self.assertTrue(p.submit(owner,receipt[0]))
        caption=p.run_one(owner);self.assertFalse(caption.final)
        self.assertTrue(p.caption_current(owner,caption))
        self.assertIsNone(p.take_final(owner,a))
        self.assertEqual(self.access.report()["bound_turns"],0)
        self.assertIsNone(self.h._dsh_task);self.assertEqual(self.srv.model_calls,[])
        receipt[0]=BatchSnapshot(a,True,10,59,audio(50),(start,end))
        self.assertTrue(p.submit(owner,receipt[0]));self.assertIsNone(p.run_one(owner))
        self.assertFalse(p.caption_current(owner,caption));self.assertEqual(self.srv.model_calls,[])
        final=p.take_final(owner,a)
        self.assertTrue(p.candidate_current(owner,final))
        self.assertIsNone(p.take_final(owner,a));self.assertEqual(self.srv.model_calls,[])
        self.assertTrue(self.session.on_final(self.source,n,*receipt[0].receipt,final.text))
        self.wait(lambda:self.session.view()["naturalReplies"]==1)
        self.assertFalse(self.session.on_final(self.source,n,start,end,final.text))
        self.assertEqual(self.h._dsh_task.goal,"写一个日落短剧")
        self.assertEqual(self.h._dsh_task.revision,1)
        self.assertEqual(self.h.snapshot()["replySource"],"dsh_text_reply")
        self.assertEqual((self.access.report()["bound_turns"],self.access.report()["messages_validated"]),(1,1))
        self.assertEqual((len(self.srv.model_calls),len(self.srv.search_calls)),(1,0))
        self.assertIsNone(self.h._pet_preview._platform)
        self.assertEqual(offered,[audio(34),audio(50)])
        self.assertEqual((p.report()["attempts"],p.report()["validated"],p.report()["completeCandidates"]),(2,2,1))
