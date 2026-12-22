"""Qt source-to-classic-editor engineering composition, using a synthetic editor."""
from queue import Empty, Queue
import threading
import time
import unittest

from .qt_notepad_turn import EngineeringTurn, FixtureSample
from ..execution.workflow_guard import Loss, Stage
from ..execution.workflow_notepad_lifecycle import GuardedHiddenNotepad, _AttemptSlot, _NativeHidden
from ..execution.workflow_notepad_lifecycle_test import BODY, EDIT, ROOT, Observer, Win


class Harness:
    def __init__(self, *, clock=time.monotonic):
        self.clock = clock
        self.signal = Queue()
        self.editor,self.slot = Win(),_AttemptSlot()
        self.reader = Observer(self.editor)
        self.next_body,self.next_nonce,self.next_gen = BODY,"qt-"+"a"*36,"generation-A"
        self.turn = EngineeringTurn(sample_requested=lambda:self.signal.put(True),changed=lambda:None,
                                    editor_factory=self.factory,clock=clock)

    def factory(self,gate,fresh,draft):
        life = GuardedHiddenNotepad.__new__(GuardedHiddenNotepad)
        life._setup(True,gate,fresh,self.reader,draft,_NativeHidden(self.editor),self.slot)
        return life

    def sample(self):
        return FixtureSample(self.next_body,self.next_nonce,self.next_gen,1,self.clock())

    def service(self):
        try:
            self.signal.get(timeout=.01)
        except Empty:
            return
        request = self.turn.pending_probe()
        if request is not None:
            self.turn.deliver(request,self.sample())

    def until(self, predicate, timeout=2):
        deadline=time.monotonic()+timeout
        while not predicate():
            if time.monotonic()>=deadline:
                raise AssertionError(f"not reached: {self.turn.view()}")
            self.service()

    def phase(self,phase):
        self.until(lambda:self.turn.view().phase==phase)

    def ended(self):
        self.until(lambda:not self.turn.view().busy)

    def approved(self):
        self.token = self.turn.preview(self.sample())
        assert self.token is not None
        assert self.turn.approve(BODY,preview_id=self.token)


