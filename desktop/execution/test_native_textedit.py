"""Fake accessibility objects intentionally cannot certify real macOS TextEdit."""
import unittest
from types import SimpleNamespace

from .calculator import Halted, Unsupported, Unverified
from .native_textedit import _EMPTY_SAMPLE_BUDGET, _MISSING, _UNSUPPORTED, Cocoa, NativeTextEdit, _short_draft


class FakeAX:
    def __init__(self):
        self.tick = 0
        self.active_app = True
        self.app = object()
        self.permitted = True
        self.value_reads = []
        self.empty_probes = []
        self.writes = []
        self.presses = []
        self.launches = 0
        self.owners = {}
        self.values = {
            ("root","AXWindows"):("old",),
            ("root","AXFocusedWindow"):"old",
            ("root","AXFocusedUIElement"):"oldArea",
            ("root","AXMenuBar"):"menus",
            ("menus","AXChildren"):("file",),
            ("file","AXRole"):"AXMenuBarItem",
            ("file","AXTitle"):"文件",
            ("file","AXChildren"):("fileMenu",),
            ("fileMenu","AXRole"):"AXMenu",
            ("fileMenu","AXChildren"):("new",),
            ("new","AXRole"):"AXMenuItem",
            ("new","AXTitle"):"新建文稿",
            ("new","AXEnabled"):True,
            ("window","AXRole"):"AXWindow",
            ("window","AXSubrole"):"AXStandardWindow",
            ("window","AXTitle"):"未命名 2",
            ("window","AXDocument"):_MISSING,
            ("window","AXChildren"):("one",),
            ("one","AXRole"):"AXTextArea",
            ("one","AXValue"):"",
            ("oldArea","AXValue"):"既有私密文本，不应读取",
        }
        self.onpress = self._show_new
        self.onwrite = lambda n,t: self.values.__setitem__((n,"AXValue"),t)

    def _show_new(self):
        self.values.update({
            ("root","AXWindows"):("old","window"),
            ("root","AXFocusedWindow"):"window",
            ("root","AXFocusedUIElement"):"one",
        })

    def trusted(self): return self.permitted
    def apps(self): return [self.app]
    def valid(self,app): return app is self.app
    def active(self,app): return self.active_app
    def pid(self,app): return 42  # intentionally unchanged across fake app generations
    def same_app(self,original,current): return original is current
    def activate(self): self.launches += 1
    def now(self): return self.tick
    def sleep(self,seconds): self.tick += seconds
    def root(self,pid): return "root"
    def same(self,a,b): return a == b and a is not None
    def owner(self,node): return self.owners.get(node,42)

    def attr(self,n,k):
        if n == "oldArea" or (n == "files" and k == "AXChildren"):
            raise AssertionError("existing document attempted read")
        if k=="AXValue":
            self.value_reads.append(n)
        return self.values.get((n,k),_UNSUPPORTED)

    def focused_empty(self,n):
        self.empty_probes.append(n)
        val=self.values.get((n,"AXValue"),_UNSUPPORTED)
        count=self.values.get((n,"AXNumberOfCharacters"),len(val) if isinstance(val,str) else _UNSUPPORTED)
        return (self.values["root","AXFocusedUIElement"]==n and
                self.values["root","AXFocusedWindow"]=="window" and type(count) is int and count==0)

    def settable(self,n): return n == "one"
    def press(self,n):
        self.presses.append(n)
        self.onpress()

    def write(self,n,t):
        self.writes.append((n,t))
        self.onwrite(n,t)

    def point(self,n): return {"screen_x":12, "screen_y":17,"space":"macos-ax-screen"}


