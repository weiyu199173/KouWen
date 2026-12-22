"""Run from repository root: python -m unittest discover -s desktop/assistant -t ."""
import json, tempfile, unittest
from contextlib import contextmanager
from threading import Event, Thread
from http.server import BaseHTTPRequestHandler, HTTPServer
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo
from .model import ChatEndpoint
from .session import Assistant

class Capture:
    def __init__(self,cloud=False):self.messages=[]; self.cloud=cloud
    def complete(self,messages,**kwargs):
        self.messages.append(messages);return "聊天草稿，不是执行结果。"

class SessionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"db"
        self.local=Capture(); self.cloud=Capture(True)
        self.a=Assistant(self.path,local_model=self.local,external_model=self.cloud)
        self.now=datetime(2026,12,18,18,tzinfo=timezone(timedelta(hours=8)))

    def test_explicit_memory_and_deletion(self):
        a=self.a
        a.handle("我喜欢靛蓝色")
        self.assertNotIn("靛蓝色",a.handle("我的记忆")["text"])
        a.handle("请记住：喜欢靛蓝色")
        bid=Assistant(self.path)
        self.assertIn("喜欢靛蓝色",bid.handle("我的记忆")["text"])
        self.assertNotIn("靛蓝色",bid.handle("删除记忆1")["text"])
        self.assertNotIn("靛蓝色",a.handle("我的记忆")["text"])
        a.handle("你记得我偏爱哪种颜色吗")
        self.assertNotIn("喜欢靛蓝色",str(self.local.messages[-1]))

    def test_lists_and_results_do_not_require_the_writer_slot(self):
        self.a.handle("记住：星桥")
        self.a.handle("明早九点提醒我核对星图", now=self.now)
        self.a.record_result("17")
        with self.a._db() as writer:
            writer.execute("BEGIN IMMEDIATE")
            writer.execute("UPDATE notes SET body='未提交内容'")
            for command, expected in (("查看记忆", "星桥"), ("查看提醒", "核对星图"),
                                      ("上次结果", "17")):
                reply = self.a.handle(command, now=self.now)
                self.assertIn(expected, reply["text"])
                self.assertNotIn("未提交内容", reply["text"])
            writer.rollback()
        self.assertFalse(self.local.messages)

    def test_precise_context_restart(self):
        a=self.a
        a.handle("记住：星空是紫色")
        a.record_result("37×24=888")
        a.handle("请介绍这个项目")
        b=Assistant(self.path,local_model=self.local)
        b.handle("能展开说说吗")
        for v in ("星空是紫色","37×24=888","请介绍这个项目"):
            self.assertIn(v,str(self.local.messages[-1]))
        b.handle("清除对话")
        b.handle("忘掉上次结果")
        b.handle("还有什么其他的事情吗")
        self.assertNotIn("请介绍这个项目",str(self.local.messages[-1]))
        self.assertNotIn("888",str(self.local.messages[-1]))

    def test_future_result_and_remove(self):
        a=self.a
        self.assertEqual(a.handle("明早九点提醒我核对这个结果",now=self.now)["kind"],"clarify")
        a.record_result("888")
        r=a.handle("明早九点提醒我核对这个结果",now=self.now)
        when=self.now.replace(day=19,hour=9)
        self.assertEqual(r["at"],when.timestamp())
        self.assertEqual(a.due(self.now),[])
        b=Assistant(self.path)
        self.assertEqual(b.due(when)[0]["text"],"核对888")
        self.assertEqual(b.due(when)[0]["id"],r["id"])
        self.assertFalse(b.ack_reminder(r["id"],now=self.now))
        self.assertTrue(b.ack_reminder(r["id"],now=when))
        self.assertFalse(b.ack_reminder(r["id"],now=when))
        self.assertFalse(a.due(when+timedelta(days=1)))

    def test_cancel_and_invalid(self):
        a=self.a;t=self.now
        self.assertEqual(a.handle("五分钟后提醒我喝水",now=t)["at"],int(t.timestamp())+300)
        self.assertEqual(a.handle("明晚九点半提醒我看星星",now=t)["at"],t.replace(day=19,hour=21,minute=30).timestamp())
        self.assertIn("已取消",a.handle("取消提醒1")["text"])
        for s in ("0分钟后提醒我x","昨天提醒我x","明早99点提醒我喝水","上午九点提醒我睡觉","提醒我见面","明早九点六十提醒我喝水"):
            self.assertEqual(a.handle(s,now=t)["kind"],"clarify",s)
        with self.assertRaises(ValueError):a.due(datetime(2026,1,1))
        self.assertEqual(len(a.due(t+timedelta(days=2))),1)

    def _create_across_clock_change(self,text,entered,ready,*,advance_at="BEGIN IMMEDIATE"):
        current=entered
        original_db=self.a._db

        def trace(statement):
            nonlocal current
            if statement==advance_at:
                current=ready

        @contextmanager
        def traced():
            with original_db() as db:
                db.set_trace_callback(trace)
                yield db

        # Keep time deterministic; exercise real SQL and the actual parser.
        # An explicit entered timezone also avoids the test machine's OS zone.
        with patch.object(self.a,"_db",traced), patch("desktop.assistant.session._now",side_effect=lambda _:current):
            return self.a.handle(text,now=entered)

    def test_new_reminder_expiring_before_insert_is_not_saved(self):
        slot=self.now.replace(day=20,hour=9)
        for advance_at,ready in (
            ("BEGIN IMMEDIATE",slot),
            ("SELECT count(*) FROM reminders",slot+timedelta(seconds=2)),
        ):
            with self.subTest(advance_at=advance_at):
                result=self._create_across_clock_change("今天九点提醒我核对星图",slot-timedelta(seconds=1),ready,
                                                        advance_at=advance_at)
                self.assertEqual(result["kind"],"invalid")
                self.assertIn("未设置提醒",result["text"])
                self.assertEqual(Assistant(self.path).due(ready+timedelta(days=1)),[])

    def test_new_reminder_still_future_after_wait_keeps_exact_deduplication(self):
        slot=self.now.replace(day=20,hour=9)
        entered=slot-timedelta(seconds=45)
        ready=slot-timedelta(seconds=20)
        command="今天九点提醒我核对星图"
        first=self._create_across_clock_change(command,entered,ready)
        second=self._create_across_clock_change(command,entered,ready)
        self.assertEqual(first["kind"],"reminder")
        self.assertEqual(first["at"],int(slot.timestamp()))
        self.assertTrue(second["already_scheduled"])
        self.assertEqual(second["id"],first["id"])
        reopened=Assistant(self.path)
        self.assertEqual(reopened.due(ready),[])
        self.assertEqual(reopened.due(slot),[{"id":first["id"],"text":"核对星图","at":first["at"]}])

    def test_reminder_wait_across_midnight_does_not_reinterpret_original_time(self):
        entered=self.now.replace(hour=23,minute=58,second=59)
        ready=entered+timedelta(seconds=63)
        rejected=self._create_across_clock_change("今天23:59提醒我检查封面",entered,ready)
        self.assertEqual(rejected["kind"],"invalid")
        self.assertEqual(Assistant(self.path).due(ready+timedelta(days=2)),[])
        cases=(
            ("明天00:01提醒我核对星图",ready.replace(minute=1,second=0)),
            ("十分钟后提醒我校对说明",entered+timedelta(minutes=10)),
        )
        for text,expected in cases:
            with self.subTest(text=text):
                result=self._create_across_clock_change(text,entered,ready)
                self.assertEqual(result["at"],int(expected.timestamp()))

    def test_dst(self):
        la=ZoneInfo("America/Los_Angeles")
        for dt,cmd in [(datetime(2026,3,7,18,tzinfo=la),"明天02:30提醒我出去"),(datetime(2026,10,31,18,tzinfo=la),"明天01:30提醒我出去")]:
            self.assertEqual(self.a.handle(cmd,now=dt)["kind"],"clarify")
        dt=datetime(2026,3,7,18,tzinfo=la)
        self.assertEqual(self.a.handle("明早九点提醒我出去",now=dt)["at"],datetime(2026,3,8,9,tzinfo=la).timestamp())

    def test_private_cloud_minimization(self):
        a=self.a
        a.handle("记住：非公开名录")
        a.record_result("非公开结果")
        a.handle("非公开对话")
        self.assertFalse(self.cloud.messages)
        self.assertEqual(a.handle("只转发这句给外部服务",allow_cloud=True)["source"],"external")
        body=str(self.cloud.messages[0])
        self.assertIn("只转发这句",body);self.assertNotIn("非公开",body)
        self.assertEqual(len(self.cloud.messages[0]),2)

    def test_model_cannot_trigger_reminders_or_results(self):
        self.local.complete=lambda *a,**k: "明早九点提醒我出发；计算器已完成"
        ans=self.a.handle("说一句提醒词")
        self.assertEqual(ans["kind"],"chat")
        self.assertFalse(self.a.due(self.now+timedelta(days=10)))
        self.assertIn("没有经过核对",self.a.handle("上次结果")["text"])

    def test_no_service_no_fallback(self):
        self.local.complete=lambda *a,**k: (_ for _ in ()).throw(RuntimeError())
        self.assertEqual(self.a.handle("不要自动换用另一个服务")["kind"],"unavailable")
        self.assertFalse(self.cloud.messages)
        self.assertEqual(Assistant(self.path).handle("提一个想法")["kind"],"unavailable")
        self.assertEqual(Assistant(self.path).handle("提一个想法",allow_cloud=True)["kind"],"unavailable")

    def test_inflight_forget_does_not_restore_text(self):
        self.a.handle("记住：临时暗号")
        started,release=Event(),Event()
        def delayed(*args,**kwargs):
            started.set(); release.wait(2); return "临时暗号"
        self.local.complete=delayed
        out=[]; th=Thread(target=lambda:out.append(self.a.handle("它是什么")))
        th.start()
        try:
            self.assertTrue(started.wait(2))
            self.a.handle("删除记忆1")
        finally:
            release.set();th.join()
        self.assertEqual(out[0]["kind"],"stale")

    def test_limits(self):
        for i in range(64):self.a.handle(f"记住：第{i}条")
        self.assertEqual(self.a.handle("记住：太多了")["kind"],"invalid")
        self.assertEqual(self.a.handle("X"*2001)["kind"],"invalid")
        for i in range(5):self.a.handle(f"继续询问{i}")
        self.assertLessEqual(len(self.local.messages[-1]),7)

    def test_endpoint_and_real_wire_without_tool(self):
        for url,cloud in [("http://example.net/v1/chat/completions",False),("https://127.0.0.1/v1/chat/completions",True),("http://127.0.0.1/v1/chat/completions?q=1",False)]:
            with self.assertRaises(ValueError):ChatEndpoint(url,"model",cloud=cloud)
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def do_POST(h):
                req=json.loads(h.rfile.read(int(h.headers["content-length"])))
                h.server.got=(h.path,req,h.headers.get("Authorization"))
                m={"role":"assistant","content":"测试回答"}
                if h.server.bad:m["tool_calls"]=[{"name":"no"}]
                data=json.dumps({"choices":[{"finish_reason":"stop","message":m}]}).encode()
                h.send_response(200);h.send_header("content-length",str(len(data)));h.end_headers();h.wfile.write(data)
        with HTTPServer(("127.0.0.1",0),Handler) as server:
            t=Thread(target=server.serve_forever,daemon=True);t.start()
            try:
                e=ChatEndpoint(f"http://127.0.0.1:{server.server_port}/v1/chat/completions","fixture","dummy")
                a=Assistant(self.path,local_model=e);server.bad=False
                self.assertEqual(a.handle("测试适配器")["text"],"测试回答")
                path,data,key=server.got
                self.assertNotIn("tools",data);self.assertEqual(key,"Bearer dummy")
                self.assertEqual(path,"/v1/chat/completions")
                server.bad=True
                self.assertEqual(a.handle("测试异常响应")["kind"],"unavailable")
            finally:server.shutdown();t.join()
