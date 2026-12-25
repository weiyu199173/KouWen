"""Existing P7 Host/JSONL parser and real local SQLite in separate processes.

Only the original socket/official peer is the existing MemoryPeer substitute.
No official application/provider, actual credentials, microphone or device.
"""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from desktop.assistant import delegation,task_history
from desktop.assistant.official_desktop_navigation import capture_desktop_profile,resolve_current_bubble
from desktop.assistant.official_desktop_link import OfficialDesktopLink
if sys.platform=="linux":
    from desktop.assistant.paired_archive import paired_archive,_BINDING
from desktop.assistant.test_official_session_history import Listener,SID
from desktop.host import Host
from desktop.qa import native_official_companion_text as native


def _wait(predicate):
    end=time.monotonic()+5
    while time.monotonic()<end:
        value=predicate()
        if value:return value
        time.sleep(.01)
    raise AssertionError("controlled process did not settle")


def _row(app,project):
    page=task_history.list_recent(app,project)
    if page and page["records"]:return page["records"][0]


def _association(app,project,row):
    page=task_history.list_recent(app,project)
    return task_history.official_session_association(app,project,epoch=page["_epoch"],
        task_id=row["taskId"],revision=row["revision"],turn=row["turn"])


def _child(mode,root,archive,home,project):
    # Every process calls the actual user-facing launcher parser/selection;
    # the full native/official startup is explicitly replaced with the same
    # original CompanionHost using its existing synthetic JSONL peer.
    result={}
    def run(args,dsh_home,runtime,data,three_plan,app,profile):
        assert app is not None and app.path==archive/"state.sqlite3"
        assert profile.current() and app._profile_file_current(app.path)
        with TemporaryDirectory(dir=root) as pipe,ExitStack() as cleanup:
            pair=Path(pipe)
            link=OfficialDesktopLink(pair,"a"*64,object(),fixture=True)
            h=native.CompanionHost(app,dsh=link,dsh_text_only=True,plain_keyboard=True,
                dsh_project_name=project)
            cleanup.callback(h.begin_shutdown)
            initial=h.snapshot(native=True)
            result.update(originalHost=True,oldAuthority=(h._dsh_task is not None or h._dsh_completed is not None
                or h._local_reply is not None or h._continuous_voice is not None
                or link.used or link._history_binding is not None or link.session_id is not None
                or delegation.latest(app,project) is not None))
            assert result["oldAuthority"] is False and h.phase=="idle"
            record=_row(app,project)
            result["previousStatus"]=record["status"] if record else None
            result["previousAssociation"]=bool(record and _association(app,project,record))
            result["privateNotRendered"]=SID not in json.dumps(initial)
            if record:
                # Reopened historical Session identity must not turn into a
                # live navigation selection or task after a new pairing.
                selection=dict(scope="f"*32,taskId=record["taskId"],revision=record["revision"],turn=record["turn"])
                assert resolve_current_bubble(h,selection) is None
            if mode=="hold":
                print(json.dumps(dict(held=True,pid=os.getpid())),flush=True)
                sys.stdin.readline()
                return 0
            if mode=="inspect":return 0
            if mode=="forget":
                # Existing internal local-maintenance action, NOT a new P7
                # keyboard route: that remains explicitly one-text-only.
                assert h._dsh_task is None
                assert Host.command(h,dict(kind="text",text="清除 DSH 任务记录"))
                result["forgot"]=task_history.list_recent(app,project)["records"]==[]
                result["associationAfterForget"]=bool(record and _association(app,project,record))
                assert not link.used and link.session_id is None
                return 0
            listener=Listener(pair,"manual_held" if mode=="crash" else "reply")
            cleanup.enter_context(patch("desktop.assistant.official_desktop_link.socket.socket",return_value=listener))
            cleanup.enter_context(patch.object(link,"_same_peer",side_effect=lambda p:p is listener.peer and not p.closed.is_set()))
            assert h.command(dict(kind="text",text="synthetic arbitrary text"))
            if mode=="crash":
                _wait(lambda:listener.peer is not None and listener.peer.idle_read.is_set())
                listener.peer.accept()
                _wait(lambda:listener.peer.idle_read.is_set() and link._accepted_session is not None
                    and (current:=_row(app,project)) and _association(app,project,current))
                current=_row(app,project)
                assert current["status"]=="observing"
                print(json.dumps(dict(status="observing",association=True,pid=os.getpid())),flush=True)
                # Actual abrupt process death. No cooperative shutdown,
                # simulated Stop, group kill or re-use of its old pair.
                os._exit(0)
            _wait(lambda:h.phase=="done")
            current=_wait(lambda:(row:=_row(app,project)) and row["status"]=="reply" and row)
            receipt=_association(app,project,current)
            assert receipt is not None and receipt.session_id==SID and receipt.receiver=="local_fixture"
            result.update(status="reply",association=True,newTask=record is None or record["taskId"]!=current["taskId"],
                staged=current["events"]==["accepted","handoff","sdk_received","model_step","text_formed","reply"],
                modelPosts=link.model_posts,pid=os.getpid())
            assert not h.command(dict(kind="text",text="not a second task"))
            return 0
    with patch.object(native,"_image",return_value=True),patch.object(native,"_launch",side_effect=run),\
         patch.dict(os.environ,{"XDG_RUNTIME_DIR":str(root),"WAYLAND_DISPLAY":"fictional","XDG_DATA_HOME":str(root)}),\
         patch.object(sys,"argv",["paired","--appimage",str(root/"never-executed"),"--official-dsh-home",str(home),
              "--confirmed-one-official-text-preview","--existing-official-app-normally-exited","--local-archive",str(archive)]):
        code=native.main()
    if mode!="hold":print(json.dumps(result),flush=True)
    return code


