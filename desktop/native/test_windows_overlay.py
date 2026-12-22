import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from .windows_projection import PointerLease, exact_origin, exact_target, shared_art, sprite, windows_point_space

ART = Path(__file__).parents[1]/"pet"/"web"/"index.html"

def state(tid="abc",phase="acting"):
    return {"phase":phase,"taskId":tid}

def record(**kw):
    return {"space":"windows-uia-physical","screen_x":-1911.25,"screen_y":2.75,
            "stage":"target","taskId":"abc","seq":1,**kw}

class Projection(unittest.TestCase):
    def test_rejects_webengine_debug_before_native_boot(self):
        from . import windows_overlay
        server = SimpleNamespace(origin="http://127.0.0.1:8008", token="A"*43)
        for key, val in (("QTWEBENGINE_REMOTE_DEBUGGING", "9222"),
                         ("QTWEBENGINE_DISABLE_SANDBOX", "1"),
                         ("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox")):
            with self.subTest(key=key), patch.object(windows_overlay.sys, "platform", "win32"), patch.dict(os.environ, {key:val}, clear=True), patch.object(windows_overlay, "prepare_dpi") as dpi:
                with self.assertRaisesRegex(RuntimeError, "安全覆盖"):
                    windows_overlay.run(server)
                dpi.assert_not_called()

    def test_loopback_only(self):
        key="A"*43
        self.assertEqual(exact_origin("http://127.0.0.1:8008",key),8008)
        for url in ("http://127.0.0.1:0","http://127.0.0.1:65536","http://127.0.0.1:8008/",
                    "https://127.0.0.1:8008","http://localhost:8008","http://127.0.0.1:8008@somewhere",
                    "http://127.0.0.1:8008#test","file://abc"):
            with self.subTest(url=url), self.assertRaises(RuntimeError): exact_origin(url,key)
        with self.assertRaises(RuntimeError): exact_origin("http://127.0.0.1:8008","too-short")
    def test_exact_pointer_space(self):
        self.assertEqual(exact_target(state(),record()),("abc",1,-1911,3,"target"))
        for bad in ({"space":"windows-uia-screen"},{"space":"macos-ax-screen"},{"stage":"pretend"},
                    {"screen_x":True},{"screen_x":float("inf")},{"screen_y":float("nan")},
                    {"screen_x":-1e30},{"taskId":"wrong"},{"seq":False}):
            with self.subTest(bad=bad): self.assertIsNone(exact_target(state(),record(**bad)))
        self.assertIsNone(exact_target(state(phase="stopping"),record()))
        self.assertIsNone(exact_target(state(phase="done"),record()))
    def test_sequence_lease(self):
        l=PointerLease()
        self.assertIsNotNone(l.get(state(),record(),0.0))
        self.assertIsNotNone(l.get(state(),record(),1.6))
        self.assertIsNone(l.get(state(),record(),2.0))
        self.assertIsNone(l.get(state(),record(seq=0),2.0))
        self.assertIsNotNone(l.get(state(),record(seq=2,stage="invoked"),2.1))
        self.assertIsNone(l.get(state(),record(seq=2,stage="invoked"),2.6))
        self.assertIsNone(l.get(state(phase="paused"),record(seq=3),2.6))
        self.assertIsNotNone(l.get(state("next"),record(seq=1,taskId="next"),2.6))
    def test_art_from_shared_source(self):
        art=ART.read_text(encoding="utf8")
        defs,ptr=shared_art(art)
        idle=sprite(defs,ptr,"idle")
        listen=sprite(defs,ptr,"listening")
        error=sprite(defs,ptr,"error")
        cursor=sprite(defs,ptr,"acting",use_pointer=True)
        self.assertIn(b"#ffca78",idle)
        self.assertIn(b"viewBox=\"0 0 100 96\"",cursor)
        self.assertIn(b"M1 1l9 34",cursor)
        self.assertNotIn(b"<use",cursor)
        self.assertNotEqual(idle,listen)
        self.assertNotEqual(idle,error)

class QtRender(unittest.TestCase):
    def test_alpha_in_real_renderer(self):
        try:
            from PySide6.QtCore import QByteArray,QRectF,Qt
            from PySide6.QtGui import QImage,QPainter
            from PySide6.QtSvg import QSvgRenderer
        except ImportError: self.skipTest("Qt not installed")
        defs,ptr=shared_art(ART.read_text(encoding="utf8"))
        for phase,use_pointer in (("idle",False),("listening",False),("acting",True),("error",False)):
            renderer=QSvgRenderer(QByteArray(sprite(defs,ptr,phase,use_pointer=use_pointer)))
            self.assertTrue(renderer.isValid())
            im=QImage(128,112,QImage.Format.Format_ARGB32_Premultiplied)
            im.fill(Qt.GlobalColor.transparent)
            p=QPainter(im);renderer.render(p,QRectF(0,0,128,112));p.end()
            self.assertEqual(im.pixelColor(127,111).alpha(),0)
            self.assertGreater(im.pixelColor(64,56).alpha(),0)

if __name__ == "__main__": unittest.main()

