"""Actual original Host/SQLite independent full conversation retention."""
import json,sqlite3
from .test_independent_root_host import RootHost,_Model
from .test_official_ordinary_voice_host import VoiceHost
from desktop.voice.test_continuous import wait
from .independent_root import _selected_root_history

class FullRootHistory(RootHost):
    def test_full_original_root_history_retained_across_many_turns(self):
        self.command("fictional first",dict(kind="reply",message="甲"*1250+" original beginning"))
        for i in range(6):
            self.command(f"fictional follow-up {i}",dict(kind="reply",message=f"fictional answer {i}"))
        self.assertEqual(len(self.recent()),14)
        self.assertEqual(self.recent()[1][1],"甲"*1250+" original beginning")
        self.assertEqual(len(self.m.inputs[-1]["payload"]["history"]),12)
        self.assertEqual(self.m.inputs[-1]["payload"]["history"][1]["text"],self.recent()[1][1])
        self.assertEqual(self.peers,[])
        # A deliberately tiny software transport test cannot delete or slice
        # any persisted complete user/assistant turns.
        with sqlite3.connect(self.app.path) as db:
            rows,omitted=_selected_root_history(db,byte_limit=300)
            self.assertTrue(omitted);self.assertTrue(rows);self.assertEqual(len(rows)%2,0)
            self.assertEqual(rows[-1],self.recent()[-1]);self.assertEqual(len(self.recent()),14)
    def test_actual_model_context_capacity_failure_is_not_unknown_or_a_fake_work(self):
        self.m.run=lambda *_:{"kind":"root-model-text","status":"context_window"}
        self.assertTrue(self.h.command({"kind":"text","text":"fictional input beyond selected model"}))
        self.finish()
        self.assertEqual(self.peers,[]);self.assertEqual(self.recent(),[])
        self.assertIn("没有发送模型请求",self.h.detail)

    def test_unknown_backend_work_is_context_not_a_global_chat_lock_or_grant(self):
        from unittest.mock import patch
        from . import delegation
        self.command("fictional work",dict(kind="delegate",goal="fictional selected previous work"))
        previous=self.h._dsh_task
        with self.h.lock,patch.object(delegation,"revoke",return_value=False):
            self.assertFalse(self.h._dsh_stop_locked(previous))
        self.assertIs(self.h._dsh_unknown_stop,previous)
        self.command("what happened to that work",dict(kind="reply",message="fictional outcome is unknown"))
        self.assertEqual(self.m.inputs[-1]["payload"]["task"],{"goal":previous.goal,"state":"unknown"})
        self.assertEqual(self.h.detail,"fictional outcome is unknown")
        self.assertEqual(len(self.peers),1)
        self.command("try old task again",dict(kind="continue",goal="fictional redo"))
        self.assertEqual(len(self.peers),1)
        self.command("new actual effect",dict(kind="delegate",goal="fictional new effect"))
        self.assertEqual(len(self.peers),1)
        self.assertIs(self.h._dsh_unknown_stop,previous)

class FullRootVoiceHistory(VoiceHost):
    def test_unknown_old_backend_does_not_block_actual_asr_capability_question(self):
        from unittest.mock import patch
        from . import delegation
        m=_Model()
        self.assertTrue(self.host.bind_independent_root(m,authorized=lambda:True,authorize_dsh=lambda *_:True,
            share_recent=True,share_task=True))
        m.results.append(dict(kind="delegate",goal="fictional previous work"))
        self.assertTrue(self.host.command(dict(kind="text",text="fictional first work")));self.settled(1)
        old=self.host._dsh_task
        with self.host.lock,patch.object(delegation,"revoke",return_value=False):
            self.assertFalse(self.host._dsh_stop_locked(old))
        self.assertIs(self.host._dsh_unknown_stop,old)
        self.speech_text="现在能看到屏幕吗？"
        m.results.append(dict(kind="reply",message="当前没有读取或观察屏幕。"))
        self.open();self.say()
        self.assertTrue(wait(lambda:self.host.phase=="done" and self.host._local_reply is None,4))
        self.assertEqual(len(self.uploads),1);self.assertEqual(len(self.tasks),1)
        self.assertEqual(m.inputs[-1]["payload"]["text"],self.speech_text)
        self.assertEqual(m.inputs[-1]["payload"]["task"]["state"],"unknown")
        self.assertEqual(self.host.detail,"当前没有读取或观察屏幕。")
        self.assertIs(self.host._dsh_unknown_stop,old)

