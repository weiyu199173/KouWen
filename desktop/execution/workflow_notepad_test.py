"""Synthetic provenance and UIA fakes; no real Windows, writer, or hidden app."""
from contextlib import contextmanager
from dataclasses import replace
import threading
from types import ModuleType,SimpleNamespace
import sys
import unittest
from unittest.mock import patch

from .workflow_notepad import (HiddenNotepadObserver,OwnedDraftAttestation,
                               _Binding,_WindowsReadOnly,_TEXT_CAP,_preloaded_uia)


class Child: pass


class TestTimer:
    def __init__(self,interval,fn,args=()):
        self.interval,self.fn,self.args,self.cancelled=interval,fn,args,False
    def start(self):pass
    def cancel(self):self.cancelled=True
    def fire(self):self.fn(*self.args)


class Probe:
    def __init__(self):
        self.calls=[]
        self.binding=_Binding(990,100,200,301,302,400,"Untitled - Notepad",(42,302))
        self.raw="第一行：007\r\n第二行：12.50"
        self.block=None
        self.refuse=False
        self.prewrite_exists=True
    def bind_empty(self,d,*,allowed):
        if not allowed():return None
        self.calls.append(("sample-before-write",d.root,d.edit))
        return replace(self.binding,prewrite_empty=True) if self.prewrite_exists and allowed() else None
    def bind(self,d,*,allowed):
        if not allowed():return None
        self.calls.append(("bind",d.root,d.edit))
        if self.refuse:return None
        return self.binding
    def read_bound_text(self,b,*,allowed):
        if not allowed():return None
        self.calls.append(("sample",b.root,b.edit))
        if self.block:self.block()
        return self.raw if allowed() else None
    def drop(self,b):
        self.calls.append(("drop-process-handle",b.handle))


