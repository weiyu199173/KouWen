"""Host-only regressions for the optional, owned X11 editor; no display or device."""
from contextlib import contextmanager
from email.message import Message
from io import BytesIO
import json
from pathlib import Path
import sqlite3
import sys
from threading import Event, RLock
from types import SimpleNamespace
import unittest

from desktop.assistant import Assistant
from desktop.host import Handler, Host

COMMAND = "在自有 X11 测试窗写草稿："
DIGITS = "007349"
STAGES = ("opened","target","invoked","readback")


def http_command(core, command, *, allowed=True):
    """Actual HTTP Handler dispatch over synthetic bytes, no bound socket."""
    class InProcessHandler(Handler):
        def __init__(self):
            raw = json.dumps(command).encode()
            self.path = "/api/command"
            self.server = SimpleNamespace(core=core, origin="http://127.0.0.1:9", token="fictional")
            self.connection = SimpleNamespace(settimeout=lambda s: None)
            self.headers = Message()
            for k,v in (("Host","127.0.0.1:9"), ("Origin",self.server.origin),
                        ("X-Xukong-Key",self.server.token if allowed else "wrong"),
                        ("Content-Length",str(len(raw))), ("Content-Type","application/json")):
                self.headers[k] = v
            self.rfile = BytesIO(raw)
        def reply(self, status, payload):
            return status, payload
    return InProcessHandler().do_POST()


class MemoryProfile(Assistant):
    """Exercise the real result guard/readback SQL without a fixture on disk."""

    def __init__(self, name):
        self.path = Path("/synthetic-only") / name / "state.sqlite3"
        self.local_model = self.external_model = None
        self.lock = RLock()
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.executescript("""
            CREATE TABLE reminders(id INTEGER, body TEXT, at INTEGER);
            CREATE TABLE result_guard(k INTEGER PRIMARY KEY, generation INTEGER, state TEXT);
            INSERT INTO result_guard VALUES(1,0,'history');
            CREATE TABLE results(k INTEGER PRIMARY KEY, body TEXT);
        """)

    @contextmanager
    def _db(self, *, expected_path=None):
        if expected_path is not None and self.path != expected_path:
            raise ValueError("fictional profile changed")
        with self.lock, self.db:
            yield self.db

    def audit(self):
        with self._db() as db:
            return (db.execute("SELECT state FROM result_guard").fetchone()[0],
                    db.execute("SELECT count(*) FROM results").fetchone()[0])


def verified(text, **change):
    return dict(status="verified", app="X11OwnedDraft", evidence="owned-x11-pixel-readback",
                length=len(text), submittedCount=1, sent=True, freshEmptyVerified=True,
                openSubmitted=True, launched=True, releaseConfirmed=True,
                stopRequested=False, stopConfirmed=False) | change


