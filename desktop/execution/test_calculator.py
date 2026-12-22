import unittest
from unittest.mock import patch
from . import calculator as c

class Keys:
    def __init__(self):
        self.s="0"; self.last=None; self.op=None; self.fresh=True; self.events=[]
    def open_fresh(self,check): check(); self.events.append("open")
    def locate(self,k): return {"screen_x":12,"screen_y":34,"space":"test-fixture"}
    def invoke(self,k):
        self.events.append(k)
        if k=="clear": self.s="0";self.fresh=True;self.op=None
        elif k.isdigit():
            self.s=k if self.fresh else self.s+k
            self.fresh=False
        elif k!="=":
            self.op=k;self.last=int(self.s);self.fresh=True
        else:
            a,b=self.last,int(self.s)
            if self.op=="*": v=a*b
            elif self.op=="+": v=a+b
            elif self.op=="-": v=a-b
            else: v=a//b
            self.s=str(v)
    def display(self): return "Display is "+self.s

class Contract(unittest.TestCase):
    def call(self,a=37,op="×",b=24,driver=None,approve=True,cancel=lambda:False,emit=lambda e:None):
        return c._run(a,op,b,approve,cancel,emit,lambda:driver or Keys())
    def test_sequence(self):
        d=Keys();ev=[]
        r=self.call(driver=d,emit=ev.append)
        self.assertEqual(r["status"],"verified");self.assertEqual(r["result"],888)
        self.assertEqual(d.events,["open","clear","3","7","*","2","4","="])
        self.assertEqual([e["control"] for e in ev if e["stage"]=="target"],d.events[1:])
    def test_ops(self):
        for a,op,b,result in [(0,"+",0,0),(0,"-",4,-4),(999,"*",999,998001),(72,"÷",8,9),(12,"−",3,9)]:
            with self.subTest(a=a,op=op): self.assertEqual(self.call(a,op,b)["result"],result)
    def test_bad(self):
        for a,op,b in [(True,"+",1),(1,";",2),(1,"/",2),(1,"/",0),(1000,"+",0),(-1,"+",0),(1,{},2)]:
            with self.subTest(a=a,op=op):
                d=Keys();self.assertEqual(self.call(a,op,b,driver=d)["status"],"invalid");self.assertFalse(d.events)
    def test_denied(self):
        for val in (False,1,"yes",None):
            d=Keys();self.assertEqual(self.call(driver=d,approve=val)["status"],"denied");self.assertFalse(d.events)
    def test_stop_prior(self):
        d=Keys();self.assertEqual(self.call(driver=d,cancel=lambda:True)["status"],"stopped");self.assertFalse(d.events)
    def test_stop_before_button(self):
        d=Keys();ev=[];r=self.call(driver=d,emit=ev.append,cancel=lambda:any(e.get("control")=="7" for e in ev))
        self.assertEqual(r["status"],"stopped");self.assertEqual(d.events,["open","clear","3"])
    def test_stop_after_button(self):
        d=Keys();r=self.call(driver=d,cancel=lambda:"*" in d.events)
        self.assertEqual(r["status"],"stopped");self.assertIn("*",r["submitted"]);self.assertNotIn("result",r)
    def test_cleanup_failure_preserves_attempts_but_not_verified_readback_or_stop(self):
        class FailsRelease(Keys):
            def close(inner):
                inner.events.append("release")
                # The shared execution lock is still owned during cleanup.
                self.assertEqual(self.call(driver=Keys())["status"],"busy")
                raise RuntimeError("fixture diagnostic must not leave this layer")

        for scenario in ("correct display","stop after operator","invoke and release both fail"):
            with self.subTest(scenario=scenario):
                d=FailsRelease()
                if scenario=="invoke and release both fail":
                    invoke=d.invoke
                    def fails_at_operator(key):
                        if key=="*":
                            raise RuntimeError("fixture diagnostics must not be returned")
                        invoke(key)
                    d.invoke=fails_at_operator
                cancelled=lambda:scenario=="stop after operator" and "*" in d.events
                result=self.call(driver=d,cancel=cancelled)
                given=["clear","3","7","*","2","4","="] if scenario=="correct display" else ["clear","3","7","*"]
                self.assertEqual(result["submitted"], given, "submitted means attempted, not received")
                self.assertEqual(result["status"],"unverified")
                self.assertIs(result["releaseConfirmed"],False)
                self.assertIs(result["displayMatchedBeforeRelease"],scenario=="correct display")
                self.assertNotIn("result",result)
                self.assertNotIn("evidence",result)
                self.assertNotIn("fixture diag",repr(result))
                self.assertEqual(d.events.count("release"),1)
                self.assertEqual(d.events.count("open"),1)
                self.assertLessEqual(d.events.count("="),1)
        self.assertEqual(self.call()["status"],"verified","the shared lock is released after cleanup finishes")

    def test_bad_readback(self):
        d=Keys();d.display=lambda:"Display is 999"
        with patch.object(c.time,"monotonic",side_effect=[0,100]):
            r=self.call(driver=d)
        self.assertEqual(r["status"],"unverified");self.assertNotIn("result",r);self.assertEqual(d.events,["open","clear"])
    def test_unsupported_doesnt_fall_back(self):
        with patch.object(c.sys,"platform","linux"): self.assertEqual(c.execute(37,"*",24,approved=True)["status"],"unavailable")
    def test_busy(self):
        nested=[]
        def emit(e):
            if not nested: nested.append(self.call())
        self.call(emit=emit)
        self.assertEqual(nested[0]["status"],"busy")
    def test_display(self):
        for raw,val in [("Display is 888",888),("显示为 −12",-12),("０",0),("0x20",None),("2026 = 888",None),("1.200",None),("1,200",None),("1 2",None),("9\n8",None),("Display is 0 kg",None)]:
            self.assertEqual(c.display_integer(raw),val)

