"""Real original private peer + actual official auth/runtime and 127 TLS.
Synthetic frame pixels only; no real credential, provider, screen or input."""
import io,os,signal,shutil,socket,subprocess,tempfile,time,unittest,secrets,json
from pathlib import Path
from PIL import Image
from desktop.assistant import Assistant,delegation
from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
from desktop.assistant.official_root_model import OfficialRootModelLink
from desktop.assistant.root_intent import RootIntent
from desktop.control.loop import Frame
from desktop.control.readback import TargetScope
from .__main__ import Stop,cancellable
from .official_vision import OfficialRootVisionLink

class OfficialVisualCarrier(unittest.TestCase):
    def test_actual_pair_and_original_fresh_owner_guard_two_inline_frames(self):
        modules=os.environ.get("KOUWEN_VISUAL_AUTH_FIXTURE")
        if not modules or not Path(modules).is_dir() or not shutil.which("node"):self.skipTest("locked public auth/model fixture unavailable")
        with tempfile.TemporaryDirectory(prefix="kw-root-visual-") as td:
            root=Path(td).resolve()
            try:
                with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as p:p.bind(str(root/"probe.sock"))
                (root/"probe.sock").unlink()
            except PermissionError:self.skipTest("isolated environment does not allow AF_UNIX")
            secret=secrets.token_hex(32)
            script=Path(__file__).resolve().parents[2]/"packages/dsh-ordinary/root-visual-auth-official-fixture.mjs"
            process=subprocess.Popen(["/bin/sh","-c",'node "$1" "$2" "$3" & wait',"fixture",str(script),modules,str(root)],
                start_new_session=True,env={"PATH":os.environ["PATH"],"FICTIONAL_ROOT_TEST_SECRET":secret},stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            try:
                ordinary=OfficialOrdinaryLink(root,secret,process,fixture=True)
                model=OfficialRootModelLink(ordinary);vision=OfficialRootVisionLink(model)
                until=time.monotonic()+10
                while not vision.available() and process.poll() is None and time.monotonic()<until:time.sleep(.02)
                self.assertTrue(vision.available(), "actual official pair did not mount configured visual route")
                self.assertFalse((root/"fixture-visual-post-count").exists())
                i=RootIntent("1"*24,"fictional actual visual request",visual=True)
                ans=model.run(i,lambda:True);prop=i.parse(ans.get("text"))
                self.assertEqual(prop.kind,"visual")
                app=Assistant(root/"state.sqlite3")
                task=delegation.start(app,"fictional",prop.goal)
                self.addCleanup(delegation.revoke,app,task)
                r=vision.bind(app,task,(i,prop));stop=Stop()
                visual=r.model(stop,task,lambda:delegation.responsive(app,task))
                visual._page_witness=lambda:delegation.current(app,task)
                held=[None]
                decide=cancellable(visual,stop,lambda f:f is held[0] and delegation.current(app,task))
                scope=TargetScope(8,1,96,72,32)
                def frame(color):
                    out=io.BytesIO();Image.new("RGB",(96,72),color).save(out,"PNG")
                    return Frame(out.getvalue(),96,72,55,time.monotonic(),target_scope=scope)
                held[0]=frame("blue")
                first=json.loads(decide(task.goal,held[0],()))
                self.assertEqual(first["action"],"click")
                self.assertEqual((root/"fixture-visual-post-count").read_text(),"1")
                held[0]=frame("green")
                second=json.loads(decide(task.goal,held[0],({"submitted":first,"pixelsChanged":True,"verified":False},)))
                self.assertEqual(second["action"],"done")
                self.assertEqual((root/"fixture-visual-post-count").read_text(),"2")
                with self.assertRaises((PermissionError,RuntimeError,ValueError)):decide(task.goal,held[0],())
                self.assertEqual((root/"fixture-visual-post-count").read_text(),"2")
                self.assertFalse((root/"root-visual-grant.json").exists());self.assertFalse((root/"root-visual.sock").exists())
                self.assertFalse(ordinary.used)
            finally:
                if process.poll() is None:os.killpg(process.pid,signal.SIGTERM)
                process.wait(5)
                if process.stderr is not None:process.stderr.close()

    def test_actual_original_model_guard_and_signed_private_transport_with_fixture_peer(self):
        """Run all original Python guard/serializer methods even on a cloud
        which denies AF_UNIX; the real physical test above is separate."""
        from unittest.mock import patch
        from desktop.assistant.official_desktop_link import _mac,_json
        import hashlib
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve();secret="a"*64
            ordinary=OfficialOrdinaryLink(root,secret,object(),fixture=True)
            model=OfficialRootModelLink(ordinary);vision=OfficialRootVisionLink(model)
            def ready(name,fields):
                p=root/(name+"-ready.json");p.write_bytes(_json(fields));p.chmod(0o600)
            ready("root-model",{"kind":"root-model-ready","proof":_mac(secret,["kouwen-root-model-ready-v1",root.name])})
            ready("root-visual",{"kind":"root-visual-ready","configured":True,"proof":_mac(secret,["kouwen-root-visual-ready-v1",root.name,True])})
            made=[];staged=[];posts=[]
            digest=lambda s:hashlib.sha256(s.encode()).hexdigest()
            class Peer:
                def __init__(self,arm):
                    self.arm=arm;self.closed=False;self.queue=[];self.fields=[v for k,v in arm.items() if k!="mac"]
                    self.push(dict(kind="root-visual-local-ready",nonce=arm["nonce"],requestId=arm["requestId"],
                        proof=_mac(secret,["kouwen-root-visual-local-ready-v1",*self.fields])))
                def push(self,v):self.queue.append(_json(v)+b"\n")
                def recv(self,n):return self.queue.pop(0)
                def settimeout(self,*_):pass
                def sendall(self,raw):
                    d=json.loads(raw);g=self.arm
                    if d["kind"]=="root-visual-body":
                        assert digest(d["payloadJson"])==g["bodyHash"];x=json.loads(d["payloadJson"])
                        assert x["model"]=="deepseek-flash" and x["max_tokens"]==1024;staged.append(1)
                        # This small readiness message contains no image or key.
                        ns=str(time.monotonic_ns())
                        self.push(dict(kind="root-visual-task-ready",nonce=g["nonce"],requestId=g["requestId"],clockNs=ns,
                            proof=_mac(secret,["kouwen-root-visual-task-ready-v1",*self.fields,ns])))
                    else:
                        assert d["kind"]=="root-visual-send" and "payloadJson" not in d
                        assert int(d["deadlineNs"])>time.monotonic_ns()
                        assert d["proof"]==_mac(secret,["kouwen-root-visual-send-v1",g["nonce"],g["requestId"],g["bodyHash"],d["deadlineNs"]])
                        posts.append(1)
                        choice={"action":"click","x":12,"y":20,"evidence":"fictional","expected":"change"} if len(posts)==1 else {"action":"done","evidence":"fictional","expected":"look"}
                        body=json.dumps({"choices":[{"finish_reason":"stop","message":{"role":"assistant","content":json.dumps(choice)}}]})
                        self.push(dict(kind="root-visual-result",nonce=g["nonce"],requestId=g["requestId"],bodyJson=body,
                            proof=_mac(secret,["kouwen-root-visual-result-v1",g["nonce"],g["requestId"],digest(body)])))
                def shutdown(self,*_):self.closed=True
                def close(self):self.closed=True
            class Listener:
                def bind(self,path):Path(path).touch()
                def listen(self,*_):pass
                def settimeout(self,*_):pass
                def accept(self):
                    peer=Peer(json.loads((root/"root-visual-grant.json").read_text()));made.append(peer);return peer,None
                def close(self):pass
            with patch.object(ordinary,"available",return_value=True),patch.object(ordinary,"_same_peer",side_effect=lambda p:p in made and not p.closed),patch("desktop.dsh_visual.official_vision.socket.socket",side_effect=lambda *_:Listener()):
                self.assertTrue(vision.available())
                i=RootIntent("2"*24,"fictional request",visual=True);prop=i.parse('{"kind":"visual","goal":"fictional selected window"}')
                app=Assistant(root/"state.sqlite3");task=delegation.start(app,"fictional",prop.goal)
                try:
                    r=vision.bind(app,task,(i,prop));stop=Stop()
                    visual=r.model(stop,task,lambda:delegation.responsive(app,task));visual._page_witness=lambda:delegation.current(app,task)
                    held=[None];decide=cancellable(visual,stop,lambda f:f is held[0] and delegation.current(app,task))
                    def frame(color):
                        out=io.BytesIO();Image.new("RGB",(96,72),color).save(out,"PNG")
                        return Frame(out.getvalue(),96,72,55,time.monotonic(),target_scope=TargetScope(8,1,96,72,32))
                    held[0]=frame("blue")
                    first=json.loads(decide(task.goal,held[0],()));self.assertEqual(first["action"],"click")
                    held[0]=frame("green")
                    second=json.loads(decide(task.goal,held[0],({"submitted":first,"pixelsChanged":True,"verified":False},)))
                    self.assertEqual(second["action"],"done")
                    self.assertEqual((len(staged),len(posts)),(2,2));self.assertFalse((root/"root-visual-grant.json").exists())
                    self.assertFalse((root/"root-visual.sock").exists())
                    self.assertIsNone(visual._model.token)
                finally:delegation.revoke(app,task)
