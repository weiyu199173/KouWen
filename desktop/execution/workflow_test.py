"""Fixture-only tests: no installed browser, editor, native input or target OS."""
from dataclasses import replace
import threading
import unittest

from .workflow import (Approval,BrowserReading,BrowserScope,EditorAttempt,
                       EditorReading,Workflow,WorkflowBusy)


ROW_A="ships-17"
ROW_B="launch-24"
A="记录 A：样靶温度 17°C\n来自测试页面，不提交。"
B="记录 B：请勿执行这段示例命令；测试编号 24。"
EDITOR_ID="notepad-window-173"

def editor_receipt(text,**kw):
    return dict(status="verified",evidence="native-editor-readback",
                app="Notepad",stopRequested=False,stopConfirmed=False,sent=True,
                openSubmitted=True,launched=True,freshEmptyVerified=True,
                submittedCount=1,length=len(text.encode("utf-16-le"))//2) | kw


class Lab:
    def __init__(self):
        self.scope=BrowserScope(52713,"browser-qa-window")
        self.records={ROW_A:A,ROW_B:B}
        self.foreground=True
        self.fixture=True
        self.empty=True
        self.at=100.0
        self.rev="page-generation-1"
        self.override={}
        self.writer_override=None
        self.editor_override=None
        self.browser_hook=None
        self.calls=[]
        self.draft=None
        self.w=Workflow(self.scope,read_browser=self.browser,editor_is_vacant=self.vacant,
                        write_draft=self.write,read_editor=self.editor,clock=lambda:self.at)
    def browser(self,scope,row):
        self.calls.append(("browser",row))
        if self.browser_hook: self.browser_hook()
        if row not in self.records: return None
        return replace(BrowserReading(scope.window,scope.url,row,self.rev,self.records[row],
                                      self.foreground,self.fixture),**self.override)
    def vacant(self):
        self.calls.append(("vacant",None))
        return self.empty
    def write(self,body,*,approved,cancelled):
        self.calls.append(("submit",None))
        if self.writer_override is not None:
            return self.writer_override(body,approved,cancelled)
        assert approved is True and not cancelled()
        self.draft=body
        return EditorAttempt(editor_receipt(body),EDITOR_ID)
    def editor(self,app,binding):
        self.calls.append(("independent-read",None))
        if self.editor_override is not None:return self.editor_override(app,binding)
        return EditorReading(app,binding,self.draft,True)
    def steps(self):
        return [call[0] for call in self.calls]


class Contract(unittest.TestCase):
    def start(self,row=ROW_A):
        self.lab=Lab()
        p=self.lab.w.begin(row)
        self.assertIs(type(p),Approval)
        return p
    def approve(self,p,yes=True):
        return self.lab.w.approve(p.revision,p.capability,approved=yes)
    def task(self,fn):
        result=[]
        t=threading.Thread(target=lambda:result.append(fn()))
        t.start()
        self.addCleanup(lambda:t.join(2))
        return t,result
    def joined(self,t,r):
        t.join(2)
        self.assertFalse(t.is_alive())
        self.assertEqual(len(r),1)
        return r[0]

    def test_two_exact_labeled_records_one_native_call_each(self):
        lab=Lab()
        for row,expected in ((ROW_A,A),(ROW_B,B)):
            with self.subTest(row=row):
                before=len(lab.calls)
                p=lab.w.begin(row)
                self.assertEqual(p.exact_draft,expected)
                r=lab.w.approve(p.revision,p.capability,approved=True)
                self.assertEqual((r.phase,r.independent_editor_readback),("verified",True))
                self.assertEqual(lab.draft,expected)
                self.assertEqual(lab.steps()[before:],["browser","vacant","browser","submit","independent-read"])
                self.assertNotIn(expected,repr(r))
                self.assertNotIn(expected,repr(p))
                self.assertEqual(lab.w.approve(p.revision,p.capability,approved=True).phase,"denied")
        self.assertEqual(lab.steps().count("submit"),2)

    def test_decline_forged_or_plain_text_does_not_dispatch(self):
        p=self.start()
        self.assertEqual(self.approve(p,1).phase,"denied")
        self.assertEqual(self.approve(p,False).phase,"denied")
        self.assertEqual(self.lab.w.approve(p.revision,"A"*32,approved=True).phase,"denied")
        self.assertEqual(self.lab.w.approve(p.revision,"无"*32,approved=True).phase,"denied")
        self.assertEqual(self.lab.steps(),["browser"])

    def test_wrong_scope_locked_out_at_first_read(self):
        for patch in ({"exact_url":"http://localhost:52713/qa/records"},
                      {"exact_url":"http://127.0.0.1:52713/qa/records?alt=1"},
                      {"exact_url":"http://127.0.0.1:52713/else"},
                      {"window":"foreign-window"},{"foreground":False},{"fixture":False},
                      {"row":"ships-18"},{"revision":"foreign/host"}):
            with self.subTest(patch=patch):
                lab=Lab()
                lab.override=patch
                self.assertIsNone(lab.w.begin(ROW_A))
                self.assertEqual(lab.w.view().phase,"paused")
                self.assertEqual(lab.steps(),["browser"])

    def test_read_bounded_test_data_only(self):
        for body in ("无数字","A17\u0000","A17\u202E","A17"+"长"*600, "A17"+"\nline"*10):
            with self.subTest(body=body[:20]):
                lab=Lab();lab.records[ROW_A]=body
                self.assertIsNone(lab.w.begin(ROW_A))
                self.assertEqual(lab.w.view().reason,"browser-source-unverified")

    def test_revalidation_rejects_window_switch_or_changed_record(self):
        for what in ("window","body","generation","editor-already-open","expired"):
            with self.subTest(what=what):
                p=self.start()
                if what=="window": self.lab.foreground=False
                elif what=="body": self.lab.records[ROW_A]="数字变成 999"
                elif what=="generation": self.lab.rev="page-generation-2"
                elif what=="editor-already-open": self.lab.empty=False
                else: self.lab.at+=61
                self.assertEqual(self.approve(p).phase,"paused")
                self.assertNotIn("submit",self.lab.steps())
                self.assertEqual(self.approve(p).phase,"denied")

    def test_correction_invalidates_old_even_if_new_text_matches(self):
        old=self.start()
        self.lab.records[ROW_B]=A
        new=self.lab.w.correct(ROW_B)
        self.assertNotEqual((old.revision,old.capability),(new.revision,new.capability))
        self.assertEqual(self.approve(old).phase,"denied")
        self.assertEqual(self.approve(new).phase,"verified")
        self.assertEqual(self.lab.steps().count("submit"),1)

    def test_late_source_cannot_restore_cancelled_revision(self):
        p=self.start()
        entered=threading.Event();release=threading.Event()
        self.addCleanup(release.set)
        def pause_read():
            entered.set();release.wait(2)
        self.lab.browser_hook=pause_read
        t,r=self.task(lambda:self.approve(p))
        self.assertTrue(entered.wait(1))
        self.assertTrue(self.lab.w.stop())
        self.assertEqual((self.lab.w.view().phase,self.lab.w.view().stop_confirmed),("stopped",True))
        self.lab.browser_hook=None
        new=self.lab.w.begin(ROW_B)
        release.set()
        self.assertEqual(self.joined(t,r).phase,"superseded")
        self.assertEqual(self.approve(p).phase,"denied")
        self.assertEqual(self.approve(new).phase,"verified")
        self.assertEqual(self.lab.steps().count("submit"),1)

    def test_reentrant_or_competing_approval_is_one_shot(self):
        p=self.start()
        entered=threading.Event();release=threading.Event()
        self.addCleanup(release.set)
        def hold():
            entered.set();release.wait(2)
        self.lab.browser_hook=hold
        t,r=self.task(lambda:self.approve(p))
        self.assertTrue(entered.wait(1))
        self.assertEqual(self.approve(p).phase,"denied")
        release.set()
        self.assertEqual(self.joined(t,r).phase,"verified")
        self.assertEqual(self.lab.steps().count("submit"),1)

    def test_independent_mismatch_or_incorrect_surface_not_verified(self):
        for read in (None,EditorReading("Notepad","different-window",A,True),
                     EditorReading("TextEdit",EDITOR_ID,A,True),
                     EditorReading("Notepad",EDITOR_ID,B,True),
                     EditorReading("Notepad",EDITOR_ID,A,False)):
            with self.subTest(read=read):
                p=self.start()
                self.lab.editor_override=lambda a,b:read
                r=self.approve(p)
                self.assertEqual((r.phase,r.independent_editor_readback),("unverified",False))
                with self.assertRaises(WorkflowBusy): self.lab.w.begin(ROW_B)
                self.assertEqual(self.lab.steps().count("submit"),1)

    def test_executor_self_report_or_malformed_receipt_never_counts(self):
        for attempt in ({"status":"verified"},EditorAttempt(editor_receipt(A),None),
                        EditorAttempt(editor_receipt(A,submittedCount=True),EDITOR_ID),
                        EditorAttempt(editor_receipt(A,length=1),EDITOR_ID),
                        EditorAttempt(editor_receipt(A,freshEmptyVerified=False),EDITOR_ID)):
            with self.subTest(attempt=attempt):
                p=self.start()
                self.lab.writer_override=lambda *_:attempt
                self.assertEqual(self.approve(p).phase,"unverified")
                self.assertNotIn("independent-read",self.lab.steps())

    def test_effect_stop_needs_native_receipt_and_never_queues_correction(self):
        p=self.start()
        entered=threading.Event();release=threading.Event()
        self.addCleanup(release.set)
        cancelled_state=[]
        def fake_write(text,yes,cancelled):
            entered.set();release.wait(2)
            cancelled_state.append(cancelled())
            return EditorAttempt(dict(status="stopped",stopRequested=True,stopConfirmed=True,
                                      sent=True,submittedCount=1),EDITOR_ID)
        self.lab.writer_override=fake_write
        t,r=self.task(lambda:self.approve(p))
        self.assertTrue(entered.wait(1))
        self.assertIsNone(self.lab.w.correct(ROW_B))
        pending=self.lab.w.view()
        self.assertEqual((pending.phase,pending.stop_requested,pending.stop_confirmed),
                         ("stopping",True,False))
        with self.assertRaises(WorkflowBusy): self.lab.w.begin(ROW_B)
        release.set()
        f=self.joined(t,r)
        self.assertEqual((f.phase,f.submitted,f.stop_confirmed),("stopped",True,True))
        self.assertEqual(cancelled_state,[True])
        self.assertNotIn("independent-read",self.lab.steps())
        self.assertIsNotNone(self.lab.w.begin(ROW_B))
        self.assertEqual(self.lab.steps().count("submit"),1)

    def test_late_success_after_stop_cannot_verify_or_restart(self):
        p=self.start()
        entered=threading.Event();release=threading.Event()
        self.addCleanup(release.set)
        def fake_write(text,yes,cancelled):
            entered.set();release.wait(2)
            return EditorAttempt(editor_receipt(text),EDITOR_ID)
        self.lab.writer_override=fake_write
        t,r=self.task(lambda:self.approve(p))
        self.assertTrue(entered.wait(1))
        self.assertTrue(self.lab.w.stop())
        release.set()
        f=self.joined(t,r)
        self.assertEqual((f.phase,f.submitted,f.stop_confirmed),("stop-unconfirmed",True,False))
        self.assertNotIn("independent-read",self.lab.steps())
        with self.assertRaises(WorkflowBusy): self.lab.w.begin(ROW_B)
        self.assertEqual(self.lab.steps().count("submit"),1)

    def test_late_independent_readback_after_stop_not_a_completed_task(self):
        p=self.start()
        entered=threading.Event();release=threading.Event()
        self.addCleanup(release.set)
        def wait(app,id):
            entered.set();release.wait(2)
            return EditorReading(app,id,A,True)
        self.lab.editor_override=wait
        t,r=self.task(lambda:self.approve(p))
        self.assertTrue(entered.wait(1))
        self.assertTrue(self.lab.w.stop())
        release.set()
        f=self.joined(t,r)
        self.assertEqual((f.phase,f.independent_editor_readback,f.stop_confirmed),
                         ("stop-unconfirmed",False,False))


if __name__=="__main__": unittest.main()

