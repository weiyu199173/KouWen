"""G04 contract test: actual Host + Qt-owned witness API, no real Qt or input."""
from contextlib import ExitStack
import json
import sys
from threading import Thread
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from ..grounding.order_pet_preview import OrderPetPreview
from ..grounding.plan_preview_fixture import canned_stream
from ..qa.local_reply_order_stop_fixture import StateReadBarrier
from ..qa.order_spoken_preview_fixture import Partial, TimedFeed
from ..voice.controller import FOLLOW_SILENT_END, SILENT_END, VoiceController
from ..voice.test_controller import wait
from ..host import Host, make_server
from . import qt_source as qa, qt_voice_qa


def host(enabled=True):
    return Host(SimpleNamespace(due=lambda: []), timeline=True, native_fixture_preview=enabled)


class Source:
    def __init__(self, core, nonce, generation, *, available=True):
        self.bridge = qa._PreviewBridge(core)
        self.widget = SimpleNamespace(title="same exact title")
        self.available = available
        self.generation = generation
        self.bound = self.notice = None
        self.closed = False
        self.diagnostic = qa._NativeDiagnostic(self.widget, nonce, self.bind, self.bridge.lose)

    def bind(self, widget, scope, notice):
        if not self.available:
            raise OSError("no native provider")
        if widget is not self.widget:
            raise RuntimeError("wrong window object")
        self.bound, self.notice = scope, notice
        return self

    def sample(self, scope):
        return (qa.NativeForeground(scope.window, self.generation, 1, True)
                if self.bound is scope and not self.closed else None)

    def matches_widget(self, widget):
        return widget is self.widget and not self.closed

    def invalidate(self):
        self.closed = True
        self.notice(qa.Loss.SOURCE_LOST)

    def start(self, dataset, row):
        read_fence = self.bridge.begin_read()
        before = self.diagnostic.before_dom()
        ticket = self.bridge.before_read(before, dataset, row, read_fence)
        return before,ticket

    def finish(self, read, document_focused=True):
        before,ticket = read
        proof = self.diagnostic.after_dom(before, document_focused)
        return self.bridge.after_read(ticket, proof=="observed-read-only")


