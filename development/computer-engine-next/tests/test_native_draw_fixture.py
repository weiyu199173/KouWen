import unittest
from computer_engine.platform.ink_projection import FrameMapping
from computer_engine.platform.native_draw import prepare_draw,render_draw
class NativeDrawTests(unittest.TestCase):
    def test_original_parser_and_geometry(self):
        f=FrameMapping('a',7,(100,80),(-200.,30.,200.,160.),((-200.,30.,200.,160.),))
        self.assertEqual(prepare_draw('circle 10 20 5',f).place.rect,(-189.,61.,20.,20.))
        self.assertEqual(prepare_draw('box 10 20 5 10',f).place.rect,(-180.,70.,10.,20.))
        self.assertEqual(prepare_draw('pen 1 1 2 2 4 0',f).place.points,((-197.,33.),(-193.,37.),(-185.,37.)))
        self.assertIsNone(prepare_draw('line 1 1 1 1',f))
        self.assertIsNone(prepare_draw('click 10 20',f))
        self.assertEqual(prepare_draw('answer "你好"',f).command.args['text'],'你好')
        self.assertIsNone(prepare_draw('erase @a',f).place)
        self.assertIsNone(prepare_draw('clear',f).place)
        class Table(dict):table='T'
        table=Table({2:{'role':'button'}})
        self.assertEqual(prepare_draw('box #2 "Save"',f,element={'table':'T','n':2},element_table=table,resolve_element=lambda *_:(-180.,50.,40.,20.)).place.rect,(-184.,46.,48.,28.))
        self.assertIsNone(prepare_draw('box #2 "Save"',f,element={'table':'old','n':2},element_table=table,resolve_element=lambda *_:(-180.,50.,40.,20.)))
        class N:
            def apply_draw(self,r):return False
        self.assertFalse(render_draw(prepare_draw('clear',f),N()))
