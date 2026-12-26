"""Exact original CompanionHost + loopback HTTP; substituted official peer.

The actual user profile, official app, model, microphone and native GUI
are not used. The test deliberately checks production-shaped Host receipts
and not a fixed animation script or fabricated renderer-side authority.
"""
import contextlib
import http.client
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time
from types import MappingProxyType
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.assistant.official_desktop_link import OfficialDesktopLink
from desktop.host import ASSETS, WEB, Handler, make_server
from desktop.pet.three_renderer import PairedThreeAssets,PairedThreeHandler,prepare_paired_three_assets
from desktop.qa.native_official_companion_text import CompanionHost,configure_paired_three
from desktop.qa import native_official_companion_text as launcher


class ActualPairedThree(unittest.TestCase):
    def test_invalid_renderer_or_archive_refuses_before_official_process(self):
        base=["preview","--appimage","/fiction.AppImage","--official-dsh-home","/fiction-profile",
              "--confirmed-one-official-text-preview","--existing-official-app-normally-exited"]
        for args in (["--orb-renderer","three"],["--three-archive","/fiction.tgz"],["--orb-quality","high"],["--orb-quality","balanced"]):
            with patch("sys.argv",base+args),patch.object(launcher,"_image_issue",side_effect=AssertionError("must reject before image")),patch.object(launcher.subprocess,"Popen",side_effect=AssertionError("no real app")):
                self.assertEqual(launcher.main(),2)
        with tempfile.TemporaryDirectory() as tmp:
            fake=Path(tmp)/"fake.tgz";fake.write_bytes(b"bad archive")
            with patch("sys.argv",base+["--orb-renderer","three","--three-archive",str(fake),"--orb-quality","high"]),patch.object(launcher,"_image_issue",return_value=None),patch.object(launcher.subprocess,"Popen",side_effect=AssertionError("no real app")),contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(launcher.main(),2)

    def test_quality_launch_choice_is_forwarded_before_any_pair_or_app(self):
        base=["preview","--appimage","/fiction.AppImage","--official-dsh-home","/fiction-profile-does-not-exist",
              "--confirmed-one-official-text-preview","--existing-official-app-normally-exited",
              "--orb-renderer","three","--three-archive","/fiction.tgz"]
        for args,wanted in (([],"balanced"),(["--orb-quality","balanced"],"balanced"),(["--orb-quality","high"],"high")):
            with self.subTest(wanted=wanted),patch("sys.argv",base+args),patch.object(launcher,"_image_issue",return_value=None),patch.object(launcher.subprocess,"Popen",side_effect=AssertionError("no real app")),patch("desktop.pet.three_renderer.prepare_paired_three_assets",return_value=object()) as prepare:
                self.assertEqual(launcher.main(),2) # fictional profile rejected
                prepare.assert_called_once_with(Path("/fiction.tgz"),quality=wanted)

    @unittest.skipUnless(os.environ.get("KOUWEN_THREE_QA_ARCHIVE"),"Official local archive not supplied")
    def test_exact_runtime_assets_and_normal_host_gate(self):
        plan=prepare_paired_three_assets(Path(os.environ["KOUWEN_THREE_QA_ARCHIVE"]))
        self.assertIs(PairedThreeHandler.do_POST,Handler.do_POST)
        self.assertNotIn("/three-orb-size.css",ASSETS)
        self.assertNotIn("/orb-motion-contract.mjs",ASSETS)
        self.assertNotIn("/pet.js",plan.resources)
        self.assertNotIn("/three-orb-preview.css",plan.resources)
        self.assertNotIn("/api/state",plan.resources)
        html=plan.resources["/"][0].decode()
        old=(WEB/"index.html").read_text()
        recovered=(html.replace(' data-orb-preview="three" data-orb-runtime="paired" data-orb-palette="warm" data-orb-optical-edge="true"',"")
                   .replace('<svg class="orb-fallback" hidden aria-hidden="true"','<svg class="orb-fallback" aria-hidden="true"')
                   .replace('<link rel="stylesheet" href="/three-orb-size.css"><script defer src="/orb-preview-metrics.js"></script>',
                            '<script defer src="layered-orb.js"></script>'))
        self.assertEqual(recovered,old)
        archive=Path(os.environ["KOUWEN_THREE_QA_ARCHIVE"])
        high=prepare_paired_three_assets(archive,quality="high")
        self.assertEqual(set(high.resources),set(plan.resources))
        for path in plan.resources:
            if path!="/":self.assertEqual(high.resources[path],plan.resources[path],path)
        self.assertEqual(high.resources["/"][0].decode(),
            html.replace(' data-orb-optical-edge="true">',' data-orb-optical-edge="true" data-orb-quality="high">',1))
        for disabled in ("data-orb-motion-demo","data-orb-warm","data-orb-sample","data-orb-surface"):
            self.assertNotIn(disabled,high.resources["/"][0].decode())
        self.assertNotIn('data-orb-quality',html)
        with self.assertRaises(ValueError):prepare_paired_three_assets(archive,quality="arbitrary")
        self.assertNotIn("data-orb-motion-demo",html)
        self.assertNotIn("data-orb-warm",html)
        self.assertNotIn("data-orb-sample",html)
        self.assertIn('id="stop"',html)
        self.assertIn('id="voice"',html)
        self.assertNotIn("#stop",plan.resources["/three-orb-size.css"][0].decode())
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp);pair=directory/"pair";pair.mkdir(mode=0o700)
            g=OfficialDesktopLink(pair,"e"*64,object(),fixture=True)
            h=CompanionHost(Assistant(directory/"state.sqlite3"),dsh=g,dsh_text_only=True,plain_keyboard=True)
            with make_server(h) as ordinary:
                self.assertIs(ordinary.RequestHandlerClass,Handler)
                worker=threading.Thread(target=ordinary.serve_forever,daemon=True);worker.start()
                def get(path):
                    c=http.client.HTTPConnection("127.0.0.1",ordinary.server_port,timeout=4)
                    try:
                        c.request("GET",path);r=c.getresponse();return r.status,r.read()
                    finally:c.close()
                try:
                    self.assertEqual(get("/"),(200,(WEB/"index.html").read_bytes()))
                    self.assertEqual(get("/three-orb-size.css")[0],404)
                    self.assertEqual(get("/orb-motion-contract.mjs")[0],404)
                finally:ordinary.shutdown();worker.join(3)
            with make_server(h) as server:
                with self.assertRaises(ValueError):
                    configure_paired_three(server,PairedThreeAssets(MappingProxyType({"/api/state":(b"fake","text/javascript")}),object()))
                configure_paired_three(server,plan)
                self.assertIs(server.RequestHandlerClass,PairedThreeHandler)
                with self.assertRaises(ValueError):configure_paired_three(server,plan)
            h.begin_shutdown()

    @unittest.skipUnless(os.environ.get("KOUWEN_THREE_QA_ARCHIVE"),"Official local archive not supplied")
    def test_actual_p7_host_progress_reply_and_stop_through_same_original_http(self):
        plan=prepare_paired_three_assets(Path(os.environ["KOUWEN_THREE_QA_ARCHIVE"]),quality="high")
        for stop in (False,True):
            with self.subTest(stop=stop),tempfile.TemporaryDirectory() as tmp:
                directory=Path(tmp);pair=directory/"pair";pair.mkdir(mode=0o700)
                # Exact official class and original local permission/Host;
                # only the official exchange is substituted at ask.
                g=OfficialDesktopLink(pair,"e"*64,object())
                core=CompanionHost(Assistant(directory/"state.sqlite3"),dsh=g,dsh_text_only=True,plain_keyboard=True)
                entered=threading.Event();to_model=threading.Event();model=threading.Event();release=threading.Event();retired=threading.Event();calls=[]
                def fake_peer(owner,request_id,text,admit,*,task_id,revision,current,on_progress,**other):
                    if other or not (current() and admit() and current()):raise RuntimeError("retired")
                    calls.append((task_id,revision,text));g.session_id="session-"+"a"*32
                    with g._lock:g._scope=(task_id,revision)
                    try:
                        on_progress("handoff");entered.set()
                        if not to_model.wait(4) or not current():raise RuntimeError("retired")
                        on_progress("sdk_received");on_progress("model_step");model.set()
                        if not release.wait(4):raise RuntimeError("deadline")
                        # A deliberately late synthetic answer still must be
                        # refused by original Host when local Stop revoked it.
                        if current():g.model_posts=1;on_progress("text_formed")
                        return "synthetic exact official response"
                    finally:retired.set()
                with patch.object(g,"ask",side_effect=fake_peer),make_server(core) as server:
                    configure_paired_three(server,plan)
                    worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
                    def req(path,payload=None,auth=True,valid_host=True):
                        c=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=5)
                        headers={"Host":server.origin.removeprefix("http://") if valid_host else "invalid.local",
                                 "X-Xukong-Key":server.token if auth else "incorrect","Origin":server.origin,"Content-Type":"application/json"}
                        try:
                            c.request("GET" if payload is None else "POST",path,None if payload is None else json.dumps(payload).encode(),headers)
                            r=c.getresponse();return r.status,r.read()
                        finally:c.close()
                    def state():
                        status,data=req("/api/state");self.assertEqual(status,200);return json.loads(data)
                    def frames(s,gates=None):return {"state":s,"gates":dict(connected=True,**(gates or {}))}
                    try:
                        self.assertEqual(req("/pet.js")[1],(WEB/"pet.js").read_bytes())
                        self.assertEqual(req("/bridge.js")[1],(WEB/"bridge.js").read_bytes())
                        self.assertEqual(req("/task-briefing.js")[1],(WEB/"task-briefing.js").read_bytes())
                        self.assertEqual(req("/")[1],plan.resources["/"][0])
                        self.assertIn(b'data-orb-quality="high"',plan.resources["/"][0])
                        self.assertEqual(req("/three-r180/three.module.min.js")[0],200)
                        self.assertEqual(req("/three-orb-size.css",valid_host=False)[0],404)
                        self.assertEqual(req("/three-orb-preview.css")[0],404)
                        self.assertEqual(req("/api/state",auth=False)[0],404)
                        self.assertEqual(req("/api/qa-orb-metrics",{"fiction":True})[0],404)
                        self.assertEqual(req("/api/command",{"kind":"orb_motion","mode":"acting"})[0],409)
                        start=state()
                        self.assertEqual(start["officialTextPreview"],{"available":True})
                        events=[frames(start)]
                        self.assertEqual(req("/api/command",{"kind":"text","text":"synthetic current task"},auth=False)[0],404)
                        self.assertEqual(calls,[])
                        self.assertEqual(req("/api/command",{"kind":"text","text":"synthetic current task"})[0],200)
                        self.assertTrue(entered.wait(4))
                        waiting=state();events.append(frames(waiting))
                        f=waiting["dshTextTurn"]
                        self.assertEqual(f["status"],"waiting")
                        self.assertEqual(f["events"][-1]["stage"],"handoff")
                        to_model.set();self.assertTrue(model.wait(4))
                        thinking=state();events.append(frames(thinking))
                        self.assertEqual(thinking["dshTextTurn"]["events"][-1]["stage"],"model_step")
                        if stop:
                            scope={"taskId":f["taskId"],"revision":f["revision"]}
                            events.append(frames(thinking,{"stop":{**scope,"status":"requested"}}))
                            status,raw=req("/api/command",{"kind":"dsh_stop",**scope})
                            self.assertEqual(status,200);self.assertTrue(json.loads(raw)["ok"])
                            events.append(frames(state(),{"stop":{**scope,"status":"local_revoked"}}))
                            release.set();self.assertTrue(retired.wait(4))
                            events.append(frames(state(),{"stop":{**scope,"status":"local_revoked"}}))
                            self.assertTrue(g._cancel.is_set())
                            self.assertEqual(g.model_posts,0)
                        else:
                            release.set();self.assertTrue(retired.wait(4))
                            until=time.monotonic()+4
                            while time.monotonic()<until:
                                terminal=state()
                                if terminal["phase"]=="done":break
                                time.sleep(.02)
                            self.assertEqual(terminal["dshTextTurn"]["status"],"reply")
                            events.append(frames(terminal));events.append(frames(terminal))
                            self.assertEqual(g.model_posts,1)
                        self.assertEqual(len(calls),1)
                        self.assertEqual(req("/api/command",{"kind":"text","text":"second synthetic task"})[0],409)
                        # Apply the ACTUAL renderer reducer to the authentic
                        # original Host HTTP snapshots (entirely synthetic
                        # content). Gates match existing local JS ACK logic.
                        script="""import fs from 'node:fs';import briefing from './desktop/pet/web/task-briefing.js';
import {createOrbMotionProjection} from './desktop/pet/experiments/orb-motion-contract.mjs';
const p=createOrbMotionProjection(briefing),rows=JSON.parse(fs.readFileSync(0,'utf8'));
console.log(JSON.stringify(rows.map(x=>p.update(x.state,x.gates))));"""
                        result=subprocess.run(["node","--input-type=module","-e",script],input=json.dumps(events),text=True,capture_output=True,check=True,timeout=6)
                        out=json.loads(result.stdout)
                        self.assertEqual([x["mode"] for x in out],["standby","waiting","thinking"]+
                          (["stopping","stopped","stopped"] if stop else ["complete","complete"]))
                        self.assertEqual([x["completion"] for x in out],[0]*len(out) if stop else [0,0,0,1,1])
                        self.assertTrue(all(set(x)=={"mode","transition","completion"} for x in out))
                    finally:
                        to_model.set();release.set();server.shutdown();worker.join(3);core.begin_shutdown()


if __name__=="__main__":unittest.main()