class CandidatePreview(TestCase):
    def test_two_same_title_window_objects_and_late_read_after_close(self):
        core = host()
        a = Source(core,"a"*36,"same-fixture-generation-label")
        b = Source(core,"b"*36,"same-fixture-generation-label")
        self.assertEqual(a.widget.title,b.widget.title)
        self.assertIsNot(a.widget,b.widget)
        a_ready = a.start("atlas","atlas-lake")
        self.assertNotIn("orderPreview",core.snapshot())
        self.assertTrue(a.finish(a_ready))
        self.assertEqual(core.snapshot()["orderPreview"]["candidateId"],"QA-ATLAS-01")
        self.assertEqual(core.snapshot()["orderPreview"]["source"],"owned_qt_fixture")
        first_scope = core.snapshot()["orderPreviewScope"]
        self.assertFalse(b.finish(b.start("seeds","seeds-salt")),"same title is not a takeover")
        self.assertEqual(core.snapshot()["orderPreviewScope"],first_scope)
        delayed = a.start("atlas","atlas-bridge")
        # Actual diagnostic callback path used by close, reload and native loss.
        a.diagnostic.invalidate()
        self.assertIsNone(core.snapshot()["orderPreviewScope"])
        self.assertTrue(b.finish(b.start("seeds","seeds-salt")))
        self.assertFalse(a.finish(delayed))
        second = core.snapshot()
        self.assertGreater(second["orderPreviewScope"],first_scope)
        self.assertIsNone(core.order_preview_command({"kind":"stop","scope":first_scope}))
        self.assertEqual(second["orderPreview"]["candidateId"],"QA-SEEDS-01")
        self.assertIsNone(second["taskId"])
        self.assertIsNone(second["receipt"])
        for private in (a.bound.window,b.bound.window,a.generation,a.widget.title):
            self.assertNotIn(private,str(second["orderPreview"]))

    def test_owned_window_loss_is_coherent_in_the_public_preview_projection(self):
        core = host()
        a = Source(core,"a"*36,"same-fixture-generation-label")
        b = Source(core,"b"*36,"same-fixture-generation-label")
        self.assertEqual(a.widget.title,b.widget.title)
        self.assertTrue(a.finish(a.start("atlas","atlas-lake")))
        first = core.snapshot()
        self.assertEqual(first["orderPreview"]["candidateId"],"QA-ATLAS-01")
        old_scope = first["orderPreviewScope"]

        # The native loss notification does not take Host.lock. Deliver
        # this ordinary A-close during the independent timeline read.
        cursor = core.timeline.order_cursor
        def cursor_during_a_close():
            a.diagnostic.invalidate()
            return cursor()
        with patch.object(core.timeline,"order_cursor",side_effect=cursor_during_a_close):
            retired = core.snapshot()
        self.assertIsNone(retired["orderPreviewScope"])
        self.assertNotIn("orderPreview",retired)

        fresh = b.start("seeds","seeds-salt")
        during_read = core.snapshot()
        self.assertGreater(during_read["orderPreviewScope"],old_scope)
        self.assertNotIn("orderPreview",during_read)  # A live scope can have no candidate yet.
        self.assertTrue(b.finish(fresh))
        a.diagnostic.invalidate()
        self.assertIsNone(core.order_preview_command({"kind":"stop","scope":old_scope}))
        latest = core.snapshot()
        self.assertEqual(latest["orderPreviewScope"],during_read["orderPreviewScope"])
        self.assertEqual(latest["orderPreview"]["candidateId"],"QA-SEEDS-01")
        self.assertGreater(latest["orderPreview"]["revision"],first["orderPreview"]["revision"])

    def test_browser_publisher_expiry_is_coherent_in_the_public_preview_projection(self):
        core = host()
        clock = [10.0]
        core._order_preview = OrderPetPreview(clock=lambda:clock[0])
        active = core.order_preview_command({"kind":"open"})
        self.assertEqual(core.snapshot()["orderPreviewScope"],active["scope"])

        clock[0] = 39.999  # Last moment in the existing 30s lease.
        cursor = core.timeline.order_cursor
        def cursor_crossing_expiry():
            clock[0] = 40.0
            return cursor()
        with patch.object(core.timeline,"order_cursor",side_effect=cursor_crossing_expiry):
            retired = core.snapshot()
        self.assertIsNone(retired["orderPreviewScope"])
        self.assertNotIn("orderPreview",retired)
        reopened = core.order_preview_command({"kind":"open"})
        self.assertGreater(reopened["scope"],active["scope"])

    def test_initial_focus_changes_do_not_spend_unarmed_sources_but_armed_loss_is_permanent(self):
        core = host()
        a = Source(core,"a"*36,"native-a")
        b = Source(core,"b"*36,"native-b")
        # Same helper called by WindowDeactivate: B shows during startup, then
        # the person switches back to A, before either has tried to bind.
        a.diagnostic.focus_lost(allow_unbound=True)
        b.diagnostic.focus_lost(allow_unbound=True)
        self.assertIsNone(core.snapshot()["orderPreviewScope"])
        first = a.start("atlas","atlas-lake")
        self.assertIsNotNone(first[0])
        self.assertTrue(a.finish(first))
        delayed = a.start("atlas","atlas-bridge")
        a.diagnostic.focus_lost(allow_unbound=True)
        self.assertIsNone(core.snapshot()["orderPreviewScope"])
        b_before = b.start("seeds","seeds-salt")
        self.assertIsNotNone(b_before[0])
        self.assertNotIn("orderPreview",core.snapshot())
        self.assertTrue(b.finish(b_before))
        self.assertFalse(a.finish(delayed))
        self.assertFalse(a.finish(a.start("atlas","atlas-lake")))
        self.assertEqual(core.snapshot()["orderPreview"]["candidateId"],"QA-SEEDS-01")

        legacy = Source(host(),"c"*36,"legacy-native")
        legacy.diagnostic.focus_lost()  # Old diagnostic/guard semantics unchanged.
        self.assertFalse(legacy.finish(legacy.start("atlas","atlas-lake")))
        closed = Source(host(),"d"*36,"prebind-close-or-reload")
        closed.diagnostic.invalidate()  # Hide/close/reload are never exempt.
        self.assertFalse(closed.finish(closed.start("atlas","atlas-lake")))

    def test_same_title_reopen_does_not_inherit_grant_or_old_callback(self):
        core = host()
        a = Source(core,"a"*36,"reused-os-identity")
        old = a.start("atlas","atlas-lake")
        a.diagnostic.invalidate()
        reopened = Source(core,"c"*36,"reused-os-identity")
        self.assertEqual(a.generation,reopened.generation)
        self.assertNotIn("orderPreview",core.snapshot())
        self.assertFalse(reopened.finish(old))
        self.assertTrue(reopened.finish(reopened.start("atlas","atlas-bridge")))
        self.assertFalse(a.finish(old))
        self.assertEqual(core.snapshot()["orderPreview"]["candidateId"],"QA-ATLAS-02")

    def test_missing_foreground_and_unconfirmed_dom_never_publish(self):
        core = host()
        unavailable = Source(core,"a"*36,"gen",available=False)
        unsure = Source(core,"b"*36,"gen")
        self.assertFalse(unavailable.finish(unavailable.start("atlas","atlas-lake")))
        self.assertFalse(unsure.finish(unsure.start("atlas","atlas-lake"), False))
        self.assertNotIn("orderPreview",core.snapshot())
        fresh = Source(core,"c"*36,"gen")
        self.assertFalse(fresh.finish(fresh.start("atlas","seeds-moss")))
        disabled_host = host(False)
        disabled = Source(disabled_host,"d"*36,"gen")
        self.assertFalse(disabled.finish(disabled.start("atlas","atlas-lake")))
        self.assertNotIn("orderPreview",disabled_host.snapshot())

    def test_stop_applies_to_queued_native_only_and_expired_ticket_cannot_revive(self):
        core = host()
        now = [100.]
        core._order_preview = OrderPetPreview(clock=lambda: now[0])
        a = Source(core,"a"*36,"gen")
        old = a.start("atlas","atlas-lake")
        scope = core.snapshot()["orderPreviewScope"]
        self.assertIsNone(core.order_preview_command({"kind":"open"}))
        with self.assertRaises(ValueError):
            core.order_preview_command({"kind":"native","candidateId":"QA-ATLAS-01"})
        self.assertEqual(core.order_preview_command({"kind":"stop","scope":scope}),{})
        self.assertFalse(a.finish(old))
        timed_out = a.start("atlas","atlas-lake")
        now[0] += .81
        self.assertFalse(a.finish(timed_out))
        self.assertNotIn("orderPreview",core.snapshot())
        fresh = a.start("atlas","atlas-lake")
        self.assertTrue(a.finish(fresh))
        now[0] += 1.21
        self.assertNotIn("orderPreview",core.snapshot())

    def test_precheck_from_prior_voice_generation_cannot_get_new_ticket(self):
        core = host()
        a = Source(core,"a"*36,"native-a")
        read_fence = a.bridge.begin_read()
        before = a.diagnostic.before_dom()
        core.timeline.record(1, "voice", "preview")
        self.assertIsNone(a.bridge.before_read(before,"atlas","atlas-lake",read_fence))
        self.assertIsNone(core.snapshot()["orderPreviewScope"])
        self.assertTrue(a.finish(a.start("atlas","atlas-lake")))
        old = a.start("atlas","atlas-bridge")
        core.timeline.record(1, "voice", "decoded", order_cue="cancel")
        # No poll after the new voice event; native commit must check itself.
        self.assertFalse(a.finish(old))
        scope = core.snapshot()["orderPreviewScope"]
        self.assertIsNotNone(scope)
        self.assertTrue(a.finish(a.start("atlas","atlas-bridge")))
        core.timeline.record(1, "voice", "decoded", order_cue="cancel")
        self.assertEqual(core.snapshot()["orderPreview"]["candidateId"],"QA-ATLAS-02")
        self.assertEqual(core.snapshot()["orderPreviewScope"],scope)

    def test_cli_refuses_unsupported_platform_without_qt_or_browser(self):
        with patch.object(qa.sys,"platform","linux"),patch.object(qa,"_runtime") as qt:
            self.assertEqual(qa.main(["--confirm-source-only","--two-window-preview"]),2)
            qt.assert_not_called()
        with patch.object(qa,"_runtime") as qt:
            with self.assertRaises(SystemExit):
                qa.main(["--confirm-source-only","--two-window-preview","--guarded-notepad"])
            qt.assert_not_called()


