"""Real original Host, Scope, SQLite, private step and native geometry path.

Only the device backend and model decision are synthetic. The test never
opens an external receiver, real device or official user application.
"""
from contextlib import contextmanager
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import threading
import unittest
from unittest.mock import Mock,patch

from desktop.dsh_visual import test_official_linked_step as fixture
from desktop.dsh_visual.linked_step import one_linked_click
from desktop.dsh_visual.scope_relay import LoopbackReceiver


class LinkedEffectBrief(unittest.TestCase):
    setUp=fixture.OfficialLinkedStep.setUp
    start_text=fixture.OfficialLinkedStep.start_text
    watch_presence=fixture.OfficialLinkedStep.watch_presence
    receipts=fixture.OfficialLinkedStep.receipts
    preview=fixture.OfficialLinkedStep.preview
    prepared=fixture.OfficialLinkedStep.prepared
    call=fixture.OfficialLinkedStep.call
    wait=fixture.OfficialLinkedStep.wait

    def run_step(self,mode="submitted",*,bad_close=False):
        self.start_text()
        s,token=self.prepared("input")
        self.scope=s
        self.watch_presence(token)
        revoked=threading.Event()
        finished=threading.Event();self.facts={}
        model=Mock()
        def send(*_):
            self.effects+=1;self.color="blue"
            if mode=="unknown":raise OSError("synthetic delivery uncertainty")
        self.io.send.side_effect=send
        if mode=="not_sent":
            def ready(*_):
                if self.io.ready.call_count==2:revoked.set()
                return True
            self.io.ready.side_effect=ready
        if bad_close:
            @contextmanager
            def broken_lease():
                yield
                raise OSError("synthetic source cleanup failure")
            self.platform.screen_lease=broken_lease
        def body(_goal,screen,*args,**kwargs):
            try:
                frame=screen.capture()
                def readback(new):
                    self.facts["readback"]=new.captured>frame.captured
                decision=json.dumps(dict(action="click",x=10,y=10,evidence="fictional",expected="fictional"))
                result=one_linked_click(self.lane,self.host,self.attempt,s,screen,frame,decision,
                    caller_current=lambda:not revoked.is_set(),local_readback=readback)
                self.facts["status"]=result
                return result
            except Exception as exc:
                self.facts["error"]=repr(exc)
                raise
            finally:finished.set()
        with patch.object(LoopbackReceiver,"model",return_value=model),patch("desktop.dsh_visual.__main__.supervised",side_effect=body):
            self.assertEqual(self.call("dsh_scope_grant",scopeId=token),{})
            self.wait(lambda:s.phase=="step" or finished.is_set(),5)
            self.assertEqual(s.phase,"step",self.facts)
            self.assertEqual(self.call("dsh_scope_step",scopeId=token,actionId=s.action_proof,accept=True),{})
            self.assertTrue(finished.wait(5))
            self.wait(lambda:s.phase in ("finished","unavailable"),5)
        self._watch_stop.set()
        model.decide_observed.assert_not_called()
        self.assertNotIn("error",self.facts)
        self.assertEqual(len(self.gateway.calls),1)
        self.assertEqual(self.receipts(),[(self.task.task_id,self.task.revision,mode,0)])
        self.assertEqual(self.effects,0 if mode=="not_sent" else 1)
        self.assertEqual(self.scope.linked_source_view(self.app,self.task).phase,
                         "unknown" if bad_close else "closed")
        return self.host.snapshot(native=True)

    def test_actual_submitted_unverified_action_is_not_generic_preview(self):
        state=self.run_step()
        self.assertTrue(self.facts["readback"])
        self.assertEqual(state["dshPreview"]["actionReceipt"],"submitted_unverified")
        self.assertEqual(state["dshTask"]["taskId"],self.task.task_id)
        self.assertEqual(state["dshTask"]["revision"],self.task.revision)
        self.assertNotIn(self.scope.token,json.dumps(state))
        self.assertNotIn(self.scope.linked_source_view(self.app,self.task).claim.run,json.dumps(state))
        if shutil.which("node"):
            # Actual resulting Host snapshot is fed into the shipped JS
            # projection, not a fabricated authoritative state object.
            module=Path(__file__).resolve().parents[1]/"pet/web/task-briefing.js"
            child=subprocess.run(["node","-e",
                "const fs=require('fs'),a=require(process.argv[1]).create();"
                "a.ingest(JSON.parse(fs.readFileSync(0,'utf8')),{scope:'local',sequence:1},0);"
                "const c=a.view(0).visible[0];console.log(JSON.stringify([c.status,c.summary,c.fixed,c.visualOutcome]));",
                str(module)],input=json.dumps(state),text=True,capture_output=True,timeout=4,check=True)
            self.assertEqual(json.loads(child.stdout),["visual-submitted_unverified","操作已提交，结果还需核对。",True,True])

    def test_actual_unknown_input_cannot_be_called_completed(self):
        state=self.run_step("unknown")
        self.assertTrue(self.facts["readback"])
        self.assertEqual(state["dshPreview"]["actionReceipt"],"unknown")

    def test_actual_native_veto_after_reserved_receipt_not_sent(self):
        state=self.run_step("not_sent")
        self.assertNotIn("readback",self.facts)
        self.assertEqual(state["dshPreview"]["actionReceipt"],"not_sent")

    def test_actual_source_close_unknown_never_publish_verified_completion(self):
        state=self.run_step(bad_close=True)
        self.assertEqual(self.scope.phase,"unavailable")
        self.assertEqual(state["dshPreview"]["actionReceipt"],"unknown")

    def test_actual_original_separate_goal_check_is_human_review_not_automatic_success(self):
        # Exercise the original two-step supervised loop, with a synthetic
        # model response and explicit test-user confirmation for EACH step.
        # The actual check/capture/goal receipt logic is not substituted.
        self.start_text();s,token=self.prepared("input");self.watch_presence(token)
        def send(*_):
            self.effects+=1;self.color="blue"
        self.io.send.side_effect=send
        model=Mock();calls=[]
        def decide(_goal,_frame,history,gate):
            self.assertTrue(gate.ask())
            calls.append(tuple(history))
            return json.dumps(dict(action="click",x=10,y=10,evidence="fictional",expected="fictional")
                if len(calls)==1 else dict(action="done",evidence="fictional changed image",expected="fictional"))
        model.decide_observed.side_effect=decide
        with patch.object(LoopbackReceiver,"model",return_value=model):
            self.assertEqual(self.call("dsh_scope_grant",scopeId=token),{})
            self.wait(lambda:s.phase=="step",5)
            first=s.action_proof
            self.assertEqual(self.call("dsh_scope_step",scopeId=token,actionId=first,accept=True),{})
            self.wait(lambda:s.phase=="step" and type(s.action_proof) is str and s.action_proof!=first,5)
            self.assertEqual(s.action["action"],"done")
            # No terminal receipt before this second actual review.
            self.assertNotIn("actionReceipt",self.host.snapshot(native=True).get("dshPreview",{}))
            self.assertEqual(self.call("dsh_scope_step",scopeId=token,actionId=s.action_proof,accept=True),{})
            self.wait(lambda:s.phase=="finished",5)
        self._watch_stop.set()
        self.assertEqual(s.outcome,"user_verified")
        self.assertEqual(self.effects,1)
        self.assertEqual(self.receipts(),[(self.task.task_id,1,"submitted",1)])
        self.assertEqual(len(calls),2)
        self.assertTrue(calls[1][0]["pixelsChanged"])
        self.assertFalse(calls[1][0]["verified"])
        self.assertEqual(self.host.snapshot(native=True)["dshPreview"]["actionReceipt"],"user_verified")

    def test_removed_original_local_receipt_no_longer_projects(self):
        state=self.run_step()
        self.assertEqual(state["dshPreview"]["actionReceipt"],"submitted_unverified")
        # An absent ledger row must not be restored from the prior screen or
        # cached UI. This fixture removes only its own synthetic record.
        with sqlite3.connect(self.app.path) as db:
            db.execute("DELETE FROM visual_input_receipt")
        state=self.host.snapshot(native=True)
        self.assertNotIn("actionReceipt",state.get("dshPreview",{}))

    def test_actual_new_revision_does_not_borrow_old_effect_receipt(self):
        state=self.run_step("unknown")
        self.assertEqual(state["dshPreview"]["actionReceipt"],"unknown")
        with self.host.lock:
            self.assertTrue(self.host._ask_dsh_locked("another fictional goal",revise=self.task,source="voice",fresh=True))
        self.wait(lambda:self.host.phase=="done")
        next_task=self.host._dsh_task
        self.assertEqual((next_task.task_id,next_task.revision),(self.task.task_id,self.task.revision+1))
        self.assertIsNone(self.scope.linked_source_view(self.app,next_task))
        state=self.host.snapshot(native=True)
        self.assertEqual(state["dshTask"]["revision"],next_task.revision)
        self.assertNotIn("actionReceipt",state.get("dshPreview",{}))
        self.assertEqual(self.receipts(),[(self.task.task_id,self.task.revision,"unknown",0)])
        self.assertEqual(self.effects,1)

    def test_project_change_and_old_observation_cannot_publish(self):
        state=self.run_step()
        self.assertEqual(state["dshPreview"]["actionReceipt"],"submitted_unverified")
        self.host.dsh_project="other"
        self.host.dsh_project="fictional"
        state=self.host.snapshot(native=True)
        self.assertNotIn("actionReceipt",state.get("dshPreview",{}))


if __name__=="__main__":unittest.main()
