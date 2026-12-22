"""Local Host/voice entry points: synthetic text, PortAudio, decoder and DSH; no external calls."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant, delegation, visual_progress
from desktop.host import Host
from desktop.voice import local_asr, mic
from desktop.voice.controller import SILENT_END, FOLLOW_SILENT_END
from desktop.voice.test_controller import LOUD, QUIET, wait
from desktop.voice.test_mic import PortAudio


class Gateway:
    def __init__(self):
        self.calls = []
        self.release = {}
        self.returned = {}

    def hold(self, prompt):
        self.release[prompt] = Event()
        self.returned[prompt] = Event()

    def ask(self, owner, nonce, prompt, admit, *, task_id=None, revision=None, current=None):
        if not admit():
            raise ValueError("not admitted")
        self.calls.append((prompt, task_id, revision, current, nonce))
        if prompt in self.release:
            self.release[prompt].wait(4)
            self.returned[prompt].set()
        return "建议：" + prompt

    def reset(self):
        pass  # Deliberately finish admitted calls even after their local withdrawal.


class UnifiedHostTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.profile = Assistant(self.root / "local.sqlite")
        self.gateway = Gateway()
        self.host = Host(self.profile, dsh=self.gateway, dsh_project_name="合成")

    def text(self, s):
        return self.host.command({"kind": "text", "text": s})

    def submitted(self, goal="旧目标"):
        self.assertTrue(self.text("DSH " + goal))
        wait(lambda: bool(self.gateway.calls))
        scope = self.host.snapshot()["dshTask"]
        self.assertNotIn("goal", scope)
        return {k:scope[k] for k in ("taskId", "revision")}

    def test_inflight_revision_protects_against_late_text_and_stale_stop(self):
        self.gateway.hold("旧目标")
        old = self.submitted()
        try:
            self.assertTrue(self.host.command(dict(kind="dsh_revise", text="新目标", **old)))
            wait(lambda: self.host.phase == "done")
            new = self.host.snapshot()["dshTask"]
            self.assertEqual((new["taskId"], new["revision"]), (old["taskId"], old["revision"] + 1))
            first, second = self.gateway.calls
            self.assertFalse(first[3]())
            self.assertNotEqual(first[4], second[4])
            self.assertEqual(set(json.loads(second[0]).values()), {"新目标", "旧目标"})
            self.assertFalse(self.host.command(dict(kind="dsh_revise", text="过期", **old)))
            self.assertFalse(self.host.command(dict(kind="dsh_stop", **old)))
            self.gateway.release["旧目标"].set()
            self.assertTrue(self.gateway.returned["旧目标"].wait(2))
            self.assertIn("新目标", self.host.snapshot()["detail"])
            self.assertEqual(len(self.gateway.calls), 2)
            self.assertTrue(self.host.command(dict(kind="dsh_stop", taskId=new["taskId"], revision=new["revision"])))
            self.assertIsNone(delegation.latest(self.profile, "合成"))
            self.assertNotIn("dshTask", self.host.snapshot())
        finally:
            self.gateway.release["旧目标"].set()

    def test_text_followups_share_only_before_visual_claim_and_old_receipt_never_replays(self):
        old = self.submitted("原目标")
        wait(lambda: self.host.phase == "done")
        self.assertTrue(self.text("DSH 文字追问"))
        wait(lambda: self.host.phase == "done")
        self.assertEqual(self.gateway.calls[-1][1:3], (old["taskId"], old["revision"]))
        task = delegation.latest(self.profile, "合成")
        self.assertEqual(task.goal, "原目标")
        visual_progress.begin_linked(self.profile, task)
        self.assertTrue(self.text("DSH 独立目标"))
        wait(lambda: self.host.phase == "done")
        self.assertNotEqual(self.gateway.calls[-1][1], old["taskId"])
        self.assertFalse(self.host.command(dict(kind="dsh_stop", **old)))
        live = delegation.latest(self.profile, "合成")
        self.assertFalse(self.host.command(dict(kind="dsh_stop", taskId=live.task_id, revision=True)))
        self.host.begin_shutdown()
        self.assertFalse(delegation.current(self.profile, live))

    def test_visual_attachment_during_text_followup_blocks_late_reply(self):
        self.submitted()
        wait(lambda: self.host.phase == "done")
        self.gateway.hold("追问")
        try:
            self.assertTrue(self.text("DSH 追问"))
            wait(lambda: len(self.gateway.calls) == 2)
            visual_progress.begin_linked(self.profile, delegation.latest(self.profile, "合成"))
            self.assertFalse(self.gateway.calls[-1][3]())
            self.gateway.release["追问"].set()
            wait(lambda: self.host.phase == "done")
            self.assertNotEqual(self.host.snapshot()["replySource"], "dsh_text_reply")
        finally:
            self.gateway.release["追问"].set()

    def test_forged_voice_and_wrong_profile_are_not_resubmitted_as_text(self):
        self.assertFalse(self.host.command(dict(kind="text", text="DSH 假声", voiceDraftId="伪造")))
        old = self.submitted()
        wait(lambda: self.host.phase == "done")
        self.assertFalse(self.host.command(dict(kind="dsh_revise", text="假声", voiceDraftId="伪造", **old)))
        os.replace(self.profile.path, self.root / "old.sqlite")
        replacement = Assistant(self.profile.path)
        self.assertFalse(self.host.command(dict(kind="dsh_revise", text="旧任务", **old)))
        self.assertFalse(self.host.command(dict(kind="dsh_stop", **old)))
        self.assertIsNone(delegation.latest(replacement, "合成"))
        self.assertEqual(len(self.gateway.calls), 1)

    def voice(self, words):
        port = PortAudio()
        decode = iter(words)

        class Decoder:
            def validate(self):
                pass

            def decode_pcm16(self, _):
                s = next(decode)
                return s() if callable(s) else s

        with patch.object(local_asr, "LocalASR", return_value=Decoder()):
            self.host.configure_voice("synthetic")
        voice = self.host.voice
        def close_voice():
            worker = self.host.mute_voice()
            if worker:
                worker.join(3)
        self.addCleanup(close_voice)
        with patch.object(mic.importlib, "import_module", return_value=port):
            self.assertTrue(self.host.command(dict(kind="voice_capture", enabled=True,
                                                   captureRevision=voice.view()["captureRevision"])))
            wait(lambda: voice.view()["stage"] == "wake")
        n = 0
        def frames(parts):
            nonlocal n
            for part in parts:
                port.feed(part, adc=31 + n*.03)
                n += 1
                wait(lambda: not voice._capture._queue)
        frames([LOUD]*8 + [QUIET]*SILENT_END)
        wait(lambda: voice.view()["stage"] == "instruction")
        return frames

    def test_invited_onset_fences_before_decode_then_manual_send_revises(self):
        old = self.submitted()
        wait(lambda: self.host.phase == "done")
        task = delegation.latest(self.profile, "合成")
        frames = self.voice(["你好虚空", "请改成新目标"])
        self.assertTrue(delegation.current(self.profile, task))  # wake is not a correction
        frames([LOUD])
        wait(lambda: delegation.state(self.profile, task) == "paused")
        self.assertTrue(self.host.snapshot()["dshTask"]["paused"])
        self.assertEqual(len(self.gateway.calls), 1)
        frames([LOUD]*8 + [QUIET]*FOLLOW_SILENT_END)
        wait(lambda: self.host._voice_draft is not None)
        draft = self.host.snapshot()["voiceDraft"]
        self.assertEqual((draft["text"], draft["dshTask"]), ("请改成新目标", old))
        send = dict(kind="dsh_revise", text=draft["text"], voiceDraftId=draft["id"], **old)
        self.assertFalse(self.host.command(send))
        self.assertTrue(self.host.command(dict(kind="take_voice_draft", draftId=draft["id"])))
        self.assertFalse(self.host.command(dict(send, text="替换内容")))
        self.assertTrue(self.host.command(send))
        wait(lambda: self.host.phase == "done")
        new = delegation.latest(self.profile, "合成")
        self.assertEqual((new.task_id, new.revision, new.goal, new.source),
                         (task.task_id, 2, draft["text"], "voice"))
        self.assertFalse(self.host.command(send))

    def test_late_voice_final_cannot_bind_successor_after_scoped_stop(self):
        old = self.submitted()
        wait(lambda: self.host.phase == "done")
        entered, release = Event(), Event()
        def final():
            entered.set()
            release.wait(4)
            return "旧语音"
        frames = self.voice(["你好虚空", final])
        try:
            frames([LOUD]*8 + [QUIET]*FOLLOW_SILENT_END)
            self.assertTrue(entered.wait(2))
            self.assertTrue(self.host.command(dict(kind="dsh_stop", **old)))
            self.assertTrue(self.text("DSH 新任务 新目标"))
            wait(lambda: self.host.phase == "done")
            release.set()
            wait(lambda: self.host.voice.view()["stage"] == "wake")
            self.assertIsNone(self.host.snapshot()["voiceDraft"])
            self.assertEqual(delegation.latest(self.profile, "合成").goal, "新目标")
            self.assertEqual(len(self.gateway.calls), 2)
        finally:
            release.set()

    def test_initial_voice_draft_creates_no_task_until_manual_send(self):
        frames = self.voice(["你好虚空", "DSH 初始目标"])
        frames([LOUD]*8 + [QUIET]*FOLLOW_SILENT_END)
        wait(lambda: self.host._voice_draft is not None)
        draft = self.host.snapshot()["voiceDraft"]
        self.assertTrue(draft["dshVoiceSource"])
        self.assertNotIn("dshTask", draft)
        self.assertIsNone(delegation.latest(self.profile, "合成"))
        self.assertTrue(self.host.command(dict(kind="take_voice_draft", draftId=draft["id"])))
        message = dict(kind="text", text=draft["text"], voiceDraftId=draft["id"])
        self.assertTrue(self.host.command(message))
        wait(lambda: self.host.phase == "done")
        self.assertEqual(delegation.latest(self.profile, "合成").original_source, "voice")
        self.assertFalse(self.host.command(message))

    def test_side_chat_new_foreground_and_checkpoint_scope(self):
        old = self.submitted()
        wait(lambda: self.host.phase == "done")
        task = delegation.latest(self.profile, "合成")
        self.assertTrue(self.text("查看 DSH 进度"))
        self.assertTrue(delegation.current(self.profile, task))
        self.assertTrue(self.text("保存 DSH 进度 合成备注未核实"))
        self.assertFalse(delegation.current(self.profile, task))
        self.assertTrue(self.text("DSH 续办 合成下一步"))
        wait(lambda: self.host.phase == "done")
        resumed = delegation.latest(self.profile, "合成")
        self.assertEqual(resumed.goal, "合成下一步")
        self.assertIn("合成备注未核实", self.gateway.calls[-1][0])
        self.assertTrue(self.text("算 1+2"))
        self.assertFalse(delegation.current(self.profile, resumed))
        self.assertEqual(self.host.phase, "awaiting_approval")
        self.assertFalse(self.host.command(dict(kind="dsh_stop", **old)))

    def test_busy_stop_and_overbudget_correction_are_local_vetoes_not_success_receipts(self):
        from contextlib import closing
        import sqlite3
        scope = self.submitted("甲"*1900)
        wait(lambda: self.host.phase == "done")
        task = delegation.latest(self.profile, "合成")
        self.assertFalse(self.host.command(dict(kind="dsh_revise", text="乙"*200, **scope)))
        self.assertEqual(delegation.state(self.profile, task), "paused")
        self.assertEqual(len(self.gateway.calls), 1)
        with closing(sqlite3.connect(self.profile.path, timeout=0)) as db:
            db.execute("BEGIN IMMEDIATE")
            self.assertFalse(self.host.command(dict(kind="dsh_stop", **scope)))
            self.assertIn("未能确认", self.host.snapshot()["detail"])
            self.assertTrue(self.host.snapshot()["dshTask"]["paused"])
            self.assertFalse(delegation.current(self.profile, task))
        self.assertTrue(self.host.command(dict(kind="dsh_stop", **scope)))
        self.assertNotIn("dshTask", self.host.snapshot())

    def test_scoped_voice_stop_never_stops_successor_and_stale_draft_not_shown(self):
        old = self.submitted()
        wait(lambda: self.host.phase == "done")
        voice_stop = self.host._bind_passive_voice_stop()
        frames = self.voice(["你好虚空", "先暂停旧草稿"])
        frames([LOUD]*8 + [QUIET]*FOLLOW_SILENT_END)
        wait(lambda: self.host._voice_draft is not None)
        draft = self.host.snapshot()["voiceDraft"]
        self.assertTrue(self.host.command(dict(kind="dsh_revise", text="新的有效目标", **old)))
        wait(lambda: self.host.phase == "done")
        self.assertIsNone(self.host.snapshot()["voiceDraft"])
        self.assertFalse(self.host.command(dict(kind="take_voice_draft", draftId=draft["id"])))
        self.assertFalse(voice_stop(lambda:True))
        self.assertEqual(delegation.latest(self.profile, "合成").goal, "新的有效目标")

    def test_numbered_stop_spoken_after_confirmed_wake_retires_only_current_delegation(self):
        self.submitted()
        wait(lambda: self.host.phase == "done")
        frames = self.voice(["你好虚空", "停止"])
        frames([LOUD]*8 + [QUIET]*FOLLOW_SILENT_END)
        wait(lambda: self.host.voice.view()["stage"] == "wake")
        self.assertIsNone(delegation.latest(self.profile, "合成"))
        self.assertIsNone(self.host.snapshot()["voiceDraft"])
        self.assertIn("已发出停止请求", self.host.voice.view()["hint"])

    def test_project_and_profile_switch_revoke_exact_old_row_not_a_new_owner(self):
        self.submitted()
        wait(lambda: self.host.phase == "done")
        live = delegation.latest(self.profile, "合成")
        self.host.dsh_project = "另一个项目"
        self.assertFalse(delegation.current(self.profile, live))
        self.assertNotIn("dshTask", self.host.snapshot())
        self.assertTrue(self.text("DSH 下一项目标"))
        wait(lambda: self.host.phase == "done")
        next_task = delegation.latest(self.profile, "另一个项目")
        self.host.assistant = Assistant(self.root / "other.sqlite")
        self.assertFalse(delegation.current(self.profile, next_task))
        self.assertNotIn("dshTask", self.host.snapshot())

    def test_local_text_worker_does_not_project_or_accept_dsh_stop_for_itself(self):
        from unittest.mock import Mock
        old = self.submitted()
        wait(lambda: self.host.phase == "done")
        stop_before = self.host._bind_passive_voice_stop()
        release = Event()
        local = Mock(cloud=False)
        local.complete.side_effect = lambda *_args, **_kw: (release.wait(3), "本机说明")[1]
        self.profile.local_model = local
        try:
            self.assertTrue(self.text("合成本机问题"))
            wait(lambda: bool(self.host._local_reply))
            self.assertNotIn("dshTask", self.host.snapshot())
            self.assertIsNotNone(self.host.snapshot()["localReplyId"])
            self.assertFalse(self.host.command(dict(kind="dsh_stop", **old)))
            self.assertIsNone(self.host._bind_passive_voice_stop())
            self.assertFalse(stop_before(lambda: True))
            self.assertEqual(self.host.phase, "thinking")
            self.assertIsNotNone(delegation.latest(self.profile, "合成"))
        finally:
            release.set()
            wait(lambda: self.host.phase != "thinking")
