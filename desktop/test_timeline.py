from contextlib import closing
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from http.client import HTTPConnection

from desktop.assistant import Assistant
from desktop.host import Host, make_server
from desktop.timeline import Timeline, replay


class TimelineTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.app = Assistant(Path(d.name) / "profile.db")

    def begin(self, host, text="算123+456"):
        self.assertTrue(host.command(dict(kind="text", text=text)))
        return host.task.id

    def test_explicit_alternative_is_a_final_only_content_free_cue(self):
        from desktop.grounding.order_turn import classify_order_cue
        typed = ("这个还是那个", "那个还是这个？", "这个还是那个?")
        unchanged = ("不是这个还是那个", "引用「这个还是那个」", "这个订单什么时候到？",
                     "这个？", "那个还是这个人", "这个还是那个？我不是在问订单", "随口聊天")
        t = Timeline()
        for text in typed:
            self.assertEqual(classify_order_cue(text), "clarify")
        for text in unchanged:
            self.assertEqual(classify_order_cue(text), "unknown")
        for kind in ("preview", "empty", "decoded"):
            t.record(1, "voice", kind, order_cue=classify_order_cue(typed[0]))
        t.record(1, "host", "decoded", order_cue="clarify")
        t.record(2, "voice", "decoded", order_cue=typed[0])
        data = t.snapshot()
        self.assertEqual([e["orderCue"] for e in data["events"]],
                         [None, None, "clarify", None, None])
        self.assertNotIn(typed[0], repr(data))

    def test_no_credentials_or_content_and_no_replay_side_effects(self):
        callbacks = []
        def run(*args, on_event, **kwargs):
            callbacks.append(on_event)
            on_event(dict(stage="target", control="4", screen_x=111))
            on_event(dict(stage="invoked"))
            return dict(status="verified", evidence="native-calculator-display", result=579)
        h = Host(self.app, run, enable_draft=True, timeline=True)
        first = self.begin(h, "在系统编辑器写一份未保存草稿：私人信息")
        self.assertTrue(h.stop(first, deny=True))
        second = self.begin(h)
        self.assertFalse(h.approve(first))
        self.assertTrue(h.approve(second))
        h._worker.join(2)
        report = h.timeline.snapshot()
        self.assertEqual(report["projection"], "done")
        self.assertEqual([e["kind"] for e in report["events"]],
                         ["editor_draft","denied","calculator","approved","target","invoked","verified"])
        for secret in (first, second, "私人信息", "control", "screen_x", "result"):
            self.assertNotIn(secret, json.dumps(report, ensure_ascii=False))
        self.begin(h)
        callbacks[0](dict(stage="invoked"))
        self.assertEqual(h.timeline.snapshot()["events"][-1]["kind"], "calculator")
        self.assertEqual(len(callbacks), 1)

    def test_stop_is_not_confirmation(self):
        ready, release = threading.Event(), threading.Event()
        def run(*args, on_event, **kw):
            ready.set()
            release.wait(3)
            on_event(dict(stage="invoked"))
            return {"status": "stopped"}
        h = Host(self.app, run, timeline=True)
        tid = self.begin(h)
        h.approve(tid)
        try:
            self.assertTrue(ready.wait(2))
            self.assertTrue(h.stop(tid))
            self.assertTrue(h.stop(tid))
            self.assertEqual(h.timeline.snapshot()["projection"], "stopping")
        finally:
            release.set()
            h._worker.join(2)
        report = h.timeline.snapshot()
        self.assertEqual(report["projection"], "paused")
        self.assertEqual([e["kind"] for e in report["events"]][-3:],
                         ["stop_requested", "late_callback", "stopped"])

    def test_failed_thread_can_be_followed_by_new_task(self):
        h = Host(self.app, timeline=True)
        tid = self.begin(h)
        with patch.object(threading.Thread, "start", side_effect=RuntimeError):
            self.assertFalse(h.approve(tid))
        self.assertEqual(h.timeline.snapshot()["projection"], "error")
        self.assertIsNone(h._worker)
        self.begin(h)

    def test_missing_prefix_duplicate_and_gap(self):
        t = Timeline(3)
        for name in ("calculator", "approved", "verified"):
            t.record(1, "host", name)
        events = tuple(t._events)
        self.assertEqual(replay(events[::2]), "incomplete")
        self.assertEqual(replay(events + events[-1:]), "incomplete")
        t.record(2, "host", "calculator")
        self.assertEqual(t.snapshot()["dropped"], 1)
        self.assertEqual(t.snapshot()["projection"], "incomplete")
        t.record(2, "host", "denied")
        t.record(3, "host", "calculator")
        self.assertEqual(t.snapshot()["projection"], "pending")

    def test_span_rejects_bad_endpoints_without_losing_onset(self):
        t = Timeline()
        start = t._epoch + 1000000
        with patch("desktop.timeline.time.monotonic_ns", return_value=start + 5000000):
            for last in (None, start - 1, start, start + 6000000, True):
                t.record(1, "voice", "speech", start, last_voiced_ns=last)
            t.record(2, "host", "calculator", start, last_voiced_ns=start + 2000000)
            events = t.snapshot()["events"]
            self.assertTrue(all(e["lastVoicedUs"] is None for e in events))
            self.assertTrue(all(e["observedUs"] == 1000 for e in events))

    def test_authenticated_opt_in_only(self):
        for enabled in (False, True):
            h = Host(self.app, timeline=enabled)
            with make_server(h) as server:
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    for token in ("", server.token):
                        with closing(HTTPConnection(*server.server_address, timeout=2)) as conn:
                            conn.request("GET", "/api/timeline", headers={"X-Xukong-Key": token})
                            r = conn.getresponse()
                            self.assertEqual(r.status, 200 if enabled and token else 404)
                            self.assertEqual(r.getheader("Cache-Control"), "no-store")
                            r.read()
                finally:
                    server.shutdown()
                    thread.join(2)


