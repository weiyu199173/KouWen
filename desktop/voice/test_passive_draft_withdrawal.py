"""Actual local HTTP, Host, Capture and VAD; synthetic PCM and deterministic decoder."""
from collections import deque
import http.client
import json
from threading import Event, Lock, Thread
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from desktop.host import Host, make_server
from . import local_asr, mic
from .controller import FOLLOW_SILENT_END, SILENT_END
from .test_controller import LOUD, QUIET, wait
from .test_mic import Abort, PortAudio

WAKE = "你好虚空"
WITHDRAW = "撤回听写草稿"


class VoiceDraftWithdrawal(unittest.TestCase):
    plan_fixture = None

    def setUp(self):
        self.commands, self.executions = deque(), []
        self.release, self.entered = Event(), Event()
        self.adc = 31.
        self.driver = PortAudio()
        self.enterContext(patch.object(mic.Capture, "_active", Lock()))
        self.enterContext(patch.object(mic.importlib, "import_module", return_value=self.driver))
        decoder = self
        self.host = Host(
            SimpleNamespace(due=list), enable_draft=True, timeline=True,
            plan_fixture=self.plan_fixture,
            draft_executor=lambda *a, **k: self.executions.append((a,k)),
            executor=lambda *a, **k: self.executions.append((a,k)),
        )
        with patch.object(local_asr, "LocalASR", return_value=decoder):
            self.host.configure_voice("synthetic-placeholder")
        self.server = self.enterContext(make_server(self.host))
        worker = Thread(target=self.server.serve_forever, kwargs={"poll_interval":.01}, daemon=True)
        worker.start()
        self.addCleanup(worker.join, 2)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.close_voice)
        self.capture(True)

    @staticmethod
    def validate():
        pass

    def decode_pcm16(self, _):
        item = self.commands.popleft()
        if item is None:
            self.entered.set()
            if not self.release.wait(4):
                raise RuntimeError("fixture blocking decoder timed out")
            return WITHDRAW
        return item

    def req(self, command=None):
        client = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=2)
        try:
            headers = {"X-Xukong-Key":self.server.token,"Origin":self.server.origin}
            if command is None:
                client.request("GET", "/api/state", headers=headers)
            else:
                headers["Content-Type"] = "application/json"
                client.request("POST", "/api/command", json.dumps(command), headers)
            received = client.getresponse()
            return received.status, json.loads(received.read())
        finally:
            client.close()

    def state(self):
        status, state = self.req()
        self.assertEqual(status, 200)
        return state

    def stage(self):
        return self.host.voice.view()["stage"]

    def capture(self, enabled, expected=200):
        revision = self.host.voice.view()["captureRevision"]
        rc = self.req({"kind":"voice_capture","enabled":enabled,"captureRevision":revision})[0]
        self.assertEqual(rc, expected)
        if enabled and expected == 200:
            wait(lambda: self.stage() == "wake")
        return revision

    def close_voice(self):
        self.release.set()
        worker = self.host.mute_voice()
        if worker:
            worker.join(2)
            self.assertFalse(worker.is_alive())
        self.assertFalse(self.executions)

    def speech(self, text, *, wake=False, wait_for="wake"):
        self.commands.append(text)
        pcm = [LOUD] * 6 + [QUIET] * (SILENT_END if wake else FOLLOW_SILENT_END)
        capture = self.host.voice._capture
        for frame in pcm:
            # Normal synthetic input must not race the consumer for its
            # nonblocking callback lock. Fault cases feed separately below.
            with capture._cond:
                self.driver.feed(frame, adc=self.adc)
            self.adc += .03
            wait(lambda: not capture._queue)
        if wait_for:
            wait(lambda: self.stage() == wait_for and not self.commands)

    def invite(self):
        self.speech(WAKE, wake=True, wait_for="instruction")

    def draft(self, text):
        self.invite()
        self.speech(text)
        draft = self.state()["voiceDraft"]
        self.assertEqual(draft["text"], text)
        return draft["id"]

    def test_supervised_scope_owns_only_confirmed_voice_calculation(self):
        self.close_voice()
        rev = self.host.voice.view()["captureRevision"]
        request = dict(kind="supervised", owner="a"*32, revision=rev, action="start")
        self.assertEqual(self.req(request)[0], 200)
        wait(lambda: self.stage() == "wake")
        self.assertEqual(self.host.voice._capture._seconds, mic.SUPERVISED_LIMIT)
        request.update(revision=rev+1, action="pulse")
        self.assertEqual(self.req(request)[0], 200)
        self.assertEqual(self.req(dict(request, owner="b"*32, action="stop"))[0], 409)
        self.assertEqual(self.req({"kind":"text","text":"计算1+2"})[0], 200)
        self.assertEqual(self.host.phase, "awaiting_approval")
        self.host.stop(self.host.task.id)
        called = []
        def run(*args, **kw):
            called.append(args)
            self.entered.set()
            self.release.wait(3)
            return {"status":"unverified"}
        self.release.clear()
        self.host.executor = run
        self.invite()
        self.speech("计算七加八")
        self.assertTrue(self.entered.wait(1))
        self.assertEqual(called, [(7, "+", 8)])
        self.assertIsNone(self.host._voice_draft)
        self.assertEqual(self.req(dict(request, action="stop"))[0], 200)
        self.assertTrue(self.host.cancel.is_set())
        self.assertEqual(self.req(request)[0], 409)
        self.release.set()

    def test_supervised_stop_ack_is_not_a_release_receipt(self):
        self.close_voice()
        revision = self.host.voice.view()["captureRevision"]
        command = dict(kind="supervised", owner="a"*32, revision=revision, action="start")
        self.assertEqual(self.req(command)[0], 200)
        wait(lambda: self.stage() == "wake")
        command.update(action="pulse", revision=revision+1)
        self.assertEqual(self.req(command)[0], 200)
        self.invite()
        self.release.clear()
        try:
            self.speech(None, wait_for=None)
            self.assertTrue(self.entered.wait(2))
            self.driver.fail_close = True
            self.assertEqual(self.req(dict(command, action="stop")), (200, {"ok": True}))
            self.assertEqual(self.state()["voice"]["stage"], "releasing")
        finally:
            self.release.set()
        wait(lambda: self.stage() == "release_unknown")
        self.assertEqual(self.req(command)[0], 409)
        self.assertFalse(self.executions)
        self.assertIsNone(self.state()["voiceDraft"])

    def start_supervised_turn(self):
        self.close_voice()
        rev = self.host.voice.view()["captureRevision"]
        command = dict(kind="supervised", owner="a"*32, revision=rev, action="start")
        self.assertEqual(self.req(command)[0], 200)
        wait(lambda: self.stage() == "wake")
        self.assertEqual(self.req(dict(command, action="pulse", revision=rev+1))[0], 200)
        return self.host.voice._signal.supervision

    def test_late_supervised_withdrawal_cannot_remove_accepted_draft(self):
        scope = self.start_supervised_turn()
        old = self.draft("已保留的草稿 A")
        self.invite()
        decode = self.host.voice._decode
        def finish_after_lease(pcm):
            final = decode(pcm)
            # The authorized session times out while its decoder is working;
            # the independent watchdog has not had to run yet.
            scope.until = 0
            return final
        with patch.object(self.host.voice, "_decode", finish_after_lease):
            self.speech(WITHDRAW, wait_for=None)
            wait(lambda: self.stage() == "off")
        draft = self.state()["voiceDraft"]
        self.assertIsNotNone(draft, "late withdrawal removed an already accepted draft")
        self.assertEqual(draft["id"], old)
        self.assertIn(self.host.timeline.snapshot()["events"][-1]["kind"], ("speech", "untimed"))
        self.assertEqual(self.req({"kind":"take_voice_draft","draftId":old})[0], 200)

    def test_late_partial_cannot_publish_a_preview_event(self):
        scope = self.start_supervised_turn()
        observed = []
        class ExpiringPreview:
            def feed(self, chunk):
                observed.append(len(chunk))
                scope.until = 0
                return "改选第二个"
        with patch.object(self.host.voice, "_preview_factory", ExpiringPreview):
            self.invite()
            capture = self.host.voice._capture
            for _ in range(8):
                with capture._cond:
                    self.driver.feed(LOUD, adc=self.adc)
                self.adc += .03
                wait(lambda: not capture._queue)
            wait(lambda: self.stage() == "off")
        self.assertTrue(observed)
        self.assertNotIn("partial", self.state()["voice"])
        self.assertNotIn("preview", [e["kind"] for e in self.host.timeline.snapshot()["events"]])
        self.assertIsNone(self.state()["voiceDraft"])

    def test_lease_expiring_at_handoff_cannot_publish_draft(self):
        scope = self.start_supervised_turn()
        self.invite()
        deliver = self.host.voice._deliver_passive
        def arrive_after_lease(text, permit):
            # Emulate completion of a wait for the sink, *after* final decode.
            scope.until = 0
            return deliver(text, permit)
        with patch.object(self.host.voice, "_deliver_passive", arrive_after_lease):
            self.speech("迟到的草稿 B", wait_for=None)
            wait(lambda: self.stage() == "off")
        self.assertIsNone(self.state()["voiceDraft"])
        self.capture(True)
        self.assertTrue(self.draft("新会话自己的草稿 C"))

    def test_stale_supervision_cannot_restart_on_late_pulse(self):
        self.close_voice()
        rev = self.host.voice.view()["captureRevision"]
        request = dict(kind="supervised", owner="a"*32, revision=rev, action="start")
        self.assertEqual(self.req(request)[0], 200)
        wait(lambda: self.stage() == "wake")
        self.host.voice._signal.supervision.until = 0
        request.update(revision=rev+1, action="pulse")
        self.assertEqual(self.req(request)[0], 409)
        wait(lambda: self.stage() == "off")
        self.assertEqual(self.req(request)[0], 409)

    def test_exact_cancel_removes_unclaimed_draft_never_approval_and_fresh_B_still_takes(self):
        old = self.draft("虚构 A 听写")
        response, review = self.req({"kind":"text","text":"在系统编辑器写未保存草稿：人工输入，不要运行"})
        self.assertEqual(response, 200)
        task = review["reviewTaskId"]
        self.invite()
        self.speech(WITHDRAW)
        view = self.state()
        self.assertIsNone(view["voiceDraft"])
        self.assertIn("已撤回", view["voice"]["hint"])
        self.assertEqual((view["taskId"],view["phase"],view["receipt"]),(task,"awaiting_approval",None))
        self.assertEqual(self.req({"kind":"approve","taskId":old})[0],409)
        self.assertEqual(self.req({"kind":"take_voice_draft","draftId":old})[0], 409)
        fresh = self.draft("虚构 B 听写")
        self.assertNotEqual(old, fresh)
        self.assertEqual(self.req({"kind":"take_voice_draft","draftId":old})[0], 409)
        self.assertEqual(self.state()["voiceDraft"]["id"],fresh)
        self.assertEqual(self.req({"kind":"take_voice_draft","draftId":fresh})[0],200)
        self.assertIsNone(self.state()["voiceDraft"])
        self.assertEqual(self.req({"kind":"deny","taskId":task})[0], 200)
        serialized_events = json.dumps(self.host.timeline.snapshot(),ensure_ascii=False)
        self.assertNotIn(WITHDRAW, serialized_events)
        self.assertNotIn("虚构 A 听写", serialized_events)

    def test_mute_overtakes_held_cancel_and_reopen_needs_a_fresh_user_action(self):
        old = self.draft("迟到 A")
        self.invite()
        self.speech(None, wait_for=None)
        self.assertTrue(self.entered.wait(2))
        old_revision = self.capture(False)
        self.assertIsNone(self.state()["voiceDraft"])
        self.capture(True,409) # ASR/driver worker has not ended.
        self.release.set()
        wait(lambda: self.stage() == "off")
        self.assertEqual(self.driver.names().count("close"),1)
        self.capture(True)
        fresh = self.draft("全新 B")
        self.assertEqual(self.req({"kind":"voice_capture","enabled":False,"captureRevision":old_revision})[0],409)
        self.assertEqual(self.req({"kind":"take_voice_draft","draftId":old})[0],409)
        self.assertEqual(self.state()["voiceDraft"]["id"],fresh)
        self.assertEqual(self.driver.names().count("open"),2)

    def test_explicit_take_wins_if_it_precedes_decoding_and_cancel_is_not_new_draft(self):
        old = self.draft("使用中的 A")
        self.invite()
        self.speech(None, wait_for=None)
        self.assertTrue(self.entered.wait(2))
        self.assertEqual(self.req({"kind":"take_voice_draft","draftId":old})[0],200)
        self.release.set()
        wait(lambda: self.stage() == "wake")
        self.assertIsNone(self.state()["voiceDraft"])
        self.assertIn("没有撤回", self.state()["voice"]["hint"])

    def test_busy_callback_cannot_retract_a_held_draft(self):
        old = self.draft("保留这份草稿")
        self.invite()
        self.speech(None, wait_for=None)
        self.assertTrue(self.entered.wait(2))
        capture = self.host.voice._capture
        aborted = Event()

        def callback():
            try:
                self.driver.feed(QUIET, adc=self.adc)
            except Abort:
                aborted.set()

        worker = Thread(target=callback)
        try:
            with capture._cond:
                worker.start()
                self.assertTrue(aborted.wait(1), "callback must abort without waiting for the reader")
                self.assertIs(capture._fault[0], mic.MicrophoneOverflow)
        finally:
            self.release.set()
            worker.join(2)
        wait(lambda: self.stage() == "error")
        self.assertEqual(self.state()["voiceDraft"]["id"], old)
        self.assertEqual(self.driver.names().count("close"), 1)

    def test_known_audio_fault_does_not_retract_a_held_draft(self):
        old = self.draft("音频故障前生成的 A")
        self.invite()
        self.speech(None, wait_for=None)
        self.assertTrue(self.entered.wait(2))
        for _ in range(mic.MAX_QUEUE):
            self.driver.feed(QUIET, adc=self.adc)
            self.adc += .03
        with self.assertRaises(Abort):
            self.driver.feed(QUIET, adc=self.adc)
        self.release.set()
        wait(lambda: self.stage() == "error")
        self.assertEqual(self.state()["voiceDraft"]["id"],old)
        self.assertEqual(self.driver.names().count("close"),1)

    def test_unknown_release_does_not_start_new_voice_or_accept_held_cancel(self):
        old = self.draft("设备释放未知时的 A")
        self.invite()
        self.speech(None, wait_for=None)
        self.assertTrue(self.entered.wait(2))
        self.driver.fail_close = True
        self.capture(False)
        self.release.set()
        wait(lambda: self.stage() == "release_unknown")
        state = self.state()
        self.assertIsNone(state["voiceDraft"])
        self.assertIn("未确认",state["voice"]["hint"])
        self.assertNotIn("已撤回尚未填入",state["voice"]["hint"])
        self.capture(True,409)
        self.assertEqual(self.req({"kind":"take_voice_draft","draftId":old})[0],409)
        self.assertEqual(self.driver.names().count("open"),1)

    def test_stale_opaque_draft_cannot_withdraw_an_actual_new_draft(self):
        self.draft("待撤回 A")
        a = self.host._voice_draft_publication
        fresh = self.draft("独立新 B")
        def not_asked():
            self.fail("the old draft may not even consume a current audio permit")
        self.assertFalse(self.host._withdraw_passive_voice_draft(self.host.voice,a,not_asked))
        self.assertEqual(self.state()["voiceDraft"]["id"],fresh)

    def test_standby_cannot_retract_a_current_draft_without_fresh_wake(self):
        old = self.draft("唤醒前的 A")
        self.speech(WITHDRAW, wake=True)
        self.assertEqual(self.state()["voiceDraft"]["id"],old)

    def test_late_warmup_cannot_retract_or_stage_while_a_fresh_healthy_capture_can(self):
        # Same Host + real Capture/VAD across all three lifetimes. Only the
        # ADC source/decoder and the boundary clock are fixtures.
        from desktop import host as host_module
        from .test_passive_session_expiry import VirtualClock

        old = self.draft("先前 A 听写")
        voice = self.host.voice
        first = voice._thread
        clock = VirtualClock()
        clock.now = voice._capture._deadline
        with (patch.object(mic, "time", clock), patch.object(host_module, "time", clock),
              patch.object(voice, "_clock", clock.monotonic)):
            first.join(2)
            self.assertFalse(first.is_alive())
            self.assertEqual((self.stage(), self.state()["voiceDraft"]["id"]), ("expired", old))

            refused_pcm = []

            def late_handle():
                clock.advance_to(clock.now + mic.SESSION_LIMIT)
                try:
                    self.driver.feed(LOUD, adc=self.adc)
                except Abort:
                    refused_pcm.append(True)

            self.driver.open_hook = late_handle
            with (patch.object(voice, "_decode", wraps=voice._decode) as decode,
                  patch.object(self.host, "_withdraw_passive_voice_draft",
                               wraps=self.host._withdraw_passive_voice_draft) as withdraw):
                stale = voice.view()["captureRevision"]
                self.assertEqual(self.req({"kind":"voice_capture","enabled":True,"captureRevision":stale})[0],200)
                wait(lambda: self.stage() != "starting")
                self.assertEqual(self.driver.names().count("start"), 1, "late handle must not start")
                expired_worker = voice._thread
                expired_worker.join(2)
                self.assertFalse(expired_worker.is_alive())
                self.assertEqual(self.stage(), "expired")
                self.assertEqual(refused_pcm, [True])
                self.assertEqual(self.driver.names().count("close"), 2)
                self.assertEqual(self.state()["voiceDraft"]["id"], old)
                decode.assert_not_called()
                withdraw.assert_not_called()
                self.assertEqual(self.req({"kind":"voice_capture","enabled":True,"captureRevision":stale})[0],409)

            self.driver.open_hook = None
            self.capture(True)
            self.invite()
            self.speech(WITHDRAW)
            self.assertEqual(self.state()["voiceDraft"]["id"], old, "fresh capture cannot target older draft A")
            self.assertIn("没有撤回", self.state()["voice"]["hint"])

            fresh = self.draft("新鲜 B 听写")
            self.assertNotEqual(fresh, old)
            self.assertIn(WITHDRAW,self.state()["voice"]["hint"])
            self.invite()
            self.speech(WITHDRAW)
            self.assertIsNone(self.state()["voiceDraft"])
            self.assertIn("已撤回尚未填入", self.state()["voice"]["hint"])
            self.assertEqual(self.req({"kind":"take_voice_draft","draftId":fresh})[0],409)
            next_draft = self.draft("新手工选择 C 听写")
            self.assertEqual(self.req({"kind":"take_voice_draft","draftId":next_draft})[0],200)
            self.assertIsNone(self.state()["voiceDraft"])
            self.capture(False)
            healthy = voice._thread
            healthy.join(2)
            self.assertFalse(healthy.is_alive())
            view = self.state()
            self.assertEqual((view["voice"]["stage"], view["taskId"], view["receipt"]),("off",None,None))
            self.assertFalse(self.executions)

    def test_ambiguous_or_quoted_words_still_transcribe(self):
        for ordinary in ("不要撤回听写草稿", "“撤回听写草稿”怎么理解"):
            with self.subTest(ordinary=ordinary):
                self.assertIsNotNone(self.draft(ordinary))
