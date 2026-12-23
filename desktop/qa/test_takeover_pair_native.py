"""The paired native fixture's non-GUI contract. Never opens actual devices."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from unittest.mock import patch
import json
import os
import subprocess
import sys
import unittest

from desktop.qa.takeover_demo_clock import stage_at
from desktop.qa.takeover_pair_native import (DURATION,NORMAL_EXIT_GRACE,await_normal_exit,build_pet,
    child_commands,child_environment,supervise,synthetic_pet_state,terminate_pair)
from desktop.host import make_server


class FixturePair(unittest.TestCase):
    def test_shared_timeline_maps_original_phases_without_tasks_or_permissions(self):
        start=100
        for at,stage,phase in [(99,None,"idle"),(100,"listening","listening"),
                               (103,"acting","acting"),(111,"waiting","awaiting_approval"),
                               (114,"paused","paused"),(116,"acting","acting"),(118,None,"idle")]:
            self.assertEqual(stage_at(start,DURATION,at),stage)
            state=synthetic_pet_state(start,DURATION,at)
            self.assertEqual(state["phase"],phase)
            self.assertIn("未接管",state["detail"])
            self.assertIsNone(state["taskId"])
            self.assertIsNone(state["receipt"])
            self.assertFalse(state["receiptCurrent"])
            self.assertIsNone(state["taskReview"])

    def test_real_local_http_projection_and_all_post_routes_denied(self):
        with TemporaryDirectory() as tmp:
            now=[105.]
            host,handler=build_pet(100.,DURATION,Path(tmp),clock=lambda:now[0])
            with make_server(host) as server:
                server.RequestHandlerClass=handler
                worker=Thread(target=server.serve_forever,daemon=True)
                worker.start()
                try:
                    h={"X-Xukong-Key":server.token,"Origin":server.origin}
                    url=server.origin+"/api/state"
                    for at,phase in [(99,"idle"),(100,"listening"),(105,"acting"),(112,"awaiting_approval"),(115,"paused")]:
                        now[0]=at
                        with urlopen(Request(url,headers=h),timeout=2) as r:s=json.load(r)
                        self.assertEqual(s["phase"],phase)
                        self.assertIn("未接管",s["detail"])
                        self.assertIsNone(s["taskId"])
                        self.assertIsNone(s["receipt"])
                        self.assertFalse(s["receiptCurrent"])
                        self.assertIsNone(s.get("dshTask"))
                    for kind in ("text","voice_capture","dsh_preview_start","dsh_scope_grant","stop"):
                        req=Request(server.origin+"/api/command",method="POST",
                            data=json.dumps({"kind":kind,"text":"synthetic"}).encode(),
                            headers={**h,"Content-Type":"application/json"})
                        with self.assertRaises(HTTPError) as ctx:urlopen(req,timeout=2)
                        self.assertEqual(ctx.exception.code,409)
                    self.assertEqual(host.command_count,5)
                    for name in ("task","voice","dsh","hermes","_native_target","_worker","_local_reply"):
                        self.assertIsNone(getattr(host,name),name)
                finally:
                    host.begin_shutdown();server.shutdown();worker.join(2)

    def test_same_explicit_start_deadline_and_minimal_child_environment(self):
        pet,halo=child_commands(107.125,DURATION,"/tmp/qa-synthetic",reduced=True,executable="python")
        for cmd in (pet,halo):
            self.assertEqual(cmd[cmd.index("--fixture-start-at")+1],"107.125")
            self.assertEqual(cmd[cmd.index("--seconds")+1],"18")
        self.assertIn("--pet-child",pet)
        self.assertIn("--reduce-motion",halo)
        with patch.dict(os.environ,{"DISPLAY":":fiction","DEEPSEEK_API_KEY":"dummy-secret",
                                    "OPENAI_API_KEY":"dummy-secret","MODEL_ENDPOINT":"dummy"},clear=True):
            env=child_environment()
            self.assertEqual(env["DISPLAY"],":fiction")
            self.assertNotIn("DEEPSEEK_API_KEY",env)
            self.assertNotIn("OPENAI_API_KEY",env)
            self.assertNotIn("MODEL_ENDPOINT",env)

    def test_supervisor_stops_waiting_on_early_child_exit(self):
        class Child:
            def __init__(self,code):self.code=code
            def poll(self):return self.code
        now=[100.]
        def sleep(n):now[0]+=n
        self.assertFalse(supervise([Child(None),Child(1)],118,clock=lambda:now[0],sleep=sleep))
        self.assertEqual(now[0],100.)
        self.assertTrue(supervise([Child(None),Child(None)],100.2,clock=lambda:now[0],sleep=sleep))

    def test_near_deadline_clean_exit_allows_peer_teardown_without_signal(self):
        # Deterministically recreate the first real Linux failure: one child
        # exits just before the deadline; the peer is tearing down normally
        # after its own visual window ended. No early SIGTERM/SIGKILL.
        now=[117.7]
        def sleep(n):now[0]+=n
        class Child:
            def __init__(self,exits_at):self.exits_at=exits_at
            def poll(self):return 0 if now[0]>=self.exits_at else None
            def wait(self,timeout):
                assert self.poll()==0
                return 0
        children=[Child(117.85),Child(118.55)]
        self.assertTrue(supervise(children,118.,clock=lambda:now[0],sleep=sleep))
        self.assertAlmostEqual(now[0],118.)
        self.assertIsNone(children[1].poll())
        self.assertIsNone(stage_at(100.,DURATION,now[0]))
        self.assertEqual(await_normal_exit(children,118.,clock=lambda:now[0],sleep=sleep),"normal_exit")
        self.assertLess(now[0],118.+NORMAL_EXIT_GRACE)
        self.assertTrue(all(p.poll()==0 for p in children))
        with patch("desktop.qa.takeover_pair_native.os.killpg") as kill:
            terminate_pair(children)
            kill.assert_not_called()

    def test_normal_exit_grace_expires_at_fixed_limit_without_extending_stage(self):
        now=[118.]
        def sleep(n):now[0]+=n
        class Child:
            def __init__(self,code):self.code=code
            def poll(self):return self.code
        children=[Child(0),Child(None)]
        self.assertEqual(await_normal_exit(children,118.,clock=lambda:now[0],sleep=sleep),"cleanup_timeout")
        self.assertAlmostEqual(now[0],118.+NORMAL_EXIT_GRACE)
        self.assertIsNone(stage_at(100.,DURATION,now[0]))

    def test_failed_grace_child_does_not_wait_until_timeout(self):
        class Child:
            def __init__(self,code):self.code=code
            def poll(self):return self.code
        with patch("desktop.qa.takeover_pair_native.time.sleep") as wait:
            self.assertEqual(await_normal_exit([Child(None),Child(2)],118.,clock=lambda:118.,sleep=wait),"child_failed")
            wait.assert_not_called()

    def test_clean_but_early_child_still_stops_peer(self):
        class Child:
            def __init__(self,code):self.code=code
            def poll(self):return self.code
        with patch("desktop.qa.takeover_pair_native.time.sleep") as wait:
            self.assertFalse(supervise([Child(0),Child(None)],118.,clock=lambda:117.,sleep=wait))
            wait.assert_not_called()

    @unittest.skipUnless(sys.platform=="linux","Linux process-group fixture only")
    def test_bounded_cleanup_of_two_owned_benign_children(self):
        # These two throwaway Python sleepers are the only signalled groups.
        children=[]
        try:
            for _ in range(2):
                children.append(subprocess.Popen([sys.executable,"-B","-c","import time;time.sleep(30)"],start_new_session=True))
        finally:
            terminate_pair(children)
        self.assertEqual(len(children),2)
        self.assertTrue(all(p.poll() is not None for p in children))


if __name__=="__main__":
    unittest.main()
