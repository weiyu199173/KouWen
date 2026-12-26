"""Actual Host and original companion JSONL parsing + SQLite history.

Only the native socket/peer process identity is a known memory substitute.
No model, official user account, screen, API, microphone or real navigation.
"""
import hashlib
import json
import os
from pathlib import Path
import queue
import socket
import sqlite3
import threading
import time
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant,delegation,task_history
from desktop.assistant.official_desktop_link import OfficialDesktopLink,_mac,_json
from desktop.qa.native_official_companion_text import CompanionHost

SID="session-"+"3"*32

class Peer:
    def __init__(self,arm,mode):
        self.arm,self.mode=arm,mode
        self.incoming=queue.Queue();self.closed=threading.Event();self.created=threading.Event();self.idle_read=threading.Event()
        self.base={k:arm[k] for k in ("taskId","revision","requestId")}
        self.frame(dict(kind="ready",**self.base,nonce=arm["nonce"],protocol="kouwen-text-v2",
                        proof=_mac("a"*64,["kouwen-ready-v2",arm["nonce"],arm["taskId"],arm["revision"],arm["requestId"]])))
    def frame(self,data):
        self.incoming.put(_json(data)+b"\n")
    def sendall(self,body):
        goal=json.loads(body)
        assert goal["kind"]=="goal" and goal["nonce"]==self.arm["nonce"]
        assert hashlib.sha256(goal["goal"].encode()).hexdigest()==self.arm["goalHash"]
        self.frame(dict(kind="session",**self.base,sessionId=SID))
        self.created.set()
        if self.mode=="created_only":self.incoming.put(b"")
        elif self.mode not in ("manual","manual_held"):
            self.accept()
            if self.mode=="accepted_failed":self.incoming.put(b"")
            else:self.answer()
    def accept(self):
        data=dict(kind="progress",**self.base,sessionId=SID,stage="input_accepted")
        if self.mode=="wrong_revision_type":data["revision"]=True
        if self.mode=="wrong_session":data["sessionId"]="session-"+"4"*32
        self.frame(data)
    def answer(self):
        self.frame(dict(kind="progress",**self.base,sessionId=SID,stage="model_step"))
        self.frame(dict(kind="answer",**self.base,sessionId=SID,text="fictional answer",
                        actualTerminal=True,queueIdleKnown=True,modelPosts=1))
    def recv(self,_):
        if self.closed.is_set():return b""
        # Explicit test-only held receive: the original _Lines.take's previous
        # valid()/wire_current SQLite read has returned, and no timed polling
        # can race the controlled private history write. Close/accept/answer
        # still wake the actual original protocol loop.
        if self.mode=="manual_held" and self.created.is_set() and self.incoming.empty():
            self.idle_read.set()
            try:return self.incoming.get(timeout=4)
            except queue.Empty:raise socket.timeout
            finally:self.idle_read.clear()
        try:return self.incoming.get(timeout=.08)
        except queue.Empty:raise socket.timeout
    def settimeout(self,_):pass
    def shutdown(self,_):self.close()
    def close(self):
        self.closed.set();self.incoming.put(b"")


class Listener:
    def __init__(self,root,mode):
        self.root,self.mode=root,mode;self.peer=None
    def bind(self,path):Path(path).touch()
    def listen(self,_):pass
    def settimeout(self,_):pass
    def accept(self):
        self.peer=Peer(json.loads((self.root/"grant.json").read_bytes()),self.mode)
        return self.peer,None
    def shutdown(self,_):pass
    def close(self):pass


