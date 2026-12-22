"""Fake-driver checks only. Actual OS readback not certified by this suite."""
import sys
import threading
import unittest

from .calculator import Unsupported, _LOCK
from .editor_draft import _run, canonical_text, execute_draft

class Driver:
    def __init__(self,states=("", "核对\n星图🪐"),*,position=None):
        self.calls=[]
        self.states=list(states)
        self.position=position
        self.typed=None
    def open_fresh(self,check):
        check()
        self.calls.append("open")
    def locate(self):
        self.calls.append("locate")
        return self.position
    def write(self,text):
        self.calls.append("write")
        self.typed=text
    def read(self):
        self.calls.append("read")
        return self.states.pop(0)
    def close(self):
        self.calls.append("release")

class EditorDraftTests(unittest.TestCase):
    def run_with(self,d,text="核对\n星图🪐",*,stop=lambda:False,emit=lambda _:None,name="TextEdit"):
        return _run(text,True,stop,emit,lambda:(name,d))

    def test_canonical_only_crlf_and_utf16_bounds(self):
        self.assertEqual(canonical_text(" 甲\r\n\n乙\t ")," 甲\n\n乙\t ")
        self.assertEqual(canonical_text("é"),"é")
        self.assertEqual(canonical_text("e\u0301"),"e\u0301")
        self.assertEqual(canonical_text("🪐"*256),"🪐"*256)
        self.assertEqual(canonical_text("\r\n"*511+"x"),"\n"*511+"x")
        for s in (None,False," ","\n\t","a\rb","\r\nx\r","a\u202eb","a\u2028b",
                  "x\x00","x\x1b","x\ud800","a"*513,"🪐"*256+"x"):
            self.assertIsNone(canonical_text(s))

    def test_no_approval_or_invalid_never_resolves_platform(self):
        def never():
            self.fail("driver requested before consent/valid text")
        for value in (False,1,"approved"):
            self.assertEqual(_run("ab",value,lambda:False,lambda _:None,never)["status"],"denied")
        self.assertEqual(_run(" "*2,True,lambda:False,lambda _:None,never)["status"],"invalid")

    def test_positive_native_readback_and_no_draft_leak(self):
        text="核对\r\n星图🪐"
        d=Driver(("", "", "核对\r\n星图🪐"),
                 position={"space":"macos-ax-screen","screen_x":42,"screen_y":-200,"draftText":text})
        events=[]
        r=self.run_with(d,text,emit=events.append)
        self.assertEqual(r["status"],"verified")
        self.assertEqual(r["app"],"TextEdit")
        self.assertEqual(r["evidence"],"native-editor-readback")
        self.assertEqual(r["length"],7)
        self.assertEqual(r["submittedCount"],1)
        self.assertTrue(all(r[k] for k in ("sent","openSubmitted","launched","freshEmptyVerified")))
        self.assertFalse(r["stopRequested"])
        self.assertFalse(r["stopConfirmed"])
        self.assertEqual(d.typed,"核对\n星图🪐")
        self.assertEqual(d.calls,["open","read","locate","write","read","read","release"])
        self.assertEqual([e["stage"] for e in events],["opened","target","invoked","readback"])
        self.assertEqual(events[-1],{"phase":"acting","stage":"readback"})
        self.assertEqual(events[1]["control"],"draft")
        self.assertEqual(events[1]["screen_y"],-200)
        self.assertNotIn("draftText",events[1])
        self.assertNotIn("星图",str(r)+str(events))

    def test_never_overwrite_any_nonempty_or_unknown_editor(self):
        for existing in ("existing unsaved", " ","\n", "\r\n",None):
            d=Driver((existing,))
            r=self.run_with(d)
            self.assertEqual(r["status"],"unverified")
            self.assertFalse(r["sent"])
            self.assertFalse(r["freshEmptyVerified"])
            self.assertNotIn("write",d.calls)
            self.assertEqual(d.calls,["open","read","release"])

    def test_existing_app_prevents_any_attempt_to_read_or_write(self):
        class Existing(Driver):
            def open_fresh(self,check):raise Unsupported("private already-open title")
        d=Existing()
        r=self.run_with(d)
        self.assertEqual(r["status"],"unavailable")
        self.assertTrue(r["openSubmitted"])
        self.assertFalse(r["launched"])
        self.assertFalse(r["sent"])
        self.assertEqual(d.calls,["release"])
        self.assertNotIn("private",str(r))

    def test_readback_must_be_exact_never_retries_write(self):
        for written,readback in (("ab", "ab\n"), ("e\u0301", "é"), ("草稿\n第二行", "草稿\r第二行")):
            d=Driver(("",readback))
            r=self.run_with(d,written)
            self.assertEqual(r["status"],"unverified")
            self.assertEqual(d.calls.count("write"),1)
            self.assertEqual(r["submittedCount"],1)
            self.assertTrue(r["sent"])
            self.assertNotIn("evidence",r)
            self.assertNotIn("length",r)

    def test_cancelled_at_multiple_effect_boundaries(self):
        e=threading.Event();d=Driver()
        e.set();r=self.run_with(d,stop=e.is_set)
        self.assertEqual(d.calls,[])
        self.assertEqual(r["status"],"stopped")
        self.assertFalse(r["openSubmitted"])
        self.assertTrue(r["stopConfirmed"])

        e.clear();d=Driver()
        def on_event(x):
            if x["stage"]=="target": e.set()
        r=self.run_with(d,stop=e.is_set,emit=on_event)
        self.assertEqual(d.calls,["open","read","locate","release"])
        self.assertEqual(r["status"],"stopped")
        self.assertFalse(r["sent"])
        self.assertTrue(r["stopConfirmed"])

        e.clear();d=Driver()
        def after_write(x):
            if x["stage"]=="invoked":e.set()
        r=self.run_with(d,stop=e.is_set,emit=after_write)
        self.assertEqual(d.calls,["open","read","locate","write","release"])
        self.assertEqual(r["status"],"stopped")
        self.assertTrue(r["sent"])
        self.assertTrue(r["stopRequested"])
        self.assertTrue(r["stopConfirmed"])
        self.assertNotIn("evidence",r)

    def test_native_write_error_is_ambiguous_not_retry_or_fake_stop(self):
        class WroteButTimeout(Driver):
            def write(self,t):
                super().write(t)
                raise TimeoutError(f"sensitive content = {t}")
        d=WroteButTimeout()
        r=self.run_with(d)
        self.assertEqual(r["status"],"unverified")
        self.assertEqual(r["submittedCount"],1)
        self.assertTrue(r["sent"])
        self.assertFalse(r["stopConfirmed"])
        self.assertNotIn("星图",r["detail"])
        self.assertNotIn("sensitive",str(r))

    def test_release_failure_cannot_confirm_stop_or_success(self):
        class ReleaseFails(Driver):
            def close(self):raise RuntimeError("private native metadata")
        d=ReleaseFails()
        r=self.run_with(d)
        self.assertEqual(r["status"],"unverified")
        self.assertNotIn("evidence",r)
        d=ReleaseFails()
        e=threading.Event()
        r=self.run_with(d,stop=e.is_set,emit=lambda _:e.set())
        self.assertTrue(r["stopRequested"])
        self.assertFalse(r["stopConfirmed"])
        self.assertEqual(r["status"],"unverified")
        self.assertNotIn("private",str(r))

    def test_shared_calc_lock_and_untrusted_geometry(self):
        d=Driver()
        _LOCK.acquire()
        try:
            r=self.run_with(d)
            self.assertEqual(r["status"],"busy")
            self.assertEqual(d.calls,[])
        finally:
            _LOCK.release()
        for pos in ({"space":"x","screen_x":1,"screen_y":2},
                    {"space":"windows-uia-physical","screen_x":float("nan"),"screen_y":200},
                    {"space":"windows-uia-physical","screen_x":True,"screen_y":200},
                    {"space":"windows-uia-physical","screen_x":0,"screen_y":1<<64}):
            d=Driver(position=pos);events=[]
            self.assertEqual(self.run_with(d,emit=events.append,name="Notepad")["status"],"verified")
            self.assertNotIn("screen_x",events[1])

    @unittest.skipUnless(sys.platform.startswith("linux"),"Linux gate only; never opens an editor")
    def test_production_linux_no_fallback(self):
        r=execute_draft("draft",approved=True)
        self.assertEqual(r["status"],"unavailable")
        self.assertFalse(r["openSubmitted"])
        self.assertFalse(r["sent"])

