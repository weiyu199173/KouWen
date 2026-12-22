"""Actual Host + controller timing over finite synthetic frames; never a real device."""
from pathlib import Path
import tempfile
import threading
import unittest

from desktop.assistant import Assistant
from desktop.host import Host
from .controller import FOLLOW_SILENT_END, VoiceController
from .kws_policy import AcousticWake
from .test_controller import LOUD, QUIET, wait


class ScriptedTurns:
    def __init__(self):
        # 20 prefix frames, 660 ms between clauses, 9 later frames. Pause
        # feed after the exact old negative-stop repro so Host can be checked.
        self.first=iter([LOUD]*20+[QUIET]*22+[LOUD]*9+[QUIET]*34)
        self.later=iter([LOUD]*21+[QUIET]*(FOLLOW_SILENT_END+4)+[LOUD]*22+[QUIET]*(FOLLOW_SILENT_END+4))
        self.elapsed=0
        self.first_done,self.next_turn,self.finished,self.closed = (threading.Event() for _ in range(4))
        self.followup_armed=[]
    def read_chunk(self,timeout):
        if not self.first_done.is_set():
            frame=next(self.first,None)
            if frame is None:
                self.first_done.set()
        else:
            frame=None
        if frame is None and self.next_turn.is_set():
            frame=next(self.later,None)
            if frame is None:self.finished.set()
        if frame is None:
            self.closed.wait(min(timeout,.012))
            return None
        self.elapsed+=30
        return frame
    def arm_followup(self):self.followup_armed.append(self.elapsed)
    def request_stop(self):self.closed.set()
    def close(self):self.closed.set()


class FirstTurnStop(unittest.TestCase):
    def test_negated_first_turn_cannot_stop_but_later_separate_final_turn_can(self):
        self._exercise(manual=False)

    def test_independent_manual_stop_remains_reachable_during_recovery_hint(self):
        self._exercise(manual=True)

    def test_asr_only_ignored_suffix_keeps_recovery_visible(self):
        self._exercise(manual=True, acoustic=False)

    def _exercise(self,*,manual,acoustic=True):
        mic=ScriptedTurns()
        entered, finish=threading.Event(),threading.Event()
        detection, transcripts, stops, work = [], [], [], []
        def stub_work(*_, approved, cancelled, on_event):
            self.assertTrue(approved)
            work.append(True)
            entered.set()
            self.assertTrue(finish.wait(3))
            return {"status":"stopped","stopConfirmed":True} if cancelled() else {"status":"unverified"}

        def detector(pcm):
            voiced=pcm.count(LOUD)
            detection.append((mic.elapsed,voiced))
            if voiced in (20,21):
                return AcousticWake("你好虚空",.06,.48,len(pcm)/32000)
            return None

        def decoder(pcm):
            voiced=pcm.count(LOUD)
            transcripts.append((mic.elapsed,voiced))
            return {20:"你好虚空，停止",21:"你好虚空",22:"停止",9:"但不要停"}[voiced]

        with tempfile.TemporaryDirectory() as profile:
            h=Host(Assistant(Path(profile)/"state.sqlite3"),executor=stub_work)
            def stop():
                stops.append(mic.elapsed)
                return h.stop_current()
            c=h.voice=VoiceController(lambda _:mic,decoder,h._store_voice_draft,stop,
                                      detect_wake=detector if acoustic else None,clock=lambda:mic.elapsed/1000)
            try:
                self.assertTrue(h.command({"kind":"text","text":"算 2+3"}))
                task=h.snapshot()["taskId"]
                self.assertTrue(h.approve(task))
                self.assertTrue(entered.wait(1))
                self.assertTrue(c.toggle())
                self.assertTrue(mic.first_done.wait(1))
                s=h.snapshot()
                self.assertEqual(detection,[(1170,20),(2100,9)] if acoustic else [])
                self.assertEqual(transcripts,[(1170,20)] if acoustic else [(1170,20),(2100,9)])
                self.assertEqual((stops,mic.followup_armed),([],[]))
                self.assertEqual((s["phase"],s["taskId"]),("acting",task))
                self.assertIsNone(s["receipt"])
                self.assertIsNone(s["voiceDraft"])
                self.assertFalse(h.cancel.is_set())
                self.assertIn("先单独说唤醒词",s["voice"]["hint"])

                if manual:
                    self.assertTrue(h.stop_current())
                    self.assertEqual(stops,[])  # not an automatic voice action
                    self.assertEqual(mic.followup_armed,[])
                else:
                    mic.next_turn.set()
                    self.assertTrue(mic.finished.wait(1))
                    self.assertEqual(len(mic.followup_armed),1)
                    self.assertEqual(len(stops),1)
                    self.assertEqual(stops[-1],transcripts[-1][0])
                    self.assertGreater(stops[0],mic.followup_armed[0])
                self.assertTrue(h.cancel.is_set())
                self.assertEqual(h.snapshot()["phase"],"stopping")
                self.assertIsNone(h.snapshot()["receipt"])  # request is not completion
                finish.set()
                wait(lambda:h.snapshot()["phase"]=="paused")
                receipt=h.snapshot()["receipt"]
                self.assertEqual(receipt["taskId"],task)
                self.assertEqual(receipt["status"],"stopped")
                self.assertTrue(receipt["stopConfirmed"])
                self.assertNotIn("result",receipt)
                self.assertIsNone(h.snapshot()["voiceDraft"])
                self.assertEqual(work,[True])  # no second host action
            finally:
                finish.set()
                c.mute()
                worker=h.begin_shutdown()
                if worker is not None:worker.join(2)


if __name__=="__main__":
    unittest.main()
