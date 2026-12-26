"""Actual original profile + inherited native pipe, fictional peer only."""
import hashlib, tempfile, unittest
from unittest.mock import patch
from pathlib import Path
from desktop.assistant.session import Assistant
from .freefall_native import NativeFreefallWorker,NativeRetired
from .portal_restore_profile import PortalRestoreProfile,TOKEN
PEER=r'''#!/usr/bin/python3
import json,sys
from pathlib import Path
def send(msg):print(json.dumps(msg),flush=True)
send({"kind":"ready_for_open","protocol":2})
opened=False
for line in sys.stdin:
    q=json.loads(line)
    if q["kind"]=="open":
        assert not opened
        opened=True
        answer={"kind":"opened","id":q["id"]}
        if "remember_dir" in q:
            Path(q["remember_dir"],"remote-desktop-monitor.token").write_text("fake-portal-token")
            answer["restore"]="remembered"
        send(answer)
    elif q["kind"]=="stop":
        send(dict(kind="closed",opened=opened,input_known=True,stream_joined=True,portal_closed=True))
        break
'''
class RestoreProfile(unittest.TestCase):
    def test_real_app_store_and_wire_remember_vs_explicit_revoke(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with patch.dict('os.environ',{'XDG_STATE_HOME':str(root/'state')}):
                profile=PortalRestoreProfile.create()
                self.assertTrue(profile.current())
                self.assertEqual(profile.directory,root/'state'/'io.github.weiyu199173.KouWen'/'portal-restore')
                self.assertEqual(profile.directory,PortalRestoreProfile.create().directory)
                self.assertEqual(profile.directory.stat().st_mode & 0o777,0o700)
                self.assertEqual(profile.app_directory.stat().st_mode & 0o777,0o700)
                peer=root/'peer';peer.write_text(PEER);peer.chmod(0o700)
                digest=hashlib.sha256(peer.read_bytes()).hexdigest()
                w=NativeFreefallWorker(peer,digest,restore_profile=profile)
                self.addCleanup(w.close)
                w.open_authorized()
                self.assertEqual(w.restore_state,'remembered')
                self.assertTrue(w.close().known)
                self.assertTrue((profile.directory/TOKEN).is_file())
                # New invocation of the same app, not a selected memory file.
                again=PortalRestoreProfile.create()
                self.assertEqual(again.directory,profile.directory)
                w=NativeFreefallWorker(peer,digest,restore_profile=again)
                self.addCleanup(w.close)
                w.open_authorized();self.assertTrue(w.forget_restore());self.assertTrue(w.close().known)
                self.assertFalse((profile.directory/TOKEN).exists())
                self.assertFalse(again.current())
                w=NativeFreefallWorker(peer,digest,restore_profile=again)
                self.addCleanup(w.close)
                with self.assertRaises(NativeRetired):w.open_authorized()
                self.assertTrue(w.close().known)

    def test_swapped_directory_refuses_token_and_does_not_delete_other_file(self):
        with tempfile.TemporaryDirectory() as d:
            with patch.dict('os.environ',{'XDG_STATE_HOME':str(Path(d)/'state')}):
                profile=PortalRestoreProfile.create()
                directory=profile.directory;directory.rename(directory.with_name(directory.name+'-old'))
                directory.mkdir(mode=0o700)
                (directory/TOKEN).write_text('not-the-original-file')
                self.assertFalse(profile.current());self.assertFalse(profile.forget())
                self.assertTrue((directory/TOKEN).exists())

    def test_actual_selected_archive_does_not_influence_app_store(self):
        from desktop.qa.native_official_joint_launch import select_existing_memory
        from desktop.assistant.official_memory import ExistingMemoryAssistant
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);state=root/'state'
            with patch.dict('os.environ',{'XDG_STATE_HOME':str(state)}):
                profile=PortalRestoreProfile.create()
                self.assertTrue(profile.current())
                self.assertFalse((root/'state.sqlite3').exists())
                for name in ('first','second'):
                    folder=root/name;folder.mkdir(mode=0o700)
                    archive=folder/'state.sqlite3';Assistant(archive);archive.chmod(0o600)
                    selected=select_existing_memory(archive)
                    self.assertTrue(selected.current())
                    self.assertIs(type(selected.assistant),ExistingMemoryAssistant)
                    self.assertEqual(PortalRestoreProfile.create().directory,profile.directory)
                    # Archive replacement is not a desktop restore identity.
                    archive.rename(folder/'old.sqlite3')
                    self.assertFalse(selected.current())
                    self.assertTrue(profile.current())
                    self.assertFalse(any(folder.glob('portal-restore-*')))
                with self.assertRaises(TypeError):PortalRestoreProfile.create(root/'arbitrary')

    def test_app_store_rejects_relative_symlink_and_shared_directories(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);state=root/'state';state.mkdir(mode=0o700)
            alias=root/'alias';alias.symlink_to(state,target_is_directory=True)
            for bad in ('relative',str(alias)):
                with patch.dict('os.environ',{'XDG_STATE_HOME':bad}):
                    self.assertIsNone(PortalRestoreProfile.create())
            with patch.dict('os.environ',{'XDG_STATE_HOME':str(state)}):
                profile=PortalRestoreProfile.create()
                self.assertTrue(profile.current())
                profile.app_directory.chmod(0o755)
                self.assertFalse(profile.current())
                self.assertIsNone(profile.wire_directory())
                self.assertIsNone(PortalRestoreProfile.create())
                profile.app_directory.chmod(0o700)
                profile.directory.chmod(0o755)
                self.assertFalse(profile.current())
                self.assertIsNone(PortalRestoreProfile.create())
