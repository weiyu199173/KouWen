"""Actual original Host, local SQLite and signed ordinary DSH test peer.
The selected root provider is an explicit synthetic in-process test adapter.
"""
import hashlib,json,sqlite3,threading
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from desktop.assistant import Assistant,delegation,task_history
from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
from desktop.assistant.test_official_ordinary_link import OrdinaryListener
from desktop.qa.native_official_companion_text import CompanionHost
from desktop.voice.test_continuous import wait
from desktop.assistant.test_official_ordinary_voice_host import VoiceHost


class _Model:
    def __init__(self):self.results=[];self.inputs=[];self.entered=threading.Event();self.release=None
    def available(self):return True
    def run(self,intent,current):
        assert current()
        self.inputs.append(intent.wire());self.entered.set()
        if self.release is not None:self.release.wait(2)
        assert self.results
        return {"kind":"root-model-text","status":"completed","text":json.dumps(self.results.pop(0))}


class RootHost(TestCase):
    def setUp(self):
        root=self.root=Path(self.enterContext(TemporaryDirectory()))
        self.app=Assistant(root/"state.sqlite3")
        self.link=OfficialOrdinaryLink(root,"a"*64,object(),fixture=True)
        self.h=CompanionHost(self.app,dsh=self.link,dsh_text_only=True,plain_keyboard=True,dsh_project_name="fictional")
        self.addCleanup(self.h.begin_shutdown);self.addCleanup(self.link.close)
        self.m=_Model();self.peers=[];self.allowed=True;self.connected=True;self.delegation_allowed=True
        def listener(*_):
            l=OrdinaryListener(root,len(self.peers)+1,"reply");self.peers.append(l);return l
        self.enterContext(patch.object(self.link,"available",side_effect=lambda:self.connected))
        self.enterContext(patch.object(self.link,"_same_peer",side_effect=lambda p:p is self.peers[-1].peer and not p.closed.is_set()))
        self.enterContext(patch("desktop.assistant.official_ordinary_link.socket.socket",side_effect=listener))
        self.assertTrue(self.h.bind_independent_root(self.m,authorized=lambda:self.allowed,
            authorize_dsh=lambda *_:self.delegation_allowed,share_recent=True,share_task=True))
    def command(self,text,result,*,new=False):
        self.m.results.append(result)
        p=dict(kind="text",text=text)
        if new:p["newSession"]=True
        self.assertTrue(self.h.command(p));self.finish()
    def finish(self):
        self.assertTrue(wait(lambda:self.h._local_reply is None and self.h.phase in ("done","error"),3))
    def recent(self):
        with sqlite3.connect(self.app.path) as db:return db.execute("SELECT role,body FROM recent ORDER BY id").fetchall()
    def test_real_reply_while_dsh_unavailable_uses_same_original_recent_only(self):
        self.app.handle("记住：fictional private note")
        self.connected=False
        self.assertTrue(self.h.snapshot(native=True)["officialOrdinaryInput"]["available"])
        self.command("hello",dict(kind="reply",message="hello reply"))
        self.assertEqual(self.h.phase,"done");self.assertEqual(self.h._reply_source,"local_chat")
        snap=self.h.snapshot(native=True)
        self.assertEqual(snap["independentRootReply"]["status"],"reply");self.assertNotIn("dshTask",snap)
        self.assertEqual(snap["detail"],"hello reply")
        self.command("another",dict(kind="reply",message="another reply"))
        self.assertEqual(self.peers,[]);self.assertIsNone(self.h._dsh_task)
        self.assertEqual(self.recent(),[("user","hello"),("assistant","hello reply"),("user","another"),("assistant","another reply")])
        self.assertEqual(self.m.inputs[1]["payload"]["history"],[{"role":"user","text":"hello"},{"role":"assistant","text":"hello reply"}])
        self.assertNotIn("fictional private note",json.dumps(self.m.inputs))
    def test_only_model_work_proposal_dispatches_original_dsh_and_continuation(self):
        self.command("first work",dict(kind="delegate",goal="first interpreted goal"))
        first=self.h._dsh_task;self.assertEqual(first.goal,"first interpreted goal")
        self.command("thanks",dict(kind="reply",message="welcome"))
        self.assertIs(self.h._dsh_task,first);self.assertEqual(len(self.peers),1)
        self.command("continue first",dict(kind="continue",goal="continue interpreted"))
        self.assertIs(self.h._dsh_task,first);self.assertEqual(len(self.peers),2)
        self.assertEqual(self.peers[0].peer.sid,self.peers[1].peer.sid)
        self.assertEqual(self.peers[1].peer.goal,"continue interpreted")
        grant=self.peers[1].peer.arm
        root_request=self.m.inputs[2]["requestId"]
        self.assertEqual(grant["rootExecution"],{"requestId":root_request,"inputHash":hashlib.sha256(b"continue first").hexdigest()})
        self.assertEqual(grant["goalHash"],hashlib.sha256(b"continue interpreted").hexdigest())
        self.command("another work",dict(kind="independent",goal="another interpreted goal"))
        self.assertNotEqual(first.task_id,self.h._dsh_task.task_id);self.assertEqual(len(self.peers),3)
        self.assertIsNone(self.peers[2].peer.arm["sessionId"])
        self.assertNotIn("sessionId",json.dumps(self.m.inputs))
        self.assertEqual(self.m.inputs[1]["payload"]["task"],{"goal":"first interpreted goal","state":"completed"})
        p=task_history.list_recent(self.app,"fictional")
        self.assertEqual(len(p["records"]),3)
        self.assertEqual({r["status"] for r in p["records"]},{"reply"})
    def test_contextual_current_work_then_real_work_then_plain_conversation(self):
        # Scripted model proposals exercise actual original Host/SQLite and
        # the signed backend peer. The model's real semantic quality needs
        # the separately approved user trial.
        self.command("解释一个虚构知识问题",dict(kind="reply",message="虚构知识答复"))
        self.command("了解虚构地点星湾",dict(kind="reply",message="虚构对话背景"))
        self.assertEqual(self.peers,[])
        self.command("明天的最新情况呢",dict(kind="delegate",goal="查证虚构地点星湾明天的最新资料"))
        self.assertEqual(self.h.phase,"done")
        self.assertEqual(self.peers[0].peer.goal,"查证虚构地点星湾明天的最新资料")
        self.assertIn(("了解虚构地点星湾"),[row["text"] for row in self.m.inputs[-1]["payload"]["history"]])
        self.assertEqual(self.peers[0].peer.arm["rootExecution"]["inputHash"],hashlib.sha256("明天的最新情况呢".encode()).hexdigest())
        self.command("另一个独立工作：完成虚构构建",dict(kind="independent",goal="在获准工作区执行虚构构建并核对结果"))
        self.assertEqual(len(self.peers),2)
        self.assertEqual(self.peers[1].peer.goal,"在获准工作区执行虚构构建并核对结果")
        self.command("谢谢，解释什么是质数",dict(kind="reply",message="虚构普通知识答复"))
        self.assertEqual(len(self.peers),2)
        self.assertEqual(self.h.snapshot(native=True)["independentRootReply"]["status"],"reply")

    def test_stale_dialogue_epoch_rejects_proposal_before_any_dsh_call(self):
        self.m.release=threading.Event();self.m.results.append(dict(kind="delegate",goal="work"))
        self.assertTrue(self.h.command(dict(kind="text",text="fictional work")))
        self.assertTrue(self.m.entered.wait(1))
        self.app.handle("记住：changed fictional epoch")
        self.m.release.set();self.finish()
        self.assertEqual(self.peers,[]);self.assertIsNone(self.h._dsh_task)
    def test_stop_during_root_model_keeps_old_reply_out_of_history_and_dsh(self):
        self.m.release=threading.Event();self.m.results.append(dict(kind="delegate",goal="work"))
        self.assertTrue(self.h.command(dict(kind="text",text="fictional work")))
        self.assertTrue(self.m.entered.wait(1))
        tid=self.h.snapshot(native=True)["localReplyId"]
        self.assertTrue(self.h.command(dict(kind="stop",localReplyId=tid)))
        self.m.release.set();self.finish()
        self.assertEqual(self.peers,[]);self.assertEqual(self.recent(),[])
        self.assertEqual(self.h._reply_source,"local_chat_cancelled")
    def test_stale_compare_and_set_in_actual_delegation_writer_leaves_previous(self):
        self.command("first work",dict(kind="delegate",goal="first"))
        old=self.h._dsh_task;real=delegation.start
        def race(*a,**kw):
            self.app.handle("记住：changed at actual CAS")
            return real(*a,**kw)
        with patch.object(delegation,"start",side_effect=race):
            self.command("new work",dict(kind="independent",goal="new"))
        self.assertEqual(self.h.phase,"error");self.assertEqual(len(self.peers),1)
        self.assertIs(self.h._dsh_task,old);self.assertTrue(delegation.current(self.app,old))
        self.assertFalse(self.h._dsh_paused)
    def test_no_implicit_memory_revision_or_delegation_escalation(self):
        self.command("fictional info",dict(kind="remember",fact="fictional info"))
        with sqlite3.connect(self.app.path) as db:self.assertEqual(db.execute("SELECT count(*) FROM notes").fetchone()[0],0)
        self.delegation_allowed=False
        self.command("explicit help",dict(kind="delegate",goal="work"))
        self.assertEqual(self.peers,[]);self.assertIsNone(self.h._dsh_task)
        self.assertEqual(self.h.phase,"error")
    def test_foreign_task_does_not_become_root_execution_authority(self):
        foreign=Assistant(self.app.path)
        other=delegation.start(foreign,"fictional","foreign")
        try:
            self.command("new work",dict(kind="delegate",goal="work"))
            self.assertEqual(self.h.phase,"error");self.assertEqual(self.peers,[])
            self.assertTrue(delegation.current(foreign,other))
        finally:delegation.revoke(foreign,other)


