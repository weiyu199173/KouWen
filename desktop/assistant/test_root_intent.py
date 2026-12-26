"""Fictional model proposals against actual original Assistant/Delegation.

No provider, input device, DSH Agent or execution; real private temp SQLite.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import json
from .session import Assistant
from . import delegation
from .root_intent import RootIntent


class RootIntentTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = Assistant(Path(self.temp.name) / "state.sqlite3")
        self.addCleanup(lambda: getattr(self.app, "_dsh_live_creator", None)
                        and self.app._dsh_live_creator.close())

    def test_direct_reply_does_not_open_task_or_store_memory(self):
        self.app.handle("记住：虚构私密旧记忆")
        intent = RootIntent("a" * 24, "请回答一个虚构问题")
        wire = json.dumps(intent.wire(), ensure_ascii=False)
        self.assertNotIn("虚构私密旧记忆", wire)
        self.assertEqual(intent.wire()["payload"]["history"], [])
        self.assertEqual(intent.wire()["payload"]["task"], None)
        proposal = intent.parse('{"kind":"reply","message":"虚构直接答复"}')
        self.assertIs(proposal.origin, intent)
        self.assertEqual(proposal.kind, "reply")
        self.assertIsNone(delegation.latest(self.app, None))
        with self.app._db() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM notes").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT count(*) FROM recent").fetchone()[0], 0)

    def test_explicit_history_and_task_do_not_export_owner_identity(self):
        task = delegation.start(self.app, None, "虚构原始目标")
        intent = RootIntent("b" * 24, "继续修改刚才的任务",
                            history=(("user", "虚构授权近对话"),),
                            task=task, task_state="active", share_task=True)
        wire = json.dumps(intent.wire(), ensure_ascii=False)
        self.assertIn("虚构原始目标", wire)
        self.assertIn("虚构授权近对话", wire)
        self.assertNotIn(task.task_id, wire)
        self.assertNotIn(str(self.app.path), wire)
        p = intent.parse('{"kind":"revise","goal":"虚构更正目标"}')
        self.assertIs(p.origin.task, task)
        self.assertEqual(delegation.latest(self.app, None), task)
        # The real original application owns the separate CAS. Model parsing
        # did not mutate it and cannot reauthorize a stale revision.
        corrected = delegation.revise(self.app, task, p.goal)
        self.assertEqual(corrected.revision, 2)
        self.assertFalse(delegation.current(self.app, p.origin.task))
        self.assertTrue(delegation.current(self.app, corrected))

    def test_independent_proposal_never_replaces_active_delegation(self):
        task = delegation.start(self.app, None, "虚构在途目标")
        intent = RootIntent("c" * 24, "另外找一个资料",
                            task=task, task_state="active", share_task=True)
        p = intent.parse('{"kind":"independent","goal":"虚构独立目标"}')
        self.assertEqual(p.kind, "independent")
        self.assertEqual(delegation.latest(self.app, None), task)
        self.assertIsNone(RootIntent("d" * 24, "继续").parse('{"kind":"continue","goal":"不存在旧目标"}'))

    def test_memory_candidates_are_literal_and_no_write(self):
        intent = RootIntent("d" * 24, "我喜欢暖铜，记住")
        self.assertEqual(intent.parse('{"kind":"remember","fact":"我喜欢暖铜"}').fact, "我喜欢暖铜")
        self.assertIsNone(intent.parse('{"kind":"remember","fact":"用户住在虚构旧地址"}'))
        read = RootIntent("e" * 24, "你还记得我喜欢什么颜色吗")
        self.assertEqual(read.parse('{"kind":"recall","query":"我喜欢"}').query, "我喜欢")
        with self.app._db() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM notes").fetchone()[0], 0)

    def test_reject_arbitrary_model_schemas_and_hidden_task(self):
        task = delegation.start(self.app, None, "虚构未获发送旧目标")
        intent = RootIntent("f" * 24, "你好", task=task, task_state="active")
        self.assertNotIn("虚构未获发送旧目标", json.dumps(intent.wire(), ensure_ascii=False))
        for response in (
            '{"kind":"reply","message":"a","message":"b"}',
            '{"kind":"delegate","goal":"虚构任务","provider":"different"}',
            '{"kind":"reply","message":NaN}',
            '{"kind":"continue","goal":"虚构旧目标"}',
            '{"kind":"delegate","goal":"虚构任务","taskId":"forged"}',
            '{"kind":"execute","tool":"shell"}',
            'not json',
        ):
            self.assertIsNone(intent.parse(response))
        self.assertTrue(delegation.current(self.app, task))

    def test_stop_candidate_not_stop_and_paused_cannot_continue(self):
        task = delegation.start(self.app, None, "虚构任务")
        intent = RootIntent("1" * 24, "我是不是该停止？", task=task,
                            task_state="active", share_task=True)
        p = intent.parse('{"kind":"stop_candidate","message":"停止意图需核实"}')
        self.assertEqual(p.kind, "stop_candidate")
        self.assertTrue(delegation.current(self.app, task))
        self.assertTrue(delegation.pause(self.app, task))
        paused = RootIntent("2" * 24, "继续", task=task, task_state="paused", share_task=True)
        self.assertIsNone(paused.parse('{"kind":"continue","goal":"旧作业"}'))

    def test_current_visual_control_witness_is_private_and_task_exact(self):
        import hashlib
        task=delegation.start(self.app,None,"fictional visual")
        h=lambda t:hashlib.sha256(t.encode()).hexdigest()
        c=("2"*24,h("fictional original user input"),h(task.goal),task.task_id,task.revision)
        r=RootIntent("3"*24,"fictional question",task=task,task_state="active",share_task=True,visual=True,visual_control=c)
        self.assertNotIn("visualControl",r.wire()["payload"])
        self.assertNotIn(c[0],json.dumps(r.wire()))
        for changed in (c[:2]+(h("different"),)+c[3:],c[:3]+("a"*32,c[4]),c[:4]+(2,)):
            with self.assertRaises(ValueError):
                RootIntent("3"*24,"fictional question",task=task,task_state="active",share_task=True,visual=True,visual_control=changed)

    def test_not_admitted_old_visual_task_cannot_be_continued_as_success(self):
        task=delegation.start(self.app,None,"fictional prior operation")
        r=RootIntent("e"*24,"fictional question",task=task,share_task=True,task_state="not_admitted",visual=True)
        self.assertEqual(r.wire()["payload"]["task"]["state"],"not_admitted")
        self.assertIsNone(r.parse('{"kind":"continue","goal":"retry the prior effect"}'))
        self.assertIsNone(r.parse('{"kind":"revise","goal":"replay prior effect"}'))
        self.assertEqual(r.parse('{"kind":"visual","goal":"fictional distinct new objective"}').kind,"visual")

    def test_installed_application_candidate_requires_explicit_current_capability_shape(self):
        goal='fictional open installed app'
        shape=json.dumps(dict(kind='visual',goal=goal,appLaunch=True))
        absent=RootIntent("8"*24,goal,visual=True)
        self.assertIsNone(absent.parse(shape))
        present=RootIntent("9"*24,goal,visual=True,app_launch_available=True,voice_reply=True)
        self.assertIs(present.parse(shape).app_launch,True)
        self.assertIs(present.parse(json.dumps(dict(kind='visual',goal=goal))).app_launch,False)
        self.assertIsNone(present.parse(json.dumps(dict(kind='visual',goal=goal,appLaunch=False))))
        self.assertIsNone(present.parse(json.dumps(dict(kind='visual',goal=goal,appLaunch=True,appId='untrusted'))))
        self.assertEqual(present.wire()["payload"]["appLaunch"],True)
        self.assertEqual(present.wire()["payload"]["voiceReply"],True)

    def test_visual_historical_predecessor_is_not_active_task_and_only_explicit_observation_shape_is_accepted(self):
        task=delegation.start(self.app,None,"fictional prior actual visual")
        r=RootIntent("f"*24,"fictional actual current observation",task=task,task_state="completed",share_task=True,
            visual=True,observe_only_available=True,previous_visual=(task.goal,"needs_user_verification"),previous_is_visual=True)
        self.assertIsNone(r.wire()["payload"]["task"])
        self.assertEqual(r.wire()["payload"]["previousVisual"],{"goal":task.goal,"state":"needs_user_verification"})
        self.assertIsNone(r.parse('{"kind":"continue","goal":"fictional repeat"}'))
        p=r.parse('{"kind":"visual","goal":"fictional current observation","observeOnly":true}')
        self.assertTrue(p.observe_only);self.assertFalse(p.app_launch);self.assertFalse(p.existing_focus_only)
        self.assertIsNone(r.parse('{"kind":"visual","goal":"fictional goal","observeOnly":false}'))
        self.assertIsNone(r.parse('{"kind":"visual","goal":"fictional goal","existingFocusOnly":true}'))
