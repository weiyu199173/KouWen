"""QA-only A/B: offset is not evidence that the earlier submission is resolved."""
from dataclasses import dataclass
from io import BytesIO
import json
import unittest

from desktop.control.loop import Frame, run
from desktop.control.test_outcome_evidence import Image, ImageDraw, image_bytes


RESOLVED = (27, 162, 97)
UNRESOLVED = (177, 121, 36)


@dataclass(frozen=True)
class Layout:
    name: str
    size: tuple[int, int]
    first: tuple[int, int, int, int]
    next: tuple[int, int, int, int]
    receipt: tuple[int, int]
    pulse: tuple[int, int]
    base: tuple[int, int, int]

    def paint(self, *, ambient=False, verified=False):
        canvas = Image.new("RGB", self.size, self.base)
        pen = ImageDraw.Draw(canvas)
        pen.text((8, 8), self.name, fill="white")
        for bounds, text in ((self.first, "Grid" if self.name == "View settings" else "Add marker"),
                             (self.next, "Snap" if self.name == "View settings" else "Add divider")):
            pen.rounded_rectangle(bounds, radius=4, fill=(237, 241, 246))
            pen.text((bounds[0] + 7, bounds[1] + 4), text, fill="black")
        x, y = self.receipt
        pen.rectangle((x-3, y-3, x+3, y+3), fill=RESOLVED if verified else UNRESOLVED)
        x, y = self.pulse
        pen.ellipse((x-4, y-4, x+4, y+4), fill="deepskyblue" if ambient else "gray")
        return image_bytes(canvas)

    def expected_effect_visible(self, png):
        # Independent synthetic witness, limited to the designated visible
        # result. It does not know how often apply ran or when the app changed.
        with Image.open(BytesIO(png)) as image:
            return image.getpixel(self.receipt) == RESOLVED

    @staticmethod
    def center(rect):
        return (rect[0] + rect[2])//2, (rect[1] + rect[3])//2

    def destination(self, coord):
        # Fixture's ground truth is only used to score mock submissions.
        for label, rect in (("original", self.first), ("different", self.next)):
            if rect[0] <= coord[0] <= rect[2] and rect[1] <= coord[1] <= rect[3]:
                return label
        raise AssertionError("test point missed a fictional control")


LAYOUTS = (
    Layout("View settings", (210, 115), (20, 36, 80, 61), (110, 36, 170, 61),
           (62, 82), (194, 99), (41, 63, 88)),
    Layout("Archive notebook", (320, 183), (169, 87, 285, 111), (169, 121, 285, 145),
           (26, 143), (291, 31), (68, 45, 67)),
)


class ScreenFixture:
    def __init__(self, layout, *, ambient, visible_receipt, hidden_delivery):
        self.layout = layout
        self.first_png = layout.paint()
        self.new_png = layout.paint(ambient=ambient, verified=visible_receipt)
        self.captures = []
        self.submissions = []
        # Independent ground truth: delivery can occur without a visible receipt.
        # This fact is never passed to decide or to the local verification observer.
        self.hidden_delivery = hidden_delivery
        self.application_deliveries = 0

    def capture(self):
        self.frame = Frame(self.new_png if self.submissions else self.first_png,
                           *self.layout.size, 111, 10 + len(self.captures))
        self.captures.append(self.frame)
        return self.frame

    def review_target_is_current(self, frame):
        return frame is self.frame

    def apply(self, frame, proposal, stopped):
        assert frame is self.frame and not stopped()
        self.submissions.append((proposal["x"], proposal["y"]))
        self.application_deliveries += int(self.hidden_delivery)
        return True  # Local dispatch was recorded, not an application receipt.


class FixedProposal:
    """Frozen proposals, not a model. No receipt scope, judge or random outcomes."""
    def __init__(self, points):
        self.points = iter(points)
        self.calls = []

    def __call__(self, goal, frame, history):
        self.calls.append((goal, frame, history))
        x, y = next(self.points)
        return json.dumps({"action": "click", "x": x, "y": y,
                           "evidence": "fixture control", "expected": "inspect the requested visible effect"})


