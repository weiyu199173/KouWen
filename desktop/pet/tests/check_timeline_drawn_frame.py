"""Real loopback Host/Timeline + deterministic JS DOM/media, no Chromium."""
import json
from collections import deque
from pathlib import Path
import subprocess
import sys
from threading import Thread
from types import SimpleNamespace
from unittest.mock import patch

from desktop.host import Host, make_server
from desktop.timeline import Timeline
from desktop.voice.controller import FOLLOW_SILENT_END, SILENT_END, VoiceController
from desktop.voice.test_controller import LOUD, QUIET, wait
from desktop.voice.test_partials import FeedMic


class SyntheticPCM(FeedMic):
    def read_chunk(self, timeout):
        packet = super().read_chunk(timeout)
        if packet is None:
            return None
        chunk, self.frame_observed_ns = packet
        return chunk

    def utterance(self, onset, quiet, now):
        # Four voiced 30-ms frames plus the real VAD's trailing-silence threshold.
        assert 0 < onset <= now - (3 + quiet) * 30
        for i in range(4 + quiet):
            self.queue.put((LOUD if i < 4 else QUIET, (onset + 30*i) * 1_000_000))


def run():
    if len(sys.argv) > 2 or (len(sys.argv) == 2 and sys.argv[1] != "--expect-old-bug"):
        raise SystemExit("only optional --expect-old-bug")
    clock = SimpleNamespace(ns=0)
    host = Host(SimpleNamespace(due=lambda: []), timeline=False)
    pcm = None

    def close_voice():
        nonlocal pcm
        if pcm is None:
            return
        recording = host.voice.mute()
        if recording is not None:
            recording.join(2)
            assert not recording.is_alive()
        assert not pcm.stops and not pcm.decoded
        pcm = None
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
                        close_voice()
                        clock.ns = 0
                        host.timeline = Timeline()
                        host.timeline.begin_voice_capture() # Synthetic diagnostic timestamps below.
                    else:
                        now = step["now"]
                        assert type(now) is int and 0 <= now <= 20_000
                        clock.ns = now * 1_000_000
                        if "pcm" in step:
                            mode, onset = step["pcm"]
                            assert mode in ("wake", "select")
                            if pcm is None:
                                mic, decoded, stops = SyntheticPCM(), deque(), []
                                pcm = SimpleNamespace(mic=mic, decoded=decoded, stops=stops, drafts=[])
                                host.voice = VoiceController(lambda _: mic, lambda _: decoded.popleft(),
                                                             lambda _: pcm.drafts.append(True),
                                                             lambda: stops.append(True),
                                                             clock=lambda: clock.ns / 1e9,
                                                             timeline=host.timeline)
                                host.voice.toggle()
                            target = "你好虚空" if mode == "wake" else "选这条"
                            pcm.decoded.append(target)
                            last = host.timeline.order_cursor()[1]
                            pcm.mic.utterance(onset, SILENT_END if mode == "wake" else FOLLOW_SILENT_END, now)
                            if mode == "wake":
                                wait(lambda: host.voice.view()["stage"] == "instruction")
                            else:
                                wait(lambda: host.voice.view()["stage"] == "wake" and
                                     host.timeline.order_cursor()[1] > last)
                            events = [e for e in host.timeline.snapshot()["events"] if e["seq"] > last]
                            assert [(e["kind"], e["orderCue"]) for e in events] == [
                                ("speech", None), ("decoded", "select" if mode == "select" else None)]
                            assert events[0]["observedUs"] == onset * 1000
                            assert events[0]["lastVoicedUs"] == (onset + 90) * 1000
                            assert all(target not in str(e) for e in events)
                        if "speech" in step:
                            seq, onset, tail = step["speech"]
                            assert 0 < onset < tail <= now
                            host.timeline.record(seq,"voice","speech",onset*1_000_000,last_voiced_ns=tail*1_000_000)
                        if "terminal" in step:
                            revision, cue = step["terminal"]
                            assert cue in ("cancel", "select", "reject", "clarify", "unknown")
                            host.timeline.record(revision, "voice", "decoded", order_cue=cue)
                    assert host.task is None
                    send({"ok":True})
                return job.wait(timeout=10)
        finally:
            close_voice()
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    raise SystemExit(run())
