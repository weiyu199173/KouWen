"""New exact JPEG-pixel C3 model contract; original legacy grid fixtures unchanged."""
import json,math,unittest
from types import SimpleNamespace
from freefall.commands import PIXELS,NORM1000
from computer_engine.runtime.chained_trial import parse_c3_line,c3_frame_coordinate_prompt
from computer_engine.runtime.answer_overlay import commands,inspect_plan
from computer_engine.runtime.c3_display_mark import C3_ANNOTATION_CAPABILITY,C3_TEXT_CAPABILITY
from computer_engine.runtime.frame_contract import FrameMapping,FrameIdentity
from computer_engine.runtime.visual_grounding import grounding_geometry,proposal_geometry,checked_geometry_record
from tests import test_c3_display_mark_scheduler as mark_fixture
from tests import test_c3_answer_contract_repair as answer_fixture

class PixelMath(unittest.TestCase):
    def test_exact_round5_observation_vs_old_grid_and_other_resolutions(self):
        for source,frame,origin,point in [
             ((1440,900),(1280,800),(0,0),(293,452)),
             ((2560,1440),(1280,720),(0,0),(1180,605)),
             ((1441,901),(1280,800),(173,29),(1279,799))]:
            w,h=frame;m=FrameMapping("display",0,*source,w,h,(*origin,*source))
            f=SimpleNamespace(width=w,height=h)
            x,y=point
            cmd=parse_c3_line(f"click {x} {y} left",f,PIXELS)
            self.assertEqual(cmd.raw,f"click {x} {y} left")
            self.assertEqual((cmd.args["x"],cmd.args["y"]),(x,y))
            self.assertEqual(tuple(map(math.floor,m.to_region(x,y))),
                (math.floor(origin[0]+(x+.5)*source[0]/w),math.floor(origin[1]+(y+.5)*source[1]/h)))
            self.assertIsNone(parse_c3_line(f"click {w} {y} left",f,PIXELS))
            self.assertIsNone(parse_c3_line(f"click {x} {h} left",f,PIXELS))
        f=SimpleNamespace(width=1280,height=800)
        current=parse_c3_line("circle 293 452 24",f,PIXELS)
        legacy=parse_c3_line("circle 293 452 24",f,NORM1000)
        self.assertEqual(current.raw,"circle 293 452 24")
        self.assertEqual(legacy.raw,"circle 375 361 25")
        self.assertIsNone(parse_c3_line("circle 1270 790 24",f,PIXELS))
        prompt=c3_frame_coordinate_prompt(1280,800,PIXELS)
        self.assertIn("X in [0,1279]",prompt)
        self.assertIn("Y in [0,799]",prompt)
        self.assertIn("actual JPEG pixels",prompt)
    def test_pixel_structured_answer_and_diagnostics(self):
        f=SimpleNamespace(width=1280,height=800)
        caps={C3_ANNOTATION_CAPABILITY,C3_TEXT_CAPABILITY}
        raw=[dict(kind="text",x=1180,y=605,size=18,text="x=2")]
        lines,issue=inspect_plan(raw,space=PIXELS,frame_size=(1280,800))
        self.assertEqual(issue,"aInkPlanStructured")
        self.assertEqual(commands(lines,f,PIXELS,caps)[0].raw,'text 1180 605 "x=2"')
        self.assertFalse(inspect_plan(raw)[0])
        self.assertFalse(inspect_plan([dict(raw[0],y=800)],space=PIXELS,frame_size=(1280,800))[0])
        i=FrameIdentity(1,1,"scope","source","clock",23,100,
            FrameMapping("display",0,1440,900,1280,800,(0.,0.,1440.,900.)),"a"*64)
        cmd=parse_c3_line("click 1180 605 left",f,PIXELS)
        out=proposal_geometry(cmd,i,space=PIXELS)
        self.assertEqual(out["space"],PIXELS)
        self.assertEqual(out["points"],[[1180,605,1180,605]])
        reply={"ok":True,"observed":{"kouwen_c3_geometry":{"v":1,"frame_seq":23,"frame":[1280,800],
            "points":[[1180,605,2656,1362]],"mark_box":[]}}}
        row=grounding_geometry(cmd,i,reply,space=PIXELS)
        self.assertTrue(checked_geometry_record(row))
        self.assertEqual(row["space"],PIXELS)
        self.assertEqual(row["points"][0][:6],[1180,605,1180,605,1180,605])

class PixelC(mark_fixture.MarkGoal):
    for _n in dir(mark_fixture.MarkGoal):
        if _n.startswith("test_"):locals()[_n]=None
    fixture_coordinate_space="auto"
    async def test_first_circle_and_continuation_click_exact_pixels(self):
        self.proposal="circle 293 150 18";self.desired=1
        self.plans=["click 293 150 left"]
        await self.start_c();await self.finish()
        self.assertEqual(self.config.coordinate_space,PIXELS)
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual([c["line"] for c in self.commands if c["line"].startswith(("circle","click"))],
            ["circle 293 150 18","click 293 150 left"])
        for post in self.posts[:2]:
            sys=post["messages"][0]["content"]
            self.assertIn("JPEG",sys);self.assertIn("X in [0,319]",sys)
            self.assertIn("Y in [0,179]",sys)
            self.assertNotIn("1000*px/",sys)
        self.assertEqual(self.seed().space,PIXELS)

class PixelA(answer_fixture.ActualA):
    for _n in dir(answer_fixture.ActualA):
        if _n.startswith("test_"):locals()[_n]=None
    fixture_coordinate_space="auto"
    async def test_screen_writing_exact_pixels_with_rolling_first_model(self):
        self.first_wire_override=json.dumps(dict(v=2,route="A",disposition="ready",answer="x=2",
            overlay=[dict(kind="text",x=250,y=120,size=18,text="x=2")]))
        self.dynamic_first_scene=True
        h,tx=self.transaction(final="synthetic ordinary question",allowed=frozenset())
        _,r=await self.submit(h,tx)
        claim=await self.accept(h,tx,r)
        self.assertTrue(claim["overlay_presented"])
        self.assertEqual(self.config.coordinate_space,PIXELS)
        self.assertEqual(json.loads(self.commands[0]["line"].split(" ",1)[1]),['text18 250 120 "x=2"'])
        self.assertFalse(self.physical())
        self.assertIn("真实整数像素",self.posts[0]["messages"][0]["content"])
        self.assertIn("X in [0,319]",self.posts[0]["messages"][0]["content"])
