"""Original real Capture/Host/SQLite held-visual control seam, fictional
official ASR and selected semantic model, no device/network. Not a keyword test.
"""
from . import test_visual_voice_deferred as fixture
from unittest import TestCase

class VisualVoiceControl(TestCase):
    setUp=fixture.VisualVoiceDeferred.setUp
    open=fixture.VisualVoiceDeferred.open
    say=fixture.VisualVoiceDeferred.say
    pump=fixture.VisualVoiceDeferred.pump
    begin=fixture.VisualVoiceDeferred.begin
    diag=fixture.VisualVoiceDeferred.diag

    def test_actual_model_stop_candidate_stops_same_task_without_reopening_mic(self):
        from . import task_history
        self.begin();self.m.results.append(dict(kind="stop_candidate",message="fictional explicit requested stop"))
        w=self.host._independent_root.work
        self.say()
        self.assertTrue(self.pump(lambda:self.host._local_reply is None and w.stop.is_set()))
        self.assertEqual(len(self.m.inputs),2);self.assertEqual(self.m.inputs[-1]["payload"]["task"]["state"],"active")
        self.assertEqual(self.m.inputs[-1]["payload"]["task"]["goal"],w.task.goal)
        self.assertEqual(task_history.capability_receipt(self.host.assistant,w.ticket)["status"],"withdrawn")
        self.assertTrue(self.c.capture_view()["active"])
        self.assertEqual(len(self.uploads),1);self.assertEqual(len(self.visual_calls),1)
        # Same lease can now handle ordinary conversation through original Root.
        self.m.results.append(dict(kind="reply",message="fictional after stop"))
        self.say();self.assertTrue(self.pump(lambda:self.host._local_reply is None and len(self.m.inputs)==3))
        self.assertEqual(self.host.detail,"fictional after stop")

    def test_actual_reply_does_not_stop_and_no_second_model_call(self):
        self.begin();self.m.results.append(dict(kind="reply",message="fictional ordinary answer"))
        w=self.host._independent_root.work
        self.say();self.assertTrue(self.pump(lambda:len(self.m.inputs)==2 and self.diag().get("decodeActive") is False))
        self.assertIs(self.host._local_reply,w.job.turn);self.assertFalse(w.stop.is_set())
        self.assertEqual(len(self.uploads),1)
        self.release.set()
        self.assertTrue(self.pump(lambda:self.host._local_reply is None and self.host.detail=="fictional ordinary answer"))
        self.assertEqual(len(self.m.inputs),2);self.assertEqual(len(self.visual_calls),1)
        self.assertEqual(self.diag().get("decodeAccepted"),1)


    def test_new_onset_invalidates_late_old_stop_candidate(self):
        import threading
        self.begin();self.m.release=threading.Event()
        self.addCleanup(self.m.release.set)
        self.m.results.extend([dict(kind="stop_candidate",message="fictional stale stop"),
            dict(kind="reply",message="fictional new current answer")])
        w=self.host._independent_root.work
        self.say();self.assertTrue(self.pump(lambda:len(self.m.inputs)==2))
        # Real new onset retires the old not-yet-admitted exact ASR receipt.
        self.say();self.assertTrue(self.pump(lambda:len(self.uploads)==2))
        self.m.release.set()
        self.assertTrue(self.pump(lambda:len(self.m.inputs)==3))
        self.assertFalse(w.stop.is_set());self.assertIs(self.host._local_reply,w.job.turn)
        self.release.set()
        self.assertTrue(self.pump(lambda:self.host._local_reply is None and self.host.detail=="fictional new current answer"))
        self.assertEqual(len(self.m.inputs),3);self.assertEqual(len(self.uploads),2)

    def test_unrelated_forget_epoch_cannot_rebase_held_original_answer(self):
        import sqlite3
        from unittest.mock import patch
        from . import visual_voice_control
        original=visual_voice_control.publish_visual_voice_answer_locked
        attempted=[]
        def forgotten(host,answer,receipt):
            # The same original Task recorded its terminal fact; an
            # intervening external conversation Forget must still veto.
            self.assertEqual(answer.work.terminal_dialogue_epoch,answer.epoch+1)
            with sqlite3.connect(answer.owner.path) as db:
                db.execute("DELETE FROM recent")
                db.execute("UPDATE chat_epoch SET epoch=epoch+1 WHERE k=1")
            result=original(host,answer,receipt)
            attempted.append(result);return result
        self.enterContext(patch.object(visual_voice_control,"publish_visual_voice_answer_locked",side_effect=forgotten))
        self.begin();self.m.results.append(dict(kind="reply",message="fictional obsolete answer"))
        self.say();self.assertTrue(self.pump(lambda:len(self.m.inputs)==2 and self.diag().get("decodeActive") is False))
        self.release.set();self.assertTrue(self.pump(lambda:attempted==[False]))
        with sqlite3.connect(self.host.assistant.path) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM recent").fetchone(),(0,))
        self.assertEqual(len(self.m.inputs),2)
