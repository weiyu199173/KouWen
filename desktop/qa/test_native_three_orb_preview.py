"""No real windows, devices, provider or profile. Exact loopback QA routes."""
import contextlib
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from desktop.assistant import Assistant
from desktop.host import ASSETS,make_server
from desktop.qa.native_three_orb_preview import (
    OrbVisualHost,configure_preview,preview_assets,fixed_metric,
    verified_offline_modules,ASSET_LOCK,
)


class ThreeNativePreviewTest(unittest.TestCase):
    def test_normal_routes_not_changed_and_only_explicit_read_only_markup(self):
        self.assertNotIn("/three-orb-preview.mjs",ASSETS)
        a=preview_assets("canvas2d")
        self.assertNotIn("/orb-motion-contract.mjs",a)
        with self.assertRaises(ValueError):preview_assets("canvas2d",motion_demo=True)
        self.assertNotIn("/three-r180/three.module.min.js",a)
        self.assertNotIn("/three-orb-preview.mjs",a)
        self.assertIn(b'data-orb-preview="canvas2d"',a["/"][0])
        self.assertIn(b'src="layered-orb.js"',a["/"][0])
        self.assertIn(b'<svg class="orb-fallback" aria-hidden="true"',a["/"][0])
        self.assertIn(b'<div id="pet-quickbar" data-open="false" hidden aria-hidden="true">',a["/"][0])
        self.assertNotIn(b'<svg class="orb-fallback" hidden',a["/"][0])
        self.assertEqual(a["/layered-orb.js"][0].count(b"__kwOrbPreviewMetrics?."),2)
        self.assertNotIn("/three-orb-glass-sample.js",a)
        self.assertIn("/three-orb-glass-sample.js",preview_assets("canvas2d",glass_sample=True))
        self.assertNotIn(b'data-orb-palette',a["/"][0]);self.assertNotIn(b'data-orb-optical-edge',a["/"][0])
        with self.assertRaises(ValueError):preview_assets("canvas2d",palette="cold")
        with self.assertRaises(ValueError):preview_assets("canvas2d",quality="high")
        with self.assertRaises(ValueError):preview_assets("canvas2d",surface="smooth")
        with self.assertRaises(ValueError):preview_assets("canvas2d",surface="arbitrary")
        with self.assertRaises(ValueError):preview_assets("canvas2d",quality="invalid")
        with self.assertRaises(ValueError):preview_assets("canvas2d",optical_edge=False)
        with self.assertRaises(ValueError):preview_assets("canvas2d",palette='" onclick="bad')
        with self.assertRaises(ValueError):preview_assets("three")
        with self.assertRaises(ValueError):preview_assets("canvas2d",warmup=3,sample=5)

    def test_expanded_preview_box_fits_original_native_round_hit_and_drag_geometry(self):
        from desktop.native.linux_overlay import allocated_orb_frame,measured_orb_frame,validated_linux_layout
        from desktop.native.macos_overlay import hits
        from desktop.native.x11_pet_shape import spans
        css=preview_assets("canvas2d")["/three-orb-preview.css"][0].decode()
        self.assertIn("width:178px;height:142px;min-height:142px",css)
        self.assertIn("width:176px;height:139px",css)
        self.assertIn("width:132px;height:109px;min-height:109px",css)
        self.assertIn("width:min(132px,calc(100vw - 100px))",css)
        for work,allocation,orb in (((0,28,1440,872),(388,540),(178,142)),
                                     ((-1600,-320,1600,900),(388,540),(178,142)),
                                     ((0,0,306,340),(306,340),(132,109)),
                                     ((0,0,210,320),(210,320),(110,88))):
            l,t,w,h=work;aw,ah=allocation;ow,oh=orb
            for x,y in ((l-50,t-50),(l+w+50,t+h+50),(l+w/2,t+h/2)):
                f=allocated_orb_frame(work,(x,y),orb,allocation)
                self.assertIsNotNone(f)
                ol=f.margin_x if f.horizontal=="left" else aw-f.margin_x-ow
                ot=f.margin_y if f.vertical=="top" else ah-f.margin_y-oh
                box=[ol,ot,ol+ow,ot+oh]
                self.assertEqual(measured_orb_frame(work,(x,y),box,f),f)
                row=dict(w=aw,h=ah,scale=1,areas=[box+[min(ow,oh)/2]],focus=[],placement=17,orb=box)
                parsed=validated_linux_layout(json.dumps(row),17)
                self.assertIsNotNone(parsed)
                areas=parsed[0][2]
                self.assertTrue(hits(ol+ow/2,ot+oh/2,areas))
                self.assertFalse(hits(ol,ot,areas))
                self.assertFalse(hits(1,1,areas))
                self.assertTrue(spans(areas,1))
                self.assertIsNone(validated_linux_layout(json.dumps(row),18))
        # This is the native geometry contract on specified logical boxes,
        # not a claim that GTK has rendered/placed the revised UI.

    def test_quickbar_uses_two_original_native_hit_targets_not_the_glass_wrap(self):
        from desktop.native.linux_overlay import validated_linux_layout
        from desktop.native.macos_overlay import hits, LAYOUT_BODY
        self.assertIn("'pet-keyboard','voice','pet-tasks','stop'",LAYOUT_BODY)
        self.assertNotIn("'pet-quickbar'",LAYOUT_BODY)
        # Contract boxes at 62×28: one 1px border +2px horizontal
        # padding each side, two existing 28×26px controls; there is
        # no independently clickable outer capsule or idle rectangle.
        orb=[200,390,378,532]
        left=[108,448,136,474,13]
        right=[136,448,164,474,13]
        active=dict(w=388,h=540,scale=1,areas=[orb+[71],left,right],
                    focus=[1],placement=1,orb=orb)
        parsed=validated_linux_layout(json.dumps(active),1)
        self.assertIsNotNone(parsed)
        data,focus,_=parsed
        self.assertEqual(focus,(1,))
        self.assertTrue(hits(122,461,data[2]))
        self.assertTrue(hits(150,461,data[2]))
        self.assertFalse(hits(105,460,data[2])) # only decorative outer edge
        self.assertFalse(hits(136,448,data[2])) # rounded control gap
        self.assertFalse(hits(180,460,data[2])) # transparent carrier gap
        idle=dict(active,areas=[orb+[71]],focus=[])
        self.assertFalse(hits(122,461,validated_linux_layout(json.dumps(idle),1)[0][2]))

    def test_wrong_archive_is_never_loaded(self):
        with TemporaryDirectory() as t:
            p=Path(t)/"fake.tgz";p.write_bytes(b"synthetic")
            with self.assertRaises(ValueError):verified_offline_modules(p)
            q=Path(t)/"link.tgz";q.symlink_to(p)
            with self.assertRaises(ValueError):verified_offline_modules(q)

    @unittest.skipUnless(os.environ.get("KOUWEN_THREE_QA_ARCHIVE"),"Official local archive not supplied")
    def test_verified_actual_official_archive_and_single_preview_module(self):
        p=Path(os.environ["KOUWEN_THREE_QA_ARCHIVE"])
        a=preview_assets("three",p,5,5)
        self.assertIn("/orb-motion-contract.mjs",a)
        self.assertNotIn(b'data-orb-motion-demo',a["/"][0])
        demo=preview_assets("three",p,motion_demo=True)
        self.assertIn(b'data-orb-motion-demo="true"',demo["/"][0])
        self.assertIn(b'id="orb-motion-demo-label" role="status"',demo["/"][0])
        self.assertEqual(demo["/"][0].count(b'id="orb-motion-demo-label"'),1)
        self.assertIn(b"function command(kind,extra={},hostAck=null){return false;}",demo["/pet.js"][0])
        with self.assertRaises(ValueError):preview_assets("three",p,motion_demo="true")
        self.assertIn(b'src="/orb-preview-metrics.js"',a["/"][0])
        self.assertNotIn(b'src="/three-orb-preview.mjs"',a["/"][0])
        self.assertIn(b'<svg class="orb-fallback" hidden aria-hidden="true"',a["/"][0])
        self.assertIn(b'<div id="pet-quickbar" data-open="false" hidden aria-hidden="true">',a["/"][0])
        self.assertNotIn(b'<svg class="orb-fallback" aria-hidden="true"',a["/"][0])
        self.assertIn(b"import('/three-orb-preview.mjs')",a["/orb-preview-metrics.js"][0])
        self.assertNotIn(b'src="layered-orb.js"',a["/"][0])
        for name,(size,sha) in ASSET_LOCK.items():
            if not name.endswith(".js"):continue
            data=a["/three-r180/"+name][0]
            self.assertEqual((len(data),hashlib.sha256(data).hexdigest()),(size,sha))
        self.assertIn(b'data-orb-palette="warm"',a["/"][0])
        c=preview_assets("three",p,5,5,palette="cold")
        self.assertIn(b'data-orb-palette="cold"',c["/"][0])
        self.assertEqual(a["/"][0].replace(b'data-orb-palette="warm"',b'data-orb-palette="cold"'),c["/"][0])
        self.assertEqual({k:v for k,v in a.items() if k!="/"},{k:v for k,v in c.items() if k!="/"})
        off=preview_assets("three",p,5,5,palette="warm",optical_edge=False)
        self.assertIn(b'data-orb-optical-edge="true"',a["/"][0])
        self.assertEqual(a["/"][0].replace(b'data-orb-optical-edge="true"',b'data-orb-optical-edge="false"'),off["/"][0])
        self.assertEqual({k:v for k,v in a.items() if k!="/"},{k:v for k,v in off.items() if k!="/"})
        with self.assertRaises(ValueError):preview_assets("three",p,optical_edge="true")
        with self.assertRaises(ValueError):preview_assets("three",p,palette="arbitrary")
        self.assertIn("/layered-orb.js",a) # fallback only loads after retiring GL
        high=preview_assets("three",p,5,5,quality="high")
        self.assertNotIn(b'data-orb-quality',a["/"][0])
        self.assertIn(b'data-orb-quality="high"',high["/"][0])
        self.assertEqual(a["/"][0].replace(b'data-orb-optical-edge="true"',b'data-orb-optical-edge="true" data-orb-quality="high"'),high["/"][0])
        self.assertEqual({k:v for k,v in a.items() if k!="/"},{k:v for k,v in high.items() if k!="/"})
        smooth=preview_assets("three",p,5,5,surface="smooth")
        self.assertNotIn(b'data-orb-surface',a["/"][0])
        self.assertEqual(a["/"][0].replace(b'data-orb-optical-edge="true"',b'data-orb-optical-edge="true" data-orb-surface="smooth"'),smooth["/"][0])
        self.assertEqual({k:v for k,v in a.items() if k!="/"},{k:v for k,v in smooth.items() if k!="/"})
        both=preview_assets("three",p,5,5,quality="high",surface="smooth")
        self.assertEqual(high["/"][0].replace(b'data-orb-quality="high"',b'data-orb-quality="high" data-orb-surface="smooth"'),both["/"][0])

    @unittest.skipUnless(os.environ.get("KOUWEN_THREE_QA_ARCHIVE"),"Official local archive not supplied")
    def test_high_quality_metric_exact_owned_loopback_and_no_upshift(self):
        base=dict(stage="baseline",schema=1,status="ready",renderer="hardware",webgl2=True,
                  draws=8,callbacks=10,elapsedMs=5000,qualityEffective="balanced")
        self.assertIsNone(fixed_metric(base,"baseline"))
        self.assertIsNotNone(fixed_metric(base,"baseline","high"))
        self.assertIsNone(fixed_metric({**base,"qualityEffective":"unknown"},"baseline","high"))
        self.assertIsNone(fixed_metric({**base,"renderer":"canvas2d","webgl2":False},"baseline","high"))
        with TemporaryDirectory() as t:
            host=OrbVisualHost(Assistant(Path(t)/"fiction.sqlite3"))
            with make_server(host) as server:
                configure_preview(server,"three",Path(os.environ["KOUWEN_THREE_QA_ARCHIVE"]),5,5,quality="high")
                worker=Thread(target=server.serve_forever,daemon=True);worker.start()
                def post(payload):
                    conn=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=3)
                    try:
                        conn.request("POST","/api/qa-orb-metrics",json.dumps(payload).encode(),
                          {"Content-Type":"application/json","Origin":server.origin,"X-Xukong-Key":server.token})
                        response=conn.getresponse();response.read();return response.status
                    finally:conn.close()
                try:
                    output=io.StringIO()
                    with contextlib.redirect_stdout(output):
                        self.assertEqual(post(base),200)
                        final={**base,"stage":"final","draws":28,"callbacks":31,"elapsedMs":10000}
                        self.assertEqual(post({**final,"qualityEffective":"high"}),409)
                        self.assertEqual(post(final),200)
                    self.assertEqual([json.loads(line)["qualityEffective"] for line in output.getvalue().splitlines()],["balanced","balanced"])
                    self.assertIsNone(host.dsh)
                finally:
                    server.shutdown();worker.join(timeout=3);host.begin_shutdown()

    def test_fixed_metric_and_authenticated_local_read_only_handler(self):
        base=dict(stage="baseline",schema=1,status="ready",renderer="canvas2d",webgl2=False,
                  draws=8,callbacks=10,elapsedMs=5000)
        self.assertIsNotNone(fixed_metric(base,"baseline"))
        for bad in ({**base,"renderer":[]},{**base,"status":"wrong"},{**base,"gpu":"raw"},
                    {**base,"webgl2":True},{**base,"renderer":"software"},{**base,"draws":11},{**base,"callbacks":True}):
            self.assertIsNone(fixed_metric(bad,"baseline"))
        with TemporaryDirectory() as t:
            host=OrbVisualHost(Assistant(Path(t)/"fiction.sqlite3"))
            with make_server(host) as server:
                configure_preview(server,"canvas2d",warmup=5,sample=5)
                worker=Thread(target=server.serve_forever,daemon=True);worker.start()
                def req(url,payload=None,authorized=True):
                    conn=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=3)
                    try:
                        if payload is None:conn.request("GET",url)
                        else:conn.request("POST",url,json.dumps(payload).encode(),{
                          "Content-Type":"application/json","Origin":server.origin,
                          "X-Xukong-Key":server.token if authorized else "incorrect"})
                        r=conn.getresponse();return r.status,r.read()
                    finally:conn.close()
                try:
                    self.assertEqual(req("/")[0],200)
                    self.assertEqual(req("/three-r180/three.module.min.js")[0],404)
                    self.assertEqual(host.snapshot()["officialTextPreview"],{"available":False})
                    self.assertEqual(req("/api/command",{"kind":"text","text":"fiction"})[0],409)
                    self.assertEqual(req("/api/qa-orb-metrics",base,False)[0],404)
                    stream=io.StringIO()
                    with contextlib.redirect_stdout(stream):
                        self.assertEqual(req("/api/qa-orb-metrics",base)[0],200)
                        self.assertEqual(req("/api/qa-orb-metrics",base)[0],409)
                        self.assertEqual(req("/api/qa-orb-metrics",{**base,"stage":"final","draws":7})[0],409)
                        final={**base,"stage":"final","draws":28,"callbacks":31,"elapsedMs":10000}
                        self.assertEqual(req("/api/qa-orb-metrics",final)[0],200)
                    rows=[json.loads(line) for line in stream.getvalue().splitlines()]
                    self.assertEqual(rows,[{"kind":"orb_metrics",**base},{"kind":"orb_metrics",**final}])
                    self.assertEqual(host.command_count,1)
                    self.assertIsNone(host.dsh)
                finally:
                    server.shutdown();worker.join(timeout=3);host.begin_shutdown()


if __name__=="__main__":unittest.main()
