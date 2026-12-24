"""Actual original source + owned ASR HTTPS + same original DSH Host."""
import shutil
import time
from threading import Thread
import unittest

from desktop.assistant import test_ordinary_asr_wire as wire
from desktop.qa import test_ordinary_source_fixture as source
from desktop.voice.controller import FOLLOW_SILENT_END
from desktop.voice.test_continuous import wait


@unittest.skipUnless(shutil.which("openssl"),"owned synthetic TLS requires openssl")
class OrdinarySourceWire(unittest.TestCase):
    make=source.NativeOrdinarySource.make
    frames=source.NativeOrdinarySource.frames
    bind=source.NativeOrdinarySource.bind
    assert_reply=source.NativeOrdinarySource.assert_reply

    def attach_wire(self,respond):
        # Existing private DSH receiver remains unchanged. Separate local
        # ASR TLS receiver sees only the canonical fixture multipart.
        dsh_server=self.srv
        self.http=wire.LoopbackASRWire.server(self,respond)
        self.asr_server=self.srv
        self.srv=dsh_server

    def test_original_44100_capture_exact_wav_actual_tls_then_one_dsh(self):
        self.make(lambda _:None)
        def respond(handler,frames):
            from desktop.assistant.test_ordinary_asr import reply
            raw=reply("owned-"+str(handler.server.calls),frames,
                      "写一个" if handler.server.calls==1 else "写一个日落短剧").body
            return wire.response(handler,frames,body=raw)
        self.attach_wire(respond)
        b=self.bind(True)
        self.frames([0]*7+[3100+i for i in range(37)])
        self.assertTrue(wait(b.poll_snapshot));prefix=b._latest.receipt
        self.assertFalse(prefix.complete)
        caption=b.run_one();self.assertTrue(b.caption_current(caption))
        self.assertEqual(self.srv.model_calls,[])
        self.frames([0]*(FOLLOW_SILENT_END+3))
        self.assertTrue(wait(b.poll_snapshot));final=b._latest.receipt
        self.assertTrue(final.complete);self.assertFalse(b.caption_current(caption))
        self.assertIsNone(b.run_one())
        self.assertEqual(self.asr_server.received,[prefix.pcm,final.pcm])
        self.assertEqual(self.asr_server.rejected,0)
        self.assertEqual(self.http.report(),dict(ownedLoopback=True,connectionAttempts=2,postAttempts=2,drained=True))
        self.assertEqual(self.srv.model_calls,[]);self.assertTrue(b.deliver_final())
        self.assertFalse(b.deliver_final());self.assert_reply()

    def test_actual_original_capture_close_stops_held_tls_body_no_delivery(self):
        self.make(lambda _:None,rate=16000)
        self.attach_wire(lambda h,n:wire.response(h,n,partial=True))
        b=self.bind(False)
        self.frames([0]*7+[3200]*11+[0]*(FOLLOW_SILENT_END+3))
        self.assertTrue(wait(b.poll_snapshot))
        self.assertTrue(b._latest.receipt.complete)
        t=Thread(target=b.run_one,daemon=True);t.start()
        self.assertTrue(self.asr_server.held.wait(1))
        stopped_at=time.monotonic()
        self.assertTrue(self.h.command(dict(kind="voice_capture",enabled=False,
                                           captureRevision=self.session.capture_view()["captureRevision"])))
        self.assertTrue(self.session.shutdown_confirmed(3));self.assertTrue(self.source.release_known)
        # Owning Capture shutdown is independently observed while TLS body
        # remains held. No wait for test receiver release or timeout.
        t.join(.8)
        self.assertFalse(t.is_alive());self.assertLess(time.monotonic()-stopped_at,1.2)
        self.asr_server.release.set()
        self.assertTrue(self.http.report()["drained"]);self.assertEqual(self.asr_server.calls,1)
        self.assertFalse(b.deliver_final())
        self.assertEqual((b.report()["attempts"],b.report()["validated"]),(1,0))
        self.assertEqual(self.access.report()["bound_turns"],0);self.assertEqual(self.srv.model_calls,[])
