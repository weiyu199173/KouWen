"""Only generated colours, fictitious task/gesture, in-process model and loopback pet."""
from dataclasses import replace
import json
from types import SimpleNamespace
import time
import unittest
from unittest.mock import patch

from PIL import Image
from . import test_pet_scope as fixture
from .native import Surface
from .reference_evidence import ReferenceWindow, Bounds
from .scope_relay import LoopbackReceiver


class Evidence(unittest.TestCase):
    def setUp(self):
        self.now, self.live = 0, True
        self.w=ReferenceWindow(SimpleNamespace(task_id='T', revision=4), Surface(42,32,16,1,5,8),
                               live=lambda:self.live, clock=lambda:self.now)
        self.k=self.w.origin
        self.now=1000

    def put(self):
        w,k=self.w,self.k
        self.assertTrue(w.speech(k,2,41,Bounds(10,15),Bounds(35,40)))
        for n,sp in enumerate(((7,12),(14,21),(17,19),(21,24),(25,27),(30,38),(43,46))):
            # Overlapping arrivals are rejected, not silently sorted into the past.
            if n<2:continue
            self.assertTrue(w.frame(k,Bounds(*sp),(64,32)))
        for t,x in ((14,0),(17,7),(25,9),(39,2)):
            self.assertTrue(w.pointer(k,Bounds(t,t),x,4))

    def test_certain_speech_support_selects_real_frames_and_human_path_not_an_action(self):
        self.put()
        v=self.w.view(self.k,2,41)
        self.assertEqual((v.status,v.candidates,v.current),('associated',(1,2,3),5))
        self.assertEqual([(p[1],p[2]) for p in v.trajectory],[(7,4),(9,4)])
        self.assertFalse(hasattr(v,'png'))
        self.assertFalse(hasattr(v,'apply'))

    def test_generation_retirement_wrong_ids_and_late_source(self):
        self.put()
        self.assertEqual(self.w.view(replace(self.k),2,41).status,'unavailable')
        self.assertEqual(self.w.view(self.k,41,2).status,'speech_missing')
        self.assertFalse(self.w.speech(self.k,2,42,Bounds(20,20),Bounds(41,42)))
        self.assertFalse(self.w.speech(self.k,2,42,Bounds(90,90,'device-pts'),Bounds(95,95)))
        self.assertFalse(self.w.pointer(self.k,Bounds(0,1),0,0))
        self.assertFalse(self.w.pointer(self.k,Bounds(1001,1001),4,2))
        self.assertFalse(self.w.pointer(self.k,Bounds(900,900),32,2))
        self.live=False
        self.assertEqual(self.w.view(self.k,2,41).status,'unavailable')
        self.assertFalse(self.w.pointer(self.k,Bounds(910,910),1,1))
        self.w.close();self.live=True
        self.assertEqual((len(self.w.frames),len(self.w.points)),(0,0))
        self.assertEqual(self.w.view(self.k,2,41).status,'unavailable')

    def test_distinct_new_current_strict_freshness_and_missing_path(self):
        self.w.speech(self.k,19,5,Bounds(10,12),Bounds(38,42))
        self.w.frame(self.k,Bounds(22,24),(32,16))
        self.w.frame(self.k,Bounds(42,45),(32,16))
        self.assertEqual(self.w.view(self.k,19,5).status,'current_missing')
        self.w.frame(self.k,Bounds(50,53),(32,16))
        self.w.pointer(self.k,Bounds(20,20),2,2)
        self.assertEqual(self.w.view(self.k,19,5).status,'pointer_missing')
        self.now=30_000_000_050
        self.assertEqual(self.w.view(self.k,19,5).status,'current_missing')

    def test_eviction_and_changed_pixel_geometry_do_not_reconstruct_history(self):
        self.put()
        for i in range(50,80):self.w.frame(self.k,Bounds(i,i),(64,32))
        self.assertEqual(self.w.view(self.k,2,41).status,'history_incomplete')
        self.assertFalse(self.w.frame(self.k,Bounds(85,85),(32,16)))
        self.assertEqual(self.w.view(self.k,2,41).status,'unavailable')