class OfficialHistory(unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(TemporaryDirectory()))
        self.app=Assistant(root/"fiction.sqlite3")
        self.project="fictional"
        self.root=root
        self.link=OfficialDesktopLink(root,"a"*64,object(),fixture=True)
        self.host=CompanionHost(self.app,dsh=self.link,dsh_text_only=True,plain_keyboard=True,dsh_project_name=self.project)
        self.addCleanup(self.host.begin_shutdown)

    def wait(self,predicate):
        end=time.monotonic()+4
        while time.monotonic()<end:
            if predicate():return
            time.sleep(.01)
        self.fail("fictional Host did not settle")

    def start(self,mode):
        self.listener=Listener(self.root,mode)
        self.enterContext(patch("desktop.assistant.official_desktop_link.socket.socket",return_value=self.listener))
        # Explicit substitute for the native peer, not a claim of OS authentication.
        # Original ask/arm/HMAC/ready/admit/lines/current/receipt parser is actual.
        self.enterContext(patch.object(self.link,"_same_peer",side_effect=lambda p:p is self.listener.peer and not p.closed.is_set()))
        self.assertTrue(self.host.command(dict(kind="text",text="synthetic official goal")))
        self.wait(lambda:self.listener.peer is not None and self.listener.peer.created.is_set())
        self.peer=self.listener.peer
        # Peer.created fires synchronously in sendall, before original Host's
        # handoff observation. Synchronize this test through the original
        # Host lock and the durably observed handoff stage, not a competing
        # zero-wait direct SQLite write/read against the ask worker.
        def handoff():
            with self.host.lock:
                brief=self.host._native_text_brief
                if brief is None or "handoff" not in brief[3]:return False
                page=task_history.list_recent(self.app,self.project)
                return page is not None and bool(page["records"]) and "handoff" in page["records"][0]["events"]
        self.wait(handoff)
        with self.host.lock:
            self.task=self.host._dsh_task
            page=task_history.list_recent(self.app,self.project)
            self.epoch=page["_epoch"]
            self.turn=page["records"][0]["turn"]

    def association(self,*,app=None,project=None,**override):
        params=dict(epoch=self.epoch,task_id=self.task.task_id,revision=self.task.revision,turn=self.turn)
        params.update(override)
        return task_history.official_session_association(app or self.app,project if project is not None else self.project,**params)

    def test_actual_accepted_current_reply_persisted_but_not_in_public_projection(self):
        self.start("reply")
        self.wait(lambda:self.host.phase=="done")
        self.assertIsNotNone(self.link._accepted_session)
        r=self.association()
        self.assertEqual((r.session_id,r.receiver,r.status),(SID,"local_fixture","reply"))
        page=task_history.list_recent(self.app,self.project)
        public=self.host.snapshot(native=True)
        self.assertNotIn(SID,json.dumps(page))
        self.assertNotIn(SID,json.dumps(public))
        self.assertNotIn("official_request_stamp",json.dumps(public))
        self.host.begin_shutdown()
        # The actual official channel and original Host are no longer needed
        # for the bounded historical fact; no task is restored or authorized.
        reopened=Assistant(self.app.path)
        self.assertEqual(self.association(app=reopened).session_id,SID)
        self.assertIsNone(delegation.latest(reopened,self.project))
        self.assertIsNone(self.association(app=reopened,revision=2))
        self.assertIsNone(self.association(app=reopened,turn=self.turn+1))
        self.assertIsNone(self.association(app=reopened,project="other"))
        self.assertIsNone(self.association(app=reopened,epoch="f"*32))
        other=Assistant(self.root/"other.sqlite3")
        self.assertIsNone(self.association(app=other))

    def test_actual_model_step_exposed_only_after_current_peer_receipt(self):
        self.start("manual_held")
        self.assertTrue(self.peer.idle_read.wait(2))
        def snapshot_stages(expected):
            with self.host.lock:
                brief=self.host._native_text_brief
                if brief is None or brief[3]!=expected:return False
                state=self.host.snapshot(native=True)
                p=state.get("dshTextTurn")
                return (p is not None and p["taskId"]==self.task.task_id
                    and p["revision"]==self.task.revision and p["turn"]==self.turn
                    and p["events"]==[dict(sequence=i+1,stage=e) for i,e in enumerate(expected)])
        prior=["accepted","handoff"]
        self.assertTrue(snapshot_stages(prior))
        self.peer.accept()
        prior.append("sdk_received")
        self.wait(lambda:snapshot_stages(prior))
        self.assertTrue(self.peer.idle_read.wait(2))
        # Original parser only adds the model stage on an exact later
        # receipt, not on elapsed time, session creation or input acceptance.
        self.peer.frame(dict(kind="progress",**self.peer.base,sessionId=SID,stage="model_step"))
        prior.append("model_step")
        self.wait(lambda:snapshot_stages(prior))
        self.assertTrue(self.peer.idle_read.wait(2))
        state=self.host.snapshot(native=True)
        self.assertEqual(state["dshTextTurn"]["status"],"waiting")
        self.assertNotIn(SID,json.dumps(state))
        self.assertEqual(self.link.model_posts,0) # no completed POST receipt yet
        # The one original terminal receipt remains required for an answer.
        self.peer.frame(dict(kind="answer",**self.peer.base,sessionId=SID,text="fictional answer",
                        actualTerminal=True,queueIdleKnown=True,modelPosts=1))
        self.wait(lambda:snapshot_stages(prior+["text_formed","reply"]))
        self.assertEqual(self.host.snapshot(native=True)["dshTextTurn"]["status"],"reply")

    def test_foreign_model_step_never_reaches_current_public_fact(self):
        self.start("manual_held")
        self.peer.accept();self.wait(lambda:self.association() is not None)
        self.assertTrue(self.peer.idle_read.wait(2))
        self.peer.frame(dict(kind="progress",**self.peer.base,sessionId="session-"+"4"*32,stage="model_step"))
        self.wait(lambda:self.host.phase=="error")
        state=self.host.snapshot(native=True)
        self.assertEqual(state["dshTextTurn"]["status"],"failed")
        self.assertEqual([e["stage"] for e in state["dshTextTurn"]["events"]],
                         ["accepted","handoff","sdk_received","failed"])
        self.assertEqual(self.link.model_posts,0)

    def test_created_session_without_acceptance_is_unknown(self):
        self.start("created_only")
        self.wait(lambda:self.host.phase=="error")
        self.assertEqual(self.link.session_id,SID)
        self.assertIsNone(self.link._accepted_session)
        self.assertIsNone(self.association())

    def test_wrong_revision_type_never_associates_even_if_legacy_reply_arrives(self):
        self.start("wrong_revision_type")
        self.wait(lambda:self.host.phase in ("done","error"))
        self.assertIsNone(self.link._accepted_session)
        self.assertIsNone(self.association())

    def test_wrong_official_session_never_associates(self):
        self.start("wrong_session")
        self.wait(lambda:self.host.phase=="error")
        self.assertEqual(self.link.session_id,SID)
        self.assertIsNone(self.link._accepted_session)
        self.assertIsNone(self.association())

    def test_replaced_profile_at_same_path_cannot_read_old_association(self):
        self.start("reply");self.wait(lambda:self.host.phase=="done")
        self.assertEqual(self.association().session_id,SID)
        self.host.begin_shutdown()
        os.replace(self.app.path,self.root/"retired-fiction.sqlite3")
        replacement=Assistant(self.app.path)
        self.assertIsNone(self.association())
        self.assertIsNone(self.association(app=replacement))

    def test_accepted_then_failed_keeps_only_historical_association(self):
        self.start("accepted_failed")
        self.wait(lambda:self.host.phase=="error")
        r=self.association()
        self.assertEqual((r.session_id,r.status),(SID,"failed"))

    def test_accepted_stop_keeps_withdrawn_observation_not_permission(self):
        self.start("manual")
        self.peer.accept()
        self.wait(lambda:self.association() is not None)
        self.assertEqual(self.association().status,"observing")
        self.assertTrue(self.host.command(dict(kind="dsh_stop",taskId=self.task.task_id,revision=self.task.revision)))
        self.assertEqual(self.association().status,"withdrawn")
        self.assertIsNone(delegation.latest(self.app,self.project))
        self.assertTrue(self.host._dsh_task is None)
        self.assertTrue(self.link._cancel.is_set())

    def test_forget_before_late_acceptance_never_restores_association(self):
        self.start("manual_held")
        self.assertTrue(self.peer.idle_read.wait(2))
        with self.host.lock:
            self.assertTrue(task_history.forget(self.app,self.project))
        self.peer.accept();self.peer.answer()
        self.wait(lambda:self.host.phase in ("done","error"))
        self.assertIsNone(self.association())
        self.assertEqual(task_history.list_recent(self.app,self.project)["records"],[])

    def test_accepted_receipt_cannot_restore_new_epoch_or_different_turn(self):
        self.start("manual_held")
        self.peer.accept();self.wait(lambda:self.association() is not None)
        self.assertTrue(self.peer.idle_read.wait(2))
        receipt=self.link._accepted_session
        original=self.host._task_history_ticket
        self.assertIs(receipt.observation,original)
        self.assertTrue(task_history.forget(self.app,self.project))
        self.assertIsNone(self.association())
        # Actual original task still locally active. Even a new internally
        # accepted history ticket in a new epoch, with the exact same old
        # request stamp, cannot consume the old receipt.
        regenerated=task_history.begin(self.app,self.task,self.turn+1,kind="text",receiver="local_fixture",
                                       official_request_id=receipt.request_id)
        self.assertIsNotNone(regenerated);self.assertNotEqual(regenerated.epoch,self.epoch)
        self.assertTrue(task_history.append(self.app,regenerated,["accepted","sdk_received"],official_session=receipt))
        self.assertIsNone(self.association(epoch=regenerated.epoch,turn=regenerated.turn))
        self.assertFalse(task_history.append(self.app,original,["accepted","handoff","sdk_received","reply"],official_session=receipt))
        # The same exact local turn number re-created in another new epoch
        # also is not the original Observation object.
        self.assertTrue(task_history.forget(self.app,self.project))
        same_turn=task_history.begin(self.app,self.task,self.turn,kind="text",receiver="local_fixture",
                                     official_request_id=receipt.request_id)
        self.assertIsNotNone(same_turn)
        self.assertTrue(task_history.append(self.app,same_turn,["accepted","sdk_received"],official_session=receipt))
        self.assertIsNone(self.association(epoch=same_turn.epoch,turn=same_turn.turn))
        self.peer.answer();self.wait(lambda:self.host.phase=="done")
        self.assertIsNone(self.association(epoch=regenerated.epoch,turn=regenerated.turn))
        self.assertIsNone(self.association(epoch=same_turn.epoch,turn=same_turn.turn))

    def test_forget_after_success_deletes_private_association_same_row(self):
        self.start("reply");self.wait(lambda:self.host.phase=="done")
        self.assertEqual(self.association().session_id,SID)
        self.assertTrue(task_history.forget(self.app,self.project))
        self.assertIsNone(self.association())
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM observed_dsh_turn").fetchone(),(0,))

    def test_wrong_local_turn_stamp_cannot_bind_real_receipt(self):
        self.start("manual_held")
        self.peer.accept();self.wait(lambda:self.association() is not None)
        self.assertTrue(self.peer.idle_read.wait(2))
        receipt=self.link._accepted_session
        # The original request stamp cannot be rebound to another history row.
        self.assertIsNone(task_history.begin(self.app,self.task,self.turn+1,kind="text",receiver="local_fixture",
                                            official_request_id=receipt.request_id))
        other=task_history.begin(self.app,self.task,self.turn+1,kind="text",receiver="local_fixture",
                                 official_request_id="f"*24)
        self.assertIsNotNone(other)
        # Valid historical progress is independent; wrong receipt/turn cannot
        # create an association or replace the original association.
        self.assertTrue(task_history.append(self.app,other,["accepted","sdk_received"],official_session=receipt))
        self.assertIsNone(self.association(turn=self.turn+1))
        self.assertTrue(task_history.append(self.app,other,["accepted","sdk_received","model_step"],official_session=SID))
        self.assertIsNone(self.association(turn=self.turn+1))
        self.assertEqual(self.association().session_id,SID)
        self.peer.answer();self.wait(lambda:self.host.phase=="done")


