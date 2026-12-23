"""Real Capture/PointTurn/ForegroundScreen/PairReview, substituted QA sources.

No native device or external network. Actual X11/ASR tests remain separately
opt-in, on their original verified private display and public model assets.
"""
import threading
from dataclasses import replace
from types import SimpleNamespace
import time
import unittest
from unittest.mock import patch

from PIL import Image
from desktop.dsh_visual.native import Surface
from desktop.dsh_visual.reference_evidence import Bounds
from desktop.voice import mic
from desktop.voice.controller import SILENT_END
from desktop.voice.local_asr import LocalASR
from desktop.voice.test_mic import PortAudio
from desktop.qa.owned_window_readback import OwnedBoundary,Witness
from desktop.qa.owned_xvfb_window import Window
from desktop.qa.owned_point_owner import OwnedPointOwner

QUIET=bytes(960)
LOUD=b"\x00\x04"*480


class ScriptedPointer:
    """Test only: existing BoardSource clock+point rules, no X injection."""
    def __init__(self,window,board):
        self.window,self.board=window,board
        assert board.claim_pointer(window)
        self.ticket=None
        self.motion=None
        self.closed=False

    def begin(self):
        if self.closed or self.window.retired:return None
        self.ticket=object()
        start=time.monotonic_ns()
        assert self.board.clock_sample(self.window,start,Bounds(start,start))
        return self.ticket

    def finish(self,ticket):
        if ticket is not self.ticket or self.closed or self.window.retired:return False
        end=time.monotonic_ns()
        assert self.board.clock_sample(self.window,end,Bounds(end,end))
        if self.motion is not None:
            # source timestamp strictly between actual two fixture probes
            n=self.board.clock.marks[-2][0]
            x,y=self.motion
            assert self.board.pointer(self.window,(n+end)/2,x,y)
        self.motion=None
        self.ticket=None
        return True

    def finish_collection(self):
        if self.closed or self.ticket is not None or self.window.retired:return False
        self.closed=True
        return True

    def close(self):
        if not self.closed:
            self.closed=True
            self.board.retire()


