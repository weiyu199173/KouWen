"""Actual Linux native Host startup and authenticated pet HTTP -> locked SDK.

Only replace the graphical runner with a test caller and explicitly bind
the existing offline-fixture gateway to our loopback collector.  Never
configure a real API key, screen, mic, tool or system input.
"""
from contextlib import closing, redirect_stderr
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from unittest import TestCase, mock, skipUnless
import io
import json
import os
import shutil
import sys
import time

from desktop import host
from desktop.assistant.dsh import DshGateway
from desktop.assistant.test_dsh import Messages, SDK


class Receiver(Messages):
    def do_POST(self):
        self.server.routes.append(("POST", self.path))
        if getattr(self.server,"failed",False):
            self.rfile.read(int(self.headers["Content-Length"]))
            self.send_error(503)
            return
        super().do_POST()

    def do_GET(self):
        self.server.routes.append(("GET", self.path))
        self.send_error(404)


class LinuxNativeText(TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory()))
        node = shutil.which("node")
        self.node_root = str(Path(node).resolve().parents[1]) if node else None

    def request(self, server, kind=None, *, expected=200, **fields):
        headers={"Origin":server.origin,"X-Xukong-Key":server.token,"Content-Type":"application/json"}
        with closing(HTTPConnection("127.0.0.1",server.server_port,timeout=4)) as client:
            if kind is None:
                client.request("GET","/api/state",headers=headers)
            else:
                client.request("POST","/api/command",json.dumps({"kind":kind,**fields}),headers)
            res=client.getresponse()
            data=json.load(res)
            self.assertEqual(res.status,expected,data)
            return data

    def finish(self, server):
        end=time.monotonic()+15
        while time.monotonic()<end:
            state=self.request(server)
            if state["phase"] not in ("thinking","stopping") and not state.get("replyRefreshPending"):
                return state
            time.sleep(.05)
        self.fail("no terminal text state")

    def launch(self, runner, *, enabled, factory=None):
        profile=self.tmp/("text" if enabled else "offline")
        args=["desktop.host","--native","--profile",str(profile)]
        if enabled:args.append("--dsh")
        config={"PATH":os.defpath}
        if enabled:
            config.update(DEEPSEEK_API_KEY="offline-fixture",XUKONG_DSH_NODE_ROOT=self.node_root or "")
        with (mock.patch.object(sys,"platform","linux"),
              mock.patch.object(sys,"argv",args),
              mock.patch.dict(os.environ,config,clear=True),
              mock.patch.object(host,"_prepare_native",return_value=runner) as prepare,
              mock.patch("desktop.assistant.dsh.DshGateway",side_effect=factory or AssertionError("unexpected DSH")) as gateway):
            host.main()
            prepare.assert_called_once_with()
            self.assertEqual(gateway.call_count,int(enabled))

    def test_default_native_stays_offline_and_has_no_dsh_worker(self):
        def runner(server):
            state=self.request(server)
            self.assertNotIn("dshTextOnly",state)
            self.assertIsNone(server.core.dsh)
            ack=self.request(server,"text",text="DSH 本轮不发送")
            self.assertEqual(ack["dshDisplay"],"not_connected")
            self.assertIn("未发送",self.finish(server)["detail"])
        self.launch(runner,enabled=False)

    def test_native_text_mode_never_combines_with_other_ceiling(self):
        extras=[
            ["--hermes"],["--timeline"],["--voice-model-dir","dummy"],["--wake-model-dir","dummy"],
            ["--voice-partials"],["--plan-preview-fixture"],["--managed-engine","dummy","--managed-model","dummy"],
            ["--local-endpoint","http://127.0.0.1:1","--local-model","dummy"],["--monitor-stop"],["--vision-pixel-review"],
        ]
        profile=self.tmp/"should-not-exist"
        for extra in extras:
            with (self.subTest(extra=extra), mock.patch.object(sys,"platform","linux"),
                 mock.patch.object(sys,"argv",["desktop.host","--native","--dsh","--profile",str(profile),*extra]),
                 mock.patch.object(host,"_prepare_native") as prepare,
                 redirect_stderr(io.StringIO()),self.assertRaises(SystemExit)):
                host.main()
            prepare.assert_not_called()
            self.assertFalse(profile.exists())
        with (mock.patch.object(sys,"platform","linux"),
              mock.patch.object(sys,"argv",["desktop.host","--native","--dsh"]),
              mock.patch.object(host,"_prepare_native") as prepare,
              redirect_stderr(io.StringIO()),self.assertRaises(SystemExit)):
            host.main(scope_access=object())
        prepare.assert_not_called()

    def test_native_reserved_fixture_key_rejected_without_local_receiver(self):
        with self.assertRaisesRegex(ValueError,"回环假密钥"):
            DshGateway("offline-fixture",native_text_only=True)
        with mock.patch.dict(os.environ,{"XK_DSH_NATIVE_TEXT_ONLY":"1"},clear=True):
            gateway=DshGateway("fictional")
            self.assertNotIn("XK_DSH_NATIVE_TEXT_ONLY",gateway._env)
        narrow=DshGateway("offline-fixture",fixture_port=1234,native_text_only=True)
        with mock.patch.object(narrow,"_start") as spawn,self.assertRaises(ValueError):
            narrow._exchange("owner","a"*24,{"goal":"fictional","png":"fictional"},lambda:True)
        spawn.assert_not_called()

    @skipUnless(SDK.is_dir() and shutil.which("node"),"install locked xk-agent SDK and supported Node")
    def test_native_main_real_scoped_text_sdk_and_retired_reply(self):
        from desktop.assistant.pet_preview import SCOPE_KINDS
        api=self.enterContext(ThreadingHTTPServer(("127.0.0.1",0),Receiver))
        api.calls,api.routes,api.hold=[],[],False
        api.pending,api.release=Event(),Event()
        api.answer=lambda body: "本机替身文字建议甲" if not api.hold else "撤回后的迟到虚构答复"
        t=Thread(target=api.serve_forever,args=(.02,),daemon=True)
        t.start()
        self.addCleanup(lambda:(api.release.set(),api.shutdown(),t.join(2)))
        chosen=[];workers=[]
        def factory(key,**kwargs):
            self.assertEqual(key,"offline-fixture")
            self.assertIs(kwargs["native_text_only"],True)
            runtime=DshGateway(key,fixture_port=api.server_port,**kwargs)
            chosen.append(runtime)
            return runtime

        def runner(server):
            core=server.core
            state=self.request(server)
            self.assertIs(state["dshTextOnly"],True)
            self.assertEqual(state["dshTextReceiver"],"local_fixture")
            self.assertIn("本机虚构 SDK 回环",state["detail"])
            self.assertIn("1024",state["detail"])
            for attr in ("voice","timeline","executor","draft_executor","hermes","_vision","_native_target"):
                self.assertIsNone(getattr(core,attr),attr)
            self.assertFalse(core._pet_preview.enabled)
            self.assertIsNone(core._pet_preview._platform)
            self.assertFalse(core._pet_preview.modes)
            with self.assertRaises(RuntimeError):core.configure_voice("not-read")
            self.assertFalse(api.routes)
            self.request(server,"text",text="你能做什么")
            self.assertIn("DSH 仅文字通道",self.finish(server)["detail"])
            self.assertFalse(api.routes)

            for i,goal in enumerate(("虚构文字目标甲","虚构明确追问乙")):
                ack=self.request(server,"text",text="DSH "+goal)
                state=self.finish(server)
                self.assertEqual(state["replySource"],"dsh_text_reply",state["detail"])
                self.assertIn("本机替身文字建议甲",state["detail"])
                self.assertFalse(state["receiptCurrent"])
                self.assertIsNone(state["taskId"])
                self.assertNotIn("dshPreview",state)
                witness=ack["dshDisplay"]
                self.assertEqual(witness, {k:state["dshTask"][k] for k in ("taskId","revision")})
                self.assertEqual(ack["dshTextTurn"],i+1)
                text_turn=state["dshTextTurn"]
                self.assertEqual({k:v for k,v in text_turn.items() if k!="events"},{**witness,"turn":i+1,"status":"reply"})
                self.assertEqual(text_turn["events"],[
                    {"sequence":n,"stage":stage} for n,stage in enumerate(
                        ("accepted","handoff","sdk_received","model_step","text_formed","reply"),1)])
                if i==0:first=witness
                else:self.assertEqual(witness,first)
                self.assertEqual(len(api.calls),i+1)
                body=api.calls[-1]
                self.assertEqual(body["max_tokens"],1024)
                self.assertEqual(body["thinking"],{"type":"disabled"})
                self.assertFalse(body.get("tools"))
                wire=json.dumps(body,ensure_ascii=False)
                self.assertIn(goal,wire)
                self.assertNotIn(witness["taskId"],wire)
                self.assertNotIn("taskId",wire)
                self.assertNotIn("offline-fixture",wire)
                for message in body["messages"]:
                    for block in message.get("content",[]):
                        if isinstance(block,dict):self.assertEqual(block["type"],"text")
                if i: self.assertIn("虚构文字目标甲",wire)
            self.assertEqual(api.routes,[("POST","/v1/messages")]*2)

            # The same current task ID is not permission to manufacture a
            # screen/preview token, or invoke any old device path.
            for kind in (*sorted(SCOPE_KINDS),"dsh_preview_prepare","dsh_preview_start","dsh_preview_cancel"):
                self.request(server,kind,expected=409,**first)
            self.request(server,"voice_capture",expected=409,enabled=True,captureRevision=1)
            self.request(server,"approve",expected=409,taskId="f"*24)
            self.assertIsNone(core._pet_preview.attempt)
            self.assertEqual(len(api.routes),2)

            api.hold=True
            ack=self.request(server,"text",text="DSH 虚构等待然后停止")
            self.assertTrue(api.pending.wait(12))
            witness=ack["dshDisplay"]
            end=time.monotonic()+3
            while True:
                text_turn=self.request(server)["dshTextTurn"]
                if text_turn["events"][-1]["stage"]=="model_step" or time.monotonic()>=end:break
                time.sleep(.025)
            self.assertEqual({k:v for k,v in text_turn.items() if k!="events"},{**witness,"turn":3,"status":"waiting"})
            self.assertEqual(text_turn["events"], [{"sequence":n,"stage":stage} for n,stage in enumerate(
                ("accepted","handoff","sdk_received","model_step"),1)])
            workers.append(chosen[0]._process)
            self.request(server,"dsh_stop",**witness)
            api.release.set()
            end=time.monotonic()+5
            while time.monotonic()<end and core._local_reply is not None:time.sleep(.05)
            state=self.finish(server)
            self.assertNotEqual(state["replySource"],"dsh_text_reply")
            self.assertNotIn("dshTextTurn",state)
            self.assertNotIn("撤回后的迟到虚构答复",state["detail"])
            self.assertFalse(state["receiptCurrent"])
            self.assertNotIn("dshPreview",state)
            self.assertEqual(api.routes,[("POST","/v1/messages")]*3)
            self.request(server,"dsh_revise",expected=409,text="未经确认的旧改口",**witness)
            self.assertEqual(len(api.routes),3)

        self.launch(runner,enabled=True,factory=factory)
        for proc in workers:
            self.assertIsNotNone(proc)
            proc.wait(timeout=5)
        self.assertEqual(api.routes,[("POST","/v1/messages")]*3)

    @skipUnless(SDK.is_dir() and shutil.which("node"),"install locked xk-agent SDK")
    def test_native_exact_failed_turn_and_unrelated_local_help_are_distinct(self):
        api=self.enterContext(ThreadingHTTPServer(("127.0.0.1",0),Receiver))
        api.routes=[];api.failed=True
        thread=Thread(target=api.serve_forever,args=(.02,),daemon=True)
        thread.start()
        self.addCleanup(lambda:(api.shutdown(),thread.join(2)))
        def factory(key,**kwargs):
            return DshGateway(key,fixture_port=api.server_port,**kwargs)
        def runner(server):
            ack=self.request(server,"text",text="DSH 虚构失败任务")
            failed=self.finish(server)
            self.assertEqual(failed["phase"],"error")
            self.assertEqual(failed["replySource"],"dsh_text_failed")
            text_turn=failed["dshTextTurn"]
            self.assertEqual({k:v for k,v in text_turn.items() if k!="events"},{**ack["dshDisplay"],"turn":ack["dshTextTurn"],"status":"failed"})
            self.assertEqual([event["stage"] for event in text_turn["events"]],
                             ["accepted","handoff","sdk_received","model_step","failed"])
            self.assertIn("没有自动重试",failed["detail"])
            self.assertEqual(api.routes,[("POST","/v1/messages")])
            self.request(server,"text",text="你能做什么")
            ordinary=self.finish(server)
            self.assertNotIn("dshTextTurn",ordinary)
            self.assertNotEqual(ordinary["replySource"],"dsh_text_failed")
            self.assertEqual(api.routes,[("POST","/v1/messages")])
        self.launch(runner,enabled=True,factory=factory)

    @skipUnless(SDK.is_dir() and shutil.which("node"),"install locked xk-agent SDK")
    def test_exact_one_turn_qa_launch_uses_disclosed_local_receiver(self):
        from desktop.qa import native_dsh_text_loopback as qa
        def runner(server):
            first=self.request(server)
            self.assertEqual(first["dshTextReceiver"],"local_fixture")
            self.assertIn("不是真实模型",first["detail"])
            self.request(server,"text",text="DSH "+qa.GOAL)
            result=self.finish(server)
            self.assertIn(qa.ANSWER,result["detail"])
            self.assertEqual(result["replySource"],"dsh_text_reply")
            self.assertFalse(result["receiptCurrent"])
            self.assertNotIn("dshPreview",result)
        with mock.patch.object(host,"_prepare_native",return_value=runner):
            self.assertEqual(qa.run(self.node_root,seconds=10),0)
