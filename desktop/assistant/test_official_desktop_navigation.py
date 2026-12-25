"""Actual original P7 framing/Host/SQLite with an explicitly synthetic peer.

The child is only an owned, inert group leader, not an official Desktop.
No real navigation, credential/API, mic, screen or input.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from desktop.assistant import Assistant,task_history
from desktop.assistant.official_desktop_link import OfficialDesktopLink
from desktop.assistant.official_desktop_navigation import (
    capture_desktop_profile,resolve_current_bubble,selection_current)
from desktop.assistant import test_official_session_history as history_fixture
from desktop.host import Host
SID=history_fixture.SID
from desktop.qa.native_official_companion_text import CompanionHost


class OfficialBubble(unittest.TestCase):
    # Reuse original accepted current Host/protocol mechanism, not invent a
    # UI-provided official SessionId or a second task/official session.
    start=history_fixture.OfficialHistory.start
    wait=history_fixture.OfficialHistory.wait

    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.pair=self.root/"pair";self.pair.mkdir(mode=0o700)
        self.home=self.root/"fictional-official-home"
        self.desktop=self.home/"profiles"/"desktop"
        self.desktop.mkdir(mode=0o700,parents=True)
        self.profile=capture_desktop_profile(self.home)
        self.assertIsNotNone(self.profile)
        # Real child identity/process-group check in the local resolver.
        # Test-only inert process; no provider, credential or official app.
        self.proc=subprocess.Popen([sys.executable,"-c","import time;time.sleep(30)"],
            env={"PATH":os.defpath},stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,start_new_session=True)
        self.addCleanup(self._end_process)
        self.app=Assistant(self.root/"fictional-local.sqlite3")
        self.project="fictional"
        self.link=OfficialDesktopLink(self.pair,"a"*64,self.proc)
        self.host=CompanionHost(self.app,dsh=self.link,dsh_text_only=True,plain_keyboard=True,
            dsh_project_name=self.project,canonical_workbench=True,official_nav_profile=self.profile)
        self.addCleanup(self.host.begin_shutdown)
        # Original fixture Listener must use the pairing root, not the
        # independent official/local-profile directories.
        self.root=self.pair

    def _end_process(self):
        if self.proc.poll() is None:self.proc.terminate()
        self.proc.wait(timeout=4)

    def completed(self,mode="reply"):
        self.start(mode)
        self.wait(lambda:self.host.phase in ("done","error"))
        # Actual original public snapshot mints a history display scope.
        # Its row still contains only local display identifiers.
        snapshot=self.host.snapshot(native=True)
        page=snapshot["dshTaskHistory"]
        self.assertEqual(len(page["records"]),1)
        self.assertNotIn(SID,json.dumps(snapshot))
        row=page["records"][0]
        return dict(scope=page["scope"],**{k:row[k] for k in ("taskId","revision","turn")})

    def test_exact_current_completed_reply_resolves_private_candidate_only(self):
        q=self.completed()
        target=resolve_current_bubble(self.host,q)
        self.assertIsNotNone(target)
        self.assertEqual(target.session_id,SID)
        self.assertTrue(selection_current(self.host,target))
        self.assertNotIn(SID,repr(target))
        self.assertEqual(self.link.model_posts,1) # original synthetic receipt
        # No public navigation command or authority was added.
        self.assertFalse(self.host.command(dict(kind="official_workbench_open_task",**q)))
        self.assertIsNone(self.host._local_reply)
        self.assertTrue(self.link.used)
        self.assertFalse(self.link.can_accept())

    def test_unknown_or_wrong_selected_row_and_untrusted_extra_fields_refused(self):
        q=self.completed()
        for changes in ({"scope":"0"*32},{"taskId":"0"*32},{"revision":2},{"revision":True},
                        {"turn":self.turn+1},{"turn":True},{"sessionId":SID},{"profile":str(self.home)}):
            with self.subTest(changes=tuple(changes)):
                self.assertIsNone(resolve_current_bubble(self.host,{**q,**changes}))
        self.assertIsNone(resolve_current_bubble(self.host,{"sessionId":SID}))
        self.assertIsNotNone(resolve_current_bubble(self.host,q))

    def test_forget_rotates_history_and_old_selection_is_not_live(self):
        q=self.completed()
        target=resolve_current_bubble(self.host,q)
        self.assertIsNotNone(target)
        # The one-shot plain-text Companion deliberately routes its text
        # to DSH. Invoke the actual underlying local Host forget route
        # directly here; no extra text admission or public endpoint.
        self.assertTrue(Host.command(self.host,dict(kind="text",text="清除 DSH 任务记录")))
        self.assertFalse(selection_current(self.host,target))
        self.assertIsNone(resolve_current_bubble(self.host,q))

    def test_profile_path_replacement_permanently_retires_candidate(self):
        q=self.completed()
        target=resolve_current_bubble(self.host,q)
        self.assertIsNotNone(target)
        previous=self.desktop.with_name("retired")
        self.desktop.rename(previous);self.desktop.mkdir(mode=0o700)
        self.assertFalse(selection_current(self.host,target))
        self.assertIsNone(resolve_current_bubble(self.host,q))
        self.desktop.rmdir();previous.rename(self.desktop)
        # Even restoring the same directory after observed loss cannot
        # reactivate this retired launch or a cached target.
        self.assertFalse(selection_current(self.host,target))
        self.assertIsNone(resolve_current_bubble(self.host,q))

    def test_owned_process_exit_retires_candidate(self):
        q=self.completed()
        target=resolve_current_bubble(self.host,q)
        self.assertIsNotNone(target)
        self._end_process()
        self.assertFalse(selection_current(self.host,target))
        self.assertIsNone(resolve_current_bubble(self.host,q))

    def test_created_or_failed_without_complete_reply_never_opens(self):
        q=self.completed("accepted_failed")
        self.assertEqual(self.host.phase,"error")
        self.assertIsNotNone(task_history.official_session_association(self.app,self.project,
            epoch=self.epoch,task_id=self.task.task_id,revision=1,turn=self.turn))
        self.assertIsNone(resolve_current_bubble(self.host,q))

    def test_project_A_B_A_and_shutdown_invalidate_selection(self):
        q=self.completed()
        target=resolve_current_bubble(self.host,q)
        self.assertIsNotNone(target)
        with self.host.lock:self.host.dsh_project="other"
        self.assertFalse(selection_current(self.host,target))
        with self.host.lock:self.host.dsh_project=self.project
        self.assertFalse(selection_current(self.host,target))
        self.assertIsNone(resolve_current_bubble(self.host,q))
        self.host.begin_shutdown()
        self.assertFalse(selection_current(self.host,target))

    def test_reopened_history_cannot_replace_original_live_accepted_receipt(self):
        q=self.completed()
        target=resolve_current_bubble(self.host,q)
        self.assertIsNotNone(target)
        self.host.begin_shutdown()
        reopened=Assistant(self.app.path)
        root=self.pair.parent/"new-pair";root.mkdir(mode=0o700)
        link=OfficialDesktopLink(root,"b"*64,self.proc)
        host=CompanionHost(reopened,dsh=link,dsh_text_only=True,plain_keyboard=True,
            dsh_project_name=self.project,canonical_workbench=True,official_nav_profile=self.profile)
        self.addCleanup(host.begin_shutdown)
        page=host.snapshot(native=True)["dshTaskHistory"];row=page["records"][0]
        # Exact genuine prior ID remains a protected historical association;
        # even an identical configured current directory/live group does
        # not turn absent original current accepted receipt into navigation.
        self.assertEqual(task_history.official_session_association(reopened,self.project,
            epoch=self.epoch,task_id=self.task.task_id,revision=1,turn=self.turn).session_id,SID)
        self.assertIsNone(resolve_current_bubble(host,dict(scope=page["scope"],
            **{k:row[k] for k in ("taskId","revision","turn")})))
        self.assertFalse(selection_current(host,target))

    def test_active_accepted_then_stop_never_selectable(self):
        self.start("manual_held")
        self.peer.accept()
        self.wait(lambda:task_history.official_session_association(self.app,self.project,
            epoch=self.epoch,task_id=self.task.task_id,revision=1,turn=self.turn) is not None)
        self.assertTrue(self.peer.idle_read.wait(2))
        snapshot=self.host.snapshot(native=True)
        page=snapshot["dshTaskHistory"];row=page["records"][0]
        q=dict(scope=page["scope"],**{k:row[k] for k in ("taskId","revision","turn")})
        self.assertIsNone(resolve_current_bubble(self.host,q))
        self.assertTrue(self.host.command(dict(kind="dsh_stop",taskId=q["taskId"],revision=q["revision"])))
        self.assertIsNone(resolve_current_bubble(self.host,q))


if __name__=="__main__":unittest.main()
