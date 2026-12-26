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