def wire_fixture(*, voice_fence=False, scoped_task_preview=False, cross_lanes=False):
    # Real /api/state; fixed synthetic native sources are driven only via the
    # test subprocess's stdin, never an HTTP/native input message.
    effects = 0
    def no_effect(*_args, **_kwargs):
        nonlocal effects
        effects += 1
        raise AssertionError("native candidate projection test cannot execute")
    barrier = StateReadBarrier(lambda: []) if scoped_task_preview else None
    core = Host(SimpleNamespace(due=barrier.due if barrier else lambda: []),
                executor=no_effect, draft_executor=no_effect,
                timeline=True, native_fixture_preview=True,
                plan_fixture=canned_stream if voice_fence or scoped_task_preview or cross_lanes else None)
    voice, dropped = None, None
    if voice_fence or cross_lanes:
        mic, answers = TimedFeed(), []
        def no_stop():
            raise AssertionError("read-only test must not send global stop")
        if not cross_lanes:
            voice = core.voice = VoiceController(lambda _: mic, lambda _: answers.pop(0), lambda _: None,
                                                 no_stop, timeline=core.timeline, preview_factory=Partial)
            voice.toggle()

        def speak(kind, text=None, loud=0, quiet=0):
            last = core.timeline.order_cursor()[1]
            if text is not None:
                answers.append(text)
            mic.push(loud, quiet)
            def seen():
                events = core.timeline.snapshot()["events"]
                return events and events[-1]["seq"] > last and events[-1]["kind"] == kind
            wait(seen)

    a,b = Source(core,"a"*36,"native-a"),Source(core,"b"*36,"native-b")
    held_a = owned_voice = None
    with ExitStack() as resources, make_server(core) as server:
        if cross_lanes:
            console = True
            a.diagnostic._console_current = b.diagnostic._console_current = lambda: console
            a_owner, opens = object(), []
            def open_test_capture(**opts):
                opens.append(opts["cancelled"])
                return mic
            decoder = SimpleNamespace(validate=lambda: None,decode_pcm16=lambda _: answers.pop(0))
            resources.enter_context(patch.object(qt_voice_qa,"LocalASR",return_value=decoder))
            resources.enter_context(patch.object(qt_voice_qa,"PartialStream",side_effect=lambda _: Partial()))
            resources.enter_context(patch.object(qt_voice_qa.Capture,"start",side_effect=open_test_capture))
            owned_voice = qt_voice_qa.OwnedVoiceQA(core.timeline,None)
            def close_qa_voice():
                thread = owned_voice.close()
                if thread is not None:
                    thread.join(2)
                    assert not thread.is_alive()
            resources.callback(close_qa_voice)
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            print(json.dumps({"origin":server.origin, "key":server.token}),flush=True)
            for raw in sys.stdin:
                phase = json.loads(raw)["phase"]
                if barrier is not None and (result := barrier.stage(phase)) is not None:
                    print(json.dumps(result),flush=True)
                    continue
                if cross_lanes and phase == "arm-voice-a":
                    assert qa._begin_owned_voice(owned_voice,a_owner,a.bridge,a.diagnostic,lambda: True)
                    wait(lambda: owned_voice._voice.view()["stage"] == "wake")
                elif cross_lanes and phase == "lose-console-a":
                    held_a = a.start("atlas","atlas-bridge")
                    assert held_a[1] is not None
                    head = core.timeline.order_cursor()
                    console = False
                    qa._poll_owned_preview_console(a.diagnostic,owned_voice,a_owner)
                    assert len(opens) == 1 and opens[0].is_set()
                    assert not a.bridge.source_live() and core.snapshot()["orderPreviewScope"] is None
                    assert core.timeline.order_cursor() == head
                elif cross_lanes and phase == "restore-console":
                    console = True
                    assert core.snapshot()["orderPreviewScope"] is None
                    assert len(opens) == 1, "no automatic mic handover or reopening"
                elif phase == "show-a":
                    assert a.finish(a.start("atlas","atlas-lake"))
                elif (voice_fence or cross_lanes) and phase == "wake":
                    speak("decoded","你好虚空",10,SILENT_END)
                elif (voice_fence or cross_lanes) and phase == "partial":
                    speak("preview",loud=10)
                elif voice_fence and phase == "compete-for-cleared-a":
                    assert not b.finish(b.start("seeds","seeds-salt"))
                elif (voice_fence or cross_lanes) and phase == "select":
                    speak("decoded","选这条",quiet=FOLLOW_SILENT_END)
                elif voice_fence and phase == "hold-before-cancel":
                    dropped = a.start("atlas","atlas-bridge")
                    assert dropped[1] is not None
                elif voice_fence and phase == "cancel-and-return":
                    speak("decoded","选这条，算了",quiet=FOLLOW_SILENT_END)
                    # No state read occurred since this final. Check the ticket at commit.
                    assert dropped is not None and not a.finish(dropped), "voice-stale native commit"
                    event = core.timeline.snapshot()["events"][-1]
                    assert event["orderCue"] == "cancel"
                    turn = event["revision"]
                elif voice_fence and phase == "repeat-a-terminal":
                    # Fault injection for an old transport terminal. Real above used PCM and VAD.
                    core.timeline.record(turn,"voice","decoded",order_cue="cancel")
                    assert core.snapshot()["orderPreview"]["candidateId"] == "QA-SEEDS-01"
                elif phase == "close-a":
                    held_a = a.start("atlas","atlas-bridge")
                    assert held_a[1] is not None
                    a.diagnostic.focus_lost(allow_unbound=True)
                    assert core.snapshot()["orderPreviewScope"] is None
                elif phase == "show-b":
                    assert b.finish(b.start("seeds","seeds-salt"))
                elif phase == "late-a":
                    assert held_a is not None
                    assert not a.finish(held_a)
                    a.diagnostic.invalidate()
                    assert core.snapshot()["orderPreview"]["candidateId"] == "QA-SEEDS-01"
                elif phase == "close-b":
                    b.diagnostic.invalidate()
                else:
                    raise AssertionError("unrecognized QA stage")
                state=core.snapshot()
                if not scoped_task_preview:
                    assert state["taskId"] is None and state["receipt"] is None
                if cross_lanes:
                    assert core.voice is None and state["voiceDraft"] is None
                    with core.lock:
                        assert core._current_plan_evidence() is None
                assert effects == 0 and core._worker is None
                print(json.dumps({"ok":True}),flush=True)
        finally:
            if barrier is not None:
                barrier.release()
            if voice is not None:
                released = voice.mute()
                if released is not None:
                    released.join(2)
                    assert not released.is_alive()
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    if sys.argv[1:] not in (["--fixture"],["--fixture","--voice-fence"],
                            ["--fixture","--scoped-task-preview"],["--fixture","--cross-lanes"]):
        raise SystemExit("this subprocess only supports local --fixture modes")
    wire_fixture(voice_fence="--voice-fence" in sys.argv[1:],
                 scoped_task_preview="--scoped-task-preview" in sys.argv[1:],
                 cross_lanes="--cross-lanes" in sys.argv[1:])
