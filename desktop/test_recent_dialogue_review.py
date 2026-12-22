"""Actual Host/SQLite; only fictional local models and user-owned temp profiles."""
from contextlib import closing
import json
import sqlite3
import subprocess
import sys
from threading import Event, Thread
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant, session
from desktop.host import Host
from desktop.test_latest_result_unknown import submit
from desktop.test_local_reply_stop import Fixture


COMMAND = "查看最近对话"
FIRST = ("帮我拟一条虚构天象展签 A-103", "第一轮已经保存的本机答复 A-104")
SECOND = ("帮我拟一条虚构天象展签 B-203", "第二轮已经保存的本机答复 B-204")
FOREIGN = ("独立虚构档案的输入 X-301", "独立虚构档案的答复 X-302")
CANCELED = ("已撤回的虚构输入 C-401", "已撤回的虚构答复 C-402")
FAILED = "失败的本机虚构输入 F-601"
CANARY = "查看命令不该调用模型 M-802"
EMPTY = "还没有已保存的本机对话。"


def records(path):
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
        return (db.execute("SELECT role,body FROM recent ORDER BY id").fetchall(),
                db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone())


def save_dialogue(f, pair):
    slot=f.arm(answer=pair[1])
    slot["release"].set()
    assert f.text(pair[0])==200
    done=f.wait_phase("done")
    assert done["detail"]==pair[1] and slot["arrived"].is_set()


def fresh_process(path, query=COMMAND):
    script = """
import json, sys
from desktop.host import Host
from desktop.assistant import Assistant
from desktop.test_latest_result_unknown import submit
def prohibited(*args, **kwargs): raise SystemExit("unexpected system tool")
host = Host(Assistant(sys.argv[1]), executor=prohibited, draft_executor=prohibited, enable_draft=True)
print(json.dumps(submit(host, sys.argv[2]), ensure_ascii=False))
"""
    result = subprocess.run([sys.executable, "-B", "-c", script, str(path), query], check=True,
                            text=True, capture_output=True, timeout=8)
    return json.loads(result.stdout)