class VoiceTimingTests(unittest.TestCase):
    def test_voice_scope_mute_reopen_rejects_late_events_without_new_metadata(self):
        t = Timeline()
        first = t.begin_voice_capture()
        t.record(41, "voice", "preview", capture=first)
        t.end_voice_capture(first)
        cleared = t.snapshot()
        self.assertIsNone(cleared["voiceCapture"])
        self.assertEqual([e["kind"] for e in cleared["events"]], ["preview"])
        second = t.begin_voice_capture()
        scope = t.snapshot()["voiceCapture"]
        self.assertEqual(scope["afterSeq"], 1)
        self.assertGreater(second, first)
        t.record(41, "voice", "decoded", order_cue="select", capture=first)
        t.end_voice_capture(first) # A late close cannot clear a newer capture.
        t.record(42, "voice", "preview", capture=second)
        state = t.snapshot()
        self.assertEqual(state["voiceCapture"], scope)
        self.assertEqual(scope["revision"], second)
        self.assertLessEqual(scope["openedUs"], state["nowUs"])
        self.assertEqual([(e["revision"], e["kind"]) for e in state["events"]],
                         [(41, "preview"), (42, "preview")])

    def test_real_vad_pairs_onset_with_decode_without_transcript(self):
        from types import SimpleNamespace
        from desktop.voice import local_asr, mic
        from desktop.voice.test_controller import LOUD, QUIET, wait
        from desktop.voice.controller import SILENT_END
        from desktop.voice.test_mic import PortAudio
        driver = PortAudio()
        h = Host(None, timeline=True)
        with patch.object(local_asr, "LocalASR") as decoder:
            decoder.return_value.decode_pcm16.return_value = "私人内容"
            h.configure_voice("synthetic")
        with patch.object(mic.importlib, "import_module", return_value=driver):
            self.assertTrue(h.voice.set_capture_target(True, h.voice.view()["captureRevision"]))
            wait(lambda: h.voice.view()["stage"] == "wake")
        try:
            # The simulated first frame was captured 30 ms before its callback.
            wait(lambda: h.timeline.snapshot()["nowUs"] > 35000)
            for turn, age in enumerate((.03, None, 5, -.01, .03)):
                for i, chunk in enumerate([LOUD]*6 + [QUIET]*SILENT_END):
                    adc = 100 + turn + .03*i
                    if turn == 4 and i == 5:
                        age = None  # Missing final voiced timestamp must not reuse the previous one.
                    clock = SimpleNamespace(inputBufferAdcTime=adc,
                                            currentTime=None if age is None else adc+age)
                    # Synthetic producer only. Wait for a free reader lock before
                    # simulating an uncontended callback. Real callbacks never wait.
                    with h.voice._capture._cond:
                        driver.cfg["callback"](chunk, 480, clock, False)
                    wait(lambda: not h.voice._capture._queue)
                wait(lambda: len(h.timeline.snapshot()["events"]) == 2*(turn+1))
                data = h.timeline.snapshot()
                start, end = data["events"][-2:]
                self.assertEqual(start["kind"], "speech" if turn in (0, 4) else "untimed")
                self.assertEqual(end["kind"], "decoded")
                self.assertEqual(start["revision"], end["revision"])
                self.assertEqual(data["projection"], "idle")
                self.assertNotIn("私人内容", str(data))
                if turn == 0:
                    self.assertGreater(start["lastVoicedUs"], start["observedUs"])
                    self.assertLess(start["lastVoicedUs"], start["receivedUs"])
                    self.assertGreaterEqual(start["receivedUs"] - start["observedUs"], 29_999)
                else:
                    self.assertIsNone(start["lastVoicedUs"])
        finally:
            worker = h.voice.mute()
            if worker:
                worker.join(2)
