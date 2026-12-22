"""Metadata-only TextEdit QA contracts with controlled fake platform objects."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

from ..execution.calculator import Unverified
from ..execution.native_textedit import _MISSING, _UNSUPPORTED
from ..execution.test_native_textedit import FakeAX
from . import macos_textedit_metadata as m


class Sandbox(FakeAX):
    def __init__(self):
        super().__init__()
        self.front=self.app
        self.console=True
        self.attrs=[]
        self.pids=[]
        self.roots=[]
        self.values["root","AXWindows"]=()
        self.values["root","AXFocusedWindow"]=_MISSING
        self.values["root","AXFocusedUIElement"]=_MISSING
        self.values["window","AXMinimized"]=False
        self.on_sleep=lambda:None
        self.on_batch=lambda:None

    def root(self,pid):
        self.roots.append(pid)
        return super().root(pid)

    def owner(self,n):
        self.pids.append(n)
        return super().owner(n)

    def attr(self,n,k):
        self.attrs.append((n,k))
        if k=="AXValue":
            raise AssertionError("QA cannot read any AXValue")
        return super().attr(n,k)

    def focused_empty(self,n):
        out=super().focused_empty(n)
        self.on_batch()
        return out

    def activate(self):
        raise AssertionError("QA cannot activate or launch an app")

    def press(self,n):
        raise AssertionError("QA cannot synthesize New")

    def write(self,n,t):
        raise AssertionError("QA cannot write anything")

    def settable(self,n):
        raise AssertionError("QA cannot consult AXValue even for writability")

    def sleep(self,seconds):
        super().sleep(seconds)
        self.on_sleep()

    def manual_new(self):
        self.values["root","AXWindows"]=("window",)
        self.values["root","AXFocusedWindow"]="window"
        self.values["root","AXFocusedUIElement"]="one"


class ReadOnlyTest(unittest.TestCase):
    def setUp(self):
        self.s=Sandbox()
        self.port=m._ReadOnlyAX(self.s,front=lambda:self.s.front,console=lambda:self.s.console)
        self.baselines=[]

    def baseline(self):
        self.baselines.append(True)
        self.s.manual_new()

    def refused(self, code, before=None):
        with self.assertRaises(m.ProbeRejected) as e:
            m.observe_manual_new(self.port,before or self.baseline)
        self.assertEqual(e.exception.code,code)
        self.assertEqual(self.s.value_reads,[])

    def test_exact_one_new_window_manual_only_and_no_document_content(self):
        self.s.front=object()
        self.s.on_sleep=lambda:setattr(self.s,"front",self.s.app)
        m.observe_manual_new(self.port,self.baseline)
        self.assertEqual(self.baselines,[True])
        self.assertEqual(self.s.roots,[42])
        self.assertEqual(self.s.empty_probes,["one"])
        self.assertNotIn("old",self.s.pids)
        self.assertNotIn("oldArea",self.s.pids)
        self.assertEqual(self.s.value_reads,[])
        self.assertIn(("window","AXMinimized"),self.s.attrs)
        self.assertFalse(any(k not in m._ALLOWED for _,k in self.s.attrs))
        for action in ("activate","press","write","settable","point","close"):
            self.assertFalse(hasattr(self.port,action))

    def test_privacy_baseline_refuses_preexisting_windows_without_any_subtree(self):
        self.s.values["root","AXWindows"]=("old",)
        self.refused("baseline-has-windows")
        self.assertEqual(self.s.attrs,[("root","AXWindows")])
        self.assertEqual(self.s.pids,["root"])
        self.assertEqual(self.baselines,[])
        self.assertEqual(self.s.empty_probes,[])

    def test_zero_window_baseline_requires_a_positive_empty_listing_and_no_focus(self):
        for sample in (_MISSING,_UNSUPPORTED,"",None):
            with self.subTest(sample=sample):
                self.setUp()
                self.s.values["root","AXWindows"]=sample
                self.refused("baseline-unverified")
                self.assertEqual(self.baselines,[])
        self.setUp()
        self.s.values["root","AXFocusedWindow"]="old"
        self.refused("baseline-unverified")
        self.assertEqual(self.baselines,[])
        self.assertEqual(self.s.pids,["root"])

    def test_no_ax_before_trust_or_without_a_frontmost_ordinary_app(self):
        self.s.permitted=False
        self.refused("accessibility-not-granted")
        self.assertEqual(self.s.roots+self.s.attrs,[])
        self.setUp()
        self.s.front=object()
        self.refused("foreground-unobserved")
        self.assertEqual(self.s.roots+self.s.attrs,[])
        self.assertGreaterEqual(self.s.tick,15)

    def test_no_new_and_two_new_windows_never_get_scoped_to_any_editor(self):
        self.refused("new-window-missing", lambda:None)
        self.assertEqual(self.s.pids,["root"])
        self.assertEqual(self.s.empty_probes,[])
        self.setUp()
        def two():
            self.s.manual_new()
            self.s.values["root","AXWindows"]=("window","other")
        self.refused("multiple-new-windows",two)
        self.assertEqual(self.s.pids,["root"])
        self.assertEqual(self.s.empty_probes,[])

    def test_focus_and_process_loss_after_baseline_deny_without_rebinding(self):
        for case in ("foreign-front","console-loss","same-pid-new-application","inactive"):
            with self.subTest(case=case):
                self.setUp()
                def lost():
                    self.s.manual_new()
                    if case=="foreign-front":
                        self.s.front=object()
                    elif case=="console-loss":
                        self.s.console=False
                    elif case=="same-pid-new-application":
                        self.s.front=self.s.app=object()
                    else:
                        self.s.active_app=False
                with self.assertRaises(Unverified):
                    m.observe_manual_new(self.port,lost)
                self.assertEqual(self.s.roots,[42])
                self.assertEqual(self.s.pids,["root"])
                self.assertEqual(self.s.empty_probes,[])

    def test_new_visible_focused_window_with_exact_one_retained_text_area_only(self):
        for change,exc in (
            ({("window","AXMinimized"):True},m.ProbeRejected),
            ({("window","AXMinimized"):_UNSUPPORTED},m.ProbeRejected),
            ({("root","AXFocusedWindow"):"old"},Unverified),
            ({("root","AXFocusedUIElement"):"oldArea"},Unverified),
            ({("window","AXRole"):"AXSheet"},Unverified),
            ({("window","AXModal"):True},Unverified),
            ({("one","AXNumberOfCharacters"):7},Unverified),
            ({("window","AXDocument"):"file:///private/path"},Unverified),
        ):
            with self.subTest(change=change):
                self.setUp()
                def candidate():
                    self.s.manual_new()
                    self.s.values.update(change)
                with self.assertRaises(exc):
                    m.observe_manual_new(self.port,candidate)
                self.assertEqual(self.s.value_reads,[])
                self.assertNotIn("oldArea",[n for n,_ in self.s.attrs])

    def test_window_replacement_during_candidate_scope_not_inspected(self):
        get=self.s.attr
        reads=[]
        def replace(node,key):
            response=get(node,key)
            if (node,key)==("root","AXWindows") and response==("window",):
                reads.append(True)
                if len(reads)==1:
                    self.s.values["root","AXWindows"]=("other",)
            return response
        self.s.attr=replace
        self.refused("new-window-unverified")
        self.assertNotIn("other",self.s.pids)
        self.assertFalse(any(n=="other" for n,_ in self.s.attrs))

    def test_foreground_lost_after_final_batch_is_not_positive_evidence(self):
        self.s.on_batch=lambda:setattr(self.s,"front",object())
        with self.assertRaises(Unverified):
            m.observe_manual_new(self.port,self.baseline)
        self.assertEqual(self.s.empty_probes,["one"])

    def test_after_metadata_reply_duplicate_windows_or_lost_in_app_focus_is_denied(self):
        for change in (
            {("root","AXWindows"):("window","first-time-other")},
            {("root","AXFocusedUIElement"):"oldArea"},
            {("root","AXFocusedWindow"):"old"},
        ):
            with self.subTest(change=change):
                self.setUp()
                self.s.on_batch=lambda:self.s.values.update(change)
                with self.assertRaises((m.ProbeRejected,Unverified)):
                    m.observe_manual_new(self.port,self.baseline)
                self.assertEqual(self.s.empty_probes,["one"])
                self.assertNotIn("first-time-other",self.s.pids)
                self.assertNotIn("oldArea",[n for n,_ in self.s.attrs])

    def test_no_accessor_can_query_axvalue_even_if_given_old_doc_handle(self):
        with self.assertRaises(m.ProbeRejected):
            self.port.attr("oldArea","AXValue")
        self.assertEqual(self.s.attrs,[])

    def test_cli_linux_is_unavailable_without_constructing_cocoa(self):
        out,err=io.StringIO(),io.StringIO()
        with patch.object(m.sys,"platform","linux"),patch.object(m,"Cocoa") as cocoa,redirect_stdout(out),redirect_stderr(err):
            self.assertEqual(m.main(["--confirm-isolated-read-only"]),3)
        cocoa.assert_not_called()
        self.assertEqual(json.loads(out.getvalue()),{"status":"platform-unavailable","effectAuthority":False,
                                                     "editorQualified":False})
        self.assertEqual(err.getvalue(),"")

    def test_cli_fixed_receipt_distinguishes_incomplete_and_positive_and_never_logs_raw(self):
        for error,code,exit_code in ((None,"metadata-observed",0),
                (Unverified("private-path/actual-file"),"new-window-unverified",3),
                (m.ProbeRejected("accessibility-not-granted"),"accessibility-not-granted",3)):
            with self.subTest(code=code):
                self.setUp()
                out,err=io.StringIO(),io.StringIO()
                observe=m.observe_manual_new
                def check(port,phase):
                    self.assertIs(port,self.port)
                    if error is not None:
                        raise error
                    observe(port,lambda:(phase(),self.baseline()))
                with patch.object(m,"_live_port",return_value=self.port),patch.object(m,"observe_manual_new",side_effect=check),redirect_stdout(out),redirect_stderr(err):
                    self.assertEqual(m.main(["--confirm-isolated-read-only"]),exit_code)
                parsed=[json.loads(line) for line in out.getvalue().splitlines()]
                self.assertEqual(parsed[-1]["status"],code)
                self.assertEqual(parsed[-1]["effectAuthority"],False)
                self.assertEqual(parsed[-1]["editorQualified"],False)
                self.assertNotIn("private-path",out.getvalue()+err.getvalue())

if __name__=="__main__":
    unittest.main()