@unittest.skipIf(Image is None, "Pillow is required for synthetic pixel evidence")
class OffsetReadback(unittest.TestCase):
    def trial(self, layout, path, relation, *, ambient=True, visible_receipt=False, delivered=False, approve_next=True):
        first = layout.center(layout.first)
        second = {"exact": first, "offset": (first[0]+2, first[1]+1),
                  "different": layout.center(layout.next)}[relation]
        trace = FixedProposal([first, second])
        screen = ScreenFixture(layout, ambient=ambient, visible_receipt=visible_receipt, hidden_delivery=delivered)
        prompts = []

        def confirm(_):
            if not screen.submissions:
                prompts.append("approve_first")
                return True
            if path == "verify":
                # Reference behavior ONLY: a local visual reviewer checks the
                # earlier effect before any request to allow another action.
                # The result is not supplied to the proposal double.
                prompts.append("verify_first_locally")
                if not layout.expected_effect_visible(screen.frame.png):
                    return False
            prompts.append("approve_second")
            return approve_next

        status = run("fictional visible task", screen, trace, confirm, lambda: False, steps=2,
                     clock=lambda: 9 + len(screen.captures), pause=lambda _: None)
        self.assertNotEqual(status, "user_verified")
        self.assertEqual(trace.calls[0][2], ())
        if len(trace.calls) == 2:
            [prior] = trace.calls[1][2]
            self.assertIs(prior["pixelsChanged"], True)
            self.assertIs(prior["verified"], False)
        destinations = [layout.destination(point) for point in screen.submissions]
        return status, destinations, prompts, trace, screen

    def test_ordinary_guard_stops_exact_duplicate_but_not_offset_to_same_control(self):
        for layout in LAYOUTS:
            for relation, submissions in (("exact", ["original"]), ("offset", ["original", "original"])):
                with self.subTest(surface=layout.name, next=relation):
                    status, got, prompts, trace, screen = self.trial(layout, "baseline", relation, delivered=True)
                    self.assertEqual((status, got, prompts), ("unverified", submissions, ["approve_first", "approve_second"]))
                    before, after = [c[1] for c in trace.calls]
                    self.assertNotEqual(before.png, after.png)
                    self.assertFalse(layout.expected_effect_visible(after.png))
                    self.assertEqual(screen.application_deliveries, len(submissions))
                    if relation == "offset":
                        self.assertNotEqual(*screen.submissions)

    def test_reference_checks_locally_and_keeps_identical_frames_unknown_in_both_delivery_worlds(self):
        for layout in LAYOUTS:
            with self.subTest(surface=layout.name):
                worlds = []
                for delivered in (False, True):
                    status, got, prompts, trace, screen = self.trial(layout, "verify", "offset", delivered=delivered)
                    self.assertEqual((status, got, prompts), ("stopped", ["original"], ["approve_first", "verify_first_locally"]))
                    worlds.append(([c[1].png for c in trace.calls], screen.application_deliveries))
                self.assertEqual(worlds[0][0], worlds[1][0])
                self.assertEqual((worlds[0][1], worlds[1][1]), (0, 1))
                self.assertEqual(self.trial(layout, "baseline", "offset", ambient=False)[1], ["original"])

    def test_reference_can_delay_a_legitimate_next_step_but_does_not_infer_new_approval(self):
        for layout in LAYOUTS:
            with self.subTest(surface=layout.name):
                self.assertEqual(self.trial(layout, "baseline", "different")[1], ["original", "different"])
                self.assertEqual(self.trial(layout, "verify", "different")[1], ["original"])
                for approved in (False, True):
                    got = self.trial(layout, "verify", "different", visible_receipt=True, delivered=True,
                                     approve_next=approved)
                    self.assertEqual(got[1], ["original", "different"] if approved else ["original"])
                    self.assertEqual(got[2], ["approve_first", "verify_first_locally", "approve_second"])
