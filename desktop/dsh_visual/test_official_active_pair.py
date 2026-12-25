"""Original active paired Host/Scope/SQLite and exact old JSONL protocol.

Known in-process endpoints are synthetic; the real AF_UNIX peer credential
predicate is not exercised here. Actual installed Desktop and real devices
remain disabled. Real source/journal/review and post-connect loop are used.
"""
from contextlib import nullcontext
import json
from pathlib import Path
import queue
import socket
import sqlite3
from tempfile import TemporaryDirectory
import threading
import time
from types import MethodType
import unittest
from unittest.mock import Mock,patch
from PIL import Image
from desktop.assistant import Assistant,delegation
from desktop.assistant.official_desktop_link import OfficialDesktopLink,_mac,_json
from desktop.dsh_visual.native import ForegroundScreen,Surface
from desktop.dsh_visual.pet_scope import Platform,ScopeAccess
from desktop.dsh_visual.scope_relay import LoopbackReceiver
from desktop.dsh_visual.test_scope_lifetime_veto import _VoiceAttempt
from desktop.qa.native_official_companion_text import CompanionHost

class MemoryPeer:
    """Explicitly test-only in-memory stream; no OS-peer claim."""
    def __init__(self):
        self.incoming=queue.Queue();self.outgoing=queue.Queue();self.closed=threading.Event()
        self.secret="a"*64
        self.goal=None
        self.identity=None
    def sendall(self,raw):
        if self.closed.is_set():raise OSError("fixture disconnected")
        self.outgoing.put(json.loads(raw))
    def recv(self,_n):
        if self.closed.is_set():return b""
        try:return self.incoming.get(timeout=.12)
        except queue.Empty:raise socket.timeout
    def shutdown(self,_):self.close()
    def close(self):
        self.closed.set();self.incoming.put(b"")
    def send(self,frame):
        if self.closed.is_set():raise OSError("fixture disconnected")
        self.incoming.put(_json(frame)+b"\n")
    def take(self):
        return self.outgoing.get(timeout=5)
    def envelope(self,kind,**kw):
        return dict(kind=kind,**self.identity,**kw)
    def ask(self,link,owner,request_id,text,admit,*,task_id,revision,current,on_progress,**other):
        valid,nonce,deadline,arm=link._prepare_ask(owner,request_id,text,admit,task_id=task_id,revision=revision,
                                                     current=current,on_progress=on_progress,**other)
        link._peer=self
        sid="session-"+"3"*32
        self.identity=dict(taskId=task_id,revision=revision,requestId=request_id,sessionId=sid,epoch=nonce)
        self.send(dict(kind="ready",taskId=task_id,revision=revision,requestId=request_id,nonce=nonce,protocol="kouwen-text-v2",
                       proof=_mac(link.secret,["kouwen-ready-v2",nonce,task_id,revision,request_id])))
        # Exercise actual original handshake, stage receipt parsing, scope
        # carrier, and same channel responses. Do not replace peer validation
        # in the real ask() function or pretend this is AF_UNIX.
        try:return link._serve_peer(self,valid,nonce,deadline,task_id,revision,request_id,text,
                                    admit,on_progress,lambda p:p is self and not self.closed.is_set())
        finally:link._finish_ask()
    def stages(self):
        self.goal=self.take()
        assert self.goal["kind"]=="goal"
        fields={k:self.identity[k] for k in ("taskId","revision","requestId","sessionId")}
        self.send(dict(kind="session",**fields))
        for stage in ("input_accepted","model_step"):self.send(dict(kind="progress",**fields,stage=stage))

