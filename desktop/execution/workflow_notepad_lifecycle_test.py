"""Guarded lifecycle tests, Linux fakes only. Does not launch/read actual apps."""
from dataclasses import replace
from types import SimpleNamespace
import threading
import unittest

from .workflow import EditorReading
from .workflow_guard import Loss,SourceCheckpoint,SourceHandoffGate,Stage
from .workflow_notepad import OwnedDraftAttestation
from .workflow_notepad_lifecycle import GuardedHiddenNotepad,_AttemptSlot,_NativeHidden


BODY="第一行：07\n第二行：12.50"
ROOT=43
EDIT=44


class Probe:
    def __init__(self):
        self.serial=1
        self.binding="owned-source"
        self.document=6
        self.foreground=8
        self.confirmed=True
        self.missing=False
        self.hook=None
    def proof(self):
        if self.hook:self.hook()
        self.serial+=1
        if self.missing:return None
        return SourceCheckpoint(self.binding,self.document,self.foreground,self.serial,self.confirmed)


class Win:
    """Only trusted backend fakes. Capture attempted writes and show requests."""
    def __init__(self):
        self.effects=[]
        self.win=True
        self.pids=set()
        self.path_=r"C:\Windows\System32\notepad.exe"
        self.child=SimpleNamespace(pid=73,poll=lambda:self.exit_status)
        self.exit_status=None
        self.root=ROOT
        self.edit=EDIT
        self.on_show=None
        self.on_start=None
        self.on_set=None
        self.shown=False
        self.changed=False
        self.body=""
        self.caption_="Untitled - Notepad"
        self.owned=True
        self.fail_start=False
        self.fail_set=False
        self.fail_show=False
        self.low_bound=0
    def classic_supported(self):return self.win
    def path(self):return self.path_
    def notepad_pids(self):return self.pids
    def launch(self,path):
        assert path==self.path_
        self.effects.append(("launch-no-args",None))
        if self.on_start:self.on_start()
        if self.fail_start:raise RuntimeError("possible native dispatch")
        self.pids={self.child.pid}
        return self.child
    def own_process(self,child,path):
        return self.owned and child is self.child and self.exit_status is None and path==self.path_
    def roots(self,pid):
        self.low_bound+=1
        if pid==self.child.pid and self.root:return [self.root]
        return []
    def edits(self,root,pid):
        if root==self.root and pid==self.child.pid and self.edit:return [self.edit]
        return []
    def visible(self,h):
        assert h in (ROOT,EDIT)
        return self.shown
    def caption(self,h):
        assert h==ROOT
        return self.caption_
    def hidden_usable_edit(self,h):
        return h==EDIT and not self.shown
    def empty_clean(self,h):
        assert h==EDIT
        return not self.body and not self.changed
    def set_text(self,h,text):
        assert h==EDIT and not self.shown and not self.changed and not self.body
        self.effects.append(("submit",h))
        self.body=text
        if self.on_set:self.on_set()
        if self.fail_set:raise RuntimeError("possibly applied")
        return True
    def reveal(self,h):
        assert h==ROOT
        self.effects.append(("show-no-activate",h))
        if self.on_show:self.on_show()
        if self.fail_show:raise RuntimeError("possibly posted")
        # An acknowledged queued ShowWindowAsync isn't a visible observation.
        return True


class Observer:
    def __init__(self,w):
        self.win=w
        self.issues=[]
        self.reads=[]
        self.revokes=0
        self.hook=None
        self.reply=None
        self.enabled=True
        self.emptiness=""
        self.before_empty=None
        self.preflights=[]
        self.lease=None
        self.token="editor-one-use"
    def issue(self,attestation,*,approved,cancelled):
        assert approved is True and not cancelled()
        assert type(attestation) is OwnedDraftAttestation and attestation.child is self.win.child
        assert (attestation.root,attestation.edit)==(ROOT,EDIT)
        assert attestation.draft==BODY and not self.win.shown
        self.issues.append(attestation)
        return self.token if self.enabled else None
    def prepare_empty(self,attestation,*,approved,cancelled,prewrite_allowed):
        assert approved is True and not self.win.body and not self.win.shown
        assert attestation.child is self.win.child and attestation.edit==EDIT
        assert self.win.effects==[("launch-no-args",None)]  # never after WM_SETTEXT
        if not prewrite_allowed() or cancelled():
            return None
        self.preflights.append((attestation.root,attestation.edit))
        if self.before_empty:
            self.before_empty()
        if (not prewrite_allowed() or cancelled() or type(self.emptiness) is not str
                or self.emptiness!=""):
            return None
        self.lease=self.issue(attestation,approved=approved,cancelled=cancelled)
        return self.lease
    def prepared(self,token):
        return self.enabled and type(token) is str and self.lease==token
    def read_editor(self,app,token):
        assert app=="Notepad" and self.prepared(token) and not self.win.shown
        self.lease=None
        self.reads.append(token)
        if self.hook:self.hook()
        return self.reply or EditorReading("Notepad",token,self.win.body,True)
    def revoke(self):
        self.lease=None
        self.revokes+=1


