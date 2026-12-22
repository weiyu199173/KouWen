"""Windows identity/transport fakes; this does not open Notepad on the test host."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from .calculator import Halted,Unsupported,Unverified
from . import native_notepad as win
from .native_notepad import NativeNotepad,_units

class System:
    def __init__(self):
        self.supported=True
        self.pids=set()
        self.proc=SimpleNamespace(pid=27)
        self.win=100;self.edit=101
        self.ops=[]
        self.read_deadlines=[]
        self.foreground=False
        self.data=""
        self.dirty=False
        self.image=True
        self.child_usable=True
        self.cap="Untitled - Notepad"
        self.other=[]
        self.edits2=[]
        self.send_result=True
        self.show_result=True
        self.check_before=None
    def classic_supported(self): return self.supported
    def path(self): return r"C:\Windows\System32\notepad.exe"
    def notepad_pids(self): return self.pids
    def launch(self,path):
        if path!=self.path(): raise AssertionError("not fixed system image")
        self.ops.append(("launch",path));self.pids={self.proc.pid}
        return self.proc
    def own_process(self,child,path):
        return self.image and child is self.proc and path==self.path()
    def roots(self,pid):
        return ([self.win,*self.other] if pid==self.proc.pid else [])
    def edits(self,w,pid):
        return ([self.edit,*self.edits2] if w==self.win and pid==self.proc.pid else [])
    def visible(self,w):
        if w!=self.win: raise AssertionError("foreign handle")
        return self.foreground
    def hidden_usable_edit(self,w): return self.child_usable and w==self.edit and not self.foreground
    def caption(self,w): return self.cap if w==self.win else ""
    def empty_clean(self,w):
        if w!=self.edit: raise AssertionError("foreign edit")
        self.ops.append(("check-empty",w))
        return not self.data and not self.dirty
    def set_text(self,w,text):
        if w!=self.edit or self.foreground: raise AssertionError("nonisolated target")
        self.ops.append(("write",text));self.data=text
        return self.send_result
    def text(self,w,length,*,deadline,before_value):
        before_value()
        if w!=self.edit or self.foreground: raise AssertionError("nonisolated target")
        self.read_deadlines.append(deadline)
        self.ops.append(("read",length))
        return self.data
    def reveal(self,w):
        if w!=self.win: raise AssertionError("foreign handle")
        self.ops.append(("reveal",w))
        self.foreground=self.show_result
        return self.show_result

class NativeDraft(unittest.TestCase):
    def setUp(self):
        self.sys=System()
        self.driver=NativeNotepad.__new__(NativeNotepad)
        self.driver._init(self.sys)
    def open(self,check=lambda:None): self.driver.open_fresh(check)
    def names(self): return [k for k,_ in self.sys.ops]
    def test_verified_sequence(self):
        self.open()
        self.assertEqual(self.driver.read(),"")
        self.assertEqual(self.driver.locate(),{})
        self.driver.write("首行\n🌌次行")
        self.assertFalse(self.sys.foreground)
        self.assertEqual(self.driver.read(),"首行\n🌌次行")
        self.assertTrue(self.sys.foreground)
        self.driver.close()
        self.assertEqual(self.names(),["launch","check-empty","check-empty","check-empty","check-empty","write","read","read","reveal"])
        self.assertEqual(len(self.sys.read_deadlines),2)
        self.assertEqual(len(set(self.sys.read_deadlines)),1)
        self.assertIn(("write","首行\r\n🌌次行"),self.sys.ops)
        self.assertIn(("read",_units("首行\r\n🌌次行")),self.sys.ops)
    def test_refuse_existing_or_unproven_windows_version_before_launch(self):
        self.sys.pids={999}
        with self.assertRaises(Unsupported): self.open()
        self.sys.pids=set();self.sys.supported=False
        with self.assertRaises(Unsupported): self.open()
        self.assertEqual(self.names(),[])
    def test_foreign_binary_refused(self):
        self.sys.image=False
        with self.assertRaises(Unsupported): self.open()
        self.driver.close()
        self.assertEqual(self.names(),["launch"])
    def test_unproven_starts_visible_or_caption_elsewhere(self):
        self.sys.foreground=True
        with self.assertRaises(Unsupported): self.open()
        self.driver.close()
        self.assertEqual(self.names(),["launch"])
    def test_wrong_initial_document_name(self):
        self.sys.cap="existing document.txt - Notepad"
        with self.assertRaises(Unsupported): self.open()
        self.assertNotIn("write",self.names())
        self.assertNotIn("read",self.names())
    def test_existing_content_not_read_and_not_overwritten(self):
        self.sys.data="some restored text"
        with self.assertRaises(Unsupported): self.open()
        self.assertEqual(self.names(),["launch","check-empty"])
    def test_recheck_empty_prevents_overwrite(self):
        self.open()
        self.sys.data="unexpected draft"
        with self.assertRaises(Unverified): self.driver.write("proposed")
        self.assertNotIn("write",self.names())
        self.assertEqual(self.sys.data,"unexpected draft")
    def test_drifts_during_second_check(self):
        self.open()
        original=self.sys.empty_clean
        calls=[]
        def change(w):
            calls.append(w)
            if len(calls)==2: self.sys.data="arrived during verification"
            return original(w)
        self.sys.empty_clean=change
        with self.assertRaises(Unverified): self.driver.write("new")
        self.assertNotIn("write",self.names())
    def test_dirty_empty_prevents_replacing(self):
        self.open();self.sys.dirty=True
        with self.assertRaises(Unverified): self.driver.write("some draft")
        self.assertNotIn("write",self.names())
    def test_preflight_rejects_identity_window_and_process_drift(self):
        self.open()
        for field,value in (("pids",{27,8}),("other",[500]),("edits2",[600]),("image",False),
                            ("child_usable",False),("foreground",True),("cap","new file - Notepad")):
            with self.subTest(field=field):
                original=getattr(self.sys,field);setattr(self.sys,field,value)
                with self.assertRaises(Unverified): self.driver.write("proposed")
                setattr(self.sys,field,original)
        self.assertNotIn("write",self.names())
    def test_check_stop_at_last_bound_before_write(self):
        stopped=False
        def check():
            if stopped: raise Halted()
        self.open(check)
        stopped=True
        with self.assertRaises(Halted): self.driver.write("parked")
        self.driver.close()
        self.assertNotIn("write",self.names())
    def test_unverified_native_call_is_never_resubmitted(self):
        self.open();self.sys.send_result=False
        with self.assertRaises(Unverified): self.driver.write("once")
        self.assertEqual(self.names().count("write"),1)
        with self.assertRaises(Unverified): self.driver.write("twice")
        self.assertEqual(self.names().count("write"),1)
    def test_readback_mismatch_not_successful_or_revealed_by_read(self):
        self.open();self.driver.write("once")
        self.sys.data="different"
        with self.assertRaises(Unverified): self.driver.read()
        self.assertNotIn("reveal",self.names())
        self.assertEqual(self.names().count("read"),1)

    def test_handoff_does_not_reopen_reads_even_if_original_window_hides_again(self):
        self.open()
        self.driver.write("one")
        self.assertEqual(self.driver.read(),"one")
        self.sys.foreground=False
        with self.assertRaises(Unverified):
            self.driver.read()
        self.driver.close()
        self.assertEqual(self.names().count("read"),2)
        self.assertEqual(self.names().count("reveal"),1)

    def test_prevalue_ownership_and_stop_abort_without_a_second_read(self):
        for fault in ("visible", "replaced", "stop"):
            with self.subTest(fault=fault):
                self.setUp()
                stopped=False
                def gate():
                    if stopped: raise Halted()
                self.open(gate)
                self.driver.write("AAAA")
                native=self.sys.text
                def between_length_and_text(edit,length,**kw):
                    nonlocal stopped
                    if fault=="visible": self.sys.foreground=True
                    elif fault=="replaced": self.sys.edit=172
                    else: stopped=True
                    return native(edit,length,**kw)
                self.sys.text=between_length_and_text
                with self.assertRaises(Halted if fault=="stop" else Unverified):
                    self.driver.read()
                self.assertEqual(self.names().count("write"),1)
                self.assertNotIn("read",self.names())
                self.assertNotIn("reveal",self.names())

    def test_raw_transport_consumes_the_same_bound_timeout(self):
        transport=win._Win32.__new__(win._Win32)
        waits=[]
        transport.u=SimpleNamespace(SendMessageTimeoutW=lambda *args: waits.append(args[-2]) or 1)
        with patch.object(win.time,"monotonic",side_effect=(10.01,10.61,10.84)):
            for _ in range(2):
                transport._message(101,win.WM_GETTEXTLENGTH,deadline=10.84)
            with self.assertRaises(Unverified):
                transport._message(101,win.WM_GETTEXTLENGTH,deadline=10.84)
        self.assertEqual(waits[0],420)
        self.assertTrue(1<=waits[1]<=230)
        self.assertEqual(len(waits),2)

    def test_raw_transport_rechecks_before_accessing_chars_even_after_length(self):
        transport=win._Win32.__new__(win._Win32)
        calls=[]
        def message(*args,**kw):
            calls.append(args[1])
            return 4
        transport._message=message
        def lost(): raise Halted()
        with self.assertRaises(Halted):
            transport.text(101,4,deadline=10.84,before_value=lost)
        self.assertEqual(calls,[win.WM_GETTEXTLENGTH])

    def test_host_one_window_readback_or_unknown_does_not_repeat(self):
        import http.client
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from threading import Thread

        from desktop.assistant import Assistant
        from desktop.host import Host,make_server
        from desktop.test_latest_result_unknown import settle,submit
        from . import editor_draft

        for fault in ("unchanged", "changed-text", "replaced-on-show"):
            with self.subTest(fault=fault), TemporaryDirectory() as tmp:
                self.setUp()
                w=self.sys
                read,reveal=w.text,w.reveal
                def changed(edit,length,**kw):
                    sample=read(edit,length,**kw)
                    if fault=="changed-text": w.data="BBBB"
                    return sample
                def revealed(root):
                    result=reveal(root)
                    if fault=="replaced-on-show": w.edit=172
                    return result
                w.text,w.reveal=changed,revealed
                profile=Assistant(Path(tmp)/"fixture.sqlite3")
                profile.record_result("旧结果 41")
                host=Host(profile,draft_executor=editor_draft.execute_draft,enable_draft=True,timeline=True)
                with patch.object(editor_draft,"_native",return_value=("Notepad",self.driver)) as native:
                    with make_server(host) as server:
                        thread=Thread(target=server.serve_forever,kwargs={"poll_interval":.01},daemon=True)
                        thread.start()
                        def call(payload=None):
                            c=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=2)
                            try:
                                headers={"X-Xukong-Key":server.token,"Origin":server.origin,
                                         "Content-Type":"application/json"}
                                if payload is None: c.request("GET","/api/state",headers=headers)
                                else: c.request("POST","/api/command",json.dumps(payload),headers)
                                r=c.getresponse()
                                return r.status,json.loads(r.read())
                            finally: c.close()
                        try:
                            code,pending=call({"kind":"text","text":"在系统编辑器写未保存草稿：AAAA"})
                            self.assertEqual(code,200)
                            native.assert_not_called()
                            approval={"kind":"approve","taskId":pending["reviewTaskId"]}
                            self.assertEqual(call(approval)[0],200)
                            settle(host)
                            code,state=call()
                            self.assertEqual(code,200)
                            self.assertEqual(call(approval)[0],409)
                        finally:
                            server.shutdown()
                            thread.join(2)
                    native.assert_called_once_with()
                receipt=state["receipt"]
                self.assertEqual(receipt["submittedCount"],1)
                self.assertLessEqual(self.names().count("reveal"),1)
                self.assertEqual(self.names().count("write"),1)
                self.assertEqual(self.names().count("read"),2)
                self.assertEqual(w.data,"BBBB" if fault=="changed-text" else "AAAA")
                recalled=submit(Host(Assistant(profile.path)),"上次结果")
                if fault=="unchanged":
                    self.assertEqual((state["phase"],receipt["status"],state["taskReview"]["receipt"]),
                                     ("done","verified","verified"))
                else:
                    self.assertEqual((state["phase"],receipt["status"],state["taskReview"]["receipt"]),
                                     ("error","unverified","unknown"))
                    self.assertNotIn("evidence",receipt)
                    self.assertIn("不会自动重试",state["detail"])
                    self.assertIn("仍未确认",recalled["detail"])
                    self.assertNotIn("旧结果 41",recalled["detail"])

    def test_failed_reveal_not_claimed(self):
        self.open();self.driver.write("once")
        self.sys.show_result=False
        with self.assertRaises(Unverified): self.driver.read()
        self.assertFalse(self.sys.foreground)
        self.driver.close()
        self.assertEqual(self.names().count("reveal"),1)

if __name__=="__main__": unittest.main()