@unittest.skipUnless(sys.platform == "linux", "owned private X11 test Host")
class OwnedX11HostTest(unittest.TestCase):
    def profile(self, name="current"):
        profile = MemoryProfile(name)
        self.addCleanup(profile.db.close)
        return profile

    def request(self, core, *, expected=True, draft=DIGITS):
        self.assertTrue(core.command({"kind":"text", "text":COMMAND + draft}))
        status = core.snapshot()
        self.assertEqual(status["phase"], "awaiting_approval" if expected else "error")
        if expected:
            self.assertIn(draft, status["detail"])
            self.assertIsNotNone(status["taskId"])
        else:
            self.assertIsNone(status["taskId"])
        return status["taskId"]

    def complete(self, core):
        core._worker.join(2)
        self.assertFalse(core._worker.is_alive())
        return core.snapshot()

    def test_default_disabled_bad_inputs_and_wrong_consent_never_dispatch(self):
        core = Host(self.profile())
        self.request(core, expected=False)
        calls = []
        core = Host(self.profile(), owned_x11_draft_executor=lambda *a,**k:calls.append(a))
        for bad in ("", "123", "1234567890123", "１２３４", " 1234", "4489\n"):
            self.request(core, expected=False, draft=bad)
        tid = self.request(core)
        self.assertFalse(core.command({"kind":"approve", "taskId":"old"}))
        self.assertTrue(core.command({"kind":"deny", "taskId":tid}))
        self.assertFalse(core.command({"kind":"approve", "taskId":tid}))
        self.assertEqual(calls, [])
        self.assertIn("not-started", core.snapshot()["taskReview"]["receipt"])

    def test_one_exact_write_readback_and_only_content_free_evidence(self):
        calls = []
        def adapter(text, *, approved, cancelled, on_event):
            calls.append((text, approved, cancelled()))
            for stage in STAGES:
                on_event({"stage":stage})
            return verified(text)
        profile = self.profile()
        core = Host(profile, owned_x11_draft_executor=adapter)
        code, review = http_command(core, {"kind":"text","text":COMMAND+DIGITS})
        self.assertEqual(code,200)
        tid = review["reviewTaskId"]
        self.assertEqual(core.snapshot()["taskId"],tid)
        self.assertEqual(http_command(core, {"kind":"approve","taskId":tid}, allowed=False)[0],404)
        self.assertEqual(calls,[])
        self.assertEqual(http_command(core, {"kind":"approve","taskId":tid})[0],200)
        state = self.complete(core)
        self.assertEqual(calls, [(DIGITS,True,False)])
        self.assertEqual((state["phase"], state["receipt"]["taskId"], state["taskReview"]["receipt"]),
                         ("done", tid, "verified"))
        self.assertEqual(state["receipt"]["evidence"], "owned-x11-pixel-readback")
        self.assertNotIn(DIGITS, str(state))
        self.assertEqual(profile.audit(), ("editor",0))
        self.assertFalse(core.command({"kind":"approve", "taskId":tid}))

    def test_taken_over_after_possible_input_receipt_unknown_no_reentry(self):
        opened, release = Event(), Event()
        calls = []
        def adapter(text, *, approved, cancelled, on_event):
            calls.append(text)
            for stage in STAGES[:-1]:
                on_event({"stage":stage})
            opened.set()
            if not release.wait(2):
                raise AssertionError("test barrier")
            self.assertTrue(cancelled())
            # A late readback does not certify the withdrawn turn.
            on_event({"stage":"readback"})
            return verified(text)
        profile = self.profile()
        core = Host(profile, owned_x11_draft_executor=adapter)
        tid = self.request(core)
        self.assertTrue(core.command({"kind":"approve", "taskId":tid}))
        try:
            self.assertTrue(opened.wait(2))
            self.assertEqual(http_command(core, {"kind":"stop","taskId":"old"})[0],409)
            self.assertEqual(http_command(core, {"kind":"stop","taskId":tid})[0],200)
            self.assertEqual(core.snapshot()["phase"],"stopping")
            self.assertEqual(http_command(core, {"kind":"text","text":COMMAND+"6821"})[0],409)
        finally:
            release.set()
            state = self.complete(core)
        self.assertEqual((state["phase"],state["receipt"]["status"],state["taskReview"]["receipt"]),
                         ("error","unverified","unknown"))
        self.assertEqual(state["receipt"]["submittedCount"],1)
        self.assertIs(state["receipt"]["stopConfirmed"],False)
        self.assertEqual(calls,[DIGITS])
        self.assertEqual(profile.audit(),("unknown",0))

    def test_stop_before_input_needs_terminal_adapter_confirmation(self):
        for releases in (True,False):
            ready, release = Event(), Event()
            def adapter(text, *, approved, cancelled, on_event):
                on_event({"stage":"target"})
                ready.set()
                if not release.wait(2):
                    raise AssertionError("test barrier")
                self.assertTrue(cancelled())
                return {"status":"stopped", "submittedCount":0,"sent":False,
                        "stopRequested":True,"stopConfirmed":True,"releaseConfirmed":releases}
            core = Host(self.profile(), owned_x11_draft_executor=adapter)
            tid = self.request(core)
            self.assertTrue(core.command({"kind":"approve", "taskId":tid}))
            try:
                self.assertTrue(ready.wait(2))
                self.assertTrue(core.command({"kind":"stop", "taskId":tid}))
            finally:
                release.set()
                state = self.complete(core)
            self.assertEqual(state["taskReview"]["receipt"],"stopped" if releases else "unknown")
            self.assertEqual(state["receipt"]["submittedCount"],0)
            self.assertEqual(state["receipt"]["stopConfirmed"],releases)

    def test_reject_mismatch_or_missing_readback_cleanup_and_target_swap(self):
        for stages, fields in (((),{}),(("readback",),{}),(STAGES[-2:],{}),(STAGES,{"app":"Notepad"}),
                               (STAGES,{"length":2}),(STAGES,{"freshEmptyVerified":False}),
                               (STAGES,{"releaseConfirmed":False}),(STAGES,{"submittedCount":0})):
            def adapter(text, *, approved, cancelled, on_event):
                for stage in stages:
                    on_event({"stage":stage})
                return verified(text, **fields)
            core = Host(self.profile(), owned_x11_draft_executor=adapter)
            tid = self.request(core)
            self.assertTrue(core.command({"kind":"approve", "taskId":tid}))
            self.assertEqual(self.complete(core)["taskReview"]["receipt"],"unknown")
        core = Host(self.profile(), owned_x11_draft_executor=lambda *a,**k:self.fail("wrong profile"))
        tid = self.request(core)
        core.assistant = self.profile("another")
        self.assertFalse(core.command({"kind":"approve", "taskId":tid}))
        self.assertIsNone(core.snapshot()["receipt"])

    def test_late_stop_after_proven_readback_does_not_erase_fact(self):
        got, release = Event(), Event()
        def adapter(text, *, approved, cancelled, on_event):
            for stage in STAGES:
                on_event({"stage":stage})
            got.set()
            if not release.wait(2):
                raise AssertionError("test barrier")
            return verified(text)
        core = Host(self.profile(), owned_x11_draft_executor=adapter)
        tid = self.request(core)
        self.assertTrue(core.command({"kind":"approve", "taskId":tid}))
        try:
            self.assertTrue(got.wait(2))
            self.assertTrue(core.command({"kind":"stop", "taskId":tid}))
        finally:
            release.set()
            state = self.complete(core)
        self.assertEqual(state["receipt"]["status"],"verified")
        self.assertIs(state["receipt"]["stopRequested"],True)
        self.assertIs(state["receipt"]["stopConfirmed"],False)
        self.assertIn("停止请求晚于已完成操作",state["detail"])
