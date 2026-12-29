"""Aggregate native renderer samples only; no window, device, media or API."""
import json
from types import SimpleNamespace as NS
import unittest
from desktop.native.linux_overlay import (_BRIEFING_COUNTS,validated_briefing_diagnostic,
                                           start_briefing_diagnostic)

def report(n=1):
    return {"schema":1,**{key:n for key in _BRIEFING_COUNTS}}

class TimerFixture:
    def __init__(self):
        self.created=[];self.removed=[]
        self.MainContext=NS(default=lambda:NS(find_source_by_id=lambda n:n not in self.removed))
    def timeout_add(self,ms,callback):
        n=len(self.created)+1;self.created.append((n,ms,callback));return n
    def source_remove(self,n):
        self.removed.append(n)

class ViewFixture:
    def __init__(self):self.calls=[]
    def run_javascript(self,script,cancel,callback,data):self.calls.append((script,callback,data))
    def run_javascript_finish(self,result):
        return NS(get_js_value=lambda:NS(to_string=lambda:result))

class BriefingDiagnostic(unittest.TestCase):
    def test_strict_count_only_schema(self):
        good=report()
        self.assertEqual(validated_briefing_diagnostic(json.dumps(good)),good)
        for row in ({"schema":True,**{k:1 for k in _BRIEFING_COUNTS}},
                    {**good,"reply":"forbidden"}, {**good,"hostA":1.5},
                    {**good,"projectedA":True},{**good,"holdHover":-1},
                    {**good,"lastQueued":1000001},{**good,"schema":2},
                    {k:v for k,v in good.items() if k!="observations"}):
            with self.subTest(row=row):self.assertIsNone(validated_briefing_diagnostic(json.dumps(row)))
        self.assertIsNone(validated_briefing_diagnostic(json.dumps(good)[:-1]+',"hostA":2}'))
        self.assertIsNone(validated_briefing_diagnostic("x"*1025))
    def test_explicit_opt_in_one_read_local_only_and_close_discards_late_callback(self):
        glib=TimerFixture();view=ViewFixture();core=NS(_measure_native_first=False)
        self.assertIsNone(start_briefing_diagnostic(glib,core,view,lambda:True))
        self.assertEqual(glib.created,[])
        core._measure_native_first=True;live=[False]
        sampler=start_briefing_diagnostic(glib,core,view,lambda:live[0])
        self.assertEqual(len(glib.created),1)
        n,ms,tick=glib.created[0];self.assertEqual(ms,2000)
        self.assertTrue(tick());self.assertEqual(view.calls,[])
        live[0]=True
        self.assertTrue(tick());self.assertTrue(tick());self.assertEqual(len(view.calls),1)
        script,callback,data=view.calls[-1]
        self.assertEqual(script,"JSON.stringify(window.XukongPet?.briefingDiagnostic?.()??null)")
        callback(view,json.dumps(report(3)),data)
        self.assertEqual(core._native_briefing_diagnostic,report(3))
        self.assertTrue(tick());live[0]=False
        view.calls[-1][1](view,json.dumps(report(4)),None)
        self.assertEqual(core._native_briefing_diagnostic,report(3))
        live[0]=True;self.assertTrue(tick())
        sampler.close();sampler.close()
        self.assertEqual(glib.removed,[n])
        view.calls[-1][1](view,json.dumps(report(5)),None)
        self.assertFalse(tick());self.assertEqual(core._native_briefing_diagnostic,report(3))
