"""Actual inherited-pipe lifecycle regressions, no physical native device.

The peer emits fictional native release flags; the real reader/process and
opaque fixture marker must still be retired only after their exact receipt.
"""
import hashlib
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
from desktop.assistant.official_root_model import OfficialRootModelLink
from desktop.assistant.freefall_provider_lease import OfficialFreefallProviderLink
from desktop.native.linux_qa_pointer_release import QAPointerRelease
from .official_desktop_vision import present_original_freefall_desktop
from .original_rust_portal import _OriginalActor,OriginalRustPortalCapability


class ReleaseLifecycleTest(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()));self.root.chmod(0o700)
        self.link=OfficialOrdinaryLink(self.root,'a'*64,object(),fixture=True)
        self.addCleanup(self.link.close)
        self.model=OfficialRootModelLink(self.link)
        self.enterContext(patch('desktop.dsh_visual.root_visual._native_environment',return_value=('unix:fictional',str(self.root))))
        self.enterContext(patch.object(OfficialFreefallProviderLink,'available',return_value=True))
        self.app=object()
        self.peer=self.root/'fictional-release-only-client'
        self.peer.write_text('#!/usr/bin/env python3\nimport json,sys\nassert json.loads(sys.stdin.readline())["kind"]=="close"\nprint(json.dumps(dict(kind="closed",opened=True,input_known=True,stream_joined=True,portal_closed=True)),flush=True)\n')
        self.peer.chmod(0o700)
        self.digest=hashlib.sha256(self.peer.read_bytes()).hexdigest()

    def control(self):
        return OriginalRustPortalCapability(self.app,self.model,executable=self.peer,sha256=self.digest,
            owner_current=lambda:True,decider='local',confirm=lambda *_:False,on_event=lambda *_:False,remember_desktop=False)

    def peer_actor(self,known=True):
        if not known:
            self.peer.write_text(self.peer.read_text().replace('input_known=True','input_known=False'))
            self.digest=hashlib.sha256(self.peer.read_bytes()).hexdigest()
        return _OriginalActor(self.peer,self.digest)

    def test_configuration_survives_temporary_foreign_marker(self):
        external=QAPointerRelease(self.root);identity=external.create()
        v=present_original_freefall_desktop(self.app,self.model,executable=self.peer,sha256=self.digest,
            review_action=lambda *_:False,owner_current=lambda:True,authorize_app_launch=lambda *_:False,
            confirm=lambda *_:False,on_event=lambda *_:False,original_portal_only=True)
        self.assertIs(type(v),OriginalRustPortalCapability)
        self.assertFalse(v.available());self.assertTrue(external.current(identity))
        self.assertEqual(v.setup_diagnostic()['reason'],'prior_native_release_unconfirmed')
        self.assertFalse(v.join(.1));self.assertTrue(external.current(identity))
        # Only this fixture's exact external owner releases its fixture marker.
        # Production construction and availability never touch an old marker.
        self.assertTrue(external.clear_owned(identity))
        self.assertTrue(v.available())

    def test_exited_process_pending_actual_close_reader_stays_owned(self):
        v=self.control();v.identity=v.guard.create()
        gate=threading.Event();original_read=_OriginalActor._read
        def delayed(actor):
            gate.wait(5);original_read(actor)
        with patch.object(_OriginalActor,'_read',delayed):
            a=self.peer_actor()
        v.actor=a
        try:
            a.close();a.process.wait(3) # actual child exited, final line still unread
            self.assertIsNone(a.closed)
            actual_join=a.join
            with patch.object(a,'join',side_effect=lambda *_:actual_join(.05)):
                v._discard()
            self.assertIs(v.actor,a)
            self.assertTrue(v.guard.current(v.identity))
            self.assertFalse(v.join(.05))
        finally:
            gate.set();a.reader.join(2)
        self.assertTrue(v.join(2))
        self.assertIsNone(v.actor);self.assertTrue(v.guard.absent())

    def test_actual_negative_terminal_never_releases_fixture_marker(self):
        v=self.control();v.identity=v.guard.create();identity=v.identity
        v.actor=self.peer_actor(known=False)
        v._discard()
        self.assertIsNone(v.actor)
        self.assertFalse(v.join(.1));self.assertTrue(v.guard.current(identity))
        self.assertFalse(v.available())

    def test_exact_known_receipt_survives_transient_marker_unlink_failure(self):
        v=self.control();v.identity=v.guard.create();identity=v.identity
        a=v.actor=self.peer_actor();real_clear=v.guard.clear_owned
        with patch.object(v.guard,'clear_owned',return_value=False):v._discard()
        self.assertIs(v.actor,a);self.assertTrue(v.guard.current(identity))
        self.assertTrue(v.join(2))
        self.assertIsNone(v.actor);self.assertTrue(v.guard.absent())