class LeaseTests(unittest.TestCase):
    def setUp(self):
        self.probe=Probe()
        self.t=1.0
        self.obs=HiddenNotepadObserver.__new__(HiddenNotepadObserver)
        self.obs._initialize(self.probe,clock=lambda:self.t,timer=TestTimer)
        self.a=OwnedDraftAttestation(Child(),301,302,"Untitled - Notepad","第一行：007\n第二行：12.50")
    def ticket(self,**kw):return self.obs.issue(self.a,approved=True,**kw)
    def test_no_windows_host_is_not_supported_by_public_constructor(self):
        if sys.platform=="win32":self.skipTest("negative is non-Windows-only")
        with self.assertRaises(RuntimeError):HiddenNotepadObserver()
    def test_unapproved_untyped_reused_hwnd_and_unknown_caption_never_bind(self):
        self.assertIsNone(self.obs.issue(self.a,approved=1))
        self.assertIsNone(self.obs.issue({"pid":123,"root":301,"edit":302},approved=True))
        for a in (OwnedDraftAttestation(Child(),301,301,self.a.initial_caption,self.a.draft),
                  OwnedDraftAttestation(Child(),301,302,"Foreign.txt",self.a.draft),
                  OwnedDraftAttestation(Child(),True,302,self.a.initial_caption,self.a.draft)):
            self.assertIsNone(self.obs.issue(a,approved=True))
        self.assertEqual(self.probe.calls,[])
    def test_prewrite_ticket_pins_same_observer_for_single_post_write_read(self):
        tok=self.obs.prepare_empty(self.a,approved=True,cancelled=lambda:False,prewrite_allowed=lambda:True)
        self.assertTrue(self.obs.prepared(tok))
        self.assertIsNone(self.ticket())  # original identity may not be offered again
        self.assertEqual(self.obs.read_editor("Notepad",tok).body,self.a.draft)
        self.assertFalse(self.obs.prepared(tok))
        self.assertIsNone(self.obs.read_editor("Notepad",tok))
        self.assertEqual(self.probe.calls,[("sample-before-write",301,302),("sample",301,302),
                                           ("drop-process-handle",990)])

    def test_expired_prewrite_ticket_or_revoked_source_can_never_be_reused(self):
        for expired in (True,False):
            with self.subTest(expired=expired):
                self.setUp()
                tok=self.obs.prepare_empty(self.a,approved=True,cancelled=lambda:False,prewrite_allowed=lambda:True)
                self.assertTrue(self.obs.prepared(tok))
                if expired:self.t+=3
                else:self.obs.revoke()
                self.assertFalse(self.obs.prepared(tok))
                self.assertIsNone(self.obs.read_editor("Notepad",tok))
                self.assertIsNone(self.obs.prepare_empty(self.a,approved=True,
                    cancelled=lambda:False,prewrite_allowed=lambda:True))
                self.assertEqual(self.probe.calls,[("sample-before-write",301,302),("drop-process-handle",990)])

    def test_no_resource_bind_when_trusted_source_proof_is_missing(self):
        tok=self.obs.prepare_empty(self.a,approved=True,cancelled=lambda:False,prewrite_allowed=lambda:False)
        self.assertIsNone(tok)
        self.assertEqual(self.probe.calls,[])

    def test_exact_bound_independent_value_one_shot_no_reoffer(self):
        tok=self.ticket()
        self.assertRegex(tok,r"editor-[0-9a-f]{40}$")
        self.assertIsNone(self.ticket())
        r=self.obs.read_editor("Notepad",tok)
        self.assertEqual(r.body,self.a.draft)
        self.assertTrue(r.new_unsaved)
        self.assertEqual(r.bound_editor,tok)
        self.assertNotIn("007",repr(r))
        self.assertIsNone(self.obs.read_editor("Notepad",tok))
        self.assertIsNone(self.ticket())
        self.assertEqual(self.probe.calls,[("bind",301,302),("sample",301,302),("drop-process-handle",990)])
    def test_wrong_token_cannot_sample_and_wrong_app_consumes_correct_token(self):
        tok=self.ticket()
        self.assertIsNone(self.obs.read_editor("Notepad","editor-"+"0"*40))
        self.assertIsNone(self.obs.read_editor("Other",tok))
        self.assertIsNone(self.obs.read_editor("Notepad",tok))
        self.assertEqual(self.probe.calls,[("bind",301,302),("drop-process-handle",990)])
    def test_timeout_and_manual_revoke_release_exactly_once(self):
        tok=self.ticket()
        timer=self.obs._timer
        self.t+=3
        self.assertIsNone(self.obs.read_editor("Notepad",tok))
        timer.fire()
        self.obs.revoke()
        self.assertEqual(self.probe.calls,[("bind",301,302),("drop-process-handle",990)])
    def test_auto_expire_without_read(self):
        tok=self.ticket()
        self.obs._timer.fire()
        self.assertIsNone(self.obs.read_editor("Notepad",tok))
        self.assertEqual(self.probe.calls,[("bind",301,302),("drop-process-handle",990)])
    def test_no_text_or_normalization_fallback_when_actual_buffer_differs(self):
        for text in ("第一行：7\r\n第二行：12.50",self.a.draft+"\n","C:/some/title",None,
                     self.a.draft+"注"*1500):
            with self.subTest(seed=repr(text)[:50]):
                self.obs.revoke()
                self.a=OwnedDraftAttestation(Child(),301,302,self.a.initial_caption,self.a.draft)
                self.probe.raw=text
                tok=self.ticket()
                self.assertIsNone(self.obs.read_editor("Notepad",tok))
                self.assertIsNone(self.obs.read_editor("Notepad",tok))
        self.assertEqual(sum(x[0]=="sample" for x in self.probe.calls),5)
        self.assertEqual(sum(x[0]=="drop-process-handle" for x in self.probe.calls),5)
    def test_cancel_before_or_after_bind_does_not_read(self):
        stop=threading.Event()
        tok=self.ticket(cancelled=stop.is_set)
        stop.set()
        self.assertIsNone(self.obs.read_editor("Notepad",tok))
        self.assertEqual(self.probe.calls,[("bind",301,302),("drop-process-handle",990)])
    def test_cancellation_during_read_never_returns_late_plaintext(self):
        entered=threading.Event();release=threading.Event();done=[]
        def reading():entered.set();release.wait(2)
        self.probe.block=reading
        tok=self.ticket()
        t=threading.Thread(target=lambda:done.append(self.obs.read_editor("Notepad",tok)))
        t.start()
        try:
            self.assertTrue(entered.wait(1))
            self.obs.revoke()
            self.assertIsNone(self.obs.read_editor("Notepad",tok))
        finally:
            release.set()
            t.join(2)
        self.assertFalse(t.is_alive())
        self.assertEqual(done,[None])
        self.assertEqual(self.probe.calls,[("bind",301,302),("sample",301,302),("drop-process-handle",990)])


