"""Geometry, capability and isolation only. No provider or native success stubs."""
from types import SimpleNamespace
import unittest
from computer_engine.runtime.answer_overlay import commands, plan_lines, actual_receipt
from computer_engine.runtime.c3_display_mark import C3_ANNOTATION_CAPABILITY, C3_TEXT_CAPABILITY
from freefall.commands import NORM1000

class AnswerInk(unittest.TestCase):
    def test_structured_explicit_layout_lossless_and_common_single_item(self):
        from computer_engine.runtime.answer_overlay import inspect_plan
        frame=SimpleNamespace(width=1280,height=800)
        caps={C3_ANNOTATION_CAPABILITY,C3_TEXT_CAPABILITY}
        text=dict(kind="text",x=250,y=500,size=18,text='解："x²" = 4')
        for raw in (text,[text],[dict(kind="clear"),text],[dict(kind="retain"),text]):
            lines,shape=inspect_plan(raw)
            self.assertEqual(shape,"aInkPlanStructured")
            cmd=commands(lines,frame,NORM1000,caps)[-1]
            self.assertEqual(cmd.args,{"x":320,"y":400,"text":text["text"]})
            self.assertTrue(lines[-1].startswith("text18 250 500 "))
        self.assertEqual(inspect_plan('text18 250 500 "x²"'),(('text18 250 500 "x²"',),"aInkPlanLegacy"))
        self.assertEqual(inspect_plan([]),((),"aInkExplicitEmpty"))
    def test_structured_never_guesses_missing_coordinates_text_or_input(self):
        from computer_engine.runtime.answer_overlay import inspect_plan
        good=dict(kind="text",x=100,y=200,size=18,text="解：x=2")
        cases=[(dict(good,x=1.5),"aInkShapeBounds"),(dict(good,x=True),"aInkShapeBounds"),
            (dict(good,size=20),"aInkShapeBounds"),(dict(good,text="a\nb"),"aInkShapeBounds"),
            (dict(good,extra=1),"aInkShapeFields"),({k:v for k,v in good.items() if k!="x"},"aInkShapeFields"),
            ({"kind":"click","x":100,"y":200},"aInkShapeFields"),([good,{"kind":"clear"}],"aInkShapeClearOrder"),([good,{"kind":"retain"}],"aInkShapeClearOrder"),([{"kind":"retain"},{"kind":"clear"},good],"aInkShapeClearOrder"),
            ([{"kind":"arrow","x1":100,"y1":100,"x2":200,"y2":200}],"aInkShapeNoText")]
        for raw,shape in cases:self.assertEqual(inspect_plan(raw),((),shape))
        lines,shape=inspect_plan([good,{"kind":"arrow","x1":100,"y1":100,"x2":200,"y2":200}])
        self.assertEqual(lines[1],"arrow 100 100 200 200")
    def test_text_sizes_and_physical_exclusion(self):
        frame=SimpleNamespace(width=1280,height=800)
        caps={C3_ANNOTATION_CAPABILITY,C3_TEXT_CAPABILITY}
        for size in ("","18","24"):
            lines=plan_lines(["clear",f'text{size} 250 500 "x²"'])
            self.assertEqual(commands(lines,frame,NORM1000,caps)[1].raw,'text 320 400 "x²"')
            self.assertFalse(commands(lines,frame,NORM1000,{}))
        for bad in ("type test","press return","clear","text36 0 0 x","click 0 0 left"):
            self.assertFalse(plan_lines(['text 1 1 "a"',bad]))
        self.assertFalse(actual_receipt({}, "missing",1,["text"]))

class Metrics(unittest.IsolatedAsyncioTestCase):
    async def test_closed_vocabulary(self):
        import asyncio,contextlib,io
        from computer_engine.runtime.native_owner_process import _core_events
        stream=asyncio.StreamReader(limit=128)
        stream.feed_data(b"other\nkw_focus stage=unknown\nkw_ink kind=text extra\n"+b"a"*180+
                         b"\nkw_ink kind=text\nkw_focus stage=window\nkw_ink kind=clear")
        stream.feed_eof()
        output=io.StringIO()
        with contextlib.redirect_stderr(output):
            await _core_events(stream)
        self.assertEqual(output.getvalue(),"kw_ink kind=text\nkw_focus stage=window\n")
