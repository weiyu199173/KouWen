"""One original P7 Host: authenticated JSONL, local history and display.

Only the OS peer identity and official end of the paired channel are
substituted. No actual provider, user profile, official application, device
or GUI. The real-shaped receiver label does not imply a real API request.
"""
import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant, task_history, official_desktop_link as link_module
from desktop.assistant.test_official_session_history import Listener, SID
from desktop.assistant.official_desktop_navigation import (capture_desktop_profile, resolve_current_bubble, selection_current)
from desktop.host import Host, make_server
from desktop.pet.three_renderer import prepare_paired_three_assets
from desktop.qa.native_official_companion_text import CompanionHost, configure_paired_three


SCRIPT = """import fs from 'node:fs';
import briefing from './desktop/pet/web/task-briefing.js';
import {createOrbMotionProjection} from './desktop/pet/experiments/orb-motion-contract.mjs';
const projection=createOrbMotionProjection(briefing);
console.log(JSON.stringify(JSON.parse(fs.readFileSync(0,'utf8')).map(
  ({state,gates})=>projection.update(state,gates))));
"""


class OriginalHistoryAndRenderer(unittest.TestCase):
    def _terminate(self, process):
        if process.poll() is None:
            process.terminate()
        process.wait(timeout=4)

    @unittest.skipUnless(os.environ.get("KOUWEN_THREE_QA_ARCHIVE"), "Official local archive not supplied")
    def test_one_original_protocol_history_and_motion_lifecycle(self):
        plan = prepare_paired_three_assets(Path(os.environ["KOUWEN_THREE_QA_ARCHIVE"]), quality="high")
        for ending in ("reply", "stop", "forgotten"):
            with self.subTest(ending=ending), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                app = Assistant(root / "fiction.sqlite3")
                pair = root / "pair"
                pair.mkdir(mode=0o700)
                official_home = root / "fictional-official-home"
                (official_home / "profiles" / "desktop").mkdir(parents=True, mode=0o700)
                profile = capture_desktop_profile(official_home)
                self.assertIsNotNone(profile)
                # Only an owned inert test group validates the original
                # private local resolver's process witness, not a real DSH.
                process = subprocess.Popen([sys.executable, "-c", "import time;time.sleep(30)"],
                                           env={"PATH":os.defpath}, stdin=subprocess.DEVNULL,
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                           start_new_session=True)
                self.addCleanup(self._terminate, process)
                link = link_module.OfficialDesktopLink(pair, "a"*64, process)
                host = CompanionHost(app, dsh=link, dsh_text_only=True, plain_keyboard=True,
                                     dsh_project_name="fictional", canonical_workbench=True, official_nav_profile=profile)
                listener = Listener(pair, "manual_held")
                # The module-local replacement affects only AF_UNIX in the
                # original paired protocol, not actual numeric-loopback HTTP.
                socket_proxy = SimpleNamespace(**vars(socket))
                def unix_socket(family, kind):
                    self.assertEqual((family, kind), (socket.AF_UNIX, socket.SOCK_STREAM))
                    return listener
                socket_proxy.socket = unix_socket
                frames = []
                exited = threading.Event()
                original_ask = link.ask
                def observe_exit(*args, **kwargs):
                    # Real ask implementation runs unchanged; deterministic
                    # late-result assertion waits for its actual finally.
                    try:
                        return original_ask(*args, **kwargs)
                    finally:
                        exited.set()
                def wait(check):
                    deadline = time.monotonic()+4
                    while time.monotonic()<deadline:
                        if check(): return
                        time.sleep(.01)
                    self.fail("fictional original Host did not settle")
                with patch.object(link_module, "socket", socket_proxy), \
                     patch.object(link, "_same_peer", side_effect=lambda p: p is listener.peer and not p.closed.is_set()), \
                     patch.object(link, "ask", side_effect=observe_exit), \
                     patch("desktop.qa.native_official_companion_text._canonical_workbench_available", return_value=False), \
                     make_server(host) as server:
                    configure_paired_three(server, plan)
                    worker = threading.Thread(target=server.serve_forever, daemon=True)
                    worker.start()
                    def request(path, payload=None, *, auth=True):
                        conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=4)
                        try:
                            conn.request("GET" if payload is None else "POST", path,
                                         None if payload is None else json.dumps(payload).encode(),
                                         {"Host": server.origin.removeprefix("http://"),
                                          "X-Xukong-Key": server.token if auth else "incorrect",
                                          "Origin": server.origin, "Content-Type": "application/json"})
                            r = conn.getresponse()
                            return r.status, r.read()
                        finally:
                            conn.close()
                    def frame(**gates):
                        code, data = request("/api/state")
                        self.assertEqual(code, 200)
                        self.assertNotIn(SID.encode(), data)
                        self.assertNotIn(b"official_request_stamp", data)
                        state = json.loads(data)
                        frames.append({"state":state, "gates":dict(connected=True, **gates)})
                        return state
                    try:
                        self.assertEqual(request("/")[1], plan.resources["/"][0])
                        self.assertIn(b'data-orb-quality="high"', plan.resources["/"][0])
                        self.assertEqual(request("/api/state", auth=False)[0], 404)
                        self.assertEqual(request("/api/command", {"kind":"text","text":"fictional goal"}, auth=False)[0], 404)
                        frame()
                        self.assertEqual(request("/api/command", {"kind":"text","text":"fictional goal"})[0], 200)
                        wait(lambda: listener.peer is not None and listener.peer.idle_read.is_set())
                        peer = listener.peer
                        waiting_state = frame()
                        waiting = waiting_state["dshTextTurn"]
                        self.assertEqual(waiting["events"][-1]["stage"], "handoff")
                        page = task_history.list_recent(app, "fictional")
                        observation = host._task_history_ticket
                        scope = dict(taskId=waiting["taskId"], revision=waiting["revision"])
                        def associated():
                            return task_history.official_session_association(
                                app, "fictional", epoch=observation.epoch, task_id=scope["taskId"],
                                revision=scope["revision"], turn=waiting["turn"])
                        self.assertEqual(page["records"][0]["status"], "observing")
                        self.assertIsNone(associated()) # session-created is not accepted.
                        selector = dict(scope=waiting_state["dshTaskHistory"]["scope"],
                                        **scope, turn=waiting["turn"])
                        self.assertIsNone(resolve_current_bubble(host, selector))
                        if ending == "forgotten":
                            with host.lock:
                                self.assertTrue(task_history.forget(app, "fictional"))
                        peer.accept()
                        if ending != "forgotten":
                            wait(lambda: associated() is not None)
                            self.assertEqual(associated().session_id, SID)
                            self.assertIs(link._accepted_session.observation, observation)
                        peer.frame(dict(kind="progress", **peer.base, sessionId=SID, stage="model_step"))
                        wait(lambda: host._native_text_brief is not None and
                             host._native_text_brief[3][-1] == "model_step" and peer.idle_read.is_set())
                        frame()
                        if ending == "stop":
                            frame(stop=dict(**scope, status="requested"))
                            self.assertEqual(request("/api/command", dict(kind="dsh_stop", **scope))[0], 200)
                            self.assertEqual(associated().status, "withdrawn")
                            self.assertTrue(link._cancel.is_set())
                            frame(stop=dict(**scope, status="local_revoked"))
                        peer.frame(dict(kind="answer", **peer.base, sessionId=SID, text="fictional answer",
                                        actualTerminal=True, queueIdleKnown=True, modelPosts=1))
                        self.assertTrue(exited.wait(4))
                        self.assertTrue(peer.closed.is_set())
                        wait(lambda: host._local_reply is None and host.phase in ("done","error"))
                        if ending == "stop":
                            frame(stop=dict(**scope, status="local_revoked"))
                            self.assertEqual(link.model_posts, 0)
                            self.assertEqual(associated().status, "withdrawn")
                            self.assertIsNone(resolve_current_bubble(host, selector))
                        else:
                            self.assertEqual(frame()["dshTextTurn"]["status"], "reply")
                            frame()
                            self.assertEqual(link.model_posts, 1)
                            if ending == "reply":
                                self.assertEqual(associated().status, "reply")
                                target = resolve_current_bubble(host, selector)
                                self.assertIsNotNone(target)
                                self.assertEqual(target.session_id, SID)
                                self.assertTrue(selection_current(host, target))
                                # Private selection is no public command or
                                # new navigation authority. Even an exact
                                # row cannot cause a public task opening.
                                self.assertEqual(request("/api/command", dict(
                                    kind="official_workbench_open_task", **selector))[0], 409)
                                self.assertTrue(Host.command(host, dict(
                                    kind="text", text="清除 DSH 任务记录")))
                                self.assertIsNone(resolve_current_bubble(host, selector))
                                self.assertFalse(selection_current(host, target))
                                self.assertIsNone(associated())
                            else:
                                self.assertIsNone(associated())
                                self.assertEqual(task_history.list_recent(app,"fictional")["records"], [])
                                self.assertIsNone(resolve_current_bubble(host, selector))
                        self.assertEqual(request("/api/command", {"kind":"text","text":"another fictional goal"})[0], 409)
                        out = json.loads(subprocess.run(
                            ["node","--input-type=module","-e",SCRIPT],
                            input=json.dumps(frames), text=True, capture_output=True,
                            check=True, timeout=6).stdout)
                        self.assertEqual([x["mode"] for x in out],
                                         ["standby","waiting","thinking"]+(
                                             ["stopping","stopped","stopped"] if ending=="stop" else ["complete","complete"]))
                        self.assertEqual([x["completion"] for x in out],
                                         [0]*len(out) if ending=="stop" else [0,0,0,1,1])
                        self.assertTrue(all(set(x)=={"mode","transition","completion"} for x in out))
                    finally:
                        host.begin_shutdown()
                        server.shutdown()
                        worker.join(4)
                        self._terminate(process)


if __name__ == "__main__":
    unittest.main()
