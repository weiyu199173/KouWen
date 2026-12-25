"""Independent actual old-reader/SQLite pause contention.

Only artificial public modules/fictional local profile, no actual user or
provider. This deliberately prolongs a *real already opened* reader in the
actual old xk-dsh worker. It neither mocks pause nor changes its result.
"""
import json
import sqlite3
import threading
import unittest
from unittest.mock import patch

from desktop.assistant import delegation
from desktop.qa.test_official_revision_host import RevisionOriginalHost
from desktop.voice.test_continuous import wait


class RevisionPauseReadRace(RevisionOriginalHost):
    def test_actual_old_ask_reader_versus_pause(self):
        task = self.first_held()
        held, release, done = threading.Event(), threading.Event(), threading.Event()
        row = delegation._row
        pause = delegation.pause
        calls, results = [], []
        def hold_read(db):
            result = row(db)
            if (threading.current_thread().name == "xk-dsh" and result
                    and result[0] == task.task_id and result[1] == 1
                    and not held.is_set()):
                held.set()
                release.wait(2)
            return result
        def observe_pause(app, exact):
            result = pause(app, exact)
            calls.append(result)
            return result
        def onset():
            try:
                results.append(self.binding.onset())
            finally:
                done.set()
        try:
            with patch.object(delegation, "_row", hold_read), patch.object(delegation, "pause", observe_pause):
                self.assertTrue(held.wait(2))
                self.feed([0] * 6 + [4100] * 20)
                self.assertTrue(wait(lambda: self.binding._ticket.veto.is_set()))
                t = threading.Thread(target=onset, daemon=True)
                t.start()
                returned_early = done.wait(.25)
                release.set()
                self.assertTrue(done.wait(3))
                t.join(1)
                with self.h.lock, sqlite3.connect(self.profile.path) as db:
                    observed = {
                        "oldReadHeld": True,
                        "onsetVeto": self.binding._ticket.veto.is_set(),
                        "onsetReturnedWhileReadHeld": returned_early,
                        "pauseResults": calls,
                        "onsetWitness": self.binding._onset_witness is not None,
                        "dbActive": db.execute("SELECT active FROM dsh_delegation").fetchone()[0],
                        "oldHistory": self.rows()[0][1],
                        "transportOnset": self.transport.onset_record is not None,
                        "acceptedOnset": results,
                        "asrOwnedPosts": self.asr_posts,
                        "pairRetired": self.pair.report()["retired"],
                    }
                print(json.dumps(observed, ensure_ascii=False))
                self.assertEqual(results, [True])
                self.assertEqual(calls, [True])
                self.assertFalse(returned_early)
                self.assertTrue(observed["onsetWitness"] and observed["transportOnset"])
                self.assertEqual((observed["dbActive"], observed["oldHistory"]), (2, "withdrawn"))
                self.assertEqual(observed["asrOwnedPosts"], 1)
                self.assertFalse(observed["pairRetired"])
        finally:
            release.set()

    def test_post_commit_bind_veto_unknown_stop(self):
        self.prepare_host()
        receipt = self.recognize(self.first())
        original = self.binding.bind_admitted
        def stop_before_ticket(task, turn):
            # The original SQLite transaction already committed at this
            # point. Actually retire this owned synthetic source before
            # attempting the original ticket bind, not a fake result.
            self.source.stop()
            return original(task, turn)
        with patch.object(self.binding, "bind_admitted", stop_before_ticket):
            self.assertFalse(self.binding.submit(receipt))
        self.assertTrue(self.source.join(3))
        self.assertTrue(self.source.release_known)
        task = self.h._dsh_task
        self.assertIsNotNone(task)
        self.assertEqual(self.h.phase, "error")
        self.assertEqual(self.rows()[0][0:2], (1, "failed"))
        self.assertFalse(self.transport.held.is_set())
        calls = []
        before = delegation.revoke
        def unknown(app, exact):
            self.assertIs(exact, task)
            calls.append(exact)
            return False if len(calls) == 1 else before(app, exact)
        with patch.object(delegation, "revoke", unknown):
            self.assertFalse(self.h.command({"kind": "dsh_stop", "taskId": task.task_id,
                                             "revision": task.revision}))
            marked = self.h._dsh_unknown_stop is task
            self.h.begin_shutdown()
            print(json.dumps({"actualSourceRetired": True, "revision1FailedBeforeWire": True,
                              "asrOwnedPosts": self.asr_posts, "officialModelHeld": self.transport.held.is_set(),
                              "unknownMarker": marked, "revokeCalls": len(calls),
                              "phase": self.h.phase, "taskRetained": self.h._dsh_task is task},
                              ensure_ascii=False))
            self.assertEqual(len(calls), 1)
            self.assertTrue(marked)
            self.assertIs(self.h._dsh_task, task)
            self.assertEqual(self.h.phase, "error")


if __name__ == "__main__":
    unittest.main()
