"""Real loopback Host/Timeline + deterministic JS DOM/help panel, no Chromium."""
import json
from pathlib import Path
import subprocess
import sys
from threading import Thread
from types import SimpleNamespace
from unittest.mock import patch

from desktop.host import Host, make_server
from desktop.timeline import Timeline


def run():
    modes = ("--expect-old-bug", "--clock-bounds", "--expect-old-clock")
    if len(sys.argv) > 2 or (len(sys.argv) == 2 and sys.argv[1] not in modes):
        raise SystemExit("only optional --expect-old-bug, --clock-bounds or --expect-old-clock")
    clock = SimpleNamespace(ns=0)
    host = Host(SimpleNamespace(due=lambda: []), timeline=False)
    with patch("desktop.timeline.time", SimpleNamespace(monotonic_ns=lambda: clock.ns)), make_server(host) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with subprocess.Popen(
                ["node", str(Path(__file__).with_suffix(".driver.js")), *sys.argv[1:]],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
            ) as job:
                def send(data):
                    job.stdin.write(json.dumps(data) + "\n")
                    job.stdin.flush()
                send({"url":server.origin, "key":server.token})
                for raw in job.stdout:
                    step = json.loads(raw)
                    if step.get("report") is not None:
                        print(json.dumps(step["report"],ensure_ascii=False),flush=True)
                        continue
                    if step.get("reset") is True:
                        clock.ns = 0
                        host.timeline = Timeline()
                    else:
                        now = step["now"]
                        assert type(now) is int and 0 <= now <= 20_000
                        clock.ns = now * 1_000_000
                        if "speech" in step:
                            seq, onset, tail = step["speech"]
                            assert 0 < onset < tail <= now
                            host.timeline.record(seq,"voice","speech",onset*1_000_000,last_voiced_ns=tail*1_000_000)
                        if "final" in step:
                            host.timeline.record(step["final"],"voice","decoded",order_cue="select")
                    assert host.task is None
                    send({"ok":True})
                return job.wait(timeout=10)
        finally:
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    raise SystemExit(run())
