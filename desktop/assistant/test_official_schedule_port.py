"""Cross-language actual signed frame, no real socket or schedule execution."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest
from .official_schedule_port import _frame,_decode

class Wire(unittest.TestCase):
    def test_actual_node_python_canonical_unicode_mac(self):
        node=shutil.which("node")
        if not node:self.skipTest("Node unavailable")
        module=(Path(__file__).resolve().parents[2]/"packages/dsh-dot-schedule/owner-carrier.mjs").as_uri()
        key="a"*64;id="b"*64
        body={"op":"create","scope":"c"*32,"plan":{"title":"虚构名称","prompt":"虚构\n目标","timing":{"kind":"at","at":"2030-01-01T00:00:00.000Z"}}}
        js=f"""import {{encode,decode}} from {json.dumps(module)};
const k={json.dumps(key)},i={json.dumps(id)},b={json.dumps(body,ensure_ascii=False)};
let raw=process.argv[1];let x=decode(k,raw);if(JSON.stringify(x.body)!==JSON.stringify(b)||x.id!==i)throw Error('wrong');
process.stdout.write(encode(k,'command',i,b));"""
        raw=_frame(key,"command",id,body)
        result=subprocess.check_output([node,"--input-type=module","-e",js,raw.decode().rstrip("\n")])
        self.assertEqual(result,raw)
        self.assertEqual(_decode(key,result.rstrip(b"\n")),("command",id,body))
        with self.assertRaises(ValueError):_decode("d"*64,result)
        with self.assertRaises(ValueError):_decode(key,result.replace(b"2030-01-01",b"2030-01-02"))


class PhysicalOwner(unittest.TestCase):
    def test_original_pair_dedicated_schedule_shape_delivery_and_stop(self):
        # Real owner port and original SQLite. The Node counterpart is an
        # explicitly fictional official service shape, not the real scheduler.
        import os,signal,socket,tempfile,threading,time,secrets
        from datetime import datetime,timezone
        from .session import Assistant
        from . import delegation
        from .official_ordinary_link import OfficialOrdinaryLink
        from .official_schedule_authority import OfficialScheduleAuthority
        from .official_schedule_port import OfficialScheduleOwnerPort
        def wait(check,sec=8):
            end=time.monotonic()+sec
            while not check() and time.monotonic()<end:time.sleep(.025)
            return check()
        with tempfile.TemporaryDirectory(prefix="kw-schedule-port-") as t:
            root=Path(t).resolve()
            try:
                with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as p:p.bind(str(root/"probe.sock"))
                (root/"probe.sock").unlink()
            except PermissionError:
                self.skipTest("isolated environment does not allow AF_UNIX")
            key=secrets.token_hex(32)
            script=Path(__file__).resolve().parents[2]/"packages/dsh-dot-schedule/owner-carrier-fixture.mjs"
            node=shutil.which("node")
            if not node:self.skipTest("Node unavailable")
            child=subprocess.Popen(["/bin/sh","-c",'node "$1" "$2" & wait',"fixture",str(script),str(root)],
                start_new_session=True,env={"PATH":os.environ["PATH"],"FICTIONAL_ROOT_TEST_SECRET":key},
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            app=Assistant(root/"state.sqlite3")
            owner=object();lock=threading.RLock()
            exact=object()
            authority=OfficialScheduleAuthority(app,owner,approve=lambda w,t,a,*_:w is owner and a is exact,current=lambda:True,verify_result=lambda *_:False)
            port=OfficialScheduleOwnerPort(OfficialOrdinaryLink(root,key,child,fixture=True),authority,owner,lock)
            try:
                self.assertTrue(port.start());self.assertTrue(wait(port.available))
                task=delegation.start(app,None,"fictional requested scheduled goal")
                due=int(time.time()*1000)+700
                at=datetime.fromtimestamp(due/1000,timezone.utc).isoformat(timespec="milliseconds").replace("+00:00","Z")
                with lock:
                    p=authority.prepare(owner,task,session_id="session-"+"a"*32,title="fictional title",prompt="fictional text",at=at,expires_ms=due+20000,allow_restart=False,approval=exact)
                    self.assertIsNotNone(p);self.assertTrue(port.queue_create(p))
                self.assertTrue(wait(lambda:port.result(p)=="created"))
                self.assertEqual(authority.local_status(owner,p),"active")
                while time.time()*1000<due+5:time.sleep(.015)
                (root/"fixture-deliver").touch()
                self.assertTrue(wait(lambda:(root/"fixture-admitted").exists()))
                self.assertEqual(authority.local_status(owner,p),"delivered")
                with lock:self.assertTrue(port.queue_stop(p))
                self.assertTrue(wait(lambda:(root/"fixture-cancelled").exists()))
                self.assertEqual(authority.local_status(owner,p),"revoked")
                self.assertTrue(wait(lambda:port.result(p)=="no_future_timer"))
            finally:
                port.close()
                if child.poll() is None:
                    os.killpg(child.pid,signal.SIGTERM);child.wait(5)
                if getattr(app,"_dsh_live_creator",None):app._dsh_live_creator.close()
