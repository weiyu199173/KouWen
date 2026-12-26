"""Actual original profile + inherited native pipe, fictional peer only."""
import hashlib, tempfile, unittest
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
    def test_real_profile_and_wire_remember_vs_explicit_revoke(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);profile=PortalRestoreProfile.create(Assistant(root/'a.db'))
            self.assertTrue(profile.current())
            self.assertNotEqual(profile.directory,PortalRestoreProfile.create(Assistant(root/'b.db')).directory)
            peer=root/'peer';peer.write_text(PEER);peer.chmod(0o700)
            digest=hashlib.sha256(peer.read_bytes()).hexdigest()
            w=NativeFreefallWorker(peer,digest,restore_profile=profile)
            self.addCleanup(w.close)
            w.open_authorized()
            self.assertEqual(w.restore_state,'remembered')
            self.assertTrue(w.close().known)
            self.assertTrue((profile.directory/TOKEN).is_file())
            w=NativeFreefallWorker(peer,digest,restore_profile=profile)
            self.addCleanup(w.close)
            w.open_authorized();self.assertTrue(w.forget_restore());self.assertTrue(w.close().known)
            self.assertFalse((profile.directory/TOKEN).exists())
            self.assertFalse(profile.current())
            w=NativeFreefallWorker(peer,digest,restore_profile=profile)
            self.addCleanup(w.close)
            with self.assertRaises(NativeRetired):w.open_authorized()
            self.assertTrue(w.close().known)
    def test_swapped_directory_refuses_token_and_does_not_delete_other_file(self):
        with tempfile.TemporaryDirectory() as d:
            profile=PortalRestoreProfile.create(Assistant(Path(d)/'state.db'))
            directory=profile.directory;directory.rename(directory.with_name(directory.name+'-old'))
            directory.mkdir(mode=0o700)
            (directory/TOKEN).write_text('not-the-original-file')
            self.assertFalse(profile.current());self.assertFalse(profile.forget())
            self.assertTrue((directory/TOKEN).exists())
    def test_actual_selected_archive_uses_same_private_restore_and_native_wire(self):
        from desktop.qa.native_official_joint_launch import select_existing_memory
        from desktop.assistant.official_memory import ExistingMemoryAssistant
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);archive=root/"state.sqlite3";created=Assistant(archive)
            archive.chmod(0o600)
            selected=select_existing_memory(archive)
            self.assertTrue(selected.current())
            self.assertIs(type(selected.assistant),ExistingMemoryAssistant)
            profile=PortalRestoreProfile.create(selected.assistant)
            self.assertIsNotNone(profile)
            self.assertTrue(profile.current())
            self.assertEqual(profile.directory,PortalRestoreProfile.create(created).directory)
            peer=root/'peer';peer.write_text(PEER);peer.chmod(0o700)
            digest=hashlib.sha256(peer.read_bytes()).hexdigest()
            w=NativeFreefallWorker(peer,digest,restore_profile=profile)
            self.addCleanup(w.close)
            w.open_authorized()
            self.assertEqual(w.restore_state,'remembered')
            self.assertTrue(w.close().known)
            self.assertTrue((profile.directory/TOKEN).is_file())
            again=select_existing_memory(archive)
            restored=PortalRestoreProfile.create(again.assistant)
            self.assertEqual(restored.directory,profile.directory)
            self.assertTrue(restored.current())
            w=NativeFreefallWorker(peer,digest,restore_profile=restored)
            self.addCleanup(w.close)
            w.open_authorized();self.assertTrue(w.forget_restore());self.assertTrue(w.close().known)
            self.assertFalse((profile.directory/TOKEN).exists())

    def test_selected_archive_permissions_identity_and_unknown_subclass(self):
        from desktop.qa.native_official_joint_launch import select_existing_memory
        from desktop.assistant.official_memory import ExistingMemoryAssistant
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);archive=root/"state.sqlite3";Assistant(archive)
            archive.chmod(0o600)
            selected=select_existing_memory(archive)
            profile=PortalRestoreProfile.create(selected.assistant)
            self.assertIsNotNone(profile)
            class Foreign(ExistingMemoryAssistant):pass
            self.assertIsNone(PortalRestoreProfile.create(Foreign(archive,selected.identity)))
            archive.chmod(0o644)
            self.assertFalse(profile.current())
            self.assertIsNone(profile.wire_directory())
            self.assertIsNone(PortalRestoreProfile.create(selected.assistant))
            archive.chmod(0o600)
            archive.rename(root/"old.sqlite3")
            Assistant(archive);archive.chmod(0o600)
            self.assertFalse(profile.current())
            self.assertIsNone(PortalRestoreProfile.create(selected.assistant))