class NativeTextEditTest(unittest.TestCase):
    def setUp(self):
        self.backend=FakeAX()
        self.d=NativeTextEdit(self.backend)
        self.halt=False
    def check(self):
        if self.halt:
            raise Halted()

    def test_only_new_window_untitled_and_independent_read(self):
        b=self.backend
        self.d.open_fresh(self.check)
        self.assertEqual(b.presses,["new"])
        self.assertEqual(self.d.read(),"")
        self.assertEqual(self.d.locate()["space"],"macos-ax-screen")
        self.d.write("两行\n次行")
        self.assertEqual(b.writes,[("one","两行\n次行")])
        self.assertEqual(b.value_reads,[])  # no prewrite AXValue access, even to read empty
        self.assertEqual(self.d.read(),"两行\n次行")
        self.assertEqual(b.value_reads,["one"])
        b.values["one","AXValue"]="实际视图的不同文本"
        self.assertEqual(self.d.read(),"实际视图的不同文本")
        with self.assertRaises(Unverified):
            self.d.write("不能重复")
        self.d.close()
        self.assertEqual(b.values["oldArea","AXValue"],"既有私密文本，不应读取")

    def test_gate_fails_closed_for_nonempty_saved_ambiguous_or_wrong_owner(self):
        for patch,owners in (
            ({("one","AXValue"):"已经有字"},{}),
            ({("window","AXDocument"):"file:///private/example"},{}),
            ({("window","AXDocument"):_UNSUPPORTED},{}),
            ({("window","AXChildren"):("one","second"),("second","AXRole"):"AXTextArea"},{}),
            ({},{"one":99}),
        ):
            with self.subTest(patch=patch,owners=owners):
                b=FakeAX(); b.values.update(patch); b.owners.update(owners)
                with self.assertRaises(Unverified):
                    NativeTextEdit(b).open_fresh(self.check)
                self.assertFalse(b.writes)

    def test_failed_identity_and_permission_do_not_launch_or_press(self):
        self.backend.permitted=False
        with self.assertRaises(Unsupported):
            self.d.open_fresh(self.check)
        self.assertEqual((self.backend.launches,self.backend.presses,self.backend.writes),(0,[],[]))
        b=FakeAX()
        b.apps=lambda: ["wrong"]
        with self.assertRaises(Unverified):
            NativeTextEdit(b).open_fresh(self.check)
        self.assertEqual((b.launches,b.presses,b.writes),(0,[],[]))

    def test_window_change_and_cancel_block_before_writing(self):
        self.d.open_fresh(self.check)
        b=self.backend
        b.values["root","AXFocusedWindow"]="old"
        with self.assertRaises(Unverified):
            self.d.write("不应该写")
        self.assertFalse(b.writes)
        b.values["root","AXFocusedWindow"]="window"
        b.values["one","AXValue"]="用户刚输入"
        with self.assertRaises(Unverified):
            self.d.write("不要覆盖")
        self.assertEqual(b.values["one","AXValue"],"用户刚输入")
        b.values["one","AXValue"]=""
        self.halt=True
        with self.assertRaises(Halted):
            self.d.write("不应该写")
        self.assertFalse(b.writes)

    def _open_picker(self):
        b=self.backend
        b.values.update({
            ("root","AXMenuBar"):_UNSUPPORTED,("root","AXWindows"):("picker",),
            ("root","AXFocusedWindow"):"picker",("picker","AXTitle"):"Open",
            ("picker","AXRole"):"AXWindow",("picker","AXSubrole"):"AXDialog",
            ("picker","AXChildren"):("files","folder","newDoc"),("files","AXRole"):"AXList",
            ("folder","AXRole"):"AXButton",("folder","AXTitle"):"New Folder",
            ("folder","AXEnabled"):True,("newDoc","AXRole"):"AXButton",
            ("newDoc","AXTitle"):"New Document",("newDoc","AXEnabled"):True})
        def add():
            b._show_new()
            b.values["root","AXWindows"]=("window",)
        b.onpress=add
        return b

    def test_initial_open_picker_does_not_choose_file(self):
        b=self._open_picker()
        self.d.open_fresh(self.check)
        self.assertEqual(b.presses,["newDoc"])

    def test_late_picker_stop_and_deadline_block_axpress(self):
        for case,boundary,error in (("stop",2,Halted),("deadline",2,Unverified),
                                    ("stop",3,Halted),("deadline",3,Unverified),("replacement",2,Unverified)):
            with self.subTest(case=case,boundary=boundary):
                self.setUp()
                b=self._open_picker()
                get=b.attr
                visits=[]
                def late(node,attribute):
                    result=get(node,attribute)
                    if ("root","AXFocusedWindow")== (node,attribute):
                        visits.append(True)
                        if len(visits)==boundary:  # after the old last check(), or inside final new guard
                            if case=="stop":self.halt=True
                            elif case=="deadline":b.tick=6.0
                            else:b.app=object()
                    return result
                b.attr=late
                with self.assertRaises(error):
                    self.d.open_fresh(self.check)
                self.assertEqual(b.presses,[])
                self.assertEqual(b.writes,[])
                self.assertTrue(boundary<=len(visits)<=3)

    def test_retained_appkit_identity_not_python_wrapper_or_pid(self):
        class App:
            pid=42
            def __init__(self,generation):self.generation=generation
            def isEqual_(self,other):return self.generation==other.generation
        api=Cocoa.__new__(Cocoa)
        old=App("a")
        self.assertIsNot(old,App("a"))
        self.assertTrue(api.same_app(old,App("a")))
        self.assertFalse(api.same_app(old,App("b")))
        self.assertFalse(api.same_app(old,None))

    def test_final_empty_check_cannot_authorize_late_stop_time_or_same_pid_replacement(self):
        for case,error in (("stop",Halted),("deadline",Unverified),("replacement",Unverified),
                           ("inactive",Unverified)):
            with self.subTest(case=case):
                self.setUp()
                self.d.open_fresh(self.check)
                b=self.backend
                probe=b.focused_empty
                def late(node):
                    result=probe(node)
                    if case=="stop":self.halt=True
                    elif case=="deadline":b.tick=2.5
                    elif case=="inactive":b.active_app=False
                    else:b.app=object()
                    return result
                b.focused_empty=late
                with self.assertRaises(error):
                    self.d.write("keep existing empty")
                self.assertFalse(b.writes)
                self.assertFalse(self.d.write_attempted)
                self.assertEqual(b.value_reads,[])

    def test_late_typing_saved_path_title_and_in_app_focus_loss_reject(self):
        # The old path observed AXValue="" before the third focused-area
        # query, then still dispatched when one of these arrived during it.
        changes=(
            {("one","AXValue"):"用户在最后一次焦点检查里输入"},
            {("window","AXDocument"):"file:///private/new-path.txt"},
            {("window","AXTitle"):"文稿已经另存"},
            {("root","AXFocusedUIElement"):"oldArea",("root","AXFocusedWindow"):"old"},
        )
        for change in changes:
            with self.subTest(change=change):
                self.setUp()
                b=self.backend
                self.d.open_fresh(self.check)
                get=b.attr
                reads=[]
                def late(node,attribute):
                    value=get(node,attribute)
                    if (node,attribute)==("root","AXFocusedUIElement"):
                        reads.append(True)
                        if len(reads)==3:
                            b.values.update(change)
                    return value
                b.attr=late
                with self.assertRaises(Unverified):
                    self.d.write("must not replace")
                self.assertEqual(len(reads),3)
                self.assertEqual((b.value_reads,b.writes),([],[]))
                self.assertFalse(self.d.write_attempted)

    def test_missing_metadata_cannot_fall_back_to_axvalue_at_prepare_or_write(self):
        for case in (_MISSING,_UNSUPPORTED,None,False,"0",-1,1):
            with self.subTest(case=case):
                self.setUp()
                b=self.backend
                b.values["one","AXNumberOfCharacters"]=case
                with self.assertRaises(Unverified):
                    self.d.open_fresh(self.check)
                self.assertEqual((b.value_reads,b.writes),([],[]))
                self.setUp()
                b=self.backend
                self.d.open_fresh(self.check)
                b.values["one","AXNumberOfCharacters"]=case
                with self.assertRaises(Unverified):
                    self.d.read()
                with self.assertRaises(Unverified):
                    self.d.write("不存在未知值的退路")
                self.assertEqual((b.value_reads,b.writes),([],[]))

    def test_apple_ax_batch_reads_only_bound_focus_and_length_exact_types(self):
        api=Cocoa.__new__(Cocoa)
        node=object()
        calls=[]
        reply=(0,(True,0))
        def batch(*args):
            calls.append(args)
            return reply
        api.ax=SimpleNamespace(AXUIElementCopyMultipleAttributeValues=batch,kAXCopyMultipleAttributeOptionStopOnError=1)
        self.assertTrue(api.focused_empty(node))
        for reply in ((0,[True,False]),(0,[1,0]),(0,[True,0.0]),(0,[True,3]),(0,[False,0]),
                      (-25205,[True,0]),(0,None),(0,[True]),(0,"00"),(0,["AXError",0])):
            with self.subTest(reply=reply):
                self.assertFalse(api.focused_empty(node))
        self.assertTrue(all(q==(node,("AXFocused","AXNumberOfCharacters"),1,None) for q in calls))
        del api.ax.AXUIElementCopyMultipleAttributeValues
        self.assertFalse(api.focused_empty(node))

    def test_same_window_old_control_or_new_owner_never_probed_at_dispatch(self):
        for drift in ("owner","replacement"):
            with self.subTest(drift=drift):
                self.setUp()
                b=self.backend
                self.d.open_fresh(self.check)
                n=len(b.empty_probes)
                get=b.attr
                reads=[]
                def late(node,attribute):
                    value=get(node,attribute)
                    if (node,attribute)==("root","AXFocusedUIElement"):
                        reads.append(True)
                        if len(reads)==3:
                            if drift=="owner":
                                b.owners["one"]=99
                            else:
                                b.values["root","AXFocusedUIElement"]="oldArea"
                    return value
                b.attr=late
                with self.assertRaises(Unverified):
                    self.d.write("no")
                self.assertEqual((b.value_reads,b.writes),([],[]))
                if drift=="owner":
                    self.assertEqual(len(b.empty_probes),n)
                else:
                    self.assertNotIn("oldArea",b.empty_probes)

    def test_live_app_observation_can_return_after_empty_evidence_is_stale(self):
        b=self.backend
        self.d.open_fresh(self.check)
        get=b.focused_empty
        def mark_last_probe(node):
            proof=get(node)
            # Still inside the outer 2.5s, app identity and focus are unchanged.
            b.apps=lambda: (setattr(b,"tick",_EMPTY_SAMPLE_BUDGET) or [b.app])
            return proof
        b.focused_empty=mark_last_probe
        with self.assertRaisesRegex(Unverified,"已经过时"):
            self.d.write("不要使用旧证明")
        self.assertEqual(b.tick,_EMPTY_SAMPLE_BUDGET)
        self.assertEqual((b.value_reads,b.writes),([],[]))
        self.assertFalse(self.d.write_attempted)

    def test_exact_localized_title_allowlist_is_eligibility_not_identity(self):
        for title,allowed in (("  UNTITLED 1  ",True),("未命名 2",True),("無標題",True),
                              ("untıtled",False),("untitled 0000",False),("未命名 １",False),
                              ("我的未命名 1",False),("untitled.txt",False)):
            with self.subTest(title=title):
                b=FakeAX()
                b.values["window","AXTitle"]=title
                d=NativeTextEdit(b)
                if allowed:
                    d.open_fresh(self.check)
                    self.assertEqual(d.read(),"")
                else:
                    with self.assertRaises(Unverified):
                        d.open_fresh(self.check)
                self.assertEqual((b.value_reads,b.writes),([],[]))

    def test_invalid_readback_value_is_not_returned(self):
        for case,error in (("stop",Halted),("replacement",Unverified),
                           ("old-window-focused",Unverified),("saved-same-window",Unverified),
                           ("unknown-document-path",Unverified)):
            with self.subTest(case=case):
                self.setUp()
                self.d.open_fresh(self.check)
                self.d.write("已实际提交")
                b=self.backend
                get=b.attr
                def late(node,attribute):
                    result=get(node,attribute)
                    if ("one","AXValue")== (node,attribute):
                        if case=="stop":self.halt=True
                        elif case=="replacement":b.app=object()
                        elif case=="old-window-focused":
                            b.values["root","AXFocusedWindow"]="old"
                            b.values["root","AXFocusedUIElement"]="oldArea"
                        elif case=="saved-same-window":
                            # Same app/window/text area: only the saved path changed.
                            b.values["window","AXDocument"]="file:///fixture/newly-saved.txt"
                        else:b.values["window","AXDocument"]=_UNSUPPORTED
                    return result
                b.attr=late
                with self.assertRaises(error):
                    self.d.read()
                self.assertEqual(b.writes,[("one","已实际提交")])
                self.assertEqual(b.value_reads,["one"])

    def test_after_write_replacement_window_or_textarea_has_no_readback(self):
        for case in ("same-title-window","same-window-editor"):
            with self.subTest(case=case):
                self.setUp()
                b=self.backend
                self.d.open_fresh(self.check)
                self.d.write("只提交到原文本区")
                if case=="same-title-window":
                    b.values["root","AXWindows"]=("old","window","replacement")
                    b.values["root","AXFocusedWindow"]="replacement"
                    b.values["replacement","AXTitle"]=b.values["window","AXTitle"]
                else:
                    b.values["window","AXChildren"]=("other-area",)
                    b.values["root","AXFocusedUIElement"]="other-area"
                    b.values["other-area","AXRole"]="AXTextArea"
                    b.values["other-area","AXValue"]="另一个区域的私密文字"
                with self.assertRaises(Unverified):
                    self.d.read()
                self.assertEqual(b.value_reads,[])
                self.assertEqual(b.writes,[("one","只提交到原文本区")])
                self.assertEqual(b.values["one","AXValue"],"只提交到原文本区")

    def test_ambiguous_new_document_request_is_not_repeated_or_closed(self):
        b=self.backend
        def ambiguous():
            b._show_new()
            raise Unverified("AXPress acknowledgment unavailable")
        b.onpress=ambiguous
        with self.assertRaises(Unverified):
            self.d.open_fresh(self.check)
        with self.assertRaises(Unverified):
            self.d.open_fresh(self.check)
        self.d.close()
        self.assertEqual(b.presses,["new"])
        self.assertEqual(b.values["root","AXWindows"],("old","window"))
        self.assertEqual(b.writes,[])

    def test_unconfirmed_native_attempt_is_never_retried_or_reverted(self):
        self.d.open_fresh(self.check)
        def ambiguous(node,text):
            self.backend.values[node,"AXValue"]=text
            raise Unverified("call might already have reached native TextEdit")
        self.backend.onwrite=ambiguous
        with self.assertRaises(Unverified):
            self.d.write("可能已提交")
        self.assertTrue(self.d.write_attempted)
        with self.assertRaises(Unverified):
            self.d.write("不能重试")
        self.d.close()
        self.assertEqual(self.backend.writes,[("one","可能已提交")])
        self.assertEqual(self.backend.values["one","AXValue"],"可能已提交")

    def test_more_than_one_new_window_never_written(self):
        b=self.backend
        def double():
            b._show_new()
            b.values["root","AXWindows"]=("old","window","spurious")
        b.onpress=double
        with self.assertRaises(Unverified):
            self.d.open_fresh(self.check)
        self.assertEqual(b.presses,["new"])
        self.assertFalse(b.writes)

    def test_text_limits(self):
        for good in ("一个安全草稿", "一行\n\t二行", "🌌"*256):
            self.assertTrue(_short_draft(good))
        for bad in ("", " ", "\x00", "a"*513, "🌌"*257, "x\u202e", "x\r", "x\udfff"):
            self.assertFalse(_short_draft(bad))


if __name__ == "__main__":
    unittest.main()