class WinMeta:
    """Records exact native metadata handles queried; no window search exists."""
    def __init__(self):
        self.pid={301:100,302:100,888:101}
        self.tid={301:400,302:400,888:900}
        self.parent={302:301}
        self.show={301:False,302:False}
        self.names={301:"Notepad",302:"Edit"}
        self.calls=[]
    def GetWindowThreadProcessId(self,h,ptr):
        self.calls.append(("owner",h))
        ptr._obj.value=self.pid.get(h,0)
        return self.tid.get(h,0)
    def IsWindow(self,h):self.calls.append(("window",h));return h in self.pid
    def GetAncestor(self,h,k):self.calls.append(("ancestor",h));return h
    def GetParent(self,h):self.calls.append(("parent",h));return self.parent.get(h)
    def IsWindowVisible(self,h):self.calls.append(("visible",h));return self.show.get(h,False)
    def IsWindowEnabled(self,h):self.calls.append(("enabled",h));return True
    def IsWindowUnicode(self,h):self.calls.append(("unicode",h));return True
    def GetClassNameW(self,h,b,l):self.calls.append(("class",h));b.value=self.names[h];return len(self.names[h])
    def GetWindowTextW(self,h,b,l):
        self.calls.append(("root-caption",h))
        b.value=getattr(self,"title","Untitled - Notepad")
        return len(b.value)
    def GetWindowLongW(self,h,k):self.calls.append(("style",h));return 0x50000004


class UiaElement:
    def __init__(self,actions,raw,after):
        self.CurrentNativeWindowHandle=302
        self.CurrentProcessId=100
        self.CurrentClassName="Edit"
        self.name=actions
        self.raw=raw
        self.after=after
        self.on_range=lambda:None
    def GetRuntimeId(self):return (42,302)
    def GetCurrentPattern(self,i):self.name.append(("pattern",i));return self
    def QueryInterface(self,i):self.name.append(("interface",i));return self
    @property
    def DocumentRange(self):
        self.on_range()
        return self
    def GetText(self,max_chars):
        self.name.append(("GetText",max_chars))
        self.after()
        return self.raw