class ActivePair(_VoiceAttempt,unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(TemporaryDirectory()))
        self.app=Assistant(root/"fictional.sqlite3")
        self.io=Mock();self.io.surface.return_value=Surface(42,80,60,1,5,31)
        self.io.ready.return_value=True
        self.color="white";self.effects=0
        self.io.grab.side_effect=lambda _:Image.new("RGB",(80,60),self.color)
        self.platform=Platform();self.platform.focus_delay=0
        self.platform.open=lambda:ForegroundScreen(self.io);self.platform.screen_lease=nullcontext
        self.platform.destination=LoopbackReceiver(12345) # never used, no model
        self.link=OfficialDesktopLink(root,"a"*64,Mock(),fixture=True,visual_fixture=True)
        self.peer=MemoryPeer()
        # Use the real post-connect conversation loop with explicit memory
        # transport. No OS peer witness created or forged.
        self.link.ask=MethodType(lambda link,*a,**kw:self.peer.ask(link,*a,**kw),self.link)
        self.host=CompanionHost(self.app,dsh=self.link,dsh_text_only=True,dsh_project_name="fictional",
                       scope_access=ScopeAccess(self.platform,frozenset({"input"})),
                       dsh_paired_visual_fixture=True,plain_keyboard=True)
        self.addCleanup(self.host.begin_shutdown)
        self.addCleanup(self.peer.close)
        self._watch_stop=threading.Event();self.addCleanup(self._watch_stop.set)
        self.model_guard=self.enterContext(patch.object(LoopbackReceiver,"model",side_effect=AssertionError("no second model")))

    def start(self):
        self.assertTrue(self.host.command(dict(kind="text",text="Synthetic owned-window task")))
        self.peer.stages()
        self.wait(lambda:self.link._visual_ticket is not None)
        self.task=self.host._dsh_task
        self.ticket=self.link._visual_ticket
        self.assertIs(self.ticket.parent.task,self.task)
        self.assertIs(self.ticket.parent.turn,self.host._local_reply)
        self.assertEqual(self.host.phase,"thinking")
        self.assertTrue(self.ticket.for_host(self.host,self.task))
        self.assertEqual(self.link.model_posts,0)

    def read_status(self):
        self.peer.send(self.peer.envelope("visual-status"))
        r=self.peer.take()
        self.assertEqual(r["kind"],"visual-status")
        self.assertEqual(r["epoch"],self.ticket.nonce)
        return r

    def ready_scope(self):
        self.preview(self.task)
        s,token=self.prepared("input")
        self.scope=s;self.token=token
        def poll():
            while not self._watch_stop.wait(.10):
                r=self.call("dsh_scope_read",scopeId=token)
                if r and (nonce:=r["permissionScope"]["presenceId"]):
                    self.call("dsh_scope_presence",scopeId=token,presenceId=nonce)
        thread=threading.Thread(target=poll,daemon=True);thread.start()
        self.addCleanup(thread.join,1);self.addCleanup(self._watch_stop.set)
        self.assertEqual(self.call("dsh_scope_grant",scopeId=token),{})
        self.wait(lambda:self.ticket.proof is not None,5)
        r=self.read_status()
        self.assertTrue(r["ready"]);self.assertIsNotNone(r["proof"])
        self.assertIs(self.attempt.pair,self.ticket)
        self.assertIs(self.ticket.scope,s)
        self.assertFalse(delegation.allow_followup(self.app,self.task))
        self.assertIs(self.host._local_reply,self.ticket.parent.turn)
        return r["proof"]

    def click(self,proof,changes=None):
        msg=self.peer.envelope("visual-click",proof=proof,callId="8"*24,decision=json.dumps(
            dict(action="click",x=7,y=5,evidence="fixture target",expected="fixture color change")))
        if changes:msg.update(changes)
        self.peer.send(msg)

    def receipts(self):
        with sqlite3.connect(self.app.path) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='visual_input_receipt'").fetchone():return []
            return db.execute("SELECT task_id,revision,state,goal_verified FROM visual_input_receipt").fetchall()

    def test_scope_grant_same_active_pair_one_click_only_unverified(self):
        self.start()
        self.assertIsNone(self.read_status()["proof"])
        self.io.grab.assert_not_called()
        proof=self.ready_scope()
        def dispatch(*_):
            self.effects+=1;self.color="blue"
        self.io.send.side_effect=dispatch
        self.click(proof)
        self.wait(lambda:self.scope.phase=="step")
        self.io.send.assert_not_called()
        self.assertEqual(self.call("dsh_scope_step",scopeId=self.token,actionId=self.scope.action_proof,accept=True),{})
        result=self.peer.take()
        self.assertEqual(result["kind"],"visual-result")
        self.assertEqual(result["outcome"],"unverified")
        self.assertEqual(result["readbackAvailable"],True)
        self.assertEqual(result["sourceClosed"],True)
        self.assertIs(result["goalVerified"],False)
        self.assertEqual(self.effects,1)
        self.assertEqual(self.receipts(),[(self.task.task_id,1,"submitted",0)])
        self.assertIs(self.host._dsh_task,self.task)
        self.assertIs(self.host._local_reply,self.ticket.parent.turn)
        self.assertIsNone(self.read_status()["proof"])
        self.click(proof) # replay the original exact proof, never a second call
        self.wait(lambda:self.link._cancel.is_set())
        self.assertEqual(self.effects,1)
        self.model_guard.assert_not_called()

    def test_tool_without_actual_scope_user_grant_fails_closed(self):
        self.start()
        self.click("f"*32)
        self.wait(lambda:self.link._cancel.is_set())
        self.assertEqual(self.receipts(),[])
        self.io.grab.assert_not_called();self.io.send.assert_not_called()
        self.assertIsNone(self.host._pet_preview.attempt)

    def test_wrong_epoch_retires_exact_pair(self):
        self.start()
        proof=self.ready_scope()
        self.click(proof,dict(epoch="b"*64))
        self.wait(lambda:self.link._cancel.is_set())
        self.io.send.assert_not_called()
        self.assertEqual(self.receipts(),[])

    def test_wrong_session_retires_exact_pair(self):
        self.start();proof=self.ready_scope()
        self.click(proof,dict(sessionId="session-"+"4"*32))
        self.wait(lambda:self.link._cancel.is_set())
        self.io.send.assert_not_called()
        self.assertEqual(self.receipts(),[])

    def test_noninteger_revision_retires_exact_pair(self):
        self.start();proof=self.ready_scope()
        self.click(proof,dict(revision=True))
        self.wait(lambda:self.link._cancel.is_set())
        self.io.send.assert_not_called()
        self.assertEqual(self.receipts(),[])

    def test_wrong_request_retires_exact_pair(self):
        self.start()
        proof=self.ready_scope()
        self.click(proof,dict(requestId="c"*24))
        self.wait(lambda:self.link._cancel.is_set())
        self.io.send.assert_not_called()
        self.assertEqual(self.receipts(),[])

    def test_pair_disconnect_after_private_approval_and_receipt_reserve_not_sent(self):
        self.start();proof=self.ready_scope()
        def ready(*_):
            if self.io.ready.call_count==2: # original final gate, actual durable intent exists
                self.peer.close()
                if not self.link._cancel.wait(2):raise RuntimeError("fixture disconnect not observed")
            return True
        self.io.ready.side_effect=ready
        self.click(proof)
        self.wait(lambda:self.scope.phase=="step")
        self.assertEqual(self.call("dsh_scope_step",scopeId=self.token,actionId=self.scope.action_proof,accept=True),{})
        self.wait(lambda:self.link._cancel.is_set())
        self.wait(lambda:(v:=self.scope.linked_source_view(self.app,self.task)) is not None and v.context_closed is True)
        self.io.send.assert_not_called()
        self.assertEqual(self.receipts(),[(self.task.task_id,1,"not_sent",0)])

    def test_unknown_stop_not_replayed_by_shutdown(self):
        self.start();proof=self.ready_scope();self.click(proof)
        self.wait(lambda:self.scope.phase=="step")
        original=delegation.revoke;seen=[]
        def revoke(app,task):
            if task is self.task:
                seen.append(task)
                if len(seen)==1:return False
            return original(app,task)
        with patch.object(delegation,"revoke",side_effect=revoke):
            self.host.stop_current()
            self.assertIs(self.host._dsh_unknown_stop,self.task)
            self.assertTrue(self.link._cancel.is_set())
            self.host.begin_shutdown()
            self.assertEqual(seen,[self.task])
        self.io.send.assert_not_called()

    def test_exact_tool_cancel_awaiting_user_step(self):
        self.start();proof=self.ready_scope();self.click(proof)
        self.wait(lambda:self.scope.phase=="step")
        self.peer.send(self.peer.envelope("visual-cancel",callId="8"*24))
        result=self.peer.take()
        self.assertEqual(result["kind"],"visual-result")
        self.assertEqual(result["outcome"],"stopped")
        self.assertIs(result["goalVerified"],False)
        self.assertEqual(self.receipts(),[])
        self.io.send.assert_not_called()

    def test_unknown_effect_not_verified_or_retried(self):
        self.start();proof=self.ready_scope()
        def attempt(*_):self.effects+=1;self.color="blue";raise OSError("fixture unknown")
        self.io.send.side_effect=attempt
        self.click(proof);self.wait(lambda:self.scope.phase=="step")
        self.assertEqual(self.call("dsh_scope_step",scopeId=self.token,actionId=self.scope.action_proof,accept=True),{})
        result=self.peer.take()
        self.assertEqual(result["outcome"],"input_outcome_unknown")
        self.assertIs(result["goalVerified"],False)
        self.assertEqual(self.receipts(),[(self.task.task_id,1,"unknown",0)])
        self.click(proof);self.wait(lambda:self.link._cancel.is_set())
        self.assertEqual(self.effects,1)
