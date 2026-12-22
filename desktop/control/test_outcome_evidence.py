"""Offline protocol evidence, not a vision benchmark or a real input device.

Two generated, local-only surfaces, a deliberately scripted decision double and a
separate pixel reviewer. No application, provider, OS input or screen capture.
"""
from collections import deque
from io import BytesIO
import json
from random import Random
import unittest

try:
    from PIL import Image, ImageDraw
except ImportError:
    Image = ImageDraw = None

from desktop.control.loop import Frame, run


INK = (35, 38, 41)
PAPER = (255, 255, 255)
SIZE = (224, 112)


def image_bytes(image):
    data = BytesIO()
    image.save(data, format="PNG")
    return data.getvalue()


class Scene:
    def review_target_is_current(self, frame):
        return True

    """Synthetic capture and receipt source. Only this object knows fault timing."""
    def __init__(self, kind, seed, updates, receipt=True):
        rng = Random(seed)
        self.kind = kind
        self.x, self.y = rng.randrange(12, 108), rng.randrange(28, 64)
        self.draft = f"Note {rng.randrange(100, 999)}"
        self.updates = deque(updates)
        self.receipt = receipt
        self.submitted = []
        self.seen = []
        self.phase = "before"

    def draw(self):
        pg = Image.new("RGB", SIZE, (232, 235, 240))
        pen = ImageDraw.Draw(pg)
        pen.text((7, 5), "View settings" if self.kind == "toggle" else "Scratchpad", fill=INK)
        x, y = self.x, self.y
        pen.rectangle((x, y, x + 106, y + 19), fill=PAPER)
        if self.kind == "toggle":
            pen.rectangle((x + 3, y + 3, x + 15, y + 15), outline=INK)
            if self.phase == "result":
                pen.line([(x + 5, y + 9), (x + 8, y + 12), (x + 13, y + 5)], fill=INK, width=2)
            pen.text((x + 20, y + 2), "Grid", fill=INK)
        else:
            pen.text((x + 3, y + 2), self.draft + ("" if self.phase == "result" else "!"), fill=INK)
        if self.phase in {"loading", "occluded"}:
            pen.rectangle((x, y, x + 106, y + 19), fill=(135, 140, 148))
            pen.text((x + 4, y + 2), "Loading..." if self.phase == "loading" else "Overlay", fill=INK)
        # An unrelated, independently visible footer can change in every post-frame.
        if self.phase != "before":
            pen.ellipse((203, 95, 209, 101), fill=(60, 154, 235))
        return image_bytes(pg)

    def monotonic(self):
        return 10 + len(self.seen)

    def capture(self):
        if self.submitted and self.updates:
            self.phase = self.updates.popleft()
        frame = Frame(self.draw(), *SIZE, 101, self.monotonic() + 1)
        self.seen.append(frame)
        return frame

    def apply(self, frame, choice, stopped):
        self.submitted.append((choice["action"], choice["key"]))
        return self.receipt


class Reviewer:
    """Independent test oracle. Receives pixels, not scene phase or submission receipt."""
    def __init__(self, kind, x, y, draft):
        self.kind, self.x, self.y = kind, x, y
        # Pixel reference for the requested *visible text*, not a separately
        # exposed database value. Use only the interior of the text field.
        self.wanted = Image.new("RGB", (102, 16), PAPER)
        ImageDraw.Draw(self.wanted).text((0, 0), draft, fill=INK)

    def met(self, png):
        with Image.open(BytesIO(png)) as img:
            x, y = self.x, self.y
            if self.kind == "toggle":
                interior = img.crop((x + 4, y + 4, x + 15, y + 15))
                # Ignore border and glyph endpoints (vary with rasterizer versions).
                return (img.getpixel((x + 1, y + 1)) == PAPER
                        and sum(count for count, color in interior.getcolors() if color == INK) >= 8)
            actual = img.crop((x + 3, y + 2, x + 105, y + 18))
            return actual.tobytes() == self.wanted.tobytes()