class RecentDialogue(unittest.TestCase):
    def assert_read_view(self, state, *evidence, exclude=()):
        self.assertEqual(state["phase"],"done")
        self.assertIsNone(state["taskId"])
        self.assertIsNone(state["replySource"],"do not present stored text as a new model reply")
        self.assertFalse(state["receiptCurrent"])
        for text in evidence:
            self.assertIn(text,state["detail"])
        for text in exclude:
            self.assertNotIn(text,state["detail"])

    def test_known_help_exact_command_restart_and_model_configured_reads_never_write(self):
        with Fixture() as f:
            save_dialogue(f,FIRST)
            save_dialogue(f,SECOND)
            original=records(f.path)
            with self.subTest(how="real restart without model"):
                self.assert_read_view(fresh_process(f.path), *FIRST, *SECOND)
                self.assertEqual(records(f.path),original)
            self.assertEqual(f.text("你能做什么"),200)
            with self.subTest(how="discoverable in existing help"):
                self.assertIn(COMMAND,f.wait_phase("done")["detail"])
            canary=f.arm(answer=CANARY)
            canary["release"].set()
            self.assertEqual(f.text("  "+COMMAND+"？  "),200)
            done=f.wait_phase("done","error")
            with self.subTest(how="with local provider configured"):
                self.assert_read_view(done,*FIRST,*SECOND,exclude=(CANARY,))
                self.assertLess(done["detail"].index(FIRST[0]),done["detail"].index(SECOND[0]))
                self.assertFalse(canary["arrived"].is_set())
                self.assertEqual(records(f.path),original)
            self.assertEqual(f.calls,[])

    def test_confirmed_stop_and_failure_are_not_historical_dialogue(self):
        class Breaker:
            cloud=False
            def complete(self,*_args,**_kwargs):
                raise RuntimeError("fictional model failure")
        with Fixture() as f:
            save_dialogue(f,FIRST)
            original=records(f.path)
            held=f.arm(answer=CANCELED[1])
            self.assertEqual(f.text(CANCELED[0]),200)
            self.assertTrue(held["arrived"].wait(2))
            current=f.wait_phase("thinking")
            self.assertEqual(f.stop(localReplyId=current["localReplyId"]),200)
            held["release"].set()
            self.assertIn("已撤回",f.wait_phase("done")["detail"])
            f.app.local_model=Breaker()
            self.assertEqual(f.text(FAILED),200)
            self.assertEqual(f.wait_phase("error")["phase"],"error")
            self.assertEqual(records(f.path),original)
            self.assert_read_view(fresh_process(f.path),*FIRST,exclude=(*CANCELED,FAILED))
            self.assertEqual(records(f.path),original)
            self.assertEqual(f.calls,[])

    def test_independently_opened_profile_and_user_cleared_dialogue_stay_separate(self):
        with Fixture() as a, Fixture() as b:
            save_dialogue(a,FIRST)
            save_dialogue(b,FOREIGN)
            self.assert_read_view(fresh_process(a.path),*FIRST,exclude=FOREIGN)
            self.assert_read_view(fresh_process(b.path),*FOREIGN,exclude=FIRST)
            self.assertEqual(a.text("记住：明确保存且与对话独立的虚构偏好 P-701"),200)
            self.assertIn("已记住",a.wait_phase("done")["detail"])
            self.assertEqual(a.text("清除最近对话"),200)
            self.assertIn("已清除",a.wait_phase("done")["detail"])
            emptied=records(a.path)
            self.assertEqual(emptied[0],[])
            self.assert_read_view(fresh_process(a.path),EMPTY,exclude=(*FIRST,*FOREIGN,"P-701"))
            self.assertEqual(records(a.path),emptied)
            self.assertIn("P-701",fresh_process(a.path,"查看记忆")["detail"])
            self.assert_read_view(fresh_process(b.path),*FOREIGN,exclude=FIRST)

    def test_read_while_other_window_is_waiting_to_commit_listens_only_to_committed_rows(self):
        with Fixture() as f:
            save_dialogue(f,FIRST)
            reader=Host(Assistant(f.path))
            entered,release=Event(),Event()
            f.app.hold_recent_insert=(entered,release)
            slot=f.arm(answer=SECOND[1])
            slot["release"].set()
            self.assertEqual(f.text(SECOND[0]),200)
            try:
                self.assertTrue(entered.wait(2))
                self.assert_read_view(submit(reader,COMMAND),*FIRST,exclude=SECOND)
            finally:
                release.set()
            self.assertEqual(f.wait_phase("done")["detail"],SECOND[1])
            self.assert_read_view(submit(reader,COMMAND),*FIRST,*SECOND)
            self.assertEqual(f.calls,[])

    def test_read_in_progress_cannot_show_text_cleared_after_initial_snapshot(self):
        with Fixture() as f:
            save_dialogue(f,FIRST)
            another=Host(Assistant(f.path))
            entered,release=Event(),Event()
            real=session._recent_dialogue_rows

            def delayed(db):
                answer=real(db)
                entered.set()
                if not release.wait(3):
                    raise TimeoutError("fixture scheduling barrier")
                return answer

            with patch.object(session,"_recent_dialogue_rows",side_effect=delayed):
                try:
                    self.assertEqual(f.text(COMMAND),200)
                    self.assertTrue(entered.wait(2))
                    self.assertIn("已清除",submit(another,"清除最近对话")["detail"])
                finally:
                    release.set()
                outcome=f.wait_phase("error")
            self.assertIn("对话或档案已变更",outcome["detail"])
            for marker in FIRST:
                self.assertNotIn(marker,outcome["detail"])
            self.assert_read_view(fresh_process(f.path),EMPTY,exclude=FIRST)

    def test_reply_read_from_a_does_not_show_if_current_profile_has_changed(self):
        with Fixture() as a, Fixture() as b:
            save_dialogue(a,FIRST)
            save_dialogue(b,FOREIGN)
            entered,release=Event(),Event()
            real=a.app._recent_dialogue_reply

            def delayed(path):
                self.assertEqual(path,a.path)
                report=real(path)
                entered.set()
                if not release.wait(3):
                    raise TimeoutError("fixture scheduling barrier")
                return report

            with patch.object(a.app,"_recent_dialogue_reply",side_effect=delayed):
                try:
                    self.assertEqual(a.text(COMMAND),200)
                    self.assertTrue(entered.wait(2))
                    with a.host.lock: a.host.assistant=b.app  # no switch UI today
                finally:
                    release.set()
                outcome=a.wait_phase("error")
            self.assertIn("档案已变更",outcome["detail"])
            for marker in FIRST+FOREIGN:
                self.assertNotIn(marker,outcome["detail"])
            self.assertEqual(a.text(COMMAND),200)
            self.assert_read_view(a.wait_phase("done"),*FOREIGN,exclude=FIRST)

    def test_already_displayed_history_retires_after_explicit_clear_edit_or_delete(self):
        for change in ("清除最近对话", "把第 1 条记忆改成：新虚构标签", "删除记忆1"):
            with self.subTest(change=change), Fixture() as reader, Fixture() as writer:
                with writer.host.lock:
                    writer.host.assistant=Assistant(reader.path,local_model=writer.endpoint)
                self.assertEqual(writer.text("记住：旧虚构标签"),200)
                self.assertIn("已记住",writer.wait_phase("done")["detail"])
                save_dialogue(reader,FIRST)
                self.assertEqual(reader.text(COMMAND),200)
                self.assert_read_view(reader.wait_phase("done"),*FIRST)
                self.assertEqual(writer.text(change),200)
                self.assertRegex(writer.wait_phase("done")["detail"], "已(清除|更正|删除)")
                for _ in range(2):
                    stale=reader.state()
                    self.assertEqual(stale["phase"],"error")
                    for marker in FIRST:
                        self.assertNotIn(marker,stale["detail"])
                self.assertEqual(reader.text(COMMAND),200)
                self.assert_read_view(reader.wait_phase("done"),EMPTY,exclude=FIRST)

    def test_normal_append_and_unrelated_memory_save_do_not_retire_valid_snapshot(self):
        with Fixture() as reader, Fixture() as writer:
            with writer.host.lock:
                writer.host.assistant=Assistant(reader.path,local_model=writer.endpoint)
            save_dialogue(reader,FIRST)
            self.assertEqual(reader.text(COMMAND),200)
            self.assert_read_view(reader.wait_phase("done"),*FIRST)
            save_dialogue(writer,SECOND)
            self.assert_read_view(reader.state(),*FIRST,exclude=SECOND)
            self.assertEqual(writer.text("记住：无关虚构事项"),200)
            self.assertIn("已记住",writer.wait_phase("done")["detail"])
            self.assert_read_view(reader.state(),*FIRST,exclude=SECOND)
            # A normal append does retire a displayed row once it has
            # actually fallen out of the two-turn SQLite retention window.
            third=("第三轮虚构问题 G-003","第三轮虚构回答 G-004")
            save_dialogue(writer,third)
            self.assertEqual(reader.state()["phase"],"error")
            self.assertNotIn(FIRST[0],reader.state()["detail"])
            self.assertEqual(reader.text(COMMAND),200)
            self.assert_read_view(reader.wait_phase("done"),*SECOND,*third,exclude=FIRST)

    def test_already_displayed_history_retires_without_loading_new_profile(self):
        with Fixture() as a, Fixture() as b:
            save_dialogue(a,FIRST)
            save_dialogue(b,FOREIGN)
            self.assertEqual(a.text(COMMAND),200)
            self.assert_read_view(a.wait_phase("done"),*FIRST)
            with a.host.lock:
                a.host.assistant=b.app
            hidden=a.state()
            self.assertEqual(hidden["phase"],"error")
            for marker in FIRST+FOREIGN:
                self.assertNotIn(marker,hidden["detail"])
            self.assertEqual(a.text(COMMAND),200)
            self.assert_read_view(a.wait_phase("done"),*FOREIGN,exclude=FIRST)

    def test_delayed_history_poll_cannot_erase_new_help_announcement(self):
        with Fixture() as f:
            save_dialogue(f,FIRST)
            self.assertEqual(f.text(COMMAND),200)
            self.assert_read_view(f.wait_phase("done"),*FIRST)
            entered,release=Event(),Event()
            actual=Assistant._due_rows
            def delayed(db, now):
                rows=actual(db,now)
                if not entered.is_set():
                    entered.set()
                    if not release.wait(3):
                        raise TimeoutError("fixture scheduling barrier")
                return rows
            states=[]
            with patch.object(Assistant,"_due_rows",side_effect=delayed):
                worker=Thread(target=lambda: states.append(f.state()),daemon=True)
                worker.start()
                try:
                    self.assertTrue(entered.wait(2))
                    self.assertEqual(f.text("你能做什么"),200)
                    announcement=f.wait_phase("done")["detail"]
                    self.assertIn(COMMAND,announcement)
                finally:
                    release.set()
                    worker.join(3)
            self.assertFalse(worker.is_alive())
            self.assertEqual(len(states),1)
            for marker in FIRST:
                self.assertNotIn(marker,states[0]["detail"])
            self.assertEqual(f.state()["detail"],announcement)

    def test_similar_sentence_is_not_an_automatic_history_read_and_cloud_cannot_take_exact_command(self):
        with Fixture() as f:
            save_dialogue(f,FIRST)
            original=records(f.path)
            # A direct Assistant caller choosing cloud does not export an exact
            # local-only query; the supplied adapter is a sentinel, not a service.
            class NoCloud:
                cloud=True
                def complete(self,*args,**kwargs):
                    raise AssertionError("local history must not reach an external model")
            f.app.external_model=NoCloud()
            reply=f.app.handle(COMMAND,allow_cloud=True)
            self.assertEqual(reply["kind"],"dialogue_history")
            self.assertIn(FIRST[1],reply["text"])
            self.assertEqual(records(f.path),original)
            ordinary=("如何使用查看最近对话这一功能？","这是一次普通虚构问答，不是查询命令。")
            save_dialogue(f,ordinary)
            self.assertEqual(records(f.path)[0][-2:],[("user",ordinary[0]),("assistant",ordinary[1])])

    def test_inflight_answer_about_stale_result_never_enters_local_history(self):
        from desktop.test_latest_result_unknown import run_task

        question="请解释这轮虚构核验记录。"
        late_reply="引用失效结果的迟到本机答复 R-905"
        note="明确保存的单独虚构偏好 N-906"
        result_a="从系统计算器读回：3 + 4 = 7。"

        def approved_fixture(a, op, b, *, approved, cancelled, on_event):
            self.assertTrue(approved)
            self.assertFalse(cancelled())
            self.assertEqual(op,"+")
            if a==9:
                return {"status":"unverified","submitted":["clear"]}
            return {"status":"verified","evidence":"native-calculator-display","result":a+b}

        with Fixture() as f, Fixture() as foreign:
            save_dialogue(f,FIRST)
            save_dialogue(foreign,FOREIGN)
            self.assertEqual(f.text("记住："+note),200)
            self.assertIn("已记住",f.wait_phase("done")["detail"])
            original=records(f.path)
            other_window=Host(Assistant(f.path),executor=approved_fixture)
            self.assertEqual(run_task(other_window,"算 3+4")["detail"],result_a)
            old=f.arm(answer=late_reply)
            self.assertEqual(f.text(question),200)
            self.assertTrue(old["arrived"].wait(2))
            self.assertIn(result_a,str(old["messages"]))
            self.assertEqual(run_task(other_window,"算 9+8")["receipt"]["status"],"unverified")
            self.assertIn("仍未确认",submit(other_window,"上次结果")["detail"])

            old["release"].set()
            stale=f.wait_phase("done","error")
            with self.subTest(path="actual process restart"):
                self.assert_read_view(fresh_process(f.path),*FIRST,
                                      exclude=(question,late_reply,note,result_a,*FOREIGN))
            with self.subTest(path="authorized production HTTP with model configured"):
                canary=f.arm(answer=CANARY)
                canary["release"].set()
                self.assertEqual(f.text(COMMAND),200)
                self.assert_read_view(f.wait_phase("done","error"),*FIRST,
                                      exclude=(question,late_reply,note,result_a,CANARY,*FOREIGN))
                self.assertFalse(canary["arrived"].is_set())
                self.assertEqual(records(f.path),original)
            with self.subTest(path="local reply publication guard"):
                self.assertEqual(stale["phase"],"error")
                self.assertIn("操作记录已变更",stale["detail"])
                self.assertNotIn(late_reply,stale["detail"])
            self.assert_read_view(fresh_process(foreign.path),*FOREIGN,
                                  exclude=(*FIRST,question,late_reply,note))
            self.assertEqual(f.calls+foreign.calls,[])