class OriginalPet(unittest.TestCase):
    setUp=fixture.PetScope.setUp
    setup_app=fixture.PetScope.setup_app
    pages=fixture.PetScope.pages

    def test_ungranted_preparation_constructs_no_observer_and_does_not_capture(self):
        with patch('desktop.dsh_visual.pet_scope.ReferenceWindow',side_effect=AssertionError) as create:
            self.pages('awaiting_permissions','permission-cancel')
        create.assert_not_called()
        self.io.grab.assert_not_called();self.io.send.assert_not_called()
        self.assertEqual(self.api.seen,[])

    def test_local_one_frame_without_speech_or_pointer_and_no_new_effects(self):
        from . import pet_scope
        shot=pet_scope.shot
        records=[]
        def inspect_original(frame):
            w=self.host._pet_preview.attempt.scope.references
            records.append((w,w.ordinal,w.view(w.origin,2,41).status))
            return shot(frame)
        with patch.object(pet_scope,'shot',side_effect=inspect_original):
            self.pages('awaiting_permissions','scope-local')
        (w,count,status),=records
        self.assertEqual((count,status),(1,'speech_missing'))
        self.assertEqual(w.view(w.origin,2,41).status,'unavailable')
        self.assertEqual(self.io.grab.call_count,1)
        self.io.send.assert_not_called();self.assertEqual(self.api.seen,[])

    def test_same_pet_and_supervised_runner_join_only_preexisting_observations(self):
        # Same UI, grant, Host, run_linked and wait/read loop. The only substituted
        # devices/services are synthetic pixels + a deterministic in-process model.
        # The fake speech/pointer source emits already-timed metadata, not audio.
        seen=[]
        def snap(_):
            w=self.host._pet_preview.attempt.scope.references
            if self.io.grab.call_count==1:
                now=time.monotonic_ns()
                self.assertTrue(w.pointer(w.origin,Bounds(now,now),3,5))
            return Image.new('RGB',(32,16),'white' if self.io.grab.call_count==1 else 'navy')
        self.io.grab.side_effect=snap
        def decide(goal,frame,history,gate):
            w=self.host._pet_preview.attempt.scope.references
            if not seen:
                now=time.monotonic_ns()
                self.assertTrue(w.pointer(w.origin,Bounds(now,now),18,8))
                end=time.monotonic_ns()
                self.assertTrue(w.speech(w.origin,19,41,Bounds(w.opened,w.opened),Bounds(end,end)))
            seen.append((w,w.view(w.origin,19,41)))
            return json.dumps(dict(action='wait' if len(seen)==1 else 'ask',
                                   evidence='synthetic',expected='no input'))
        model=SimpleNamespace(decide_observed=decide,reset=lambda:None)
        with patch.object(LoopbackReceiver,'model',return_value=model):
            self.pages('awaiting_permissions','scope-send')
        self.assertEqual(len(seen),2)
        (w,first),(same,last)=seen
        self.assertIs(w,same)
        self.assertEqual((first.status,first.candidates,first.current),('current_missing',(1,),None))
        self.assertEqual((last.status,last.candidates,last.current),('associated',(1,),2))
        self.assertEqual([p[1:] for p in last.trajectory],[(3,5),(18,8)])
        self.assertEqual(w.origin.revision,self.host._dsh_task.revision)
        self.assertEqual(w.origin.task_id,self.host._dsh_task.task_id)
        self.assertIsNone(self.host._pet_preview.attempt.scope.references)
        self.assertEqual(w.view(w.origin,19,41).status,'unavailable')
        self.assertEqual(self.io.grab.call_count,2)
        self.assertEqual(self.api.seen,[]);self.io.send.assert_not_called()