@unittest.skipUnless(sys.platform=="linux","Linux paired archive only")
class PairedArchive(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.home=self.official("official")
        self.profile=capture_desktop_profile(self.home)
        self.archive=self.root/"archive"

    def official(self,name):
        home=self.root/name
        (home/"profiles"/"desktop").mkdir(mode=0o700,parents=True)
        return home

    def args(self,mode,*,archive=None,home=None,project="one"):
        return [sys.executable,"-m","desktop.qa.test_paired_archive","--child",mode,
            str(self.root),str(archive or self.archive),str(home or self.home),project]

    def invoke(self,mode,**kw):
        completed=subprocess.run(self.args(mode,**kw),capture_output=True,text=True,timeout=12)
        self.assertEqual(completed.returncode,0,completed.stderr)
        return json.loads(completed.stdout)

    def test_actual_two_hosts_persist_reply_and_fresh_authority_only(self):
        first=self.invoke("reply")
        second=self.invoke("reply")
        self.assertNotEqual(first["pid"],second["pid"])
        self.assertEqual(first["previousStatus"],None)
        self.assertEqual(second["previousStatus"],"reply")
        self.assertTrue(second["previousAssociation"])
        for observed in (first,second):
            self.assertTrue(observed["originalHost"] and observed["association"] and observed["newTask"]
                            and observed["staged"] and observed["privateNotRendered"])
            self.assertFalse(observed["oldAuthority"])
            self.assertEqual(observed["modelPosts"],1)
        with paired_archive(self.archive,self.profile) as app:
            self.assertEqual(len(task_history.list_recent(app,"one")["records"]),2)
            self.assertIsNone(delegation.latest(app,"one"))

    def test_actual_abrupt_exit_is_history_not_resumed_authority(self):
        first=self.invoke("crash")
        self.assertEqual(first["status"],"observing")
        self.assertTrue(first["association"])
        with sqlite3.connect(self.archive/"state.sqlite3") as db:
            self.assertEqual(db.execute("SELECT active FROM dsh_delegation").fetchone(),(1,))
        second=self.invoke("reply")
        self.assertNotEqual(first["pid"],second["pid"])
        self.assertEqual(second["previousStatus"],"observing")
        self.assertTrue(second["previousAssociation"] and second["newTask"] and second["staged"])
        self.assertFalse(second["oldAuthority"])
        with paired_archive(self.archive,self.profile) as app:
            rows=task_history.list_recent(app,"one")["records"]
            self.assertEqual([r["status"] for r in rows],["reply","observing"])
            self.assertNotEqual(rows[0]["taskId"],rows[1]["taskId"])

    def test_forget_rotates_only_exact_project_and_archive(self):
        other=self.root/"another_archive"
        self.invoke("reply")
        self.invoke("reply",project="two")
        self.invoke("reply",archive=other)
        observed=self.invoke("forget")
        self.assertTrue(observed["forgot"] and observed["previousAssociation"])
        self.assertFalse(observed["associationAfterForget"] or observed["oldAuthority"])
        self.assertEqual(self.invoke("inspect")["previousStatus"],None)
        self.assertEqual(self.invoke("inspect",project="two")["previousStatus"],"reply")
        self.assertEqual(self.invoke("inspect",archive=other)["previousStatus"],"reply")

    def test_live_process_exclusion_then_reopen(self):
        p=subprocess.Popen(self.args("hold"),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            # Bound the wait on actual process readiness without blocking forever.
            import select
            self.assertTrue(select.select([p.stdout],[],[],5)[0])
            self.assertTrue(json.loads(p.stdout.readline())["held"])
            with self.assertRaises(BlockingIOError):
                with paired_archive(self.archive,self.profile):self.fail("concurrent archive")
        finally:
            if p.poll() is None:
                p.stdin.write("\n");p.stdin.flush()
            p.communicate(timeout=5)
        self.assertEqual(p.returncode,0)
        self.assertFalse(self.invoke("inspect")["oldAuthority"])

    def test_invalid_directory_files_and_foreign_profile_fail_before_app_start(self):
        def denied(path,profile=None):
            with self.assertRaises((OSError,ValueError)):
                with paired_archive(path,profile or self.profile):self.fail("unsafe file admitted")
        shared=self.root/"shared";shared.mkdir(mode=0o755)
        denied(shared)
        foreign=self.root/"foreign";foreign.mkdir(mode=0o700)
        original=foreign/"state.sqlite3";original.write_text("not an archive");original.chmod(0o600)
        denied(foreign);self.assertEqual(original.read_text(),"not an archive")
        alias=self.root/"alias";alias.symlink_to(foreign,target_is_directory=True)
        denied(alias);denied(alias/"child");denied(self.home/"archive")
        self.assertFalse((self.home/"archive").exists())
        with paired_archive(self.archive,self.profile):pass
        database=self.archive/"state.sqlite3"
        digest=(self.archive/_BINDING).read_bytes()
        denied(self.archive,capture_desktop_profile(self.official("different")))
        database.chmod(0o644);denied(self.archive);database.chmod(0o600)
        side=self.archive/"state.sqlite3-journal";side.symlink_to(original)
        denied(self.archive);side.unlink()
        linked=self.root/"hardlinked";os.link(database,linked);denied(self.archive);linked.unlink()
        self.assertEqual((self.archive/_BINDING).read_bytes(),digest)
        # CLI rejects the incompatible selection before any paired launch.
        argv=["paired","--appimage",str(self.root/"untouched"),"--official-dsh-home",str(self.home),
            "--confirmed-one-official-text-preview","--existing-official-app-normally-exited","--local-archive",str(foreign)]
        with patch.object(native,"_image",return_value=True),patch.object(native,"_launch") as launch,\
                patch.dict(os.environ,{"XDG_RUNTIME_DIR":str(self.root),"WAYLAND_DISPLAY":"fictional"}),\
                patch.object(sys,"argv",argv):
            self.assertEqual(native.main(),2)
            launch.assert_not_called()

    def test_selected_official_profile_replacement_sticky(self):
        with paired_archive(self.archive,self.profile) as app:
            desktop=self.home/"profiles"/"desktop";old=desktop.with_name("old")
            desktop.rename(old);desktop.mkdir(mode=0o700)
            self.assertFalse(app._profile_file_current(app.path))
            desktop.rmdir();old.rename(desktop)
            self.assertTrue(self.profile.current())
            self.assertFalse(app._profile_file_current(app.path))
        # Check the profile mismatch independently of a held directory lock.
        desktop.rename(old);desktop.mkdir(mode=0o700)
        with self.assertRaises(ValueError):
            with paired_archive(self.archive,capture_desktop_profile(self.home)):self.fail("new official profile")
        desktop.rmdir();old.rename(desktop)
        with paired_archive(self.archive,self.profile) as fresh:
            self.assertTrue(fresh._profile_file_current(fresh.path))

    def test_changed_database_or_binding_cannot_adopt_other_history(self):
        with paired_archive(self.archive,self.profile) as app:
            marker=self.archive/_BINDING
            copied=marker.with_name("old-marker")
            marker.rename(copied);marker.write_bytes(copied.read_bytes());marker.chmod(0o600)
            self.assertFalse(app._profile_file_current(app.path))
            marker.unlink();copied.rename(marker)
            self.assertFalse(app._profile_file_current(app.path))
        with paired_archive(self.archive,self.profile) as app:
            database=app.path
            moved=database.with_name("old-database")
            database.rename(moved);database.write_bytes(moved.read_bytes());database.chmod(0o600)
            self.assertFalse(app._profile_file_current(app.path))
        # Same filename and byte-for-byte content are not the original DB.
        # Move unrelated file OUT of the archive so the actual binding (not
        # merely unknown-file validation) decides this reopen.
        moved.rename(self.root/"retired-database")
        with self.assertRaises(ValueError):
            with paired_archive(self.archive,self.profile):self.fail("replaced archive database")

    def test_archive_exit_retires_only_its_actual_local_owner_witness(self):
        # Simulate a native setup/runner failure before a cooperative Host
        # Stop. Never rewrite the unknown durable task as completed/stopped.
        with paired_archive(self.archive,self.profile) as app:
            old=delegation.start(app,"one","fictional owner")
            self.assertTrue(delegation.current(app,old))
        with paired_archive(self.archive,self.profile) as fresh:
            self.assertIsNone(delegation.latest(fresh,"one"))
            self.assertIsNone(getattr(fresh,"_dsh_live_creator",None))
            with sqlite3.connect(fresh.path) as db:
                self.assertEqual(db.execute("SELECT active FROM dsh_delegation").fetchone(),(1,))

    def test_default_temporary_helper_still_erases_on_exit(self):
        for voice in (False,True):
            with native._temporary_assistant(voice) as app:
                path=app.path
                self.assertTrue(path.exists())
            self.assertFalse(path.parent.exists())


if __name__=="__main__":
    if sys.argv[1:2]==["--child"]:
        mode,root,archive,home,project=sys.argv[2:]
        raise SystemExit(_child(mode,Path(root),Path(archive),Path(home),project))
    unittest.main()
