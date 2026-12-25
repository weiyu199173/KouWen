"""Original Host/Scope/SQLite/BoundScreen and actual official tools fixture.

Device pixels and input are fictional. The child inherits only a private
stdio channel, not an installed Desktop pair, user configuration or network.
The original text lane must already have settled: the old Host does not yet
grant a scope to a pending official task. Never deploy this fixture as a route.
"""
from contextlib import nullcontext
import json
import os
from pathlib import Path
import queue
import secrets
import sqlite3
import subprocess
import threading
import time
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock,patch
from PIL import Image
from desktop.assistant import Assistant,delegation
from desktop.dsh_visual.linked_step import one_linked_click
from desktop.dsh_visual.native import ForegroundScreen,Surface
from desktop.dsh_visual.pet_scope import Platform,ScopeAccess
from desktop.dsh_visual.scope_relay import LoopbackReceiver
from desktop.dsh_visual.test_scope_lifetime_veto import _VoiceAttempt
from desktop.host import Host
from desktop.test_dsh_delegation_flow import Gateway

class Child:
    def __init__(self,task,mode):
        kit=os.environ["KOUWEN_OFFICIAL_ALPHA_KIT"]
        script=Path(__file__).resolve().parents[2]/"packages/xk-agent/experiments/official-cua-boundary/actual-single-step.mjs"
        self.identity=dict(taskId=task.task_id,revision=task.revision,sessionId="fixture-"+secrets.token_hex(16),
                           nonce=secrets.token_hex(16),callId="fixture-owned-call")
        self.p=subprocess.Popen(["node",str(script)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                                env=dict(PATH=os.environ["PATH"],HOME="/nonexistent",KOUWEN_OFFICIAL_ALPHA_KIT=kit),
                                text=True,bufsize=1)
        self.lock=threading.Lock();self.cancelled=threading.Event();self.ended=threading.Event()
        self.frames=queue.Queue();self.sent=0;self.invokes=0;self.error=None
        def read():
            try:
                for line in self.p.stdout:
                    item=json.loads(line)
                    if any(item.get(k)!=v for k,v in self.identity.items()):raise ValueError("fixture identity mismatch")
                    if item["kind"]=="cancel":self.cancelled.set()
                    if item["kind"]=="invoke":self.invokes+=1
                    self.frames.put(item)
            except Exception as exc:self.error=exc
            finally:self.ended.set();self.cancelled.set()
        self.thread=threading.Thread(target=read,daemon=True);self.thread.start()
        self.write(dict((k,v) for k,v in self.identity.items() if k!="callId")|dict(mode=mode))
    def write(self,data):
        with self.lock:
            self.p.stdin.write(json.dumps(data)+"\n");self.p.stdin.flush()
    def reply(self,kind,**fields):
        self.write(dict(kind=kind,**self.identity,**fields))
    def read(self):
        item=self.frames.get(timeout=4)
        return item
    def current(self):
        return not self.cancelled.is_set() and not self.ended.is_set()
    def close(self):
        if self.p.poll() is None:
            self.p.stdin.close()
            try:self.p.wait(1)
            except subprocess.TimeoutExpired:self.p.kill();self.p.wait(2)
        self.thread.join(1)
        for stream in (self.p.stdin,self.p.stdout):
            if not stream.closed:stream.close()

class OfficialLinkedStep(_VoiceAttempt,unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(TemporaryDirectory()))
        self.app=Assistant(root/"state.sqlite3")
        self.io=Mock();self.io.surface.return_value=Surface(42,80,60,1,5,31)
        self.io.ready.return_value=True
        self.color="white";self.effects=0
        self.io.grab.side_effect=lambda _:Image.new("RGB",(80,60),self.color)
        self.platform=Platform();self.platform.focus_delay=0
        self.platform.open=lambda:ForegroundScreen(self.io);self.platform.screen_lease=nullcontext
        self.platform.destination=LoopbackReceiver(12345) # model construction replaced below; no network
        self.gateway=Gateway()
        self.host=Host(self.app,dsh=self.gateway,dsh_project_name="fictional",
                       scope_access=ScopeAccess(self.platform,frozenset({"local","input"})))
        self.addCleanup(self.host.begin_shutdown)
        self._watch_stop=threading.Event();self.addCleanup(self._watch_stop.set)

    def start_text(self):
        self.assertTrue(self.host.command(dict(kind="text",text="DSH synthetic owned-window task")))
        self.wait(lambda:self.host.phase=="done")
        self.task=self.host._dsh_task
        self.preview(self.task)
    def watch_presence(self,token):
        def poll():
            while not self._watch_stop.wait(.08):
                r=self.call("dsh_scope_read",scopeId=token)
                if r and (nonce:=r["permissionScope"]["presenceId"]):
                    self.call("dsh_scope_presence",scopeId=token,presenceId=nonce)
        thread=threading.Thread(target=poll,daemon=True);thread.start()
        self.addCleanup(thread.join,1);self.addCleanup(self._watch_stop.set)
    def receipts(self):
        with sqlite3.connect(self.app.path) as db:
            return db.execute("SELECT task_id,revision,state,goal_verified FROM visual_input_receipt").fetchall()

    @unittest.skipUnless(os.environ.get("KOUWEN_OFFICIAL_ALPHA_KIT"),"verified official runtime fixture required")
    def test_actual_guard_stop_original_effect_and_post_frame(self):
        self.scenario("step")
    @unittest.skipUnless(os.environ.get("KOUWEN_OFFICIAL_ALPHA_KIT"),"verified official runtime fixture required")
    def test_actual_caller_abort_during_private_step(self):
        self.scenario("abort")
    @unittest.skipUnless(os.environ.get("KOUWEN_OFFICIAL_ALPHA_KIT"),"verified official runtime fixture required")
    def test_actual_caller_abort_at_native_ready_after_receipt_reservation(self):
        self.scenario("final_abort")
    @unittest.skipUnless(os.environ.get("KOUWEN_OFFICIAL_ALPHA_KIT"),"verified official runtime fixture required")
    def test_unknown_delivery_no_replay(self):
        self.scenario("unknown")
    @unittest.skipUnless(os.environ.get("KOUWEN_OFFICIAL_ALPHA_KIT"),"verified official runtime fixture required")
    def test_foreign_actual_agent_no_effect(self):
        self.scenario("foreign")

    def scenario(self,mode):
        self.start_text()
        s,token=self.prepared("input")
        self.watch_presence(token)
        outbound=Child(self.task,"foreign" if mode=="foreign" else "step")
        self.addCleanup(outbound.close)
        done=threading.Event();facts={}
        def dispatch(*_):
            self.effects+=1;self.color="blue"
            if mode=="unknown":raise OSError("fixture uncertain device")
        self.io.send.side_effect=dispatch
        if mode=="final_abort":
            def ready(*_):
                if self.io.ready.call_count==2:
                    outbound.reply("abort")
                    if not outbound.cancelled.wait(2):raise RuntimeError("caller veto not delivered")
                return True
            self.io.ready.side_effect=ready
        # Keep original run_linked, actual source, SQLite begin_linked and
        # private review. Replace only the normal supervised model loop with
        # the genuine official-tool fixture's one proposed action; no model.
        model=Mock()
        def actual_step(goal,screen,*args,**kwargs):
            try:
                caller=outbound.read()
                if caller["kind"]=="finished":
                    facts["finished"]=caller;return "needs_user"
                self.assertEqual(caller["kind"],"invoke")
                self.assertFalse(delegation.allow_followup(self.app,self.task))
                frame=screen.capture();self.assertIsNotNone(frame)
                post=[]
                def local_readback(new):
                    # An independent locally captured new Frame, not sender
                    # status or arrival time. No pixels cross the fixture pipe.
                    post.append(new)
                state=one_linked_click(self.lane,self.host,self.attempt,s,screen,frame,caller["decision"],
                                       caller_current=outbound.current,local_readback=local_readback)
                # Try same exact step again before leaving the self-owned runner.
                replay=one_linked_click(self.lane,self.host,self.attempt,s,screen,frame,caller["decision"],
                                        caller_current=outbound.current,local_readback=local_readback)
                facts.update(state=state,replay=replay,previous=frame,post=post)
                outbound.reply("settled",outcome=state)
                while True:
                    end=outbound.read()
                    if end["kind"]=="finished":facts["finished"]=end;break
                return state
            except Exception as exc:
                facts["failure"]=repr(exc);raise
            finally:done.set()
        with patch.object(LoopbackReceiver,"model",return_value=model),patch("desktop.dsh_visual.__main__.supervised",side_effect=actual_step):
            self.assertEqual(self.call("dsh_scope_grant",scopeId=token),{})
            if mode!="foreign":
                self.wait(lambda:s.phase=="step" or done.is_set(),5)
                self.assertEqual(s.phase,"step",facts)
                if mode=="abort":
                    outbound.reply("abort")
                    self.assertTrue(outbound.cancelled.wait(2))
                else:
                    self.assertEqual(self.call("dsh_scope_step",scopeId=token,actionId=s.action_proof,accept=True),{})
            self.assertTrue(done.wait(7),facts)
            self.wait(lambda:s.phase in ("finished","unavailable","cancelled","disconnected"),5)
        self._watch_stop.set()
        self.assertNotIn("failure",facts)
        self.assertEqual(outbound.p.wait(3),0)
        self.assertIsNone(outbound.error)
        self.assertEqual(len(self.gateway.calls),1)
        model.decide_observed.assert_not_called()
        self.assertEqual(self.receipts(),[] if mode in ("abort","foreign") else [
            (self.task.task_id,1,{"unknown":"unknown","final_abort":"not_sent","step":"submitted"}[mode],0)])
        self.assertEqual(self.effects,0 if mode in ("abort","final_abort","foreign") else 1)
        self.assertEqual(outbound.invokes,0 if mode=="foreign" else 1)
        self.assertEqual(facts["finished"]["error"],mode in ("abort","final_abort","foreign"))
        if mode=="foreign":return
        self.assertIn(facts["replay"],("stale_review","stopped"))
        self.assertEqual(facts["state"],{"step":"unverified","abort":"stopped","final_abort":"stopped","unknown":"input_outcome_unknown"}[mode])
        self.assertIsNotNone(s.linked_source_view(self.app,self.task))
        if mode in ("abort","final_abort"):
            self.assertEqual(facts["post"],[])
            self.assertTrue(facts["finished"]["aborted"])
        else:
            self.assertEqual(len(facts["post"]),1)
            prev,new=facts["previous"],facts["post"][0]
            self.assertIsNot(prev,new);self.assertNotEqual(prev.png,new.png)
            self.assertGreater(new.captured,prev.captured)
            self.assertEqual(new.target_scope,prev.target_scope)

    def test_actual_original_pending_text_excludes_scope_and_claim_excludes_text_followup(self):
        hold=threading.Event();entered=threading.Event()
        self.addCleanup(hold.set)
        original=self.gateway.ask
        def blocked(*args,**kw):
            entered.set();hold.wait(4)
            return original(*args,**kw)
        with patch.object(self.gateway,"ask",side_effect=blocked):
            self.assertTrue(self.host.command(dict(kind="text",text="DSH synthetic pending task")))
            self.assertTrue(entered.wait(2))
            task=self.host._dsh_task
            self.assertIsNotNone(self.host._local_reply)
            self.assertTrue(delegation.allow_followup(self.app,task))
            self.assertIsNone(self.host._pet_preview.command(self.host,dict(kind="dsh_preview_prepare",taskId=task.task_id,revision=1)))
            self.io.grab.assert_not_called();self.io.send.assert_not_called()
            hold.set();self.wait(lambda:self.host.phase=="done")
        self.assertIs(self.host._dsh_task,task)
        self.assertTrue(delegation.allow_followup(self.app,task))
        from desktop.assistant import visual_progress
        rec,_,_=visual_progress.begin_linked(self.app,task)
        self.assertFalse(delegation.allow_followup(self.app,task))
        self.assertTrue(rec("needs_user"))