class Contract(unittest.TestCase):
    def make(self,win=None,slot=None,approved=True):
        self.win=win if win is not None else Win()
        self.probe=Probe()
        self.slot=slot if slot is not None else _AttemptSlot()
        self.reader=Observer(self.win)
        self.gate=SourceHandoffGate(self.probe.proof())
        self.f=GuardedHiddenNotepad.__new__(GuardedHiddenNotepad)
        self.f._setup(approved,self.gate,self.probe.proof,self.reader,BODY,_NativeHidden(self.win),self.slot)
        return self.f

    def through_ready(self):
        self.assertTrue(self.f.launch())
        self.assertTrue(self.f.bind_ready())

    def through_submit(self):
        self.through_ready()
        self.assertTrue(self.f.submit())

    def through_read(self):
        self.through_submit()
        self.assertTrue(self.f.independent_readback())

    def check_no_show(self):
        self.assertNotIn(("show-no-activate",ROOT),self.win.effects)

    def test_explicit_approval_required(self):
        with self.assertRaises(ValueError):self.make(approved=1)
        self.assertEqual(self.win.effects,[])

    def test_exact_go_sequence_no_implicit_show_and_request_not_visibility(self):
        self.make()
        self.through_read()
        self.assertEqual(self.win.body,"第一行：07\r\n第二行：12.50")
        self.assertEqual(self.reader.preflights,[(ROOT,EDIT)])
        self.assertEqual(len(self.reader.issues),1)
        self.assertEqual(self.reader.reads,[self.reader.token])
        self.assertEqual(self.f.state().gate.allowed,(Stage.LAUNCH,Stage.SUBMIT,Stage.READBACK))
        self.assertEqual(self.f.state().phase,"verified-hidden")
        self.assertTrue(self.f.state().gate.independent_readback_confirmed)
        self.assertFalse(self.f.reveal(requested=1))
        self.check_no_show()
        self.assertTrue(self.f.reveal(requested=True))
        self.assertTrue(self.f.state().reveal_request_acknowledged)
        self.assertEqual(self.f.state().window_observation,"unknown")
        self.assertEqual(self.f.inspect_owned(),"hidden")
        self.win.shown=True
        self.assertEqual(self.f.inspect_owned(),"visible")
        self.assertFalse(self.f.reveal(requested=True))
        self.f.cleanup()
        self.assertEqual(self.win.effects,[("launch-no-args",None),("submit",EDIT),("show-no-activate",ROOT)])
        self.assertTrue(self.f.state().attempt_slot_held)
        self.assertFalse(self.f.independent_readback())

    def test_denied_source_and_preexisting_process_no_launch_no_cleanup_effect(self):
        self.make()
        self.probe.confirmed=False
        self.assertFalse(self.f.launch())
        self.f.cleanup()
        self.assertEqual(self.win.effects,[])
        self.assertFalse(self.f.state().attempt_slot_held)
        self.make()
        self.win.pids={999}
        self.assertFalse(self.f.launch())
        self.f.cleanup()
        self.assertEqual(self.win.effects,[])
        self.assertFalse(self.f.state().attempt_slot_held)

    def test_readiness_is_single_without_waiting_retry(self):
        self.make()
        self.win.root=None
        self.assertTrue(self.f.launch())
        self.assertFalse(self.f.bind_ready())
        self.win.root=ROOT
        n=self.win.low_bound
        self.assertFalse(self.f.bind_ready())
        self.assertEqual(self.win.low_bound,n)
        self.assertFalse(self.f.submit())
        self.f.cleanup()
        self.assertEqual(self.win.effects,[("launch-no-args",None)])
        self.assertTrue(self.f.state().attempt_slot_held)

    def test_latched_stop_after_launch_never_reveals_or_prepares(self):
        self.make()
        self.win.on_start=self.f.request_stop
        self.assertFalse(self.f.launch())
        self.assertFalse(self.f.bind_ready())
        self.assertFalse(self.f.submit())
        self.f.cleanup()
        self.assertTrue(self.f.state().attempt_slot_held)
        self.assertEqual(self.f.state().gate.loss,Loss.STOP_REQUESTED)
        self.assertEqual(self.win.effects,[("launch-no-args",None)])

    def test_source_revalidation_after_expensive_probe_rejects_target_drift(self):
        self.make()
        self.through_ready()
        self.probe.hook=lambda:setattr(self.win,"changed",True)
        self.assertFalse(self.f.submit())
        self.assertEqual(self.win.effects,[("launch-no-args",None)])
        self.assertFalse(self.f.state().gate.submission_may_have_started)
        self.f.cleanup()
        self.check_no_show()

    def test_no_submit_without_an_independent_exact_empty_owned_provider(self):
        for problem in ("unsupported","provider-exception","whitespace","template","hidden-drift","outside-focus",
                        "wrong-document","changed-during-provider","focus-lost-during-provider",
                        "stop-during-provider","revoked-before-write"):
            with self.subTest(problem=problem):
                self.make()
                self.through_ready()
                if problem=="unsupported":
                    self.reader.enabled=False
                elif problem=="provider-exception":
                    self.reader.prepare_empty=lambda *_a,**_k:(_ for _ in ()).throw(OSError("unavailable"))
                elif problem=="whitespace":
                    self.reader.emptiness="\r\n"
                elif problem=="template":
                    self.reader.emptiness="existing template"
                elif problem=="hidden-drift":
                    self.reader.before_empty=lambda:setattr(self.win,"shown",True)
                elif problem=="outside-focus":
                    self.probe.confirmed=False
                elif problem=="wrong-document":
                    self.probe.document+=1
                elif problem=="changed-during-provider":
                    self.reader.before_empty=lambda:setattr(self.probe,"document",self.probe.document+1)
                elif problem=="focus-lost-during-provider":
                    self.reader.before_empty=lambda:setattr(self.probe,"confirmed",False)
                elif problem=="stop-during-provider":
                    self.reader.before_empty=self.f.request_stop
                elif problem=="revoked-before-write":
                    def expired(*_a):
                        self.reader.revoke()
                        return False
                    self.reader.prepared=expired
                self.assertFalse(self.f.submit())
                self.assertFalse(self.f.state().gate.submission_may_have_started)
                self.assertEqual(self.win.effects,[("launch-no-args",None)])
                self.assertEqual(self.win.body,"")
                self.assertFalse(self.f.independent_readback())
                self.assertFalse(self.f.reveal(requested=True))
                self.assertFalse(self.f.submit())
                self.assertEqual(self.reader.reads,[])
                if problem in ("outside-focus","wrong-document"):
                    self.assertEqual(self.reader.preflights,[])
                self.assertTrue(self.f.state().attempt_slot_held)
                self.f.cleanup()

    def test_prewrite_text_observation_cannot_use_an_expired_source_proof(self):
        self.make()
        clock=[10.0]
        def fresh():
            return replace(self.probe.proof(),expires_at=clock[0]+.45)
        self.gate=SourceHandoffGate(fresh(),approval_expires=50,clock=lambda:clock[0])
        self.f._setup(True,self.gate,fresh,self.reader,BODY,_NativeHidden(self.win),self.slot)
        self.through_ready()
        self.reader.before_empty=lambda:clock.__setitem__(0,10.45)
        self.assertFalse(self.f.submit())
        self.assertEqual(self.f.state().gate.loss,Loss.OBSERVATION_UNAVAILABLE)
        self.assertEqual(self.win.effects,[("launch-no-args",None)])
        self.assertFalse(self.f.state().gate.submission_may_have_started)
        self.assertEqual(self.reader.reads,[])
        self.check_no_show()
        self.f.cleanup()

    def test_no_second_binding_when_prewrite_lease_is_lost_after_submit(self):
        self.make()
        self.through_submit()
        self.reader.revoke()
        self.assertFalse(self.f.independent_readback())
        self.assertFalse(self.f.reveal(requested=True))
        self.assertEqual(len(self.reader.issues),1)
        self.assertEqual(self.reader.reads,[])
        self.assertEqual(self.win.effects,[("launch-no-args",None),("submit",EDIT)])

    def test_stop_in_submit_or_ambiguous_write_no_readback_show_retry(self):
        for failure in ("stop","unknown"):
            with self.subTest(failure=failure):
                self.make();self.through_ready()
                if failure=="stop":self.win.on_set=self.f.request_stop
                else:self.win.fail_set=True
                self.assertFalse(self.f.submit())
                self.assertTrue(self.f.state().gate.submission_may_have_started)
                self.assertFalse(self.f.submit())
                self.assertFalse(self.f.independent_readback())
                self.assertFalse(self.f.reveal(requested=True))
                self.f.cleanup()
                self.assertEqual(self.win.effects,[("launch-no-args",None),("submit",EDIT)])
                self.assertTrue(self.f.state().attempt_slot_held)

    def test_readback_mismatch_unsupported_or_lost_never_shows(self):
        for failure in ("text","identity","unavailable","source-during-read"):
            with self.subTest(failure=failure):
                self.make();self.through_submit()
                if failure=="text":
                    self.reader.reply=EditorReading("Notepad",self.reader.token,BODY+"x",True)
                elif failure=="identity":
                    self.reader.reply=EditorReading("Notepad","foreign",BODY,True)
                elif failure=="unavailable":
                    self.reader.enabled=False
                else:
                    self.reader.hook=lambda:self.f.latch_loss(Loss.SOURCE_LOST)
                self.assertFalse(self.f.independent_readback())
                self.assertFalse(self.f.state().gate.independent_readback_confirmed)
                self.assertFalse(self.f.reveal(requested=True))
                self.f.cleanup()
                self.check_no_show()

    def test_readback_does_not_inherit_reveal_authority_after_change_or_stop(self):
        for failure in ("new-document","unavailable","stop"):
            with self.subTest(failure=failure):
                self.make();self.through_read()
                if failure=="new-document":self.probe.document+=1
                elif failure=="unavailable":self.probe.missing=True
                else:self.f.request_stop()
                self.assertFalse(self.f.reveal(requested=True))
                self.f.cleanup()
                self.check_no_show()
                self.assertFalse(self.f.state().gate.reveal_may_have_started)

    def test_uncertain_show_attempt_never_retries_or_claims_visible(self):
        self.make();self.through_read()
        self.win.fail_show=True
        self.assertFalse(self.f.reveal(requested=True))
        self.assertTrue(self.f.state().gate.reveal_may_have_started)
        self.assertFalse(self.f.state().reveal_request_acknowledged)
        self.assertEqual(self.f.state().window_observation,"unknown")
        self.assertFalse(self.f.reveal(requested=True))
        self.f.cleanup()
        self.assertEqual(self.win.effects.count(("show-no-activate",ROOT)),1)

    def test_cleanup_never_shows_even_verified_hidden_and_blocks_other_session(self):
        first=self.make()
        self.through_read()
        first.cleanup()
        self.check_no_show()
        stable_slot=self.slot
        prior=self.win
        second=self.make(slot=stable_slot)
        self.assertFalse(second.launch())
        self.assertEqual(self.win.effects,[])
        self.assertTrue(first.state().attempt_slot_held)
        prior.exit_status=0
        prior.pids=set()
        self.assertEqual(first.inspect_owned(),"exited")
        self.assertFalse(first.state().attempt_slot_held)
        self.assertTrue(self.make(slot=stable_slot).launch())

    def test_unknown_launcher_failure_or_unverified_pid_exit_retains_slot(self):
        for lost in ("popen-raised","unverified-launcher-exit"):
            with self.subTest(lost=lost):
                first=self.make()
                self.win.fail_start=lost=="popen-raised"
                self.assertEqual(first.launch(),lost!="popen-raised")
                self.win.exit_status=0
                self.win.pids=set()
                first.cleanup()
                self.assertEqual(first.inspect_owned(),"unknown")
                self.assertTrue(first.state().attempt_slot_held)
                self.assertFalse(self.make(slot=self.slot).launch())
                self.assertEqual(self.win.effects,[])


if __name__=="__main__":unittest.main()