from .test_independent_root_host import RootCapabilityHost

class UnknownVisualRoot(RootCapabilityHost):
    def test_unknown_visual_effect_keeps_keyboard_and_honest_new_goal_feedback(self):
        from desktop.dsh_visual.gnome_live import SelectedWindowResult
        from . import delegation,task_history
        def unknown(app,task,stop,*,progress):
            self.visual_calls.append(task)
            return SelectedWindowResult(task.task_id,task.revision,"unknown",True,True,())
        owner=self.h._independent_root
        owner.visual.run=unknown
        self.command("operate a fictional app",dict(kind="visual",goal="fictional actual operation"))
        old=owner.work
        self.assertEqual(old.status,"unknown")
        self.assertTrue(self.h.snapshot(native=True)["officialOrdinaryInput"]["available"])
        self.command("can you currently see my screen",dict(kind="reply",message="No screen is currently observed."))
        self.assertEqual(self.h.snapshot(native=True)["independentRootReply"]["status"],"reply")
        self.assertIsNone(self.m.inputs[-1]["payload"]["task"])
        self.assertEqual(self.m.inputs[-1]["payload"]["previousVisual"],{"goal":old.task.goal,"state":"unknown"})
        self.command("open a different fictional application",dict(kind="visual",goal="open independent fictional app"))
        snap=self.h.snapshot(native=True)
        self.assertEqual(snap["independentRootReply"]["status"],"blocked")
        self.assertIn("尚待核对",snap["detail"])
        self.assertEqual(self.visual_calls,[old.task]);self.assertEqual(self.peers,[])
        self.assertIs(owner.work,old);self.assertFalse(delegation.current(self.app,old.task))
        # New physical-unknown retirement closes native liveness without
        # deleting the original unresolved row or its actual history.
        self.assertEqual(task_history.visual_fence(self.app,old.task.project),
                         (old.task.task_id,old.task.revision,old.task.project,old.task.project_stamp))
        self.assertEqual(task_history.capability_receipt(self.app,old.ticket)["status"],"unknown")
        self.command("look up a different public fictional topic",dict(kind="web_lookup",query="fictional public query"))
        public=owner.readonly_work
        self.assertIsNotNone(public)
        self.assertEqual(public.status,"completed")
        self.assertIn("https://example.org/source",self.h.detail)
        self.assertEqual(self.h.snapshot(native=True)["independentRootWork"]["status"],"completed")
        self.assertFalse(delegation.current(self.app,public.task))
        self.assertIs(owner.work,old);self.assertFalse(delegation.current(self.app,old.task))
        # New physical-unknown retirement closes native liveness without
        # deleting the original unresolved row or its actual history.
        self.assertEqual(task_history.visual_fence(self.app,old.task.project),
                         (old.task.task_id,old.task.revision,old.task.project,old.task.project_stamp))
        self.assertEqual(task_history.capability_receipt(self.app,old.ticket)["status"],"unknown")
        self.assertEqual(task_history.capability_receipt(self.app,public.ticket)["status"],"completed")
        self.assertEqual(self.recent()[-1][0],"assistant")
        self.command("ordinary conversation again",dict(kind="reply",message="still here"))
        self.assertEqual(self.h.detail,"still here")

