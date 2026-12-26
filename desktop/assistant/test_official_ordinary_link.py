"""Real original Host/SQLite and new ordinary parser; owned peer substitute."""
import hashlib,json,time
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from desktop.assistant import Assistant,task_history
from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
from desktop.assistant.official_desktop_link import _mac
from desktop.assistant.test_official_session_history import Peer,Listener
from desktop.qa.native_official_companion_text import CompanionHost

class OrdinaryPeer(Peer):
    def __init__(self,arm,serial,mode):
        super().__init__(arm,mode);self.incoming.get_nowait()
        self.sid=arm["sessionId"] or ("session-"+str(serial).zfill(32));self.goal=None
        self.frame(dict(kind="ordinary-ready",**self.base,nonce=arm["nonce"],
            proof=_mac("a"*64,["kouwen-ordinary-task-ready-v1",arm["nonce"],arm["taskId"],arm["revision"],arm["requestId"]])))
    def sendall(self,body):
        goal=json.loads(body);assert goal["kind"]=="ordinary-goal" and hashlib.sha256(goal["goal"].encode()).hexdigest()==self.arm["goalHash"]
        self.goal=goal["goal"]
        self.frame(dict(kind="session",**self.base,sessionId=self.sid));self.created.set()
        if self.mode=="memory":
            self.frame(dict(kind="ordinary-memory-answer",**self.base,sessionId=self.sid,status="completed",
                            text="已保存本机虚构事实。",documented=True,modelPosts=0,commandId="fictional-command"))
            return
        self.frame(dict(kind="progress",**self.base,sessionId=self.sid,stage="input_accepted"))
        self.frame(dict(kind="progress",**self.base,sessionId=self.sid,stage="model_step"))
        if self.mode=="disconnect":self.incoming.put(b"")
        else:self.frame(dict(kind="ordinary-answer",**self.base,sessionId=self.sid,text="fictional actual receipt "+self.goal,actualTerminal=True,queueIdleKnown=True))
class OrdinaryListener(Listener):
    def __init__(self,root,serial,mode):
        super().__init__(root,mode);self.serial=serial
    def accept(self):
        self.peer=OrdinaryPeer(json.loads((self.root/"ordinary-grant.json").read_bytes()),self.serial,self.mode)
        return self.peer,None

class OrdinaryHost(unittest.TestCase):
    def test_two_explicit_new_tasks_one_native_host_and_private_archive(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);app=Assistant(root/"state.sqlite3")
            link=OfficialOrdinaryLink(root,"a"*64,object(),fixture=True)
            host=CompanionHost(app,dsh=link,dsh_text_only=True,plain_keyboard=True,dsh_project_name="fictional")
            ls=[]
            def listener(*_):
                l=OrdinaryListener(root,len(ls)+1,"memory" if len(ls)==1 else ("disconnect" if len(ls)==2 else "reply"));ls.append(l);return l
            with patch.object(link,"available",return_value=True),patch.object(link,"_same_peer",side_effect=lambda p:p is ls[-1].peer and not p.closed.is_set()),patch("desktop.assistant.official_ordinary_link.socket.socket",side_effect=listener):
                try:
                    for n,text in enumerate(("fictional first question","fictional explicit memory fact","fictional disconnected question","fictional fourth distinct question"),1):
                        self.assertTrue(host.snapshot(native=True)["officialOrdinaryInput"]["available"])
                        self.assertTrue(host.command({"kind":"text","text":text}))
                        end=time.monotonic()+4
                        while time.monotonic()<end:
                            with host.lock:
                                if host._local_reply is None and host.phase in ("done","error"):break
                            time.sleep(.01)
                        else:self.fail("ordinary task did not finish")
                        self.assertEqual(ls[-1].peer.goal,text)
                        self.assertEqual(host.phase,"error" if n==3 else "done")
                        if n==2:
                            self.assertTrue(host.detail.endswith("已保存本机虚构事实。"))
                            self.assertNotIn("model_step",host._native_text_brief[3])
                            self.assertIsNone(link._accepted_session)
                        elif n!=3:self.assertTrue(host.detail.endswith("fictional actual receipt "+text))
                    self.assertEqual(len(ls),4)
                    self.assertEqual(len({l.peer.arm["requestId"] for l in ls}),4)
                    self.assertEqual(len({l.peer.arm["taskId"] for l in ls}),2)
                    self.assertEqual([l.peer.arm["sessionId"] for l in ls],[None,ls[0].peer.sid,ls[0].peer.sid,None])
                    self.assertEqual(len({l.peer.sid for l in ls}),2)
                    page=task_history.list_recent(app,"fictional")
                    self.assertEqual(len(page["records"]),4)
                    self.assertEqual({r["status"] for r in page["records"]},{"reply","failed"})
                    self.assertNotIn(ls[-1].peer.sid,json.dumps(host.snapshot(native=True)))
                finally:host.begin_shutdown();link.close()
