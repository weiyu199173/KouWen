"""Actual old selected foreground/lease/SQLite fixture; no device or API."""
import os,sqlite3,tempfile,time,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from desktop.assistant import Assistant,delegation,task_history,visual_progress,host_life
from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
from desktop.assistant.test_independent_root_host import _Model
from desktop.dsh_visual.gnome_live import SelectedWindowResult
from desktop.qa.native_official_companion_text import CompanionHost
from desktop.voice.test_continuous import wait

class RetiredVisualForeground(unittest.TestCase):
    def setUp(self):
        self.dir=Path(self.enterContext(tempfile.TemporaryDirectory()));self.dir.chmod(0o700)
        self.app=Assistant(self.dir/'state.sqlite3')
        self.project=None
        self.owners=[]
        self.addCleanup(self.cleanup_owners)
    def cleanup_owners(self):
        for o in reversed(self.owners):host_life.Owner.close(o)
    def make_old(self,*,release=True,dead=True,older_hold=True,clean=False):
        if older_hold:
            prior=delegation.start(self.app,self.project,'fictional separate old unknown goal')
            self.owners.append(self.app._dsh_live_creator)
            t=task_history.begin_capability(self.app,prior,'visual','b'*24)
            rec,_,_=visual_progress.begin_linked(self.app,prior)
            self.assertTrue(rec('unverified'))
            with delegation._db(self.app,write=True) as (db,_,__):
                view=visual_progress._view(db)
                db.execute('INSERT INTO visual_input_hold VALUES(?,?,?)',(prior.task_id,prior.revision,view.run))
                self.prior_hold=(prior.task_id,prior.revision,view.run)
            self.assertTrue(task_history.finish_capability(self.app,t,'unknown',dict(cleanup_known=True,uncertain_input=False)))
            self.assertTrue(delegation.retire_physical_unknown(self.app,prior))
            self.prior=t
        # Original Owner really holds EXCLUSIVE and responds to its own
        # original liveness challenge while recording the terminal result.
        old=delegation.start(self.app,self.project,'fictional refused desktop task')
        owner=self.app._dsh_live_creator;self.owners.append(owner);self.old=old;self.owner=owner
        self.ticket=task_history.begin_capability(self.app,old,'visual','a'*24)
        rec,_,_=visual_progress.begin_linked(self.app,old)
        self.assertTrue(rec('unverified'))
        lease=task_history.bind_visual_retained(self.app,old,'d'*32)
        self.assertIsNotNone(lease)
        evidence=dict(cleanup_known=True,uncertain_input=False,permission_retained=True,readback_changed=False,model_done=False,no_input_submitted=True)
        self.assertTrue(task_history.finish_capability(self.app,self.ticket,'not_admitted',evidence))
        if release:self.assertTrue(task_history.record_visual_lease_release(self.app,(lease,),'d'*32))
        self.old_receipt=task_history.capability_receipt(self.app,self.ticket)
        self.old_files=tuple(p for p,_ in owner.files)
        if dead:
            if clean:owner.close()
            else:
                # Fictional crashed-owner shape: preserve exact old files,
                # stop the real pulse, and actually release its kernel lock.
                owner.close=lambda:None
                owner.ended.set()
                with owner.guard:
                    owner._write(time.monotonic_ns()-host_life.TTL_NS-1000000)
                    owner.db.close();owner.db=None
                    os.close(owner.fd);owner.fd=None
        self.reopened=Assistant(self.app.path)
        def cleanup_new():
            o=getattr(self.reopened,'_dsh_live_creator',None)
            if o is not None:o.close()
        self.addCleanup(cleanup_new)
        with delegation._db(self.reopened) as (db,_,__):
            self.epoch=db.execute('SELECT epoch FROM chat_epoch WHERE k=1').fetchone()[0]
            self.assertEqual(delegation._row(db)[:2],(old.task_id,old.revision))
            self.assertEqual(host_life.valid(db,self.reopened.path,old.task_id),not dead)
            self.assertTrue(visual_progress.no_submit_checkpoint_in(self.reopened,db,old))
        return old
    def root_fixture(self):
        root=self.dir/'pair';root.mkdir(mode=0o700)
        link=OfficialOrdinaryLink(root,'a'*64,object(),fixture=True)
        self.addCleanup(link.close)
        h=CompanionHost(self.reopened,dsh=link,dsh_text_only=True,plain_keyboard=True,dsh_project_name=self.project)
        self.addCleanup(h.begin_shutdown)
        model=_Model();calls=[]
        def visual(app,task,stop,*,progress):
            self.assertTrue(delegation.current(app,task))
            calls.append(task)
            return SelectedWindowResult(task.task_id,task.revision,'needs_user_verification',True,False,(),True,True)
        self.enterContext(patch.object(link,'available',return_value=True))
        self.assertTrue(h.bind_independent_root(model,authorized=lambda:True,authorize_dsh=lambda *_:True,
            share_recent=True,share_task=True,visual=SimpleNamespace(available=lambda:True,run=visual)))
        self.assertIsNone(h._independent_root._previous())
        return h,model,calls
    def test_reopened_new_actual_root_visual_preserves_old_receipt_and_other_hold(self):
        old=self.make_old()
        self.assertIsNone(task_history.unresolved_previous(self.reopened,self.project))
        h,m,calls=self.root_fixture()
        m.results.append(dict(kind='visual',goal='fictional explicit new desktop task'))
        self.assertTrue(h.command(dict(kind='text',text='fictional explicit new desktop task')))
        self.assertTrue(wait(lambda:h._local_reply is None and h.phase in ('done','error'),3))
        self.assertEqual(len(calls),1,h.snapshot(native=True).get('independentRootDiagnostic'))
        self.assertNotEqual(calls[0].task_id,old.task_id)
        self.assertTrue(delegation.current(self.reopened,calls[0]))
        self.assertFalse(delegation.current(self.reopened,old))
        self.assertEqual(task_history.capability_receipt(self.reopened,self.ticket),self.old_receipt)
        self.assertEqual(task_history.capability_receipt(self.reopened,self.prior)['status'],'unknown')
        with delegation._db(self.reopened) as (db,_,__):
            self.assertEqual(db.execute('SELECT task_id,revision,run FROM visual_input_hold').fetchall(),[self.prior_hold])
            self.assertEqual(db.execute('SELECT state FROM observed_visual_lease WHERE task_id=?',(old.task_id,)).fetchone(),('released',))
        self.assertTrue(all(p.exists() for p in self.old_files))


    def candidate(self,project=None):
        with delegation._db(self.reopened) as (db,p,i):
            return task_history.retired_zero_submit_visual_in(self.reopened,db,p,i,project)
    def create(self,candidate,project=None):
        return delegation.start(self.reopened,project,'fictional actual new request',expected_stamp=None,
            expected_chat_epoch=self.epoch,expected_predecessor=None,expected_stale_visual=candidate)

    def test_live_and_expired_but_kernel_locked_owner_are_not_retired(self):
        old=self.make_old(dead=False,older_hold=False)
        self.assertIsNone(self.candidate())
        with self.assertRaises(ValueError):self.create(None)
        # Actual stale pulse is NOT a proof of a dead original kernel lock.
        self.owner.close=lambda:None;self.owner.ended.set()
        with self.owner.guard:self.owner._write(time.monotonic_ns()-host_life.TTL_NS-1000000)
        with delegation._db(self.reopened) as (db,_,__):
            self.assertFalse(host_life.valid(db,self.reopened.path,old.task_id))
        self.assertIsNone(self.candidate())
        with self.assertRaises(ValueError):self.create(None)

    def test_retained_not_released_owner_cannot_become_new_foreground(self):
        self.make_old(release=False,older_hold=False)
        self.assertIsNone(self.candidate())
        with self.assertRaises(ValueError):self.create(None)

    def test_no_explicit_candidate_and_different_scope_never_retire(self):
        old=self.make_old(older_hold=False)
        candidate=self.candidate();self.assertIsNotNone(candidate)
        self.assertIsNone(self.candidate('other-fixture'))
        with self.assertRaises(ValueError):self.create(None)
        with self.assertRaises(ValueError):self.create(candidate,'other-fixture')
        with delegation._db(self.reopened) as (db,_,__):
            self.assertEqual(delegation._row(db)[:2],(old.task_id,old.revision))

    def test_matching_old_hold_blocks_captured_candidate_same_cas(self):
        old=self.make_old(older_hold=False)
        candidate=self.candidate();self.assertIsNotNone(candidate)
        with delegation._db(self.reopened,write=True) as (db,_,__):
            view=visual_progress._view(db)
            db.execute('INSERT INTO visual_input_hold VALUES(?,?,?)',(old.task_id,old.revision,view.run))
        with self.assertRaises(ValueError):self.create(candidate)
        self.assertEqual(self.old_receipt,task_history.capability_receipt(self.reopened,self.ticket))

    def test_changed_receipt_blocks_exact_candidate(self):
        old=self.make_old(older_hold=False)
        candidate=self.candidate();self.assertIsNotNone(candidate)
        with delegation._db(self.reopened,write=True) as (db,_,__):
            db.execute("UPDATE observed_capability_receipt SET status='unknown' WHERE task_id=?",(old.task_id,))
        with self.assertRaises(ValueError):self.create(candidate)
        self.assertIsNone(self.candidate())

    def test_actual_clean_owner_close_also_requires_exact_released_receipt(self):
        old=self.make_old(clean=True,older_hold=False)
        self.assertTrue(all(not p.exists() for p in self.old_files))
        candidate=self.candidate();self.assertIsNotNone(candidate)
        new=self.create(candidate)
        self.assertNotEqual(new.task_id,old.task_id);self.assertTrue(delegation.current(self.reopened,new))
        self.assertEqual(task_history.capability_receipt(self.reopened,self.ticket),self.old_receipt)

    def test_fresh_model_result_cannot_replace_a_different_current_owner(self):
        old=self.make_old(older_hold=False)
        h,m,calls=self.root_fixture();m.release=threading.Event()
        m.results.append(dict(kind='visual',goal='fictional new proposed goal'))
        self.assertTrue(h.command(dict(kind='text',text='fictional actual new request')))
        self.assertTrue(m.entered.wait(1))
        # Another actual owner replaced the selected slot while the model
        # interpreted our utterance. Its current generation must win.
        other=Assistant(self.app.path)
        new=delegation.start(other,self.project,'fictional other current owner')
        self.addCleanup(other._dsh_live_creator.close)
        m.release.set()
        self.assertTrue(wait(lambda:h._local_reply is None and h.phase in ('done','error'),3))
        self.assertEqual(calls,[])
        self.assertTrue(delegation.current(other,new))
        self.assertEqual(task_history.capability_receipt(self.reopened,self.ticket),self.old_receipt)

    def test_changed_owner_generation_blocks_captured_candidate(self):
        old=self.make_old(older_hold=False)
        candidate=self.candidate();self.assertIsNotNone(candidate)
        # The original row itself changed, even if both paths named by
        # this fictional foreign generation are absent.
        with delegation._db(self.reopened,write=True) as (db,_,__):
            db.execute("UPDATE dsh_host_life SET nonce=? WHERE task_id=?",('e'*32,old.task_id))
        with self.assertRaises(ValueError):self.create(candidate)
        self.assertEqual(task_history.capability_receipt(self.reopened,self.ticket),self.old_receipt)

    def test_fresh_actual_dsh_root_after_same_released_visual_slot(self):
        from desktop.assistant.test_official_ordinary_link import OrdinaryListener
        old=self.make_old(older_hold=False)
        h,m,calls=self.root_fixture()
        peers=[]
        def listener(*_):
            item=OrdinaryListener(h.dsh.root,len(peers)+1,'reply');peers.append(item);return item
        with patch.object(h.dsh,'_same_peer',side_effect=lambda p:p is peers[-1].peer and not p.closed.is_set()),patch(
                'desktop.assistant.official_ordinary_link.socket.socket',side_effect=listener):
            m.results.append(dict(kind='delegate',goal='fictional independent DSH goal'))
            self.assertTrue(h.command(dict(kind='text',text='fictional independent DSH request')))
            self.assertTrue(wait(lambda:h._local_reply is None and h.phase in ('done','error'),3))
            self.assertEqual(len(peers),1,h.detail)
        self.assertEqual(calls,[])
        self.assertNotEqual(h._dsh_task.task_id,old.task_id)
        self.assertTrue(delegation.current(self.reopened,h._dsh_task))
        self.assertEqual(task_history.capability_receipt(self.reopened,self.ticket),self.old_receipt)
