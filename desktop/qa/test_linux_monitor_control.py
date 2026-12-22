"""Real isolated X11 sampling worker and scoped desktop Host over loopback."""
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest

from desktop.assistant import Assistant
from desktop.host import Host
from desktop.qa.private_fixture_x11 import require_private_xvfb, without_desktop_session
from desktop.scheduler import Scheduler
from desktop.test_monitor_status import http_host, settled


def exercise():
    display = require_private_xvfb()
    with TemporaryDirectory() as folder:
        args = [sys.executable, "-m", "desktop.screen_watch", "--profile", folder,
                "--project", "lab", "--run", "watch", "--source", "QUAKE",
                "--box", "0", "0", "640", "200", "--hours", "1", "--interval", "1",
                "--center", "31.2", "103.5", "--radius", "50", "--worker-drain-evidence"]
        with subprocess.Popen(args, env=display.child_env(), stdout=subprocess.PIPE, bufsize=0) as worker:
            def next_update():
                if not select.select([worker.stdout], [], [], 10)[0]:
                    raise AssertionError("monitor timed out")
                return json.loads(worker.stdout.readline())

            try:
                tasks = next_update()
                token = tasks["monitor"]["taskId"]
                # A blank private display cannot be interpreted as a zero-event bulletin.
                assert next_update()["state"] == "sources_unavailable"
                agent = Assistant(Path(folder)/"state.sqlite3")
                plan = Scheduler(Path(folder)/"watch-watch.sqlite3", project_id="lab", run_id="watch")
                with http_host(Host(agent, monitor_stop=True)) as request:
                    def query():
                        assert request({"kind": "text", "text": f"查看监看状态 lab watch {token}"})["ok"]
                        return settled(request)
                    stop = {"kind": "stop_monitor", **query()["monitorStopOffer"]}
                    assert request(stop)["ok"]
                    assert not request(stop, expected=409)["ok"]
                    deadline = time.monotonic()+6
                    while time.monotonic() < deadline:
                        state = query()
                        if "已确认监看处理排空" in state["detail"]:
                            break
                        time.sleep(.15)
                    else:
                        raise AssertionError("worker did not acknowledge drain")
                    assert state["monitorStopOffer"] is None and not state["receiptCurrent"]
                    snapshot = {t["taskId"]: t for t in plan.snapshot(now=int(time.time()))}
                    assert snapshot[token]["status"] == "stopped"
                    assert snapshot[tasks["summary"]["taskId"]]["status"] == "active"
                    assert worker.poll() is None
                    print("monitor stopped, processing drained, summary active")
            finally:
                worker.terminate()


@unittest.skipUnless(os.getenv("XK_RUN_PRIVATE_X11_TRIAL") == "1" and shutil.which("xvfb-run"),
                     "opt in with private Linux X11 dependencies")
class LinuxMonitorControl(unittest.TestCase):
    def test_real_worker_receives_scoped_host_stop(self):
        run = subprocess.run(["xvfb-run", "-a", sys.executable, "-c",
                              "from desktop.qa.test_linux_monitor_control import exercise; exercise()"],
                             env=without_desktop_session(), capture_output=True, text=True, timeout=35)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("monitor stopped, processing drained, summary active", run.stdout)
