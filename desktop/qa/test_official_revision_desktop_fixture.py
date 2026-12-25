"""Actual local fake receiver + explicit isolated launch-plan regressions.
No official executable, real microphone, user display or real network.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread,Lock
from types import SimpleNamespace
from http.client import HTTPConnection
import json,socket,struct,unittest
from unittest.mock import patch
from desktop.qa import native_official_revision_desktop_fixture as f


def pcm(n,value):
    wave=struct.pack("<4sI4s4sIHHIIHH4sI",b"RIFF",36+n*960,b"WAVE",b"fmt ",16,1,1,16000,32000,2,16,b"data",n*960)
    return wave+struct.pack("<h",value)*(n*480)


def multipart(wave):
    boundary=b"dsh-speech-abcd-ef"
    return "multipart/form-data; boundary="+boundary.decode(),b"--"+boundary+b'\r\nContent-Disposition: form-data; name="file"; filename="recording.wav"\r\nContent-Type: audio/wav\r\n\r\n'+wave+b"\r\n--"+boundary+b"--\r\n"


def message(revision):
    return {"model":"deepseek-flash","stream":True,"max_tokens":1024,"thinking":{"type":"disabled"},
            "system":f.PERSONA,"messages":[{"role":"user","content":[{"type":"text","text":x} for x in ([f.FIRST] if revision==1 else [f.FIRST,f.SECOND])]}]}


class OwnedReceiver(unittest.TestCase):
    def prepare(self):
        self.srv=f.OwnedModelReceiver()
        t=Thread(target=self.srv.serve_forever,kwargs={"poll_interval":.025},daemon=True);t.start()
        self.addCleanup(lambda:(self.srv.release.set(),self.srv.shutdown(),self.srv.server_close(),t.join(2)))
        self.sid="session-"+"a"*32
        self.srv.link=SimpleNamespace(session_id=self.sid)
        self.srv.pair=SimpleNamespace(_lock=Lock(),_pending=None,_source_current=lambda r:r is self.srv.pair._pending)
    def request(self,method,path,body=None,headers=None):
        c=HTTPConnection("127.0.0.1",self.srv.server_port,timeout=3)
        try:
            c.request(method,path,body=body,headers=headers or {})
            with c.getresponse() as r:return r.status,r.read()
        finally:c.close()
    def asr(self,revision,value):
        wave=pcm(12,value);self.srv.pair._pending=SimpleNamespace(wav=wave,revision=revision)
        content,body=multipart(wave)
        code,response=self.request("POST","/v1/tools/asr",body,{"Content-Type":content,"Authorization":"Bearer "+f.FIXTURE_KEY})
        self.assertEqual(code,200)
        self.assertEqual(json.loads(response),{"text":f.FIRST if revision==1 else f.SECOND,"duration_ms":360})
    def test_exact_owned_receiver_two_asr_and_old_actual_transport_close(self):
        self.prepare()
        code,meta=self.request("GET","/models",headers={"x-api-key":f.FIXTURE_KEY})
        self.assertEqual(code,200);self.assertEqual(json.loads(meta)["data"][0]["id"],"deepseek-flash")
        self.asr(1,123)
        data=f._json_bytes(message(1));h=(f"POST /v1/messages HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\n"
            f"x-api-key: {f.FIXTURE_KEY}\r\nx-deepseek-harness-session-id: {self.sid}\r\nContent-Length: {len(data)}\r\n\r\n").encode()
        old=socket.create_connection(("127.0.0.1",self.srv.server_port),timeout=3);self.addCleanup(old.close)
        old.sendall(h+data);self.assertTrue(self.srv.first_entered.wait(2))
        self.assertFalse(self.srv.first_peer_closed.is_set())
        self.asr(2,-234);old.shutdown(socket.SHUT_RDWR);old.close()
        self.assertTrue(self.srv.first_peer_closed.wait(2))
        code,response=self.request("POST","/v1/messages",f._json_bytes(message(2)),{"Content-Type":"application/json",
            "x-api-key":f.FIXTURE_KEY,"x-deepseek-harness-session-id":self.sid})
        self.assertEqual(code,200);self.assertIn(f.ANSWER,response.decode())
        self.assertEqual(self.srv.facts(),dict(asrAttempts=2,asrValidated=2,modelPosts=2,modelValidated=2,modelCompleted=1,
                                              metadataGets=1,rejectedLocalRequests=0,oldPeerClosed=True,sameWireSession=True))
    def test_wrong_audio_and_foreign_extra_body_rejected(self):
        self.prepare()
        self.srv.pair._pending=SimpleNamespace(wav=pcm(12,123),revision=1)
        content,body=multipart(pcm(12,456))
        code,_=self.request("POST","/v1/tools/asr",body,{"Authorization":"Bearer "+f.FIXTURE_KEY,"Content-Type":content})
        self.assertEqual(code,409)
        b=message(1);b["messages"][0]["content"].append({"type":"text","text":"foreign fixture"})
        self.assertFalse(f._model_body(b,1))
        self.assertEqual(self.srv.facts()["asrValidated"],0)
        self.assertEqual(self.srv.facts()["modelPosts"],0)
    def test_wav_requires_one_exact_canonical_file(self):
        wave=pcm(12,111);ct,body=multipart(wave)
        self.assertEqual(f._wav_part(ct,body),wave)
        self.assertIsNone(f._wav_part(ct,body+b"\r\n"))
        self.assertIsNone(f._wav_part(ct,body.replace(b"audio/wav",b"audio/mp3")))
        bad=bytearray(wave);bad[8:12]=b"BAD!"
        self.assertIsNone(f._wav_part(*multipart(bad)))


class PrivateLaunchPlan(unittest.TestCase):
    def test_only_private_source_artifact_work_and_fresh_etc(self):
        with TemporaryDirectory(dir="/tmp") as local:
            root=Path(local);src=root/"src";src.mkdir();artifact=root/"verified-test-placeholder.AppImage";artifact.touch()
            argv=f._outer_command(root,src,artifact)
            for flag in ("--unshare-net","--unshare-pid","--unshare-ipc","--clearenv","--die-with-parent"):self.assertIn(flag,argv)
            self.assertNotIn("--no-sandbox",argv);self.assertNotIn("DISPLAY",argv);self.assertNotIn("WAYLAND_DISPLAY",argv)
            self.assertNotIn("DBUS_SESSION_BUS_ADDRESS",argv)
            self.assertIn(str(f.INNER_SOURCE),argv);self.assertIn(str(f.INNER_APP),argv)
            self.assertIn(str(f.INNER_ROOT),argv);self.assertIn(str(root/"etc"),argv)
            self.assertEqual((root/"etc/resolv.conf").read_bytes(),b"")
            self.assertNotIn("/home/",(root/"etc/passwd").read_text())
            self.assertFalse((root/"work/home").exists()) # created only inside isolated runner
    def test_real_default_environment_cannot_enter_inner_fixture(self):
        self.assertFalse(f._inner_isolation())
    def test_fixture_patch_never_selects_pair_before_official_install(self):
        p=f._fixture_patch("http://127.0.0.1:1234")
        self.assertFalse(any(row["id"]=="kouwen-companion-bridge" for row in p))
        self.assertEqual(f._fixture_patch("http://127.0.0.1:1234",installed=True)[-1],
            {"id":"kouwen-companion-bridge","config":{"fixtureOrigin":"http://127.0.0.1:1234"}})

    def test_verify_exact_installed_bundle_preserves_private_manifest_fields(self):
        import shutil
        with TemporaryDirectory(dir="/tmp") as local:
            profile=Path(local);bundle=profile/"node_modules"/f.COMPANION;bundle.mkdir(parents=True)
            original=f.REPO/"packages/dsh-companion-bridge";manifest=json.loads((original/"package.json").read_bytes())
            for name in ("package.json",*manifest["files"]):shutil.copyfile(original/name,bundle/name)
            info={"name":"dsh-profile-desktop","private":True,"dependencies":{f.COMPANION:"file:fixture.tgz"},
                  "dsh":{"profile":{"bundles":["@deepseek-ai/dsh-base","@deepseek-ai/dsh-web-app","@deepseek-ai/dsh-desktop-host",f.COMPANION]}},
                  "otherFixtureMetadata":"preserved"}
            (profile/"package.json").write_text(json.dumps(info))
            self.assertTrue(f._verify_install(profile,f.REPO))
            actual=json.loads((profile/"package.json").read_text())
            self.assertEqual(actual["dependencies"],info["dependencies"])
            self.assertEqual(actual["otherFixtureMetadata"],"preserved")
            self.assertEqual(actual["dsh"]["profile"]["bundles"],info["dsh"]["profile"]["bundles"]+[f.VOICE_BUNDLE])
            self.assertTrue(f._verify_install(profile,f.REPO)) # exact same once selection
            self.assertEqual(json.loads((profile/"package.json").read_text()),actual)
            (bundle/"index.mjs").write_text("changed synthetic fixture")
            with self.assertRaises(RuntimeError):f._verify_install(profile,f.REPO)
            self.assertEqual(json.loads((profile/"package.json").read_text()),actual)
    def test_signed_ready_is_only_the_provider_availability_not_audio_consent(self):
        with TemporaryDirectory(dir="/tmp") as local:
            root=Path(local);secret="a"*64;path=root/"speech-provider-status.json"
            data={"kind":"speech-provider-status","ready":True,"proof":f._mac(secret,["kouwen-speech-provider-status-v1",True])}
            f._write_private(path,data);path.chmod(0o600)
            with patch.object(f.DshGateway,"_natural_leader_exited",return_value=False):
                self.assertTrue(f._ready(root,secret,object(),.1))
                data["proof"]="0"*64;f._write_private(path,data)
                self.assertFalse(f._ready(root,secret,object(),.1))


if __name__=="__main__":unittest.main()
