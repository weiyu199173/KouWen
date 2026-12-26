"""Actual in-memory native owner + kernel SQLite contention and original lease.

The already verified transport is represented by a local pipe because the
cloud might not permit AF_UNIX. No actual provider, credential or device.
"""
import os,sqlite3,tempfile,threading,time,unittest
from pathlib import Path
from types import SimpleNamespace
from . import Assistant,delegation,visual_progress
from .freefall_provider_lease import FreefallProviderLease
from .official_root_model import _identity
from .root_intent import RootIntent,RootProposal

class NativeTransportLifetime(unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory(prefix='kw-owner-lock-')))
        self.app=Assistant(root/'fictional.sqlite3')
        self.intent=RootIntent('b'*24,'fictional original user request',visual=True)
        self.proposal=RootProposal(self.intent,'visual',goal=self.intent.text)
        self.owner=True
        with delegation._db(self.app) as (db,_,__):epoch=db.execute('SELECT epoch FROM chat_epoch WHERE k=1').fetchone()[0]
        self.task=delegation.start_native_session(self.app,None,self.intent.text,source='text',expected_stamp=None,expected_chat_epoch=epoch,owner_current=lambda:self.owner,owner_confirm=lambda:self.owner)
        self.addCleanup(delegation.close_owned,self.app,self.task)
        self.record,self.withdrawn,self.gate=visual_progress.begin_linked(self.app,self.task)
        self.stop=threading.Event()
        read,write=os.pipe();self.addCleanup(os.close,write)
        class Peer:
            def fileno(self):return read
            def shutdown(self,*_):pass
            def close(self):os.close(read)
        peer=Peer()
        fixture=SimpleNamespace(root=root,ordinary=SimpleNamespace(secret='a'*64,_same_peer=lambda actual:actual is peer),model=SimpleNamespace(available=lambda:True),_root_id=_identity(root),_lock=threading.Lock())
        fixture._lock.acquire()
        def strict():return delegation.current(self.app,self.task) and not self.withdrawn()
        self.strict=strict
        # Exact production shape: actual physical owner gate is stricter
        # than the current original provider transport's local lifetime.
        strict.native_lifetime=lambda:self.withdrawn.native_lifetime_current(self.app,self.task)
        self.lease=FreefallProviderLease(fixture,self.app,self.task,(self.intent,self.proposal),self.stop,strict)
        self.lease.path.touch(mode=0o600);self.lease.grant.touch(mode=0o600)
        self.lease.socket_id=_identity(self.lease.path);self.lease.grant_id=_identity(self.lease.grant)
        self.lease.peer=peer;self.lease.address='fictional loopback fixture'
        self.addCleanup(self.lease.close)
        self.assertTrue(self.lease.current())
        self.watcher=threading.Thread(target=self.lease._watch_current,daemon=True);self.watcher.start()
        self.addCleanup(lambda:self.watcher.join(1))
        self.addCleanup(self.stop.set)
    def writer(self):
        db=sqlite3.connect(self.app.path.as_uri()+'?mode=rw',uri=True,timeout=0)
        db.execute('BEGIN EXCLUSIVE');return db
    def test_real_kernel_contention_does_not_destroy_current_original_transport(self):
        db=self.writer()
        try:
            self.assertFalse(self.strict())
            with self.gate() as admitted:self.assertFalse(admitted) # no physical input while busy
            self.assertTrue(self.lease.current())
            # At least two actual watcher polls while real DB is exclusive.
            self.assertFalse(self.lease._retired.wait(.15))
        finally:db.rollback();db.close()
        self.assertTrue(self.strict());self.assertTrue(self.lease.current())
        self.assertFalse(self.stop.is_set())
        with delegation._db(self.app) as (d,_,__):
            self.assertEqual(d.execute('SELECT count(*) FROM visual_input_receipt').fetchone(),(0,))
    def test_real_stop_beats_memory_lock(self):
        db=self.writer()
        try:
            self.stop.set();self.assertFalse(self.lease.current())
            self.assertTrue(self.lease._retired.wait(1))
        finally:db.rollback();db.close()
    def test_old_numbered_stop_latches_exact_native_owner(self):
        with delegation._db(self.app) as (db,_,__):serial=db.execute('SELECT serial FROM visual_checkpoint').fetchone()[0]
        self.assertFalse(visual_progress.request_stop(self.app,serial+1))
        self.assertTrue(self.lease.current())
        self.assertTrue(visual_progress.request_stop(self.app,serial))
        self.assertFalse(self.lease.current())
        self.assertTrue(self.lease._retired.wait(1))
    def test_real_owner_loss_beats_memory_lock(self):
        db=self.writer()
        try:
            self.owner=False;self.assertFalse(self.lease.current())
            self.assertTrue(self.lease._retired.wait(1))
        finally:db.rollback();db.close()
