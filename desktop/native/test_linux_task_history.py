"""Actual original Host/private HTTP and locked SDK on loopback only.

Prove durable multiple native text roots and an official Team tree are read
in a fresh offline Host without resumption, new sends or current authority.
"""
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread,Event
from unittest import TestCase,mock,skipUnless
import os
import shutil
import sys

from desktop import host
from desktop.assistant.dsh import DshGateway
from desktop.assistant.session import Assistant
from desktop.native import test_linux_dsh_text as text_tests
from desktop.qa import native_dsh_team_loopback as qa

SDK=text_tests.SDK


@skipUnless(SDK.is_dir() and shutil.which("node"),"install pinned SDK")
class NativeHistory(TestCase):
    request=text_tests.LinuxNativeText.request
    finish=text_tests.LinuxNativeText.finish

    def setUp(self):
        self.tmp=Path(self.enterContext(TemporaryDirectory()))
        self.node_root=str(Path(shutil.which("node")).resolve().parents[1])

    def test_real_text_multiple_root_records_survive_actual_offline_host_restart(self):
        api=self.enterContext(ThreadingHTTPServer(("127.0.0.1",0),text_tests.Receiver))
        api.calls,api.routes,api.hold=[],[],False
        api.pending,api.release=Event(),Event()
        api.answer=lambda _:"虚构接收器真实文字回执，不操作电脑"
        worker=Thread(target=api.serve_forever,args=(.02,),daemon=True);worker.start()
        self.addCleanup(lambda:(api.release.set(),api.shutdown(),worker.join(2)))
        ids=[];scope=[];profile=self.tmp/"history"
        def factory(key,**kwargs):
            self.assertEqual(key,"offline-fixture")
            return DshGateway(key,fixture_port=api.server_port,**kwargs)
        def runner(server):
            for i,goal in enumerate(("虚构第一任务不保存正文","虚构第二任务不保存正文")):
                receipt=self.request(server,"text",text="DSH "+goal)
                state=self.finish(server)
                self.assertEqual(state["replySource"],"dsh_text_reply")
                ids.append(receipt["dshDisplay"]["taskId"])
                history=state["dshTaskHistory"];scope.append(history["scope"])
                self.assertEqual(len(history["records"]),i+1)
                if i==0:
                    self.request(server,"dsh_stop",**receipt["dshDisplay"])
            self.assertNotEqual(*ids)
        config={"PATH":os.defpath,"DEEPSEEK_API_KEY":"offline-fixture","XUKONG_DSH_NODE_ROOT":self.node_root}
        with mock.patch.object(sys,"argv",["desktop.host","--native","--dsh","--profile",str(profile)]),mock.patch.dict(os.environ,config,clear=True),\
             mock.patch.object(host,"_prepare_native",return_value=runner),mock.patch("desktop.assistant.dsh.DshGateway",side_effect=factory):
            host.main()
        self.assertEqual(len(api.calls),2)
        def offline(server):
            state=self.request(server)
            self.assertNotIn("dshTask",state);self.assertNotIn("dshTextTurn",state)
            self.assertIsNone(server.core.dsh)
            history=state["dshTaskHistory"]
            self.assertNotEqual(history["scope"],scope[-1])
            self.assertEqual([r["taskId"] for r in history["records"]],ids[::-1])
            self.assertTrue(all(r["status"]=="reply" for r in history["records"]))
            self.assertNotIn("虚构第一任务",repr(history));self.assertNotIn("虚构接收器真实文字",repr(history))
            observed=history["scope"]
            self.request(server,"text",text="清除 DSH 任务记录")
            cleared=self.request(server)["dshTaskHistory"]
            self.assertEqual(cleared["records"],[])
            self.assertNotEqual(cleared["scope"],observed)
        with mock.patch.object(sys,"argv",["desktop.host","--native","--profile",str(profile)]),mock.patch.dict(os.environ,{"PATH":os.defpath},clear=True),\
             mock.patch.object(host,"_prepare_native",return_value=offline),mock.patch("desktop.assistant.dsh.DshGateway",side_effect=AssertionError("no model on reopen")):
            host.main()
        self.assertEqual(len(api.calls),2)

    def test_actual_generic_team_projection_survives_fresh_offline_host(self):
        checked=[]
        def runner(server):
            receipt=self.request(server,"text",text="DSH "+qa.GOAL)
            state=self.finish(server)
            self.assertEqual(state["replySource"],"dsh_text_reply")
            history=state["dshTaskHistory"]
            row=history["records"][0];scope=history["scope"]
            self.assertEqual(row["taskId"],receipt["dshDisplay"]["taskId"])
            self.assertEqual(row["team"]["status"],"fixture-complete")
            self.assertEqual(len(row["team"]["children"]),2)
            self.assertEqual(len(row["team"]["teamTasks"]),2)
            path=server.core.assistant.path
            server.core.begin_shutdown()
            reopened=host.Host(Assistant(path))
            def inspect_offline(new):
                fresh=self.request(new)
                self.assertIsNone(new.core.dsh);self.assertNotIn("dshTask",fresh);self.assertNotIn("dshTeamTurn",fresh)
                self.assertNotEqual(fresh["dshTaskHistory"]["scope"],scope)
                persisted=fresh["dshTaskHistory"]["records"][0]
                self.assertEqual(persisted,row)
                checked.append(True)
            with host.make_server(reopened) as new_server:host.serve_native(new_server,inspect_offline)
        with mock.patch.object(host,"_prepare_native",return_value=runner):
            self.assertEqual(qa.run(self.node_root,seconds=30,mode="generic"),0)
        self.assertEqual(checked,[True])

    def test_explicit_forget_while_real_scoped_fixture_waits_cannot_repopulate(self):
        api=self.enterContext(ThreadingHTTPServer(("127.0.0.1",0),text_tests.Receiver))
        api.calls,api.routes,api.hold=[],[],True
        api.pending,api.release=Event(),Event()
        api.answer=lambda _:"先前已发送的虚构回执"
        t=Thread(target=api.serve_forever,args=(.02,),daemon=True);t.start()
        self.addCleanup(lambda:(api.release.set(),api.shutdown(),t.join(2)))
        def factory(key,**kwargs):return DshGateway(key,fixture_port=api.server_port,**kwargs)
        def runner(server):
            receipt=self.request(server,"text",text="DSH 虚构在途任务")
            self.assertTrue(api.pending.wait(10))
            self.assertEqual(len(api.calls),1)
            before=self.request(server)
            self.assertEqual(before["dshTaskHistory"]["records"][0]["taskId"],receipt["dshDisplay"]["taskId"])
            oldscope=before["dshTaskHistory"]["scope"]
            self.request(server,"text",text="清除 DSH 任务记录")
            cleared=self.request(server)
            self.assertEqual(cleared["dshTask"]["taskId"],receipt["dshDisplay"]["taskId"])
            self.assertEqual(cleared["dshTaskHistory"]["records"],[])
            self.assertNotEqual(cleared["dshTaskHistory"]["scope"],oldscope)
            api.release.set()
            settled=self.finish(server)
            self.assertEqual(settled["replySource"],"dsh_text_reply")
            self.assertEqual(settled["dshTaskHistory"]["records"],[])
            self.assertEqual(len(api.calls),1)
        config={"PATH":os.defpath,"DEEPSEEK_API_KEY":"offline-fixture","XUKONG_DSH_NODE_ROOT":self.node_root}
        with mock.patch.object(sys,"argv",["desktop.host","--native","--dsh","--profile",str(self.tmp/"forget")]),mock.patch.dict(os.environ,config,clear=True),\
             mock.patch.object(host,"_prepare_native",return_value=runner),mock.patch("desktop.assistant.dsh.DshGateway",side_effect=factory):
            host.main()