class RootVoiceHost(VoiceHost):
    def test_root_actual_voice_reply_then_explicit_delegation_uses_same_receipt(self):
        m=_Model()
        self.assertTrue(self.host.bind_independent_root(m,authorized=lambda:True,authorize_dsh=lambda *_:True,
            share_recent=True,share_task=True))
        self.open()
        m.results.append(dict(kind="reply",message="fictional root response"));self.say()
        self.assertTrue(wait(lambda:self.host.phase=="done" and self.host._local_reply is None,3))
        self.assertEqual(self.tasks,[]);self.assertEqual(len(self.uploads),1)
        m.results.append(dict(kind="delegate",goal="fictional interpreted work"));self.say();self.settled(1)
        self.assertEqual(len(self.uploads),2);self.assertEqual(len(m.inputs),2)
        self.assertEqual(self.tasks[0].peer.arm["source"],"voice")
        arm=self.tasks[0].peer.arm
        incoming_hash=hashlib.sha256(m.inputs[1]["payload"]["text"].encode()).hexdigest()
        self.assertEqual(arm["speech"]["goalHash"],incoming_hash)
        self.assertEqual(arm["speech"]["requestId"],self.uploads[1]["requestId"])
        self.assertEqual(arm["rootExecution"],{"requestId":m.inputs[1]["requestId"],"inputHash":incoming_hash})
        self.assertEqual(arm["goalHash"],hashlib.sha256(b"fictional interpreted work").hexdigest())
        self.assertEqual(self.tasks[0].peer.goal,"fictional interpreted work")
        from .official_desktop_link import _mac
        fields=[arm[k] for k in ("nonce","taskId","revision","requestId","goalHash","source","speech","sessionId","rootExecution")]
        self.assertEqual(arm["mac"],_mac("a"*64,["kouwen-ordinary-root-execution-v1",*fields]))
        self.assertEqual(self.host._dsh_task.goal,"fictional interpreted work")