class QA(unittest.TestCase):
    def test_separate_readiness_exact_readback_and_explicit_show(self):
        h=Harness()
        h.approved()
        h.phase("awaiting-readiness")
        self.assertEqual(h.editor.effects,[("launch-no-args",None)])
        self.assertFalse(h.turn.action("show"))
        self.assertTrue(h.turn.action("readiness"))
        h.phase("verified-hidden")
        self.assertEqual(h.editor.effects,[("launch-no-args",None),("submit",EDIT)])
        self.assertEqual(h.reader.reads,["editor-one-use"])
        self.assertTrue(h.turn.view().native.gate.independent_readback_confirmed)
        self.assertTrue(h.turn.action("show"))
        h.ended()
        self.assertEqual(h.editor.effects,[("launch-no-args",None),("submit",EDIT),("show-no-activate",ROOT)])
        status=h.turn.view()
        self.assertEqual(status.phase,"show-requested-not-confirmed")
        self.assertEqual(status.native.window_observation,"unknown")
        self.assertTrue(status.native.attempt_slot_held)
        self.assertFalse(h.turn.approve(BODY,preview_id=h.token))

    def test_displayed_text_change_and_replay_never_launch(self):
        h=Harness()
        token=h.turn.preview(h.sample())
        self.assertIsNotNone(token)
        bad=BODY.replace("07","70")
        self.assertEqual(len(BODY),len(bad))
        self.assertFalse(h.turn.approve(bad,preview_id=token))
        self.assertFalse(h.turn.approve(BODY,preview_id=token))
        self.assertEqual(h.editor.effects,[])

    def test_withdrawn_slot_and_old_same_body_identity_never_approve(self):
        h=Harness()
        old=h.turn.preview(h.sample())
        self.assertIsNotNone(old)
        h.turn.withdraw_preview()
        self.assertEqual(h.turn.view().phase,"awaiting-preview")
        self.assertFalse(h.turn.approve(BODY,preview_id=old))
        current=h.turn.preview(h.sample())
        self.assertIsNotNone(current)
        self.assertIsNot(current,old)
        self.assertFalse(h.turn.approve(BODY,preview_id=old))
        self.assertEqual(h.editor.effects,[])
        self.assertTrue(h.turn.approve(BODY,preview_id=current))
        h.phase("awaiting-readiness")
        h.turn.stop()
        h.ended()

    def test_live_same_length_body_nonce_or_generation_replacement_never_launches(self):
        for change in ("body","nonce","generation"):
            with self.subTest(change=change):
                h=Harness()
                h.approved()
                if change=="body":
                    h.next_body=BODY.replace("07","70")
                elif change=="nonce":
                    h.next_nonce="qt-"+"b"*36
                else:
                    h.next_gen="generation-B"
                h.ended()
                self.assertEqual(h.editor.effects,[])
                self.assertIs(h.turn.view().loss,Loss.SOURCE_LOST)

    def test_stop_or_focus_loss_while_gui_request_pending_ignores_late_response(self):
        for reason in (Loss.STOP_REQUESTED,Loss.SOURCE_LOST):
            with self.subTest(reason=reason):
                h=Harness()
                h.approved()
                h.signal.get(timeout=1)
                request=h.turn.pending_probe()
                self.assertIsNotNone(request)
                h.turn.latch(reason)
                self.assertFalse(h.turn.deliver(request,h.sample()))
                h.ended()
                self.assertEqual(h.editor.effects,[])
                self.assertIs(h.turn.view().loss,reason)

    def test_successful_slow_target_check_cannot_use_expired_native_source_sample(self):
        for advance in (.45,.50,41.0):
            with self.subTest(advance=advance):
                logical=[10.0]
                h=Harness(clock=lambda:logical[0])
                visits=[]
                def slow_pids():
                    visits.append(True)
                    if len(visits)==2:
                        logical[0]+=advance  # win target check inside _grant, AFTER source was read
                    return set()
                h.editor.notepad_pids=slow_pids
                h.approved()
                h.ended()
                self.assertEqual(h.editor.effects,[])
                self.assertEqual(len(visits),2)
                self.assertIs(h.turn.view().loss,Loss.OBSERVATION_UNAVAILABLE)

    def test_stale_preview_and_missing_clock_do_not_approve(self):
        for boundary in (25.0, None):
            clock=[10.0]
            h=Harness(clock=lambda:clock[0])
            token=h.turn.preview(h.sample())
            self.assertIsNotNone(token)
            clock[0]=boundary
            self.assertFalse(h.turn.approve(BODY,preview_id=token))
            self.assertEqual(h.editor.effects,[])

    def test_stop_during_native_launch_keeps_attempt_unknown_and_prevents_any_followup(self):
        h=Harness()
        entered, release = threading.Event(),threading.Event()
        def native_block():
            entered.set()
            release.wait(2)
        h.editor.on_start=native_block
        h.approved()
        try:
            h.until(entered.is_set)
            h.turn.stop()
            self.assertTrue(h.turn.view().busy)
            self.assertEqual(h.editor.effects,[("launch-no-args",None)])
        finally:
            release.set()
        h.ended()
        self.assertEqual(h.editor.effects,[("launch-no-args",None)])
        self.assertIs(h.turn.view().loss,Loss.STOP_REQUESTED)
        self.assertTrue(h.turn.view().native.gate.launch_may_have_started)
        self.assertFalse(h.turn.view().native.gate.submission_may_have_started)

    def test_no_trusted_editor_factory_stays_read_only(self):
        h=Harness()
        reader_only=EngineeringTurn(sample_requested=lambda:None,changed=lambda:None)
        self.assertFalse(reader_only.preview(h.sample()))
        self.assertFalse(reader_only.approve(BODY,preview_id=object()))
        self.assertFalse(reader_only.action("show"))
        self.assertEqual(reader_only.view().phase,"read-only")
        self.assertEqual(h.editor.effects,[])


if __name__=="__main__":
    unittest.main()
