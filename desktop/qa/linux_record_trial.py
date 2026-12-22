"""Run the fixed-layout pixel-to-keyboard trial in a fresh private Xvfb."""
import argparse
from datetime import datetime
from importlib.util import find_spec
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from desktop.qa.private_fixture_x11 import require_private_xvfb, without_desktop_session


def records(result):
    """Numeric candidate rows. Neither row type claims complete coverage."""
    from desktop.screen_watch import ZONE
    if "segment" in result:
        yield " ".join(f"{n:03d}" for n in (result["segment"], result["known"], *result["bands"]))
    for item in result.get("nearbyCandidates", []):
        stamp = datetime.fromtimestamp(item["occurred"], ZONE).strftime("%Y%m%d %H%M%S")
        yield (f"{item['eventId']} {stamp} {item['lat']:.4f} {item['lon']:.4f} "
               f"{item['magnitude']:.1f} {item['depthKm']:.1f}")


def _isolated_trial():
    scope = require_private_xvfb()
    import tkinter as tk
    from Xlib import X, XK, display
    from Xlib.ext import xtest
    from desktop.assistant import Assistant
    from desktop.qa.screen_watch_trial import trial
    from desktop.screen_watch import recognize
    from desktop.qa.linux_record_target import (bind_launched_record, guarded_record_save,
                                                record_input_focus, record_top_levels)

    server = display.Display(scope.name)
    if not server.has_extension("XTEST"):
        raise RuntimeError("XTEST required")

    def decode(image, box):
        image = image.convert("L")
        if box == field:
            image = image.resize((image.width*2, image.height*2)).point(lambda k: 255 if k > 220 else 0)
        text = " ".join(recognize(image).split())
        return text if box == field else text.upper()

    def read(box):
        return decode(scope.grab(box), box)

    title = (35, 235, 485, 295)
    count = (525, 235, 885, 295)
    field = (45, 310, 1235, 374)
    save = (45, 395, 265, 455)
    new = (345, 395, 565, 455)
    anchors = (title, count, field, save)

    def require(box, expected):
        actual = read(box)
        if actual != expected:
            raise RuntimeError(f"visual mismatch: expected {expected!r}, saw {actual!r}")

    def click(box):
        x, y, right, bottom = box
        xtest.fake_input(server, X.MotionNotify, x=(x+right)//2, y=(y+bottom)//2)
        xtest.fake_input(server, X.ButtonPress, 1)
        xtest.fake_input(server, X.ButtonRelease, 1)
        server.sync()
        time.sleep(.08)

    with tempfile.TemporaryDirectory() as work:
        def launch():
            before = record_top_levels(server)
            child = subprocess.Popen([sys.executable, "-m", "desktop.qa.linux_record_fixture", work], env=scope.child_env())
            return child, before

        def ready(expected):
            until = time.monotonic()+5
            while time.monotonic() < until and process.poll() is None:
                if read(title) == expected:
                    return bind_launched_record(server, before, anchors)
            raise RuntimeError("record window not ready")

        def close():
            process.terminate()
            process.wait(timeout=4)

        def reopened_view():
            nonlocal process, before, owner
            close()
            process, before = launch()
            owner = ready("RECORD LOADED")
            # One fresh image: never combine a prior title/count with a newer row.
            left, top, right, bottom = title[0], title[1], field[2], field[3]
            frame = scope.grab((left, top, right, bottom))
            def from_frame(box):
                x, y, r, b = box
                return decode(frame.crop((x-left, y-top, r-left, b-top)), box)
            return tuple(from_frame(box) for box in (title, count, field))

        verified = []
        def deliver(result):
            from desktop.qa.linux_record_receipt import verify_single_save
            for row in records(result):
                require(count, f"ROWS {len(verified):03d}")
                if verified:
                    require(title, "RECORD LOADED")
                    require(new, "NEW")
                    click(new)
                require(title, "RECORD READY")
                require(field, "")
                click(field)
                require(title, "RECORD INPUT")
                focus = record_input_focus(server, owner)
                for char in row:
                    key = {" ": "space", ".": "period", "-": "minus"}.get(char, char)
                    code = server.keysym_to_keycode(XK.string_to_keysym(key))
                    current = server.get_input_focus().focus
                    if not code or getattr(current, "id", None) != focus:
                        raise RuntimeError("unavailable key or focus changed")
                    xtest.fake_input(server, X.KeyPress, code)
                    xtest.fake_input(server, X.KeyRelease, code)
                server.sync()
                time.sleep(.1)
                require(field, row)
                require(save, "SAVE")
                require(title, "RECORD INPUT")
                require(count, f"ROWS {len(verified):03d}")
                def save_once():
                    guarded_record_save(server, owner, focus, anchors,
                                        still_running=lambda: process.poll() is None,
                                        click=lambda: click(save))

                ack = verify_single_save(row, len(verified), click_save=save_once,
                                         visible_ack=lambda: read(title), reopened_view=reopened_view)
                if not ack:
                    print("Save acknowledgement missing; verified by reopened screen.", flush=True)
                verified.append(row)
                print("Verified after restart:", row, flush=True)

        root = tk.Tk(screenName=scope.name)
        process, before = launch()
        try:
            owner = ready("RECORD READY")
            trial(root, Path(work)/"profile", on_result=deliver)
            reopened = Assistant(Path(work)/"profile"/"state.sqlite3")
            reply = reopened.handle("查看观察续办 lab run", allow_cloud=False)
            if (reply["kind"] != "observation_resume"
                    or "第 1 段：已核实旧简报" not in reply["text"]
                    or "第 2 段：已核实本地生成" not in reply["text"]):
                raise RuntimeError("missing local summary checkpoints")
            correction = reopened.handle("查看观察简报 lab run 1", allow_cloud=False)
            if "12303（第 2 版）" not in correction["text"] or "震级" not in correction["text"]:
                raise RuntimeError("missing revision clue")
            print("Verified both local checkpoints and revision clue")
            if len(verified) != 4:
                raise RuntimeError("expected two nearby rows and two candidate summaries")
        finally:
            close()
            root.destroy()
            server.close()


def preflight(*, platform=sys.platform, which=shutil.which, module=find_spec):
    """Check only prerequisites; never open displays, files or devices."""
    commands = ("xvfb-run", "Xvfb", "xauth", "tesseract")
    modules = ("tkinter", "PIL", "Xlib")
    return {
        "platformSupported": platform.startswith("linux"),
        "missingCommands": [name for name in commands if which(name) is None],
        "missingModules": [name for name in modules if module(name) is None],
        "testedDisplay": False,
        "testedReadback": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", action="store_true", help="检查依赖，不启动显示或试验")
    args = parser.parse_args(argv)
    if sys.flags.optimize:
        parser.error("Run with assertions enabled")
    status = preflight()
    ready = status["platformSupported"] and not status["missingCommands"] and not status["missingModules"]
    if args.preflight or not ready:
        print(json.dumps(status), flush=True)
        return 0 if ready else 2
    subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1400x650x24 -nolisten tcp",
                    sys.executable, "-c",
                    "from desktop.qa.linux_record_trial import _isolated_trial; _isolated_trial()"],
                   check=True, timeout=120, env=without_desktop_session())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