class NativeGuardTests(unittest.TestCase):
    def setUp(self):
        self.backend=_WindowsReadOnly.__new__(_WindowsReadOnly)
        self.backend.u=WinMeta()
        self.generation=200
        self.backend._process=lambda handle,pid:self.generation
        self.b=_Binding(990,100,200,301,302,400,"Untitled - Notepad",(42,302))
        self.changes=lambda:None
        self.calls=[]
        self.ui=UiaElement(self.calls,"owned draft 07",lambda:self.changes())
        def from_handle(h):
            self.calls.append(("element",h))
            self.assertEqual(h,302)
            return self.ui
        @contextmanager
        def mta():
            yield SimpleNamespace(ElementFromHandle=from_handle),"TextOnly"
        self.backend._uia_client=mta
    def exact_attestation(self):
        self.backend._classic=lambda:True
        self.backend._duplicate=lambda child:990
        self.closed=[]
        self.backend.k=SimpleNamespace(CloseHandle=self.closed.append)
        child=Child()
        child.pid=100
        return OwnedDraftAttestation(child,301,302,"Untitled - Notepad","最终草稿 007")

    def test_empty_text_pattern_binds_then_rejects_subsequent_runtime_replacement(self):
        d=self.exact_attestation()
        self.ui.raw=""
        b=self.backend.bind_empty(d,allowed=lambda:True)
        self.assertIsNotNone(b)
        self.assertTrue(b.prewrite_empty)
        self.assertEqual(b.runtime,(42,302))
        self.assertEqual(self.calls,[("element",302),("pattern",10014),("interface","TextOnly"),
                                     ("GetText",_TEXT_CAP),("element",302)])
        self.backend.u.title="*Untitled - Notepad"
        self.ui.raw=d.draft
        self.assertEqual(self.backend.read_bound_text(b,allowed=lambda:True),d.draft)
        self.calls.clear()
        self.ui.GetRuntimeId=lambda:(42,999)
        self.assertIsNone(self.backend.read_bound_text(b,allowed=lambda:True))
        self.assertEqual(self.calls,[("element",302)])
        self.assertEqual({h for _,h in self.backend.u.calls},{301,302})
        self.backend.drop(b)
        self.assertEqual(self.closed,[990])

    def test_prewrite_provider_must_return_exact_empty_not_whitespace_or_unknown(self):
        for unexpected in (None," ","\r","\r\n","prefilled"):
            with self.subTest(form=repr(unexpected)):
                self.setUp()
                d=self.exact_attestation()
                self.ui.raw=unexpected
                self.assertIsNone(self.backend.bind_empty(d,allowed=lambda:True))
                self.assertEqual(self.closed,[990])
                self.assertIn(("GetText",_TEXT_CAP),self.calls)
        self.setUp()
        d=self.exact_attestation()
        self.ui.GetCurrentPattern=lambda _:None
        # COM may raise; public observer offers no ticket on provider failure.
        ob=HiddenNotepadObserver.__new__(HiddenNotepadObserver)
        ob._initialize(self.backend,clock=lambda:1.0,timer=TestTimer)
        self.assertIsNone(ob.prepare_empty(d,approved=True,cancelled=lambda:False,prewrite_allowed=lambda:True))
        self.assertEqual(self.closed,[990])

    def test_pristine_read_refuses_already_modified_title_or_visibility_loss(self):
        d=self.exact_attestation()
        self.backend.u.title="*Untitled - Notepad"
        self.assertIsNone(self.backend.bind_empty(d,allowed=lambda:True))
        self.assertEqual(self.calls,[])
        self.backend.u.title="Untitled - Notepad"
        self.ui.raw=""
        self.changes=lambda:self.backend.u.show.update({301:True})
        self.assertIsNone(self.backend.bind_empty(d,allowed=lambda:True))
        self.assertEqual(self.closed,[990,990])
        self.assertIn(("GetText",_TEXT_CAP),self.calls)

    def test_direct_exact_hidden_control_only(self):
        self.assertEqual(self.backend.read_bound_text(self.b,allowed=lambda:True),"owned draft 07")
        self.assertEqual(self.calls,[("element",302),("pattern",10014),("interface","TextOnly"),
                                     ("GetText",_TEXT_CAP),("element",302)])
        self.assertEqual({h for _,h in self.backend.u.calls},{301,302})
    def test_process_generation_drift_no_window_or_edit_access(self):
        self.generation=201
        self.assertIsNone(self.backend.read_bound_text(self.b,allowed=lambda:True))
        self.assertEqual(self.calls,[])
        self.assertEqual(self.backend.u.calls,[])
    def test_wrong_parent_pid_or_visible_editor_no_uia_text(self):
        for field,key,new in (("pid",302,101),("tid",302,900),("parent",302,888),("show",301,True),("show",302,True)):
            with self.subTest(field=field,key=key):
                d=getattr(self.backend.u,field);old=d[key];d[key]=new
                self.assertIsNone(self.backend.read_bound_text(self.b,allowed=lambda:True))
                d[key]=old
        self.assertEqual(self.calls,[])
        self.assertNotIn(888,{h for _,h in self.backend.u.calls})
    def test_runtime_replacement_or_foreign_uia_handle_rejects_before_pattern(self):
        self.ui.GetRuntimeId=lambda:(42,999)
        self.assertIsNone(self.backend.read_bound_text(self.b,allowed=lambda:True))
        self.ui.CurrentNativeWindowHandle=888
        self.assertIsNone(self.backend.read_bound_text(self.b,allowed=lambda:True))
        self.assertEqual(self.calls,[("element",302),("element",302)])
    def test_cancel_during_document_range_prevents_get_text(self):
        cancel=threading.Event()
        self.ui.on_range=cancel.set
        self.assertIsNone(self.backend.read_bound_text(self.b,allowed=lambda:not cancel.is_set()))
        self.assertTrue(cancel.is_set())
        self.assertEqual(self.calls,[("element",302),("pattern",10014),("interface","TextOnly")])
        self.calls.clear()
        cancel.clear()
        class StopOnTextMethodLookup(UiaElement):
            @property
            def GetText(self):
                cancel.set()
                return super().GetText
        self.ui=StopOnTextMethodLookup(self.calls,"owned draft 07",lambda:None)
        self.assertIsNone(self.backend.read_bound_text(self.b,allowed=lambda:not cancel.is_set()))
        self.assertTrue(cancel.is_set())
        self.assertEqual(self.calls,[("element",302),("pattern",10014),("interface","TextOnly")])

    def test_window_drift_during_uia_request_discards_result(self):
        self.changes=lambda:self.backend.u.parent.update({302:888})
        self.assertIsNone(self.backend.read_bound_text(self.b,allowed=lambda:True))
        self.assertEqual(self.calls,[("element",302),("pattern",10014),("interface","TextOnly"),("GetText",_TEXT_CAP)])
        self.assertNotIn(888,{h for _,h in self.backend.u.calls})


