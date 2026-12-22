"""Synthetic read-only qualification; no actual Windows, Qt or UIA."""
import sys
import threading
import unittest

from .workflow_guard import SourceCheckpoint,SourceHandoffGate,Stage
from .workflow_notepad_lifecycle import _AttemptSlot
from .workflow_notepad_lifecycle_test import EDIT,ROOT,Win
from .workflow_notepad_pristine_probe import PristineNotepadProbe,_PROBE_TAG,_project_native


class Observer:
    def __init__(self,win):
        self.win=win
        self.raw=""
        self.available=True
        self.hook=lambda:None
        self.reads=[]
        self.revokes=0
        self.token=None
    def prepare_empty(self,a,*,approved,cancelled,prewrite_allowed):
        assert approved is True and self.win.effects==[("launch-no-args",None)]
        assert a.child is self.win.child and (a.root,a.edit)==(ROOT,EDIT)
        assert a.draft==_PROBE_TAG and not self.win.shown and not self.win.body
        if not prewrite_allowed() or cancelled():
            return None
        self.reads.append((a.root,a.edit))
        self.hook()
        if self.available and type(self.raw) is str and self.raw=="" and prewrite_allowed() and not cancelled():
            self.token="one-hidden-probe"
        return self.token
    def prepared(self,token):return self.token is not None and token==self.token
    def revoke(self):
        self.revokes+=1
        self.token=None


