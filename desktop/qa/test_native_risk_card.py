"""Actual original Host + loopback safety gates; no GTK window or fake owner.

No microphone, screen, system input, SDK, external service, personal data or
native consent gesture; these tests cannot grant any real authority.
"""
import http.client
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.host import Handler,Host,make_server
from desktop.qa.native_risk_card import main
from desktop.qa.native_risk_card_support import ReadOnlyRiskHandler,make_readonly_risk_server,_confirmed_risk_fact
from desktop.native.linux_parent_risk import _retired_dialog


class NativeRiskCardReadOnlyTests(unittest.TestCase):
    def setup_server(self,*,serve=False):
        root=Path(self.enterContext(TemporaryDirectory()))
        server,qa=make_readonly_risk_server(root/"fictional.sqlite3")
        self.addCleanup(server.server_close)
        self.addCleanup(server.core.begin_shutdown)
        self.addCleanup(qa.close)
        if serve:
            worker=threading.Thread(target=server.serve_forever,daemon=True)
            worker.start()
            self.addCleanup(worker.join,2)
            self.addCleanup(server.shutdown)
        return server,qa

    def request(self,server,method,path,*,value=None,authorized=True):
        connection=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=2.)
        try:
            headers={"X-Xukong-Key":server.token if authorized else "wrong",
                     "Origin":server.origin}
            data=None
            if value is not None:
                data=json.dumps(value,ensure_ascii=False).encode("utf-8")
                headers["Content-Type"]="application/json"
            connection.request(method,path,body=data,headers=headers)
            response=connection.getresponse()
            return response.status,response.read()
        finally:connection.close()

    def test_ordinary_native_entry_and_default_cli_do_not_mount_qa(self):
        root=Path(self.enterContext(TemporaryDirectory()))
        core=Host(Assistant(root/"ordinary-fictional.sqlite3"))
        self.addCleanup(core.begin_shutdown)
        with make_server(core) as server:
            self.assertFalse(hasattr(server,"_native_risk_card_qa"))
            self.assertIs(server.RequestHandlerClass,Handler)
        with patch("desktop.qa.native_risk_card._prepare_native") as native,patch("desktop.qa.native_risk_card._memory_root") as memory:
            self.assertEqual(main([]),2)
            native.assert_not_called();memory.assert_not_called()

    def test_original_assets_state_and_all_post_routes_are_read_only(self):
        server,qa=self.setup_server(serve=True)
        h=server.core
        self.assertIs(type(h),Host)
        self.assertIs(server.RequestHandlerClass,ReadOnlyRiskHandler)
        self.assertTrue(qa.matches(server))
        self.assertEqual(self.request(server,"GET","/")[0],200)  # original original pet assets
        status,raw=self.request(server,"GET","/api/state")
        self.assertEqual(status,200)
        state=json.loads(raw)
        self.assertIn("演练",state["detail"])
        self.assertIsNone(state["taskId"])
        self.assertNotIn("dshTask",state)
        blocked=[
            ("/api/command",{"kind":"text","text":"DSH fictional"}),
            ("/api/command",{"kind":"voice_capture","enabled":True,"captureRevision":1}),
            ("/api/command",{"kind":"dsh_scope_prepare","mode":"input"}),
            ("/api/command",{"kind":"dsh_scope_grant","scopeId":"fictional"}),
            ("/api/command",{"kind":"parent_risk_confirm","offerId":"fictional"}),
            ("/api/command",{"kind":"approve","taskId":"fictional"}),
            ("/api/dictation",{"kind":"begin"}),
            ("/api/order-demo",{"x":1}),
            ("/api/order-preview",{"kind":"start"}),
            ("/v1/messages",{"messages":[]}),
            ("/arbitrary",{}),
        ]
        for path,body in blocked:
            with self.subTest(path=path,kind=body.get("kind")):
                self.assertEqual(self.request(server,"POST",path,value=body)[0],409)
        self.assertEqual(self.request(server,"POST","/api/command",value={},authorized=False)[0],404)
        self.assertFalse(h.command({"kind":"text","text":"DSH fictional"}))
        self.assertTrue(qa.matches(server))
        self.assertIsNone(h.voice);self.assertIsNone(h._continuous_voice)
        self.assertIsNone(h._dsh_task);self.assertIsNone(h.task);self.assertIsNone(h._pet_preview.attempt)
        self.assertIsNone(h.executor);self.assertIsNone(h.draft_executor)
        self.assertEqual(qa.observation()["denied"],dict(post=len(blocked)+1,direct=1,screen_open=0,screen_lease=0,provider=0))
        self.assertEqual(qa.observation()["outcome"],"not_presented")
        self.assertFalse(qa.observation()["inert_fact_observed"])
        self.assertIsNone(qa._presenter)

    def test_exact_inert_configuration_hard_denials_and_no_unbound_card(self):
        server,qa=self.setup_server()
        self.assertTrue(qa.matches(server))
        self.assertFalse(qa.present(server,None,None))  # no native owner, no GTK
        self.assertIsNone(qa._presenter)
        core=server.core
        platform=core._pet_preview._platform
        self.assertEqual(platform.destination.port,server.server_port)
        for function in (platform.open,platform.screen_lease,core.dsh.ask):
            with self.assertRaises(PermissionError):function()
        self.assertEqual(qa.observation()["denied"],dict(post=0,direct=0,screen_open=1,screen_lease=1,provider=1))
        old=server.RequestHandlerClass
        server.RequestHandlerClass=Handler  # never start a server with this changed config
        self.assertFalse(qa.matches(server))
        server.RequestHandlerClass=old
        original=platform.open
        platform.open=lambda:None
        self.assertFalse(qa.matches(server))
        platform.open=original
        self.assertTrue(qa.matches(server))
        qa.close()
        self.assertFalse(qa.matches(server))
        self.assertTrue(qa.observation()["qa_closed"])
        self.assertFalse(qa.observation()["inert_fact_observed"])

    def test_non_fact_result_and_unknown_dialog_retirement_are_not_success(self):
        for value in (None,False,True,1,"confirmed",{"confirmed":True},object()):
            self.assertFalse(_confirmed_risk_fact(value))
        # Pure condition only, not a simulated native owner or actual dialog.
        self.assertTrue(_retired_dialog(False,False,False,None))
        for unknown in ((True,False,False,None),(None,False,False,None),(False,None,False,None),
                        (False,False,True,None),(False,False,False,object()),(0,0,0,None)):
            self.assertFalse(_retired_dialog(*unknown))

    def test_existing_profile_never_reused(self):
        root=Path(self.enterContext(TemporaryDirectory()))
        p=root/"already-there.sqlite3"
        p.write_bytes(b"fictional")
        with self.assertRaises(ValueError):make_readonly_risk_server(p)
        self.assertEqual(p.read_bytes(),b"fictional")