class RestartUnknownRoot(RootCapabilityHost):
    def test_reopened_archive_keeps_unknown_receipt_and_accepts_new_public_query(self):
        from desktop.dsh_visual.gnome_live import SelectedWindowResult
        from . import Assistant,delegation,task_history
        from .official_ordinary_link import OfficialOrdinaryLink
        from desktop.qa.native_official_companion_text import CompanionHost
        from unittest.mock import patch
        owner=self.h._independent_root
        owner.visual.run=lambda app,task,stop,**kw:SelectedWindowResult(task.task_id,task.revision,"unknown",True,True,())
        self.command("fictional actual operation",dict(kind="visual",goal="fictional prior work"))
        old=owner.work;self.assertEqual(old.status,"unknown")
        self.h.begin_shutdown();self.app._dsh_live_creator.close();self.link.close()
        reopened=Assistant(self.app.path)
        newlink=OfficialOrdinaryLink(self.root,"a"*64,object(),fixture=True)
        newhost=CompanionHost(reopened,dsh=newlink,dsh_text_only=True,plain_keyboard=True,dsh_project_name="fictional")
        self.addCleanup(newhost.begin_shutdown);self.addCleanup(newlink.close)
        model=_Model();model.results.append(dict(kind="web_lookup",query="different fictional current public facts"))
        with patch.object(newlink,"available",return_value=True):
            self.assertTrue(newhost.bind_independent_root(model,authorized=lambda:True,authorize_dsh=lambda *_:True,
                share_recent=True,share_task=True,web=owner.web))
            # Recreated owner cannot revive the old physical liveness; it
            # observes the retained unresolved original receipt, separately.
            self.assertFalse(delegation.current(reopened,old.task))
            self.assertTrue(newhost.command({"kind":"text","text":"look up a different fictional public topic"}))
            self.assertTrue(wait(lambda:newhost._local_reply is None and newhost.phase in ("done","error"),3))
            snap=newhost.snapshot(native=True);self.assertEqual(snap["independentRootDiagnostic"],"web_completed")
            self.assertIsNone(model.inputs[0]["payload"]["task"])
            self.assertEqual(model.inputs[0]["payload"]["previousVisual"],{"goal":old.task.goal,"state":"unknown"})
            historical=newhost._independent_root._historical_unknown
            work=newhost._independent_root.readonly_work
            self.assertEqual(historical,old.task);self.assertIsNone(newhost._dsh_task)
            self.assertFalse(delegation.current(reopened,work.task))
            self.assertEqual(task_history.capability_receipt(reopened,old.ticket)["status"],"unknown")
            self.assertEqual(task_history.capability_receipt(reopened,work.ticket)["status"],"completed")
            self.assertIn("https://example.org/source",snap["detail"])
    def test_fixed_model_shape_and_provider_status_never_exposes_raw(self):
        self.m.run=lambda *_:{"kind":"root-model-text","status":"completed","text":"fictional malformed response"}
        self.assertTrue(self.h.command({"kind":"text","text":"fictional query"}));self.finish()
        snap=self.h.snapshot(native=True)
        self.assertEqual(snap["independentRootDiagnostic"],"model_proposal_json")
        self.assertNotIn("fictional malformed",str(snap["detail"]))
        self.m.run=lambda *_:{"kind":"root-model-text","status":"provider_rate_limit"}
        self.assertTrue(self.h.command({"kind":"text","text":"different fictional question"}));self.finish()
        snap=self.h.snapshot(native=True)
        self.assertEqual(snap["independentRootDiagnostic"],"model_provider_rate_limit")
        self.assertIn("请求过多",snap["detail"])
    def test_signed_format_and_actual_local_scope_failures_are_distinct(self):
        cases=[
            ({"kind":"root-model-text","status":"proposal_duplicate_fields"},"model_proposal_duplicate_fields","出现了冲突"),
            ({"kind":"root-model-text","status":"proposal_fields"},"model_proposal_fields","完整的执行目标"),
            ({"kind":"root-model-text","status":"completed","text":'{"kind":"continue","goal":"fictional old target"}'},"model_proposal_task_context","不能继续"),
            ({"kind":"root-model-text","status":"completed","text":'{"kind":"remember","fact":"fictional unknown fact"}'},"model_proposal_memory_literal","没有读写记忆"),
        ]
        for response,diagnostic,phrase in cases:
            self.m.run=lambda *_:response
            self.assertTrue(self.h.command({"kind":"text","text":"fictional new request"}));self.finish()
            snap=self.h.snapshot(native=True)
            self.assertEqual(snap["independentRootDiagnostic"],diagnostic)
            self.assertIn(phrase,snap["detail"])
            self.assertNotIn("fictional",snap["detail"])
            self.assertEqual(self.peers,[]);self.assertEqual(self.visual_calls,[]);self.assertEqual(self.web_calls,[])