class Contract(unittest.TestCase):
    def make(self,*,slot=None):
        self.win=Win()
        self.slot=slot if slot is not None else _AttemptSlot()
        self.clock=10.0
        self.serial=1
        self.doc=7
        self.fg=3
        self.focus=True
        self.eligible=True
        self.owner=threading.current_thread()
        self.reader=Observer(self.win)
        self.read_proof=lambda:None
        def fresh():
            assert self.owner is threading.current_thread()
            self.read_proof()
            self.serial+=1
            return SourceCheckpoint("owned-qa",self.doc,self.fg,self.serial,self.focus,self.clock+.4)
        self._fresh=fresh
        self.gate=SourceHandoffGate(fresh(),approval_expires=45,clock=lambda:self.clock)
        self.probe=PristineNotepadProbe.__new__(PristineNotepadProbe)
        self.probe._setup(self.gate,fresh,lambda:self.eligible,self.reader,_project_native(self.win),
                          self.slot,clock=lambda:self.clock)
        return self.probe

    def test_non_windows_default_has_no_native_entry_or_work(self):
        if sys.platform=="win32":self.skipTest("Linux negative")
        with self.assertRaisesRegex(RuntimeError,"Win10 QA only"):
            PristineNotepadProbe(gate=None,fresh_source=None,comtypes_module=None,uia_type_library=None)

    def test_disabled_unapproved_or_unsupported_provider_does_not_launch(self):
        for confirmation in (False,None,1,"yes"):
            with self.subTest(confirmation=confirmation):
                p=self.make()
                self.reader.raw="protected template copy"
                self.assertFalse(p.begin(confirmed=confirmation))
                self.assertEqual(p.observe_once(requested=True).outcome,"not-requested")
                self.assertEqual(self.win.effects,[])
                self.assertEqual(self.reader.reads,[])
                self.assertFalse(p.report().write_authority)
        p=self.make()
        self.eligible=False
        self.assertFalse(p.begin(confirmed=True))
        self.assertEqual(self.win.effects,[])
        self.assertFalse(p.report().attempt_slot_held)

    def test_exact_empty_observation_one_owned_target_no_mutators_and_one_attempt(self):
        p=self.make()
        for name in ("set_text","reveal","close","terminate","kill","_message"):
            self.assertFalse(hasattr(p._native._api,name),name)
        for name in ("submit","reveal","close","terminate","kill"):
            self.assertFalse(hasattr(p,name),name)
        self.assertTrue(p.begin(confirmed=True))
        self.assertEqual(p.observe_once(requested=1).outcome,"awaiting-explicit-observation")
        self.assertEqual(self.reader.reads,[])
        r=p.observe_once(requested=True)
        self.assertEqual(r.outcome,"pristine-empty-observed")
        self.assertTrue(r.attempt_slot_held)
        self.assertTrue(r.launch_may_have_started)
        self.assertFalse(r.write_authority)
        self.assertEqual(self.gate.state().allowed,(Stage.LAUNCH,))
        self.assertFalse(self.gate.state().submission_may_have_started)
        self.assertEqual(self.reader.reads,[(ROOT,EDIT)])
        self.assertIsNone(self.reader.token)
        self.assertEqual(self.reader.revokes,1)
        self.assertEqual(self.win.effects,[("launch-no-args",None)])
        self.assertEqual(p.observe_once(requested=True),r)
        self.assertFalse(p.begin(confirmed=True))
        self.assertFalse(self.gate.checkpoint(Stage.SUBMIT,self._fresh()))

    def test_nonempty_unknown_or_unsupported_provider_never_observed_as_empty(self):
        for raw,ready in ((None,True),("\r\n",True),(" ",True),("private template",True),("",False)):
            with self.subTest(raw=raw,available=ready):
                p=self.make()
                self.reader.raw=raw
                self.reader.available=ready
                self.assertTrue(p.begin(confirmed=True))
                r=p.observe_once(requested=True)
                self.assertEqual(r.outcome,"pristine-empty-unconfirmed")
                self.assertNotIn("private template",repr(r))
                self.assertTrue(r.attempt_slot_held)
                self.assertFalse(r.write_authority)
                self.assertEqual(self.win.effects,[("launch-no-args",None)])
                self.assertEqual(self.gate.state().allowed,(Stage.LAUNCH,))

    def test_foreign_existing_classic_editor_never_launched_or_read(self):
        p=self.make()
        self.win.pids={888}
        self.assertFalse(p.begin(confirmed=True))
        self.assertEqual(self.win.effects,[])
        self.assertEqual(self.win.low_bound,0)
        self.assertEqual(self.reader.reads,[])
        self.assertFalse(p.report().attempt_slot_held)

    def test_source_and_identity_rechecked_during_and_after_empty_read(self):
        for kind in ("foreground","document","changed-editor","visible","source-repeat","stop",
                     "deactivated-console","expired"):
            with self.subTest(kind=kind):
                p=self.make()
                self.assertTrue(p.begin(confirmed=True))
                if kind=="foreground":hook=lambda:setattr(self,"focus",False)
                elif kind=="document":hook=lambda:setattr(self,"doc",8)
                elif kind=="changed-editor":hook=lambda:setattr(self.win,"edit",888)
                elif kind=="visible":hook=lambda:setattr(self.win,"shown",True)
                elif kind=="source-repeat":hook=lambda:setattr(self,"read_proof",lambda:setattr(self,"serial",self.serial-1))
                elif kind=="stop":hook=p.stop
                elif kind=="deactivated-console":hook=lambda:setattr(self,"eligible",False)
                else:hook=lambda:setattr(self,"clock",10.4)
                self.reader.hook=hook
                r=p.observe_once(requested=True)
                self.assertEqual(r.outcome,"pristine-empty-unconfirmed")
                self.assertEqual(self.win.effects,[("launch-no-args",None)])
                self.assertTrue(r.attempt_slot_held)
                self.assertFalse(r.write_authority)

    def test_wrong_source_or_closed_input_before_observation_never_reads(self):
        for change in ("doc","console"):
            p=self.make()
            self.assertTrue(p.begin(confirmed=True))
            if change=="doc":self.doc=111
            else:self.eligible=False
            self.assertEqual(p.observe_once(requested=True).outcome,"pristine-empty-unconfirmed")
            self.assertEqual(self.reader.reads,[])
            self.assertEqual(self.win.effects,[("launch-no-args",None)])

    def test_ambiguous_start_retains_slot_but_known_bound_process_exit_releases(self):
        p=self.make()
        self.win.fail_start=True
        self.assertFalse(p.begin(confirmed=True))
        self.assertTrue(p.report().launch_may_have_started)
        self.assertTrue(p.report().attempt_slot_held)
        self.win.exit_status=0  # expected process generation was never proved
        self.assertFalse(p.reconcile_owned_exit())
        held=self.slot
        next_p=self.make(slot=held)
        self.assertFalse(next_p.begin(confirmed=True))
        self.assertTrue(p.report().attempt_slot_held)
        self.assertEqual(self.win.effects,[])
        p=self.make()
        self.assertTrue(p.begin(confirmed=True))
        self.assertEqual(p.observe_once(requested=True).outcome,"pristine-empty-observed")
        self.assertFalse(p.reconcile_owned_exit())
        self.win.exit_status=0
        self.win.pids=set()
        self.assertTrue(p.reconcile_owned_exit())
        self.assertEqual(self.win.effects,[("launch-no-args",None)])
        self.assertFalse(p.report().attempt_slot_held)


if __name__=="__main__":
    unittest.main()
