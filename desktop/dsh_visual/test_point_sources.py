"""An actual Capture and Host; scripted PortAudio, owned board pixels, no OS IO."""
import base64
import io
import threading
import time
import unittest
from unittest.mock import patch,Mock
from PIL import Image

from desktop.control.loop import Frame
from desktop.dsh_visual import test_pet_scope as f
from desktop.dsh_visual.native import Surface
from desktop.dsh_visual.pet_scope import ScopeAccess,Platform
from desktop.dsh_visual.point_sources import BoardSource,PointFeed,PointSlot
from desktop.dsh_visual.reference_evidence import Bounds
from desktop.voice import mic
from desktop.voice.test_mic import PortAudio

class PointHost(unittest.TestCase):
    setup_app=f.PetScope.setup_app
    pages=f.PetScope.pages
    wait=f.PetScope.wait
    bind=f.PetScope.bind
    call=f.PetScope.call
    prepared=f.PetScope.prepared
    watching=f.PetScope.watching
    def counters(self):return (self.platform.open.call_count,0,0)
    def setUp(self):
        self.platform=Platform();self.platform.focus_delay=0
        self.platform.open=Mock(side_effect=AssertionError('must not open any screen'))
        self.platform.screen_lease=Mock(side_effect=AssertionError('must not claim an input device'))
        self.slot=self.platform.point_slot=PointSlot()
        self.setup_app(ScopeAccess(self.platform,frozenset({'point'})))
        self.owner=object()
        self.board=BoardSource(Surface(55,80,40,1,12,4),owner=self.owner)
    def prepare_source(self,pointing=True):
        self.driver=p=PortAudio()
        with patch.object(mic.importlib,'import_module',return_value=p):
            self.cap=mic.Capture.start(authorized=True)
        self.addCleanup(self.cap.close)
        self.scope=self.cap.arm_timed(pointing=pointing)
        feed=PointFeed(self.app,self.host._dsh_task,self.board,self.cap,self.scope)
        self.slot.install(feed)
    def png(self,color):
        stamp=time.monotonic_ns();s=self.board.surface
        out=io.BytesIO();Image.new('RGB',(s.width,s.height),color).save(out,'PNG')
        return Frame(out.getvalue(),s.width,s.height,s.focus,stamp/1e9,target_scope=s.witness()),Bounds(stamp,stamp)
    def source_samples(self,missing=False,disposition='read_only_reference'):
        self.wait(lambda:self.board.port is not None)
        turn=self.board.port
        raws=[];workers=[]
        def queue_image(color):
            frame,span=self.png(color)
            th=threading.Thread(target=lambda:raws.append(self.board.observed(self.owner,frame,span)));th.start();workers.append(th)
        for i in range(32):
            before=time.monotonic_ns();self.board.clock_sample(self.owner,i,Bounds(before,before))
            # The owner's approved reader advances its hardware clock; the
            # observed host never starts a microphone or initiates another read.
            if i in (5,7) and not missing:
                self.assertTrue(self.board.pointer(self.owner,i,17+i%2,9))
            if i==6:queue_image('white')
            if i==16:queue_image('navy')
            # An independent reader samples stream.time even when waiting for
            # input. This first probe brackets the oldest ADC support.
            t=30+.002+i*.03
            # A native clock cannot retreat behind the last block-end probe.
            self.driver.time=t-.0001 if i==0 else t+.001;self.cap.read_timed(self.scope,0)
            time.sleep(.03)
            self.driver.time=t+.03
            self.driver.feed((b'\x00\x04' if 3<=i<=11 else b'\x00\x00')*480,adc=t)
            self.cap.read_timed(self.scope,0)
        # The fixture speaker has a scripted explicit disposition. Actual
        # speech cannot receive this affirmative classification from VAD.
        self.assertIsNone(turn.result())  # no trusted disposition, despite audio and visible board
        self.assertFalse(turn.feed.resolve_utterance(object(),turn.utterance,'read_only_reference'))
        if disposition is not None:self.assertTrue(turn.feed.resolve_utterance(self.scope,turn.utterance,disposition))
        for th in workers:th.join(3)
        self.assertEqual(raws,[True,True])
        return turn
    def begin(self):
        self.bind();self.prepare_source()
        token=self.prepared('point');self.watching()
        self.assertEqual(self.call('dsh_scope_grant',scopeId=token),{})
        return token
    def test_original_host_dedicated_adc_and_known_board_return_local_before_after(self):
        token=self.begin()
        self.source_samples()
        self.wait(lambda:self.host._pet_preview.attempt.scope.phase=='point_shown')
        private=self.call('dsh_scope_read',scopeId=token)['permissionScope']
        self.assertIsNone(self.call('dsh_scope_read')['permissionScope']['image'])
        self.assertIsNone(private['recipient']);self.assertEqual(private['routePaths'],[])
        with Image.open(io.BytesIO(base64.b64decode(private['image'].split(',')[1]))) as im:
            self.assertEqual(im.size,(162,40));self.assertEqual(im.getpixel((0,0)),(255,255,255))
            self.assertEqual(im.getpixel((82,0)),(0,0,128))
        self.assertEqual(self.call('dsh_preview_cancel'),{})
        self.assertIsNone(self.host._pet_preview.attempt.scope.image)
        self.platform.open.assert_not_called();self.platform.screen_lease.assert_not_called()
    def test_one_missing_source_requests_repoint_with_no_image_or_action(self):
        token=self.begin()
        turn=self.source_samples(missing=True)
        self.wait(lambda:self.host._pet_preview.attempt.scope.phase=='point_missing')
        self.assertIsNone(self.call('dsh_scope_read',scopeId=token)['permissionScope']['image'])
        self.assertFalse(turn.available());self.platform.open.assert_not_called()
    def test_ordinary_recording_cannot_be_adopted_or_started_by_page(self):
        self.bind()
        with self.assertRaises(ValueError):self.prepare_source(pointing=False)
        self.assertIsNone(self.scope and self.cap._point_observer)
        reply=self.call('dsh_scope_prepare',mode='point')['permissionScope']
        self.wait(lambda:self.host._pet_preview.attempt.scope.phase=='point_missing')
        self.assertIsNone(self.call('dsh_scope_grant',scopeId=reply['scopeId']))
        self.platform.open.assert_not_called()
    def test_ordinary_invited_speech_still_pauses_and_drops_all_point_evidence(self):
        token=self.begin();self.wait(lambda:self.board.port is not None)
        turn=self.board.port
        self.assertIsNotNone(self.host._bind_dsh_onset(lambda:True))
        self.assertTrue(self.host._dsh_paused)
        self.assertFalse(turn.available());self.assertFalse(self.board.observed(self.owner,*self.png('red')))
        self.assertIsNone(self.call('dsh_scope_read',scopeId=token))
        self.platform.open.assert_not_called()

    def test_two_same_geometry_surfaces_cannot_supply_each_others_content_or_points(self):
        self.begin();self.wait(lambda:self.board.port is not None)
        other=object()
        twin=BoardSource(self.board.surface,owner=other)
        self.assertFalse(self.board.claim_pointer(other))
        self.assertTrue(self.board.claim_pointer(self.owner))
        self.assertFalse(self.board.claim_pointer(self.owner))
        now=time.monotonic_ns()
        self.assertFalse(self.board.clock_sample(other,1,Bounds(now,now)))
        self.assertFalse(self.board.pointer(other,1,5,6))
        self.assertFalse(self.board.observed(other,*self.png('navy')))
        self.assertFalse(twin.observed(self.owner,*self.png('red')))
        self.board.retire()
        self.assertFalse(self.board.observed(self.owner,*self.png('white')))

    def test_original_two_pet_pages_through_http_render_the_local_pair_only(self):
        errors=[]
        def already_approved_owners():
            try:
                self.wait(lambda:self.host._dsh_task is not None)
                self.prepare_source()
                self.source_samples()
            except Exception as exc:errors.append(exc)
        helper=threading.Thread(target=already_approved_owners);helper.start()
        try:self.pages('awaiting_permissions','scope-point')
        finally:helper.join(8)
        self.assertFalse(helper.is_alive())
        self.assertEqual(errors,[])
        self.platform.open.assert_not_called();self.platform.screen_lease.assert_not_called()

    def test_ambiguous_utterance_does_not_turn_voice_activity_into_pointing(self):
        token=self.begin();turn=self.source_samples(disposition='control_or_ambiguous')
        self.assertFalse(turn.feed.resolve_utterance(self.scope,turn.utterance,'read_only_reference'))
        self.wait(lambda:self.host._pet_preview.attempt.scope.phase=='point_missing')
        self.assertIsNone(self.call('dsh_scope_read',scopeId=token)['permissionScope']['image'])
        self.platform.open.assert_not_called()
