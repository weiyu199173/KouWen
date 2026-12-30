"""Actual production wire encoders bind a C3 microphone activation."""
from dataclasses import replace
from pathlib import Path
import json,unittest
from tests.test_c3_new_goal_wire import fixture
from computer_engine.runtime import first_decision_ipc as v1,multi_target_wire as w
from computer_engine.runtime.multi_target_route import TargetSet

def current_cases():
    e,h,_,_,_=fixture()
    prior=h["direct_grant"]["prior_c"]
    def reserve(label,targets,pairs,**kw):
        b=replace(e.request,source="voice",request_id=label*32)
        g=v1.direct_grant("1"*64,None,"selected-display","selected-display",pairs,
            target_signature="c"*64,c3_voice_generation=7,**kw)
        saved=w.reserve_message(TargetSet(b,targets),request_seq=7,clock_ref="local",direct=g)
        return saved
    old=replace(e.target("t1"),allowed=frozenset({("C","continue")}))
    return {
      "voice_initial":reserve("2",(e.target("new"),),{("A",None),("C","new")}),
      "voice_new":reserve("3",e.targets,{("A",None),("C","new"),("C","continue"),("C","revise")},prior_c=prior,c3_new_goal=True),
      "voice_reobserve":reserve("4",(e.target("new"),),{("A",None),("C","new")},prior_c=prior,c3_reobserve_new="a"*64),
      "voice_resume":reserve("5",(old,),{("A",None),("C","continue")},prior_c=prior,c3_resume_suspended="a"*64),
      "voice_a_only":reserve("6",(),{("A",None)})}

class VoiceGenerationWire(unittest.TestCase):
    def test_actual_fixture(self):
        p=Path(__file__).resolve().parents[1]/"computer_engine/native/common/first_wire_c3_voice_generation_cases.json"
        rows=current_cases(); self.assertEqual(json.loads(p.read_text()),rows)
        for name,r in rows.items():self.assertTrue(w.valid_request_wire(r),name)

    def test_reject_wrong_generation_scope_and_legacy(self):
        r=current_cases()["voice_initial"];g=r["direct_grant"]
        for changes in ({"c3_voice_generation":None},{"c3_voice_generation":0},{"c3_voice_generation":True},
                {"c3_voice_generation":2**63},{"c3_voice_generation":"7"},{"target_signature":None},
                {"dsh_configuration":"b"*64},{"input":"none"}):
            self.assertFalse(w.valid_header(dict(r,direct_grant=dict(g,**changes))),changes)
        self.assertFalse(v1.valid_header(w._legacy_header(r)|{"direct_grant":g}))
        e,_,_,_,_=fixture(); b=replace(e.request,source="text",request_id="2"*32)
        with self.assertRaises(ValueError):w.reserve_message(TargetSet(b,(e.target("new"),)),request_seq=7,clock_ref="local",direct=g)

class NaturalPausePhrase(unittest.TestCase):
    def test_complete_short_controls_but_no_substring_actions(self):
        from computer_engine.runtime.c3_voice_control import voice_control_phrase
        for text in ("停","停停停","停，停，停！","先别动","等一等","马上停下","你先停一下","暂停吧"):
            self.assertEqual(voice_control_phrase(text),"pause",text)
        for text in ("不要停","不停","停一下然后打开其他页面","告诉我停的意思","帮我停一下音乐","停止任务后帮我打开网页"):
            self.assertIsNone(voice_control_phrase(text),text)
