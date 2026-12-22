"""Optional end-to-end regression requiring the actual pinned Linux build and weights."""
import argparse
import json
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("model", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as profile:
        p = subprocess.Popen(
            [sys.executable, "-m", "desktop.host", "--no-browser", "--profile", profile,
             "--managed-engine", str(args.engine.resolve()), "--managed-model", str(args.model.resolve())],
            stdout=subprocess.PIPE, text=True,
        )
        try:
            url = p.stdout.readline().strip()
            assert url.startswith("http://127.0.0.1:")
            origin, key = url.split("/#")
            h = {"X-Xukong-Key": key}
            def command(text):
                req = urllib.request.Request(origin+"/api/command", headers={**h, "Origin": origin,
                    "Content-Type": "application/json"}, data=json.dumps({"kind":"text","text":text}).encode())
                with urllib.request.urlopen(req, timeout=3) as f:
                    assert f.status == 200
                deadline = time.monotonic() + 90
                while time.monotonic() < deadline:
                    req = urllib.request.Request(origin+"/api/state", headers=h)
                    with urllib.request.urlopen(req, timeout=3) as f:
                        state = json.load(f)
                    if state["phase"] in ("done","error"):
                        return state
                    time.sleep(.1)
                raise RuntimeError("local dialogue timed out")
            assert command("记住我的代号是靛蓝色")["phase"] == "done"
            state = command("我的代号是什么？只回答代号。")
            assert state["phase"] == "done" and "靛蓝色" in state["detail"], state
            print("Managed local dialogue from the desktop app host passed.")
        finally:
            if p.poll() is None:
                p.send_signal(signal.SIGINT)
                try:
                    p.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
                    raise
if __name__ == "__main__":
    main()