class PreloadedComTests(unittest.TestCase):
    def test_preloaded_modules_no_worker_import_codegen_or_flags_change(self):
        baseline=sys.__dict__.get("coinit_flags",self)
        c,u=ModuleType("trusted_comtypes_fixture"),ModuleType("trusted_uia_fixture")
        calls=[]
        def unexpected(*args,**kwargs):
            raise AssertionError("lazy module attribute, import or codegen attempted")
        c.__getattr__=u.__getattr__=unexpected
        with patch("builtins.__import__",side_effect=unexpected):
            with self.assertRaises(RuntimeError):_preloaded_uia(None,u)
            with self.assertRaises(RuntimeError):_preloaded_uia(c,u)
        class Automation:pass
        class TextPattern:pass
        u.IUIAutomation2=Automation;u.IUIAutomationTextPattern=TextPattern
        c.COINIT_MULTITHREADED=0;c.CLSCTX_INPROC_SERVER=1
        c.CoInitializeEx=lambda mode:calls.append(("init",mode))
        c.CoUninitialize=lambda:calls.append(("uninit",None))
        c.GUID=lambda text:text
        def create(clsid,interface,clsctx):
            calls.append(("create",interface,clsctx))
            return SimpleNamespace()
        c.CoCreateInstance=create
        rt=_preloaded_uia(c,u)
        # Symbols already captured. Even absent module attributes must not
        # trigger a worker lookup/import/codegen in the isolated probe.
        del c.CoCreateInstance,c.CoInitializeEx,c.CoUninitialize,u.IUIAutomation2,u.IUIAutomationTextPattern
        backend=_WindowsReadOnly.__new__(_WindowsReadOnly)
        backend._runtime=rt
        result=[]
        def worker():
            try:
                with backend._uia_client() as (ui,pattern):
                    result.append((ui.AutoSetFocus,ui.ConnectionTimeout,ui.TransactionTimeout,pattern))
            except Exception as e:
                result.append(e)
        thread=threading.Thread(target=worker)
        with patch("builtins.__import__",side_effect=unexpected):
            thread.start();thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertEqual(calls,[("init",0),("create",Automation,1),("uninit",None)])
        self.assertEqual(result,[(False,400,700,TextPattern)])
        self.assertIs(sys.__dict__.get("coinit_flags",self),baseline)


if __name__=="__main__":unittest.main()