class WinBindings(unittest.TestCase):
    def setUp(self):
        from .native_windows import Native
        from types import SimpleNamespace as Obj
        self.presses=[]
        self.d=Native.__new__(Native);self.d.pid=123;self.d._check=lambda:None
        self.el=Obj(element_info=Obj(process_id=123,automation_id="num3Button"),
                    is_visible=lambda:True,is_enabled=lambda:True,
                    rectangle=lambda:Obj(left=10,right=30,top=4,bottom=10,width=lambda:20,height=lambda:6),
                    iface_invoke=Obj(Invoke=lambda:self.presses.append("3")))
        self.elements=[self.el]
        self.d.root=Obj(descendants=self.desc)
    def desc(self,*,process):
        self.assertEqual(process,123)
        return self.elements
    def test_target_and_invoke(self):
        self.assertEqual(self.d.locate("3")["screen_x"],20)
        self.d.invoke("3");self.assertEqual(self.presses,["3"])
    def test_wrong_owner_or_duplicate(self):
        self.el.element_info.process_id=234
        with self.assertRaises(c.Unverified): self.d.invoke("3")
        self.el.element_info.process_id=123
        self.elements.append(self.el)
        with self.assertRaises(c.Unverified): self.d.invoke("3")
        self.assertFalse(self.presses)
    def test_no_click_fallback(self):
        self.el.iface_invoke=None
        with self.assertRaises(AttributeError): self.d.invoke("3")
        self.assertFalse(self.presses)

class MacBindings(unittest.TestCase):
    def setUp(self):
        from .native_macos import Native
        from types import SimpleNamespace as Obj
        self.d=Native.__new__(Native);self.events=[]
        self.win={"AXRole":"AXWindow","AXChildren":[
            {"AXRole":"AXButton","AXTitle":"3","AXEnabled":True},
            {"AXRole":"AXStaticText","AXDescription":"display","AXValue":"9"},
            {"AXRole":"AXStaticText","AXDescription":"history","AXValue":"999"}]}
        self.d.window=self.win;self.d._check=lambda:None;self.d._attribute=lambda el,k:el.get(k)
        self.d.ax=Obj(AXUIElementPerformAction=lambda el,a:self.events.append((el["AXTitle"],a)) or 0)
    def test_targeted_actions(self):
        self.d.invoke("3")
        self.assertEqual(self.events,[("3","AXPress")])
        self.assertEqual(self.d.display(),"9")
    def test_refuses_ambiguous_and_unknown(self):
        self.win["AXChildren"].append({"AXRole":"AXButton","AXTitle":"3","AXEnabled":True})
        with self.assertRaises(c.Unverified): self.d.invoke("3")
        self.win["AXChildren"][1]["AXDescription"]="history"
        with self.assertRaises(c.Unverified): self.d.display()
        self.assertFalse(self.events)

if __name__=="__main__": unittest.main()

