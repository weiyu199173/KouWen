"""Run only on an isolated X display. Uses synthetic rows and an accelerated clock."""
from pathlib import Path
import tempfile
import tkinter as tk
from datetime import datetime

from PIL import Image, ImageDraw, ImageFont, ImageTk

from desktop.screen_watch import Watch, ZONE
from desktop.qa.private_fixture_x11 import require_private_xvfb


def stamp(clock):
    return int(datetime.fromisoformat("2026-01-01T"+clock).replace(tzinfo=ZONE).timestamp())


def trial(root, profile, on_result=None):
    scope = require_private_xvfb()
    root.overrideredirect(True)
    root.geometry("1250x135+15+20")
    label = tk.Label(root, borderwidth=0)
    label.pack()
    font = ImageFont.truetype("DejaVuSansMono.ttf", 30)
    watch = Watch(profile, "lab", "run", "QUAKE", stamp("14:00:00"), 14400, (31.2, 103.5), 50, 1)

    def grab():
        return scope.grab((15, 20, 1265, 155))

    reports, nearby = [], []
    path = Path(__file__).resolve().parents[2] / "docs" / "FLAGSHIP-SCENARIO.md"
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| E0"):
            continue
        tag, clock, pos, mag, depth, _ = (s.strip() for s in line.split("|")[1:-1])
        lat, lon = (s.strip() for s in pos.split("/"))
        event = str(12300+int(tag[1:]))
        for rev, value in enumerate(mag.split("→"), 1):
            text = f"QUAKE\n{event} {rev} 2026-01-01 {clock} {lat} {lon} {value.strip()} {depth}.0"
            image = Image.new("RGB", (1250, 135), "white")
            ImageDraw.Draw(image).multiline_text((15, 10), text, font=font, fill="black", spacing=14)
            picture = ImageTk.PhotoImage(image)
            label.configure(image=picture)
            root.update()
            now = max(stamp("14:00:00"), stamp(clock if rev == 1 else "15:05:00"))
            # E00 is on screen at startup. E01 remains visible for the next one-second sample.
            if tag == "E01":
                now += 1
            for result in watch.step(grab, lambda: now):
                if on_result is not None:
                    on_result(result)
                if "segment" in result:
                    reports.append(result)
                else:
                    print(tag, rev, result["state"], result["candidatesAdded"])
                    assert result["state"] == "sources_visible", tag
                    nearby.extend(e["eventId"] for e in result["nearbyCandidates"])
            if tag == "E02":
                assert watch.step(grab, lambda: stamp("14:33:00"))[0]["candidatesAdded"] == 0
    assert nearby == ["12302", "12307"], nearby
    assert [r["bands"] for r in reports] == [[1, 2, 2, 1], [0, 1, 1, 0]], reports
    for i, result in enumerate(reports, 1):
        assert result["total"] is None
        reply = watch.agent.handle(f"查看观察简报 lab run {i}", allow_cloud=False)
        assert nearby[i-1] in reply["text"] and "总数未知" in reply["text"]
        print(reply["text"])


if __name__ == "__main__":
    scope = require_private_xvfb()
    window = tk.Tk(screenName=scope.name)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            trial(window, Path(tmp))
    finally:
        window.destroy()