class Trace:
    """Frozen protocol double. No reference to the scene, reviewer or expected result."""
    def __init__(self, key, tail):
        self.key = key
        self.steps = iter(("key", *tail))
        self.history = []

    def __call__(self, goal, frame, history):
        assert frame.png.startswith(b"\x89PNG\r\n\x1a\n")
        self.history.append(history)
        kind = next(self.steps)
        choice = {"action": kind, "evidence": "scripted protocol test",
                  "expected": "inspect the next observation"}
        if kind == "key":
            choice["key"] = self.key
        return json.dumps(choice)


@unittest.skipIf(Image is None, "Pillow required for synthetic pixel evidence")
class OutcomeEvidence(unittest.TestCase):
    def trials(self, phases, tail, expected, checks, *, receipt=True):
        results = []
        for kind, key, goal in (("toggle", "space", "Turn on the grid"),
                                 ("draft", "BackSpace", "Remove the trailing exclamation mark")):
            for seed in (17, 31):
                with self.subTest(kind=kind, seed=seed, phases=phases):
                    scene = Scene(kind, seed, phases, receipt=receipt)
                    reviewer = Reviewer(kind, scene.x, scene.y, scene.draft)
                    trace = Trace(key, tail)
                    verdicts = []

                    def confirm(choice):
                        if choice["action"] == "done":
                            verdicts.append(reviewer.met(scene.seen[-1].png))
                            return verdicts[-1]
                        return True

                    status = run(goal, scene, trace, confirm, lambda: False,
                                 steps=5, clock=scene.monotonic, pause=lambda _: None)
                    self.assertEqual(status, expected)
                    self.assertEqual(verdicts, checks)
                    self.assertEqual(scene.submitted, [("key", key)])
                    self.assertFalse(reviewer.met(scene.seen[0].png))
                    self.assertFalse(trace.history[0])
                    for history in trace.history[1:]:
                        self.assertEqual(len(history), 1)
                        self.assertIs(history[0]["pixelsChanged"], True)
                        self.assertIs(history[0]["verified"], False)
                    results.append((scene, trace))
        return results

    def test_same_trace_different_pixel_outcomes(self):
        # Same optimistic "done": one visible result, three different reasons to refuse.
        for stage in ("result", "ambient", "occluded", "loading"):
            success = stage == "result"
            for scene, trace in self.trials([stage], ["done"],
                                            "user_verified" if success else "stopped", [success]):
                self.assertNotEqual(scene.seen[0].png, scene.seen[1].png)
                self.assertEqual(len(trace.history), 2)

    def test_no_change_cannot_replay(self):
        for scene, trace in self.trials(["before"], ["key"], "unverified", []):
            self.assertEqual(scene.seen[0].png, scene.seen[1].png)
            self.assertEqual(len(trace.history), 1)

    def test_unrelated_change_cannot_authorize_same_key_twice(self):
        for scene, trace in self.trials(["ambient"], ["key"], "unverified", []):
            self.assertNotEqual(scene.seen[0].png, scene.seen[1].png)
            self.assertEqual(len(trace.history), 2)

    def test_loading_can_resolve_without_another_input(self):
        for scene, trace in self.trials(["loading", "result"], ["wait", "done"],
                                        "user_verified", [True]):
            self.assertNotEqual(scene.seen[1].png, scene.seen[2].png)
            self.assertEqual(len(trace.history), 3)

    def test_result_lost_after_reviewer_check(self):
        for scene, trace in self.trials(["result", "occluded"], ["done"], "stale", [True]):
            self.assertNotEqual(scene.seen[-1].png, scene.seen[-2].png)

    def test_unknown_receipt_never_replays_or_certifies(self):
        # Independent test observer samples once *after* run, not product recovery.
        for phase in ("before", "result"):
            for scene, trace in self.trials([phase], ["key"], "stale", [], receipt=False):
                self.assertEqual(len(scene.seen), 1)
                self.assertEqual(len(trace.history), 1)
                observer = Reviewer(scene.kind, scene.x, scene.y, scene.draft)
                self.assertEqual(observer.met(scene.capture().png), phase == "result")