class RootCapabilityHost(RootHost):
    def setUp(self):
        super().setUp()
        from types import SimpleNamespace
        root=self.h._independent_root;self.web_calls=[];self.visual_calls=[]
        self.release_web=None;self.entered_web=threading.Event()
        def web(intent,proposal,task,current):
            from .official_root_model import RootWebReceipt
            assert current()
            self.web_calls.append((intent,proposal,task));self.entered_web.set()
            if self.release_web is not None:self.release_web.wait(3)
            if not current():return RootWebReceipt(task.task_id,task.revision,"unknown")
            return RootWebReceipt(task.task_id,task.revision,"completed",(
                {"url":"https://example.org/source","title":"Fictional source","snippet":"Fictional sourced result"},))
        def visual(app,task,stop,*,progress):
            from desktop.dsh_visual.gnome_live import SelectedWindowResult
            assert app is self.app and delegation.current(app,task)
            self.visual_calls.append(task)
            assert progress("confirming")
            assert progress("select_window","123ABC")
            snapshot=self.h.snapshot(native=True)
            assert snapshot["independentRootWork"]["stage"]=="select_window" and "123ABC" in snapshot["detail"]
            assert progress("reading_back") and not stop.is_set()
            return SelectedWindowResult(task.task_id,task.revision,"needs_user_verification",True,False,(),True,True)
        root.web=SimpleNamespace(web_available=lambda:True,web_lookup=web)
        root.visual=SimpleNamespace(available=lambda:True,run=visual)

    def test_product_consent_is_not_os_sharing_but_can_be_revoked_explicitly(self):
        owner=self.h._independent_root
        owner.visual.permission_state=lambda:dict(permission_active=False,operation_active=False,stop_pending=False)
        closed=[];owner.visual.product_consent_active=lambda:True
        owner.visual.close=lambda:closed.append(True)
        self.assertEqual(owner.desktop_permission_state(),dict(permission_active=False,operation_active=False,stop_pending=False,product_consent_active=True))
        self.assertTrue(owner.stop_desktop_permission_locked());self.assertEqual(closed,[True])
    def test_settled_visual_is_read_only_history_and_new_question_is_not_active_work(self):
        owner=self.h._independent_root
        self.command("fictional initial desktop objective",dict(kind="visual",goal="fictional old visual goal"))
        old=owner.work;self.assertEqual(old.status,"needs_user_verification")
        self.assertEqual(len(self.visual_calls),1)
        self.command("fictional unrelated knowledge question",dict(kind="reply",message="fictional direct answer"))
        context=self.m.inputs[-1]["payload"]
        self.assertIsNone(context["task"])
        self.assertEqual(context["previousVisual"],dict(goal=old.task.goal,state="needs_user_verification"))
        self.assertEqual(context["history"][0],dict(role="user",text="fictional initial desktop objective"))
        self.assertEqual(context["history"][1],dict(role="assistant",text="这次电脑操作的实际结果仍需核对。"))
        self.assertEqual(self.h.detail,"fictional direct answer");self.assertEqual(len(self.visual_calls),1)
        self.assertIs(owner.work,old);self.assertTrue(delegation.current(self.app,old.task))
    def test_actual_scoped_app_open_candidate_does_not_turn_generic_visual_into_app_authority(self):
        root=self.h._independent_root
        root.visual.app_launch_available=lambda:True
        from desktop.dsh_visual.gnome_live import SelectedWindowResult
        from .root_intent import RootProposal
        observed=[]
        def actual(app,task,stop,*,progress):
            w=root.work
            verdict=root.authorize_native_app_launch(app,task,w.job.intent,w.proposal)
            observed.append(verdict)
            alien=RootProposal(w.job.intent,"visual",goal=w.proposal.goal,app_launch=True)
            self.assertFalse(root.authorize_native_app_launch(app,task,w.job.intent,alien))
            return SelectedWindowResult(task.task_id,task.revision,"needs_user_verification",True,False,(),True,True)
        root.visual.run=actual
        self.command("fictional explicit application launch",dict(kind="visual",goal="fictional installed app",appLaunch=True))
        self.assertEqual(observed,[True]);self.assertIs(root.work.proposal.app_launch,True)
        self.command("fictional generic observation",dict(kind="visual",goal="fictional view"))
        self.assertEqual(observed,[True,False]);self.assertIs(root.work.proposal.app_launch,False)
    def test_web_visual_and_explicit_dsh_are_one_original_task_authority(self):
        self.command("look up fictional public topic",dict(kind="web_lookup",query="fictional public topic"))
        w=self.h._independent_root.work
        self.assertIsNotNone(w);self.assertEqual(w.status,"completed");self.assertTrue(w.released)
        self.assertEqual(self.peers,[]);self.assertEqual(self.web_calls[0][2],w.task)
        self.assertEqual(self.h.snapshot(native=True)["independentRootWork"]["status"],"completed")
        self.assertIn("https://example.org/source",self.h.detail)
        self.assertEqual(task_history.capability_receipt(self.app,w.ticket),{"kind":"web","status":"completed","evidence":{"sources":[{"url":"https://example.org/source","title":"Fictional source"}]}})
        self.assertEqual(self.m.inputs[-1]["payload"]["capabilities"],{"publicWeb":True,"visual":True})
        self.command("operate my selected fictional window",dict(kind="visual",goal="inspect and change fictional window"))
        v=self.h._independent_root.work
        self.assertIsNotNone(v);self.assertEqual(v.status,"needs_user_verification")
        self.assertEqual(self.peers,[]);self.assertEqual(self.visual_calls,[v.task])
        self.assertNotEqual(w.task.task_id,v.task.task_id)
        self.assertFalse(delegation.current(self.app,w.task));self.assertTrue(delegation.current(self.app,v.task))
        self.assertEqual(self.h.snapshot(native=True)["independentRootWork"]["status"],"needs_user_verification")
        self.assertEqual(task_history.capability_receipt(self.app,v.ticket)["evidence"],
            {"cleanup_known":True,"uncertain_input":False,"readback_changed":True,"model_done":True})
        self.command("use DSH for independent fictional work",dict(kind="independent",goal="DSH fictional work"))
        self.assertEqual(len(self.peers),1);self.assertIsNone(self.h._independent_root.work)
        self.assertFalse(delegation.current(self.app,v.task));self.assertIsNotNone(self.h._dsh_task)

    def test_stopped_web_cannot_publish_late_answer_or_admit_new_effect(self):
        self.release_web=threading.Event();self.m.results.append(dict(kind="web_lookup",query="fictional public topic"))
        self.assertTrue(self.h.command(dict(kind="text",text="look up fictional public topic")))
        self.assertTrue(self.entered_web.wait(2))
        w=self.h._independent_root.work
        tid=self.h.snapshot(native=True)["localReplyId"]
        self.assertTrue(self.h.command(dict(kind="stop",localReplyId=tid)))
        self.release_web.set();self.finish()
        self.assertFalse(delegation.current(self.app,w.task))
        self.assertEqual(self.peers,[]);self.assertNotIn("example.org",self.h.detail)
        self.assertEqual(task_history.capability_receipt(self.app,w.ticket)["status"],"unknown")
        self.assertNotEqual(w.status,"completed")
        self.command("plain conversation",dict(kind="reply",message="conversation still available"))
        self.assertEqual(self.h.detail,"conversation still available")

    def test_visual_owner_changes_veto_final_challenge_and_known_cleanup_allows_next(self):
        from desktop.dsh_visual.gnome_live import SelectedWindowResult
        entered=threading.Event()
        def held(app,task,stop,*,progress):
            assert progress("select_window","ABCDEF")
            entered.set()
            assert stop.wait(3)
            assert not progress("reading_back")
            return SelectedWindowResult(task.task_id,task.revision,"awaiting_permissions",True,False,())
        owner=self.h._independent_root;owner.visual.run=held
        self.m.results.append(dict(kind="visual",goal="fictional window action"))
        self.assertTrue(self.h.command(dict(kind="text",text="control fictional window")))
        self.assertTrue(entered.wait(2))
        w=owner.work
        self.assertTrue(owner._liveness(w.task.task_id,w.task.revision))
        self.allowed=False
        self.assertFalse(owner._liveness(w.task.task_id,w.task.revision))
        self.allowed=True
        tid=self.h.snapshot(native=True)["localReplyId"]
        self.assertTrue(self.h.command(dict(kind="stop",localReplyId=tid)))
        self.finish()
        self.assertEqual(w.status,"withdrawn");self.assertTrue(w.released and w.retire_known)
        self.assertIsNone(owner._previous())
        self.assertEqual(task_history.capability_receipt(self.app,w.ticket)["status"],"withdrawn")
        self.command("new fictional lookup",dict(kind="web_lookup",query="fictional lookup"))
        self.assertEqual(owner.work.status,"completed")
