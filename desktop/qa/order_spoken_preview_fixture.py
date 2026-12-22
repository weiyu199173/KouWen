"""Local synthetic speech only. Transport, VAD, timeline and Host are real."""
import json
import sys
from threading import Event
import time

from desktop.grounding.plan_preview_fixture import canned_stream
from desktop.grounding.test_order_pet_preview import serve
from desktop.voice.controller import FOLLOW_SILENT_END, MAX_FRAMES, SILENT_END, VoiceController
from desktop.voice.test_controller import wait
from desktop.voice.test_partials import FeedMic


class TimedFeed(FeedMic):
    def read_chunk(self, timeout):
        chunk = super().read_chunk(timeout)
        if chunk is not None:
            self.frame_observed_ns = time.monotonic_ns()
        return chunk


class Partial:
    def feed(self, pcm):
        assert pcm
        return "选这条"


def run(*, planner=False):
    with serve(plan_fixture=canned_stream if planner else None) as (host, server):
        mic, answers, stops = TimedFeed(), [], []
        gate = None

        def decode(_):
            answer, release = answers.pop(0)
            if release is not None:
                assert release.wait(2), "delayed final did not resume"
            return answer

        voice = host.voice = VoiceController(lambda _: mic, decode, lambda _: None,
                                            lambda: stops.append(True), timeline=host.timeline,
                                            preview_factory=Partial)
        voice.toggle()
        try:
            # Only the private test pipe carries controls; no new HTTP endpoint.
            print(json.dumps({"origin": server.origin, "key": server.token}), flush=True)
            for line in sys.stdin:
                step = json.loads(line)
                before = host.timeline.snapshot()["events"]
                count = len(before)
                if step == "wake":
                    answers.append(("你好虚空", None))
                    mic.push(10, SILENT_END)
                    kind = "decoded"
                elif step == "partial":
                    mic.push(10)
                    kind = "preview"
                elif step in ("cancel", "select", "clarify", "reject"):
                    answers.append(({"cancel": "选这条，算了", "select": "选这条", "clarify": "这个还是那个", "reject": "不是这条"}[step], None))
                    mic.push(0, FOLLOW_SILENT_END)
                    kind = "decoded"
                elif step == "hold_cancel":
                    gate = Event()
                    answers.append(("选这条，算了", gate))
                    mic.push(0, FOLLOW_SILENT_END)
                    kind = "speech"
                elif step == "finish_cancel" and gate is not None:
                    gate.set()
                    gate = None
                    kind = "decoded"
                elif step == "oversize":
                    mic.push(MAX_FRAMES + 1, FOLLOW_SILENT_END)
                    kind = "preview_discarded"
                else:
                    raise ValueError("unknown fixture step")
                def done():
                    events = host.timeline.snapshot()["events"]
                    return len(events) > count and events[-1]["kind"] == kind
                wait(done)
                assert not stops and host.task is None
                print(json.dumps({"kind": kind}), flush=True)
        finally:
            if gate is not None:
                gate.set()
            thread = voice.mute()
            if thread:
                thread.join(2)
                assert not thread.is_alive()


if __name__ == "__main__":
    run(planner="--planner" in sys.argv[1:])