class OldSessionHistory(unittest.TestCase):
    def test_old_schema_read_unknown_and_next_begin_migrates_no_backfill(self):
        with TemporaryDirectory() as root:
            app=Assistant(Path(root)/"legacy.sqlite3")
            try:
                task=delegation.start(app,"fictional","legacy synthetic")
                prior=task_history.begin(app,task,1,kind="text",receiver="deepseek")
                self.assertTrue(task_history.append(app,prior,["accepted","sdk_received","reply"]))
                with sqlite3.connect(app.path) as db:
                    db.execute("DROP INDEX observed_dsh_official_request")
                    db.execute("ALTER TABLE observed_dsh_turn DROP COLUMN official_request_stamp")
                    db.execute("ALTER TABLE observed_dsh_turn DROP COLUMN official_session_id")
                self.assertIsNone(task_history.official_session_association(app,"fictional",epoch=prior.epoch,
                    task_id=task.task_id,revision=1,turn=1))
                self.assertEqual(task_history.list_recent(app,"fictional")["records"][0]["status"],"reply")
                next_ticket=task_history.begin(app,task,2,kind="text",receiver="deepseek",official_request_id="b"*24)
                self.assertIsNotNone(next_ticket)
                self.assertIsNone(task_history.official_session_association(app,"fictional",epoch=prior.epoch,
                    task_id=task.task_id,revision=1,turn=1))
                with sqlite3.connect(app.path) as db:
                    self.assertEqual(db.execute("SELECT official_session_id FROM observed_dsh_turn ORDER BY turn").fetchall(),
                                     [(None,),(None,)])
            finally:
                owner=getattr(app,"_dsh_live_creator",None)
                if owner:owner.close()
