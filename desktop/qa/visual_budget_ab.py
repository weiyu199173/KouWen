"""Offline card 11: time the existing visual pipeline, never open a device or socket."""
import argparse
from contextlib import contextmanager
from dataclasses import replace
from email.message import Message
import io
import json
from math import ceil
import random
import sys
from threading import Event
import time
from types import SimpleNamespace
from unittest.mock import patch

from desktop.control import loop, model
from desktop.control.request_wait import wait_for_final
from desktop.control.x11 import X11


def synthetic_pixels(width, height, *, detailed):
    from PIL import Image, ImageDraw
    with Image.new("RGB", (width, height), (24, 40, 60)) as im:
        if detailed:
            w, h = width // 2, height // 2
            with Image.frombytes("RGB", (w, h), random.Random(11).randbytes(w*h*3)) as patch_image:
                im.paste(patch_image, (width//4, height//4))
        draw = ImageDraw.Draw(im)
        for y in range(11, height, 31):
            draw.rectangle((2, y, 120, y+13), fill=(y % 255, 150, 180))
        return im.tobytes("raw", "BGRX")


def fixture_screen(size, pixels):
    # Construct the same capture seam with inert metadata. Never import Xlib,
    # connect to X11, or provide a fake input capability.
    width, height = size
    screen = X11.__new__(X11)
    screen.X = SimpleNamespace(ZPixmap=2)
    geom = SimpleNamespace(width=width, height=height, depth=24)
    screen.root = SimpleNamespace(
        get_geometry=lambda: geom, get_image=lambda *_: SimpleNamespace(data=pixels, depth=24))
    screen.db = SimpleNamespace(get_input_focus=lambda: SimpleNamespace(focus=21))

    def forbidden(*_args, **_kwargs):
        raise AssertionError("input or socket is outside this benchmark")

    screen.apply = forbidden
    screen.review_target_is_current = forbidden
    return screen, forbidden


def reply_fixture(filler_bytes):
    content = json.dumps(dict(action="wait", evidence="fictional pixels", expected="no change"))
    message = dict(role="assistant", content=content, reasoning_content="x"*filler_bytes)
    return json.dumps(dict(choices=[dict(finish_reason="stop", message=message)])).encode("utf-8")


@contextmanager
def png_level(level):
    from PIL import Image
    original = Image.Image.save

    def configured(image, destination, fmt=None, **kwargs):
        return original(image, destination, fmt, compress_level=level, **kwargs)

    # Scoped to a single-threaded synthetic run. Never install into startup.
    if level is None:
        yield
    else:
        with patch.object(Image.Image, "save", configured):
            yield


def one_round(size, pixels, delay, reply, *, retire=None):
    """The actual capture/transport adapter/waiter/loop with in-memory seams."""
    phases = {}
    numbers = dict(requests=0, request_bytes=0, proposals=0, captures=0, png_bytes=0)
    screen, forbidden = fixture_screen(size, pixels)
    raw_capture = screen.capture
    raw_envelope = model._assistant_reply
    raw_proposal = loop.proposal
    stale_at = None
    assembly_begin = None
    stopped = Event()
    if retire == "before_capture":
        stopped.set()

    def capture():
        begin = time.perf_counter_ns()
        frame = raw_capture()
        phases["capture_png"] = time.perf_counter_ns() - begin
        numbers["captures"] += 1
        numbers["png_bytes"] = len(frame.png)
        if retire == "before_request":
            frame = replace(frame, captured=frame.captured-30)
        return frame

    screen.capture = capture
    headers = Message()
    headers["Content-Type"] = "application/json"
    headers["Content-Length"] = str(len(reply))

    class Wire:
        def request(self, method, _path, body, req_headers):
            if method != "POST" or "Authorization" in req_headers:
                raise AssertionError("expected the uncredentialed local code path")
            phases["request_assembly"] = time.perf_counter_ns() - assembly_begin
            numbers["requests"] += 1
            numbers["request_bytes"] = len(body)

        def getresponse(self):
            nonlocal stale_at
            begin = time.perf_counter_ns()
            if delay:
                time.sleep(delay)
            phases["fixture_wait"] = time.perf_counter_ns() - begin
            if retire == "after_reply":
                # This changes only the loop's clock, to exercise its existing
                # stale-result gate without waiting 30 real seconds.
                stale_at = screen.frame.captured + 30
            return SimpleNamespace(status=200, headers=headers, read=lambda _: reply)

        def close(self):
            pass

    def envelope(response, *, legacy_local):
        begin = time.perf_counter_ns()
        try:
            return raw_envelope(response, legacy_local=legacy_local)
        finally:
            phases["reply_envelope"] = time.perf_counter_ns() - begin

    def proposal(raw, frame):
        numbers["proposals"] += 1
        begin = time.perf_counter_ns()
        try:
            return raw_proposal(raw, frame)
        finally:
            phases["proposal_parse"] = time.perf_counter_ns() - begin

    def assemble(*args):
        nonlocal assembly_begin
        assembly_begin = time.perf_counter_ns()
        return adapter(*args)

    def decide(goal, frame, history):
        begin = time.perf_counter_ns()
        try:
            return wait_for_final(assemble, goal, frame, history, stopped)
        finally:
            phases["waiter_total"] = time.perf_counter_ns() - begin

    with patch.object(model, "HTTPConnection", return_value=Wire()), \
            patch.object(model, "HTTPSConnection", side_effect=forbidden), \
            patch("socket.socket", side_effect=forbidden), \
            patch.object(model, "_assistant_reply", envelope), patch.object(loop, "proposal", proposal):
        adapter = model.VisionModel("in-memory-fixture", local_port=1)
        begin = time.perf_counter_ns()
        status = loop.run("observe a fictional static surface", screen, decide, forbidden,
                          stopped.is_set, steps=1, pause=lambda _: None,
                          clock=lambda: stale_at if stale_at is not None else time.monotonic())
        phases["step_total"] = time.perf_counter_ns() - begin
    return status, phases, numbers


def compare_exact_pixels(size, pixels):
    from PIL import Image
    screen, _ = fixture_screen(size, pixels)
    original = screen.capture()
    with png_level(1):
        fast = screen.capture()
    with Image.open(io.BytesIO(original.png)) as a, Image.open(io.BytesIO(fast.png)) as b:
        a.verify()
        b.verify()
    with Image.open(io.BytesIO(original.png)) as a, Image.open(io.BytesIO(fast.png)) as b:
        if (a.format, a.mode, a.size, a.tobytes()) != (b.format, b.mode, b.size, b.tobytes()):
            raise AssertionError("PNG comparison altered exact pixels")


def stats_ms(values):
    values = sorted(values)
    return [round(values[ceil(q*len(values))-1] / 1_000_000, 4) for q in (.5, .95, 1)]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--samples", type=int, default=24)
    parser.add_argument("--compare-fast-png", action="store_true")
    args = parser.parse_args(argv)
    if sys.platform != "linux":
        parser.error("the existing visual waiter requires Linux")
    if not 20 <= args.samples <= 80:
        parser.error("choose 20–80 samples")
    size = (1280, 721)
    for detailed, delay, filler in ((False, 0., 0), (True, 0., 48000), (True, .075, 48000)):
        pixels = synthetic_pixels(*size, detailed=detailed)
        reply = reply_fixture(filler)
        if args.compare_fast_png:
            compare_exact_pixels(size, pixels)
        for level in ((None, 1) if args.compare_fast_png else (None,)):
            with png_level(level):
                one_round(size, pixels, delay, reply)  # warm-up, not counted
                rows = [one_round(size, pixels, delay, reply) for _ in range(args.samples)]
            if any(r[0] != "limit" or r[2]["requests"] != 1 or r[2]["proposals"] != 1 for r in rows):
                raise AssertionError("unexpected benchmark behavior")
            print(json.dumps(dict(layout="detailed" if detailed else "panels",
                                  delay_ms=delay*1000, png_level=level, samples=args.samples,
                                  envelope_bytes=len(reply), png_bytes=rows[0][2]["png_bytes"],
                                  request_bytes=rows[0][2]["request_bytes"],
                                  p50_p95_worst_ms={k: stats_ms([ph[k] for _, ph, _ in rows])
                                                    for k in rows[0][1]})))
    for case in ("before_capture", "before_request", "after_reply"):
        status, phases, totals = one_round(size, pixels, 0., reply, retire=case)
        print(json.dumps(dict(case=case,status=status,observed_phases=list(phases),**totals)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