class EditorDraftTimelineTests(unittest.TestCase):
    def run_turn(self, *, readback=None, stop=None, release_fails=False):
        from unittest.mock import patch
        from desktop.host import Host
        from . import editor_draft

        body="待核对：周五补充第二条会议纪要。"
        entered, proceed = threading.Event(), threading.Event()
        delayed = []
        self.assertIn(stop,(None,"reading","callback","release"))
        def hold():
            entered.set()
            if not proceed.wait(5):
                raise TimeoutError("fixture gate")
        class GatedDriver(Driver):
            def read(self):
                if stop=="reading" and self.typed is not None:
                    hold()
                return super().read()
            def close(self):
                if stop=="release":
                    hold()
                super().close()
                if release_fails:
                    raise RuntimeError("fixture release failed")

        driver=GatedDriver(("",body if readback is None else readback))
        class Assistant:
            def due(self):
                return []
        def execute(text, *, on_event, **kwargs):
            delayed.append(on_event)
            def notify(event):
                if stop=="callback" and event["stage"]=="readback":
                    hold()
                on_event(event)
            return execute_draft(text,on_event=notify,**kwargs)

        host=Host(Assistant(),draft_executor=execute,enable_draft=True,timeline=True)
        with patch.object(editor_draft,"_native",return_value=("Notepad",driver)) as factory:
            try:
                self.assertTrue(host.command({"kind":"text","text":"在系统编辑器写未保存草稿："+body}))
                pending=host.snapshot()
                self.assertEqual(pending["phase"],"awaiting_approval")
                self.assertIn(body,pending["detail"])
                factory.assert_not_called()
                tid=pending["taskId"]
                self.assertTrue(host.command({"kind":"approve","taskId":tid}))
                if stop:
                    self.assertTrue(entered.wait(1))
                    self.assertTrue(host.command({"kind":"stop","taskId":tid}))
                    interim=host.snapshot()
                    self.assertEqual((interim["phase"],interim["receipt"]),("stopping",None))
                proceed.set()
                host._worker.join(2)
                self.assertFalse(host._worker.is_alive())
                snapshot=host.snapshot()
                timeline=host.timeline.snapshot()["events"]
                self.assertNotIn(body,str(timeline)+str(snapshot))
                self.assertEqual(driver.typed,body)
                self.assertEqual(driver.calls,["open","read","locate","write","read","release"])
                self.assertEqual(snapshot["receipt"]["submittedCount"],1)
                factory.assert_called_once_with()
                # A retired callback must never add evidence under another or no task.
                self.assertTrue(host.command({"kind":"text","text":"在系统编辑器写未保存草稿：新草稿。"}))
                current=host.snapshot()["taskId"]
                self.assertNotEqual(current,tid)
                self.assertIsNotNone(current)
                before=host.timeline.snapshot()["events"]
                delayed[0]({"phase":"acting","stage":"readback"})
                self.assertEqual(host.timeline.snapshot()["events"],before)
                self.assertTrue(host.command({"kind":"deny","taskId":current}))
                return snapshot,[e["kind"] for e in timeline]
            finally:
                proceed.set()
                if host._worker is not None:
                    host._worker.join(2)

    def test_exact_readback_is_a_step_before_verification(self):
        snapshot,events=self.run_turn()
        self.assertEqual(events[-3:],["invoked","readback","verified"])
        self.assertEqual((snapshot["phase"],snapshot["receipt"]["lastNativeStage"]),("done","readback"))

    def test_mismatch_is_not_evidence_even_after_one_write(self):
        snapshot,events=self.run_turn(readback="独立读回不符。")
        self.assertEqual(events[-2:],["invoked","unverified"])
        self.assertEqual(snapshot["phase"],"error")

    def test_stop_before_late_match_waits_for_release_and_records_no_readback(self):
        snapshot,events=self.run_turn(stop="reading")
        self.assertEqual(events[-3:],["invoked","stop_requested","stopped"])
        self.assertEqual(snapshot["phase"],"paused")
        self.assertTrue(snapshot["receipt"]["stopConfirmed"])
        self.assertNotIn("evidence",snapshot["receipt"])

    def test_exact_readback_callback_after_stop_is_only_late(self):
        snapshot,events=self.run_turn(stop="callback")
        # The exact match had already been decided before Stop, but the
        # Host did not receive its stage until afterward. No new readback
        # stage may be published after Stop; preserve the terminal result.
        self.assertEqual(events[-3:],["stop_requested","late_callback","verified"])
        self.assertNotIn("readback",events)
        self.assertTrue(snapshot["receipt"]["stopRequested"])
        self.assertFalse(snapshot["receipt"]["stopConfirmed"])
        self.assertIn("停止请求晚于已完成操作",snapshot["detail"])

    def test_readback_step_does_not_certify_release(self):
        snapshot,events=self.run_turn(release_fails=True)
        self.assertEqual(events[-3:],["invoked","readback","unverified"])
        self.assertEqual(snapshot["phase"],"error")
        self.assertNotIn("evidence",snapshot["receipt"])


if __name__=="__main__":unittest.main()
