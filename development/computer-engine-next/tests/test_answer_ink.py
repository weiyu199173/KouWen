"""Geometry, capability and isolation only. No provider or native success stubs."""
from types import SimpleNamespace
import unittest
from computer_engine.runtime.answer_overlay import commands, plan_lines, actual_receipt
from computer_engine.runtime.c3_display_mark import C3_ANNOTATION_CAPABILITY, C3_TEXT_CAPABILITY
from freefall.commands import NORM1000

class AnswerInk(unittest.TestCase):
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
