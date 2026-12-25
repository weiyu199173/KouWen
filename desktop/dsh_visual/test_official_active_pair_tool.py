"""Optional actual public official scoped-tool / original pair software runner.

New private temp profile, same exact fake task, fake image/input, no model.
Unix variant only when AF_UNIX is available; memory variant explicitly does
not assert SO_PEERCRED. Requires the separately verified public npm lock kit.
Never a launcher for a real installed DSH profile.
"""
import hashlib,json,os,queue,signal,socket,subprocess,sys,threading,time
from pathlib import Path
from types import MethodType
import unittest
from desktop.assistant.official_desktop_link import OfficialDesktopLink,_json
from desktop.dsh_visual import test_official_active_pair as fixture
from desktop.dsh_visual.test_scope_lifetime_veto import _VoiceAttempt

LOCK="4d0e6c73df9688cf3bf8e2216e75acf7ee6241064406822bedafe987dd5bae66"

class ToolPeer:
    def __init__(self,kit,root,*,unix=False,memory=None):
        script=Path(__file__).resolve().parents[1]/"qa/official_visual_tool_fixture.mjs"
        argv=["node",str(script)]+([str(root)] if unix else [])
        self.proc=subprocess.Popen([sys.executable,"-c",
            "import subprocess,sys;sys.exit(subprocess.call(sys.argv[1:]))",*argv],
            start_new_session=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            env=dict(PATH=os.environ["PATH"],HOME="/nonexistent",KOUWEN_TEST_PAIR_SECRET="a"*64,
                     KOUWEN_OFFICIAL_ALPHA_KIT=kit),text=True,bufsize=1)
        self.q=queue.Queue();self.lock=threading.Lock();self.error=None
        def read():
            try:
                for line in self.proc.stdout:
                    msg=json.loads(line)
                    if msg.get("kind")=="peer-frame":
                        if memory is None:raise ValueError("Unix fixture cannot emit memory frames")
                        memory.send(msg["frame"])
                    else:self.q.put(msg)
            except Exception as exc:self.error=exc
            finally:
                if memory is not None:memory.close()
        self.reader=threading.Thread(target=read,daemon=True);self.reader.start()
    def command(self,kind,** fields):
        with self.lock:
            self.proc.stdin.write(json.dumps(dict(kind=kind,**fields))+"\n");self.proc.stdin.flush()
    def result(self,kind):
        r=self.q.get(timeout=8)
        if r.get("kind")!=kind:raise ValueError("Wrong fixture report")
        return r
    def close(self):
        if self.proc.poll() is None:
            try:self.command("quit")
            except OSError:pass
            try:self.proc.wait(3)
            except subprocess.TimeoutExpired:
                try:os.killpg(self.proc.pid,signal.SIGTERM)
                except ProcessLookupError:pass
                self.proc.wait(3)
        self.reader.join(1)
        for s in (self.proc.stdin,self.proc.stdout):
            if not s.closed:s.close()

class ToolMemoryPeer(fixture.MemoryPeer):
    def sendall(self,raw):
        if self.closed.is_set():raise OSError("fixture disconnected")
        self.tool.command("host-frame",frame=json.loads(raw))
    def ask(self,link,owner,request_id,text,admit,*,task_id,revision,current,on_progress,**other):
        valid,nonce,deadline,arm=link._prepare_ask(owner,request_id,text,admit,task_id=task_id,
                                                  revision=revision,current=current,on_progress=on_progress,**other)
        link._peer=self
        self.tool.command("arm",arm=arm)
        try:return link._serve_peer(self,valid,nonce,deadline,task_id,revision,request_id,text,admit,on_progress,
                                    lambda p:p is self and not self.closed.is_set())
        finally:link._finish_ask()

class OfficialToolOnActivePair(_VoiceAttempt,unittest.TestCase):
    def arrange(self,unix=False):
        if unix:
            try:
                with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM):pass
            except PermissionError:self.skipTest("execution environment denies AF_UNIX")
        env=os.environ.get("KOUWEN_OFFICIAL_ALPHA_KIT")
        if not env:self.skipTest("verified official public lock kit required")
        kit=Path(env)
        manifest=kit/"node_modules/@deepseek-ai/dsh-tools/package.json"
        if not manifest.is_file():self.skipTest("verified official runtime packages unavailable")
        self.assertEqual(hashlib.sha256((kit/"package-lock.json").read_bytes()).hexdigest(),LOCK)
        fixture.ActivePair.setUp(self)
        if unix:
            tool=ToolPeer(str(kit),self.app.path.parent,unix=True)
            self.link.process=tool.proc
            self.link.ask=MethodType(OfficialDesktopLink.ask,self.link)
        else:
            self.peer=memory=ToolMemoryPeer()
            tool=ToolPeer(str(kit),self.app.path.parent,memory=memory)
            memory.tool=tool
        self.addCleanup(tool.close)
        self.tool=tool
        self.assertTrue(self.host.command(dict(kind="text",text="Synthetic owned-window task")))
        self.tool.result("fixture-ready")
        self.wait(lambda:self.link._visual_ticket is not None,5)
        self.task=self.host._dsh_task
        self.ticket=self.link._visual_ticket
        self.assertIs(self.ticket.parent.task,self.task);self.assertTrue(self.ticket.current())
        self.tool.command("status")
        self.assertFalse(self.tool.result("fixture-status")["ready"])
        self.preview(self.task)
        s,token=self.prepared("input")
        self.scope=s;self.token=token
        def poll():
            while not self._watch_stop.wait(.10):
                r=self.call("dsh_scope_read",scopeId=token)
                if r and (nonce:=r["permissionScope"]["presenceId"]):
                    self.call("dsh_scope_presence",scopeId=token,presenceId=nonce)
        th=threading.Thread(target=poll,daemon=True);th.start()
        self.addCleanup(th.join,1);self.addCleanup(self._watch_stop.set)
        self.assertEqual(self.call("dsh_scope_grant",scopeId=token),{})
        self.wait(lambda:self.ticket.proof is not None,5)
        self.tool.command("status")
        self.assertTrue(self.tool.result("fixture-status")["ready"])
        self.tool.command("invoke")
        self.wait(lambda:s.phase=="step",5)

    def run_case(self,unix=False,cancel=False):
        self.arrange(unix)
        def effect(*_):
            self.effects+=1;self.color="blue"
        self.io.send.side_effect=effect
        if cancel:self.tool.command("abort")
        else:self.assertEqual(self.call("dsh_scope_step",scopeId=self.token,actionId=self.scope.action_proof,accept=True),{})
        observed=self.tool.result("fixture-tool-result")
        self.assertIs(observed["error"],cancel)
        self.assertIs(observed["aborted"],cancel)
        self.assertTrue(observed["used"])
        self.assertIs(observed["result"]["goalVerified"],False)
        self.assertEqual(observed["result"]["outcome"],"stopped" if cancel else "unverified")
        self.assertEqual(self.effects,0 if cancel else 1)
        self.assertEqual(fixture.ActivePair.receipts(self),[] if cancel else [(self.task.task_id,1,"submitted",0)])
        self.model_guard.assert_not_called()
        self.assertEqual(self.link.model_posts,0)

    def test_actual_scoped_tool_memory_pair(self):self.run_case()
    def test_actual_tool_caller_abort_memory_pair(self):self.run_case(cancel=True)
    def test_actual_scoped_tool_unix_pair(self):self.run_case(unix=True)
    def test_actual_tool_caller_abort_unix_pair(self):self.run_case(unix=True,cancel=True)
