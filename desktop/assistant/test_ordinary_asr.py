"""Owned in-memory HTTP protocol and original source receipt contracts."""
import io
import json
import threading
import time
import unittest
import wave

from desktop.assistant.ordinary_asr import (
    BatchSnapshot,FixtureRequest,FixtureResponse,MemoryAsrHTTP,OrdinaryASRFixture,
    MAX_SEGMENT_FRAMES,MAX_UPLOAD_FRAMES,MAX_ROUNDED_SECONDS,FRAME_BYTES,PATH,_PREFIX,_SUFFIX,
)


def audio(frames,byte=b"\x11\x00"):
    return byte*(frames*FRAME_BYTES//2)


def inspect(request):
    assert type(request) is FixtureRequest and request.method=="POST" and request.path==PATH
    headers=dict(request.headers)
    assert len(headers)==3 and headers["Authorization"]=="Bearer offline-fixture-asr"
    assert headers["Content-Type"].startswith("multipart/form-data; boundary=")
    assert int(headers["Content-Length"])==len(request.body)
    assert request.body.startswith(_PREFIX) and request.body.endswith(_SUFFIX)
    assert request.body.count(b'name="file"')==1
    wav=request.body[len(_PREFIX):-len(_SUFFIX)]
    with wave.open(io.BytesIO(wav),"rb") as f:
        assert (f.getnchannels(),f.getsampwidth(),f.getframerate(),f.getcomptype())==(1,2,16000,"NONE")
        pcm=f.readframes(f.getnframes())
    assert len(wav)==44+len(pcm)
    return pcm


def reply(id,frames,text="合成识别",status=200):
    return FixtureResponse(status,"application/json",json.dumps(
        {"request_id":id,"text":text,"duration_ms":frames*30},ensure_ascii=False).encode())


class Harness:
    def __init__(self,receiver=None,**limits):
        self.owner,self.source,self.epoch=object(),object(),object()
        self.alive=True;self.ordinal=0;self.source_retired=0;self.receipts=[];self.sealed=None
        self.calls=[]
        def receive(request):
            pcm=inspect(request);self.calls.append(pcm)
            return receiver(request) if receiver else reply("synthetic-"+str(len(self.calls)),len(pcm)//FRAME_BYTES)
        self.http=MemoryAsrHTTP(receive)
        self.p=OrdinaryASRFixture(self.http,owner=self.owner,source=self.source,epoch=self.epoch,
            current=lambda s,e:self.alive and s is self.source and e is self.epoch,
            activity_current=lambda a:a.source is self.source and a.epoch is self.epoch and a.ordinal==self.ordinal,
            snapshot_current=self.current,retire_ingress=self.retire,
            deadline=time.monotonic()+30,**limits)

    def retire(self):self.source_retired+=1;return True

    def current(self,s):
        # Real adapter must bind exact PCM and source object, not just lane
        # current. This test witness emulates an original immutable receipt.
        return (self.alive and s.activity.ordinal==self.ordinal
                and any(s is x for x in self.receipts)
                and (self.sealed is None or self.sealed is s))

    def start(self):return self.p.start(self.owner,confirmed=True,awake=True)

    def begin(self,n,first=10):
        self.ordinal=n;self.receipts=[];self.sealed=None
        return self.p.begin(self.owner,n,first)

    def snapshot(self,a,frames,*,complete=False,pcm=None,last=None):
        s=BatchSnapshot(a,complete,a.first_sequence,last or a.first_sequence+frames-1,
                        audio(frames) if pcm is None else pcm,object())
        self.receipts.append(s)
        if complete:self.sealed=s
        return s

    def send(self,s):return self.p.submit(self.owner,s)
    def run(self):return self.p.run_one(self.owner)


class OrdinaryFixtureTest(unittest.TestCase):
    def h(self,*args,**kw):
        h=Harness(*args,**kw);self.addCleanup(h.p.revoke,h.owner);return h

    def test_explicit_awake_and_receiver_type(self):
        h=self.h()
        self.assertFalse(h.p.start(object(),confirmed=True,awake=True))
        self.assertFalse(h.p.start(h.owner,confirmed=True,awake=False))
        self.assertFalse(h.p.start(h.owner,confirmed=False,awake=True))
        self.assertEqual(h.calls,[])
        self.assertTrue(h.start());self.assertFalse(h.start())
        self.assertIsNone(h.p.begin(object(),1,1))
        self.assertEqual(h.p.report()["attempts"],0)
        h.p.revoke(h.owner);self.assertFalse(h.start())
        self.assertEqual(h.source_retired,1)

    def test_whole_final_multipart_actual_wav_and_one_candidate(self):
        h=self.h();h.start();a=h.begin(1)
        s=h.snapshot(a,65,complete=True)
        self.assertTrue(h.send(s));self.assertIsNone(h.p.take_final(h.owner,a))
        self.assertIsNone(h.run());self.assertEqual(h.calls,[s.pcm])
        candidate=h.p.take_final(h.owner,a)
        self.assertTrue(candidate.final);self.assertEqual(candidate.text,"合成识别")
        self.assertTrue(h.p.candidate_current(h.owner,candidate))
        self.assertIsNone(h.p.take_final(h.owner,a));self.assertFalse(h.send(s))
        h.run();self.assertEqual(len(h.calls),1)
        self.assertEqual(h.p.report()["uploadMs"],1950)
        self.assertEqual(h.p.report()["roundedUploadSeconds"],2)
        self.assertEqual(h.p.report()["completeCandidates"],1)
        h.begin(2);self.assertFalse(h.p.candidate_current(h.owner,candidate))

    def test_prefix_cumulative_not_stream_and_independent_rounding(self):
        h=self.h(preview=True);h.start();a=h.begin(1)
        p=h.snapshot(a,34);self.assertTrue(h.send(p))
        caption=h.run();self.assertFalse(caption.final)
        self.assertTrue(h.p.caption_current(h.owner,caption))
        self.assertIsNone(h.p.take_final(h.owner,a))
        f=h.snapshot(a,35,complete=True);self.assertTrue(h.send(f))
        self.assertFalse(h.p.caption_current(h.owner,caption));h.run()
        self.assertEqual(h.calls,[p.pcm,f.pcm]);self.assertIsNotNone(h.p.take_final(h.owner,a))
        report=h.p.report()
        self.assertEqual((report["attempts"],report["validated"],report["prefixAttempts"],
            report["finalAttempts"],report["uploadFrames"],report["uploadMs"],
            report["roundedUploadSeconds"]),(2,2,1,1,69,2070,4))
        self.assertEqual(report["uploadBytes"],len(p.pcm)+len(f.pcm)+2*(44+len(_PREFIX)+len(_SUFFIX)))
        a2=h.begin(2);self.assertFalse(h.send(h.snapshot(a2,34)))  # only one attempted prefix per batch
        self.assertTrue(h.send(h.snapshot(a2,50,complete=True)));h.run()

    def test_unstarted_prefix_superseded_by_exact_final(self):
        h=self.h(preview=True);h.start();a=h.begin(1)
        self.assertTrue(h.send(h.snapshot(a,34)))
        f=h.snapshot(a,40,complete=True);self.assertTrue(h.send(f));h.run()
        self.assertEqual(h.calls,[f.pcm]);self.assertEqual(h.p.report()["prefixAttempts"],0)
        self.assertIsNotNone(h.p.take_final(h.owner,a))

    def test_late_preview_after_final_seal_not_displayed(self):
        entered,release=threading.Event(),threading.Event();observations=[]
        def receiver(request):
            n=len(inspect(request))//FRAME_BYTES
            if n==34:
                entered.set()
                if not release.wait(2):raise TimeoutError
            return reply("id-"+str(n),n)
        h=self.h(receiver,preview=True);h.start();a=h.begin(1)
        self.assertTrue(h.send(h.snapshot(a,34)))
        t=threading.Thread(target=lambda:observations.append(h.run()),daemon=True);t.start()
        self.addCleanup(release.set);self.assertTrue(entered.wait(1))
        f=h.snapshot(a,61,complete=True);self.assertTrue(h.send(f))
        self.assertIsNone(h.run())  # no second in-flight request
        release.set();t.join(2);self.assertFalse(t.is_alive())
        self.assertEqual(observations,[None]);self.assertEqual(h.p.report()["discardedReplies"],1)
        self.assertEqual(h.p.report()["validated"],1)
        h.run();self.assertEqual(h.p.report()["validated"],2)
        self.assertIsNotNone(h.p.take_final(h.owner,a))

    def test_old_activity_reply_cannot_overwrite_new(self):
        entered,release=threading.Event(),threading.Event()
        def receiver(request):
            n=len(inspect(request))//FRAME_BYTES
            if n==36:
                entered.set()
                if not release.wait(2):raise TimeoutError
            return reply("id-"+str(n),n)
        h=self.h(receiver);h.start();a=h.begin(1)
        h.send(h.snapshot(a,36,complete=True))
        t=threading.Thread(target=h.run,daemon=True);t.start()
        self.addCleanup(release.set);self.assertTrue(entered.wait(1))
        b=h.begin(2,100);h.send(h.snapshot(b,42,complete=True))
        release.set();t.join(2);self.assertFalse(t.is_alive())
        self.assertIsNone(h.p.take_final(h.owner,a))
        h.run();self.assertIsNotNone(h.p.take_final(h.owner,b))
        self.assertEqual(h.p.report()["discardedReplies"],1)

    def test_exact_source_identity_and_prefix_contents(self):
        h=self.h(preview=True);h.start();a=h.begin(1)
        p=h.snapshot(a,34)
        forged=BatchSnapshot(a,False,p.first_sequence,p.last_sequence,p.pcm,p.receipt)
        self.assertFalse(h.send(forged));self.assertEqual(h.calls,[])
        self.assertTrue(h.send(p));h.run()
        bad=h.snapshot(a,45,complete=True,pcm=audio(45,b"\x22\x00"))
        self.assertFalse(h.send(bad));self.assertEqual(h.p.report()["reason"],"snapshot_invalid")
        self.assertEqual(len(h.calls),1)
        self.assertIsNone(h.p.take_final(h.owner,a))

    def test_unknown_and_rejected_are_not_retried(self):
        for response in (None,FixtureResponse(503,"application/json",b"{}"),
                         FixtureResponse(408,"application/json",b"{}")):
            with self.subTest(status=getattr(response,"status",None)):
                h=self.h(lambda _:response);h.start();a=h.begin(1)
                f=h.snapshot(a,40,complete=True);self.assertTrue(h.send(f));h.run();h.run()
                self.assertFalse(h.send(f));self.assertEqual(len(h.calls),1)
                self.assertEqual(h.p.report()["attempts"],1);self.assertEqual(h.p.report()["validated"],0)
                self.assertTrue(h.p.report()["retired"]);self.assertEqual(h.source_retired,1)

    def test_strict_response_and_duplicate_id(self):
        for bad in (FixtureResponse(200,"application/json",b'{"request_id":"a","text":"x","duration_ms":1200,"duration_ms":1200}'),
                    FixtureResponse(200,"text/html",b"secret"),
                    reply("id",39),reply("id",40,text="x\n"),
                    reply("id",40,text=""),reply("id",40,text="x"*321),
                    FixtureResponse(200,"application/json",b'{"request_id":"x","text":"x","duration_ms":1200,"tool":{}}')):
            h=self.h(lambda _:bad);h.start();a=h.begin(1)
            h.send(h.snapshot(a,40,complete=True));h.run()
            self.assertTrue(h.p.report()["retired"]);self.assertEqual(h.p.report()["validated"],0)
        h=self.h(lambda request:reply("same-id",len(inspect(request))//FRAME_BYTES),preview=True)
        h.start();a=h.begin(1);h.send(h.snapshot(a,34));h.run()
        h.send(h.snapshot(a,40,complete=True));h.run()
        self.assertEqual(h.p.report()["validated"],1)
        self.assertEqual(h.p.report()["reason"],"protocol_invalid")
        self.assertIsNone(h.p.take_final(h.owner,a))

    def test_revocation_and_disconnect_while_request_held(self):
        for disconnect in (False,True):
            entered,release=threading.Event(),threading.Event()
            def receiver(_):
                entered.set()
                if not release.wait(2):raise TimeoutError
                return reply("id",40)
            h=self.h(receiver);h.start();a=h.begin(1);h.send(h.snapshot(a,40,complete=True))
            t=threading.Thread(target=h.run,daemon=True);t.start();self.addCleanup(release.set)
            self.assertTrue(entered.wait(1))
            if disconnect:h.http.disconnect()
            else:self.assertTrue(h.p.revoke(h.owner,"muted"))
            release.set();t.join(2);self.assertFalse(t.is_alive())
            self.assertIsNone(h.p.take_final(h.owner,a));h.run()
            self.assertEqual((h.p.report()["attempts"],h.p.report()["validated"]),(1,0))
            self.assertTrue(h.p.report()["retired"]);self.assertEqual(h.source_retired,1)

    def test_optional_prefix_cannot_steal_final_allowance(self):
        for limits in (dict(max_attempts=1),dict(max_rounded_seconds=8),
                       dict(max_upload_frames=MAX_SEGMENT_FRAMES)):
            h=self.h(preview=True,**limits);h.start();a=h.begin(1)
            self.assertFalse(h.send(h.snapshot(a,34)))
            f=h.snapshot(a,MAX_SEGMENT_FRAMES,complete=True)
            self.assertTrue(h.send(f));h.run();self.assertIsNotNone(h.p.take_final(h.owner,a))
            self.assertEqual(h.calls,[f.pcm]);self.assertEqual(h.p.report()["roundedUploadSeconds"],8)

    def test_global_cap_no_fourth_activity_and_exact_hard_limits(self):
        h=self.h(preview=True);h.start()
        for n in range(1,4):
            a=h.begin(n,n*500)
            if n==1:
                h.send(h.snapshot(a,MAX_SEGMENT_FRAMES));h.run()
            h.send(h.snapshot(a,MAX_SEGMENT_FRAMES,complete=True));h.run()
            self.assertIsNotNone(h.p.take_final(h.owner,a))
        report=h.p.report()
        self.assertEqual((report["attempts"],report["uploadFrames"],report["roundedUploadSeconds"]),
                         (4,MAX_UPLOAD_FRAMES,MAX_ROUNDED_SECONDS))
        self.assertIsNone(h.begin(4,2000));self.assertTrue(h.p.report()["retired"])
        self.assertEqual(len(h.calls),4)

    def test_exact_packet_range_matches_actual_pcm(self):
        h=self.h();h.start();a=h.begin(1)
        s=h.snapshot(a,40,complete=True,last=a.first_sequence+40)
        self.assertFalse(h.send(s));self.assertEqual(h.calls,[])
        self.assertEqual(h.p.report()["reason"],"snapshot_invalid")

    def test_expiry_observed_while_checking_actual_snapshot(self):
        h=self.h();h.start();a=h.begin(1);h.send(h.snapshot(a,40,complete=True))
        def witness(s):
            h.p._deadline=time.monotonic()-1
            return h.current(s)
        h.p._snapshot_current=witness
        self.assertIsNone(h.run())
        self.assertEqual(h.calls,[]);self.assertEqual(h.p.report()["attempts"],0)
        self.assertEqual(h.p.report()["reason"],"expired")

    def test_bounded_size_expiry_and_no_private_report(self):
        h=self.h();h.start();a=h.begin(1)
        self.assertFalse(h.send(h.snapshot(a,MAX_SEGMENT_FRAMES+1,complete=True)))
        self.assertEqual(h.calls,[]);self.assertEqual(h.p.report()["reason"],"snapshot_invalid")
        h=self.h();h.start();a=h.begin(1);h.send(h.snapshot(a,35,complete=True))
        h.p._deadline=time.monotonic()-1;h.run();self.assertEqual(h.calls,[])
        self.assertEqual(h.p.report()["reason"],"expired")
        self.assertFalse(any(x in repr(h.p.report()) for x in ("speech.wav","Bearer","合成识别","request_id")))


if __name__=="__main__":unittest.main()
