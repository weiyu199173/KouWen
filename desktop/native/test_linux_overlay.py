"""Pure window contracts & local Host HTTP. No display, device or model."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.request import Request, urlopen

from desktop.assistant import Assistant
from desktop.host import Host, make_server
from desktop.native.linux_overlay import prepare_startup, scoped_script
from desktop.native.macos_overlay import hits, validated_layout
from desktop.native.x11_pet_shape import spans


class WindowBoundary(unittest.TestCase):
    def test_shape_matches_original_rounded_targets_at_one_and_two_scale(self):
        # Empty outside the three permitted controls, including an orb corner.
        areas=[(20,20,80,80,30),(5,84,96,120,9)]
        for scale in (1,2):
            rects=spans(areas,scale)
            def inside(x,y):
                return any(l<=x<l+w and t<=y<t+h for l,t,w,h in rects)
            for y in range(0,122*scale):
                for x in range(0,98*scale):
                    self.assertEqual(inside(x,y),hits((x+.5)/scale,(y+.5)/scale,areas),(x,y))
        self.assertEqual(spans((),1),[])
        for bad in (0,-1,5,1.5):
            with self.assertRaises(ValueError):spans(areas,bad)
        self.assertIsNone(validated_layout('{"w":100,"h":100,"scale":2,"areas":[]}'))

    def test_visible_control_regions_keep_gaps_and_bound(self):
        orb=(260,430,358,526,48)
        buttons=[(10+i*54,445,59+i*54,493,12) for i in range(4)]
        cards=[(50,40+i*58,260,90+i*58,14) for i in range(3)]
        rects=[orb,*buttons,*cards]
        w,h,areas=validated_layout(json.dumps(dict(w=388,h=540,scale=1,areas=rects)))
        self.assertEqual((w,h,len(areas)),(388,540,8))
        self.assertTrue(hits(32,470,areas))
        self.assertFalse(hits(61,470,areas))  # actual inter-button gap
        self.assertFalse(hits(100,94,areas))  # actual inter-card gap
        self.assertFalse(hits(7,250,areas))  # no full dock rectangle
        self.assertIsNone(validated_layout(json.dumps(dict(w=388,h=540,scale=1,areas=rects+[orb]*3))))
        row=dict(w=388,h=540,scale=1,areas=rects,focus=[1,2])
        self.assertIsNotNone(validated_layout(json.dumps(row)))
        for malformed in ([False],[8],[1,1],[1,2,3]):
            self.assertIsNone(validated_layout(json.dumps(row|{'focus':malformed})))

    def test_script_guard_is_exact_and_precedes_any_listener(self):
        import subprocess
        script=scoped_script('http://127.0.0.1:47832')
        for origin,path,query,frame,count in [
                ('http://127.0.0.1:47832','/','',True,1),
                ('http://127.0.0.1:47833','/','',True,0),
                ('http://127.0.0.1:47832','/nested','',True,0),
                ('http://127.0.0.1:47832','/','?x',True,0),
                ('http://127.0.0.1:47832','/','',False,0)]:
            # Stop at the very first installed listener; never need real media.
            pre="let n=0;const window={};window.top=" + ("window" if frame else "{}") + ";const location=" + json.dumps(
                dict(origin=origin,pathname=path,search=query)) + ";function addEventListener(){n++;throw 42;}"
            subprocess.run(['node','-e',pre+"try{"+script+"}catch(e){if(e!==42)throw e;}if(n!=="+str(count)+")process.exit(2)"],check=True)
        with self.assertRaises(ValueError):scoped_script('https://not-this-host.invalid')

    def test_no_x_server_no_fake_web_fallback(self):
        with patch.dict(os.environ,{},clear=True),patch('sys.platform','linux'):
            with self.assertRaisesRegex(RuntimeError,'XWayland'):prepare_startup()

    def test_normal_offline_host_has_an_honest_receipt(self):
        with TemporaryDirectory() as t:
            host=Host(Assistant(Path(t)/'synthetic.sqlite3'))
            with make_server(host) as server:
                worker=Thread(target=server.serve_forever,daemon=True);worker.start()
                try:
                    req=Request(server.origin+'/api/command',method='POST',data=json.dumps(
                        {'kind':'text','text':'DSH 虚构测试板','dshDisplay':{'taskId':'b'*32,'revision':8}}
                    ).encode(),headers={'Origin':server.origin,'X-Xukong-Key':server.token,'Content-Type':'application/json'})
                    with urlopen(req,timeout=5) as res:self.assertEqual(json.load(res),{'ok':True,'dshDisplay':'not_connected'})
                    self.assertIsNone(host._dsh_task);self.assertEqual(host.snapshot()['phase'],'error')
                    self.assertIn('没有连接',host.snapshot()['detail'])
                finally:host.begin_shutdown();server.shutdown();worker.join(2)


class CompactKeyboardPlacement(unittest.TestCase):
    def test_compact_editor_avoids_ball_and_clamps_at_workarea_edge(self):
        from desktop.native.linux_overlay import compact_keyboard_origin
        work=(0,28,1440,872)
        self.assertEqual(compact_keyboard_origin(work,(720,464,142),(280,36)),(580,349))
        self.assertEqual(compact_keyboard_origin(work,(60,104,142),(280,36)),(0,183))
        self.assertEqual(compact_keyboard_origin(work,(1370,850,142),(280,36)),(1160,735))
        self.assertIsNone(compact_keyboard_origin(work,(720,464,142),(2000,36)))
