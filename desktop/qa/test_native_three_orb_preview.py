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
        self.assertNotIn("/three-r180/three.module.min.js",a)
        self.assertNotIn("/three-orb-preview.mjs",a)
        self.assertIn(b'data-orb-preview="canvas2d"',a["/"][0])
        self.assertIn(b'src="layered-orb.js"',a["/"][0])
        self.assertEqual(a["/layered-orb.js"][0].count(b"__kwOrbPreviewMetrics?."),2)
        self.assertNotIn("/three-orb-glass-sample.js",a)
        self.assertIn("/three-orb-glass-sample.js",preview_assets("canvas2d",glass_sample=True))
        with self.assertRaises(ValueError):preview_assets("three")
        with self.assertRaises(ValueError):preview_assets("canvas2d",warmup=3,sample=5)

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
        self.assertIn(b'src="/three-orb-preview.mjs"',a["/"][0])
        self.assertNotIn(b'src="layered-orb.js"',a["/"][0])
        for name,(size,sha) in ASSET_LOCK.items():
            if not name.endswith(".js"):continue
            data=a["/three-r180/"+name][0]
            self.assertEqual((len(data),hashlib.sha256(data).hexdigest()),(size,sha))
        self.assertIn("/layered-orb.js",a) # fallback only loads after retiring GL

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