class OwnerTest(unittest.TestCase):
    def open(self,*,present=lambda:True):
        self.live=True
        self.task=SimpleNamespace(task_id="fictional",revision=1)
        self.app=object()
        self.driver=PortAudio()
        with patch.object(mic.importlib,"import_module",return_value=self.driver):
            self.capture=mic.Capture.start(authorized=True)
        self.addCleanup(self.capture.close)
        self.scope=self.capture.arm_timed(pointing=True)
        self.native=object.__new__(Window)
        self.native.closed=self.native.retired=False
        self.native.sample=lambda:Witness(Surface(51,80,40,1,12,6),(4,4))
        self.native.pixels=lambda:Image.new("RGB",(80,40),"navy")
        self.boundary=OwnedBoundary(self.native)
        self.asr=LocalASR("/fixture-no-model")
        self.asr._decoder=object()  # decoder is substituted, no model load
        self.asr.decode_pcm16=lambda _:"看看这个"
        self.owner=OwnedPointOwner(self.boundary,app=self.app,task=self.task,
            capture=self.capture,scope=self.scope,asr=self.asr,owner_current=lambda:self.live)
        self.addCleanup(self.owner.close)
        self.turn=self.owner.feed.begin(self.app,self.task,lambda:self.live,present)
        self.assertIsNotNone(self.turn)
        with patch("desktop.qa.owned_point_owner.OwnedX11Pointer",ScriptedPointer):
            self.assertTrue(self.owner.attach())
        self.index=0

    def poll(self,point=None):
        ticket=self.owner.pointer_begin()
        self.assertIsNotNone(ticket)
        self.owner.pointer.motion=point
        self.assertTrue(self.owner.pointer_finish(ticket))

    def frame(self,pcm):
        self.poll()
        adc=30+.002+self.index*.03
        self.index+=1
        self.driver.time=adc-.0001
        self.assertIsNone(self.owner.audio_step(0))
        self.driver.time=adc+.03
        self.driver.feed(pcm,adc=adc)
        return self.owner.audio_step(0)

    def review(self):
        for i,pcm in enumerate([QUIET]*6+[LOUD]*20+[QUIET]*SILENT_END):
            d=self.frame(pcm)
            if i==10:self.poll((10,10))
            if i==14:self.assertTrue(self.owner.observe_frame())
            if i==19:self.poll((11,10))
            if d is not None:draft=d
        self.poll()
        self.assertTrue(self.owner.observe_frame())
        self.assertTrue(self.owner.resolve(draft,"read_only_reference",owner_current=lambda:True))
        witness=self.owner.source_witness()
        self.assertIsNotNone(witness)
        self.assertIs(witness.draft,draft)
        self.assertIsNotNone(self.turn.result())
        page=object()
        review=self.turn.begin_pair_review(self.task,page,time.monotonic()+10,lambda *args:True)
        self.assertIsNotNone(review)
        card=review.view(self.task,page)
        self.assertIsNotNone(card)
        selection=tuple((im["role"],im["ordinal"],im["sha256"]) for im in card["images"])
        self.assertTrue(review.decide(self.task,page,card["reviewId"],"confirm_both",selection))
        receipt=review.confirmation(self.task,page)
        self.assertIsNotNone(receipt)
        return witness,receipt

    def test_confirmed_pair_closes_capture_and_old_turn_only(self):
        self.open()
        witness,receipt=self.review()
        self.assertTrue(self.owner.finish(witness,confirmation=receipt))
        self.assertTrue(self.driver.closed)
        self.assertEqual(self.driver.names().count("close"),1)
        self.assertTrue(self.owner.board.alive)
        self.assertIsNone(self.owner.board.port)
        self.assertFalse(self.owner.feed.matches(self.app,self.task))
        self.assertIsNone(self.owner.screen.frame)
        self.assertFalse(self.boundary.attempted)
        self.assertEqual(self.boundary.grabs,2)
        self.assertTrue(self.owner.window_current(witness,current=lambda:True))
        self.native.retired=True
        self.assertFalse(self.owner.window_current(witness,current=lambda:True))
        self.assertFalse(self.owner.board.alive)
        self.assertFalse(self.owner.window_current(witness,current=lambda:True))

    def test_forged_or_late_confirmation_never_preserves_source(self):
        self.open()
        witness,receipt=self.review()
        forged=replace(receipt,roles=receipt.roles[::-1])
        self.assertFalse(self.owner.finish(witness,confirmation=forged))
        self.assertTrue(self.driver.closed)
        self.assertFalse(self.owner.board.alive)
        self.assertFalse(self.owner.window_current(witness,current=lambda:True))

    def test_new_onset_and_atomic_unread_frame_reject_handoff(self):
        self.open()
        witness,receipt=self.review()
        original=self.capture.seal_timed
        def queued(scope,**kw):
            self.driver.feed(LOUD,adc=30+.002+self.index*.03)
            return original(scope,**kw)
        with patch.object(self.capture,"seal_timed",side_effect=queued):
            self.assertFalse(self.owner.finish(witness,confirmation=receipt))
        self.assertTrue(self.driver.closed)
        self.assertFalse(self.owner.board.alive)

    def test_unknown_actual_release_does_not_preserve_native_identity(self):
        self.open()
        witness,receipt=self.review()
        with patch.object(self.capture,"close",side_effect=mic.MicrophoneTeardownError("fixture unknown")):
            self.assertFalse(self.owner.finish(witness,confirmation=receipt))
            self.assertFalse(self.owner.close())
        self.assertFalse(self.owner.board.alive)
        self.assertFalse(self.owner.window_current(witness,current=lambda:True))
        # Original actual fixture cleanup (not another attempt by owner).
        self.assertFalse(self.driver.closed)

    def test_private_image_challenge_cannot_starve_capture_queue(self):
        entered,release=threading.Event(),threading.Event()
        self.challenges=0
        def present():
            self.challenges+=1
            entered.set()
            return release.wait(3)
        self.open(present=present)
        results=[]
        image=threading.Thread(target=lambda:results.append(self.owner.observe_frame()))
        image.start()
        try:
            self.assertTrue(entered.wait(1))
            # Longer than the entire original 16×30ms queue lifetime.
            start=time.monotonic()
            for _ in range(mic.MAX_QUEUE+5):
                self.assertIsNone(self.frame(QUIET))
                time.sleep(.03)
            self.assertGreater(time.monotonic()-start,.48)
            self.assertTrue(self.capture.point_scope_is_live(self.scope))
            self.assertEqual(len(self.capture._queue),0)
            self.assertIsNone(self.capture._fault)
        finally:
            release.set()
            image.join(4)
        self.assertEqual(results,[True])
        self.assertEqual(self.challenges,1)
        self.assertTrue(self.owner.current())
        self.assertIsNone(self.owner.screen.frame)
        self.assertEqual(self.boundary.grabs,1)
        self.assertFalse(self.boundary.attempted)

    def test_native_freshness_loss_stops_capture_no_restart(self):
        self.open()
        self.owner._last-=self.owner.MAX_NATIVE_AGE_NS+1
        self.assertIsNone(self.owner.audio_step(0))
        self.assertFalse(self.capture.point_scope_is_live(self.scope))
        self.assertFalse(self.owner.board.alive)
        self.assertFalse(self.owner.attach())
        self.assertTrue(self.owner.close())
        self.assertTrue(self.driver.closed)
        self.assertEqual(self.driver.names().count("open"),1)


if __name__=="__main__":unittest.main()
