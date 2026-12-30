import unittest,json
from types import SimpleNamespace
from freefall.commands import NORM1000
from computer_engine.runtime.direct_timing import DirectTiming,checked_summary,PREFIX
from computer_engine.runtime.visual_grounding import grounding_geometry
from computer_engine.runtime.chained_trial import parse_c3_line,c3_frame_coordinate_prompt
from computer_engine.runtime.frame_contract import FrameIdentity,FrameMapping

class Grounding(unittest.TestCase):
    def setUp(self):
        self.frame=SimpleNamespace(width=1280,height=800)
        self.identity=FrameIdentity(1,1,"scope","source","clock",23,100,
            FrameMapping("display",0,1440,900,1280,800,(0.,0.,1440.,900.)),"a"*64)
    def record(self,verb='circle 787 687 40'):
        cmd=parse_c3_line(verb,self.frame,NORM1000)
        self.assertIsNotNone(cmd)
        raw={"v":1,"frame_seq":23,"frame":[1280,800],
             "points":[[cmd.args["x"],cmd.args["y"],2266,1236]],"mark_box":[94,94] if cmd.verb=="circle" else []}
        return cmd,{"ok":True,"observed":{"kouwen_c3_geometry":raw}}
    def test_circle_trace(self):
        cmd,reply=self.record()
        record=grounding_geometry(cmd,self.identity,reply,space=NORM1000)
        self.assertEqual(record["points"][0],[787,687,1007,549,1007,549,2267,1236,2266,1236])
        self.assertEqual(record["radius"],[40,42])
        self.assertEqual(record["mark_box"],[94,94])
    def test_discrepancy_not_hidden(self):
        cmd,reply=self.record('click 787 687')
        reply["observed"]["kouwen_c3_geometry"]["points"][0]=[1007,549,2266,950]
        record=grounding_geometry(cmd,self.identity,reply,space=NORM1000)
        self.assertEqual(record["points"][0][-2:],[2266,950])
    def test_wrong_frame_or_untrusted_field_ignored(self):
        cmd,reply=self.record()
        raw=reply["observed"]["kouwen_c3_geometry"]
        raw["frame_seq"]=22
        self.assertIsNone(grounding_geometry(cmd,self.identity,reply,space=NORM1000))
        raw["frame_seq"]=23;raw["id"]="untrusted"
        self.assertIsNone(grounding_geometry(cmd,self.identity,reply,space=NORM1000))
    def test_bounded_summary(self):
        cmd,reply=self.record()
        record=grounding_geometry(cmd,self.identity,reply,space=NORM1000)
        timing=DirectTiming()
        for _ in range(10):timing.geometry(record)
        d=timing.snapshot();self.assertEqual(len(d["geometry"]),8)
        raw=PREFIX+json.dumps(d).encode();self.assertNotIn(b"frame_seq",raw)
        self.assertEqual(checked_summary(raw),d)
        d["geometry"][0]["private"]="not allowed"
        self.assertIsNone(checked_summary(PREFIX+json.dumps(d).encode()))
    def test_named_dimensions(self):
        p=c3_frame_coordinate_prompt(1280,800)
        self.assertIn("1000*px/1280",p);self.assertIn("1000*py/800",p)
        self.assertIn("floor(value*dimension/1000)",p)
