"""Offline only: original review identity and geometry independent of any model."""
from dataclasses import replace
from importlib.util import find_spec
import io
import json
import unittest
from unittest.mock import Mock

from desktop.control.loop import Frame, run
from desktop.qa.frame_payload_ab import make_view, max_axis_error, score_proposal


def synthetic(w, h, target=None):
    from PIL import Image

    with Image.new("RGB", (w, h), (15, 30, 45)) as im, io.BytesIO() as buf:
        if target is not None:
            im.putpixel(target, (250, 40, 10))
        im.save(buf, format="PNG")
        return Frame(buf.getvalue(), w, h, 21, 50)


def click(x, y):
    return json.dumps(dict(action="click", x=x, y=y, evidence="visible", expected="change"))


@unittest.skipUnless(find_spec("PIL"), "optional Pillow")
class FramePayloadTests(unittest.TestCase):
    def setUp(self):
        self.now = 51
        self.cancelled = False
        self.clock = lambda: self.now
        self.stopped = lambda: self.cancelled

    def view(self, source, limit=32):
        return make_view(source, limit, stopped=self.stopped, clock=self.clock)

    def score(self, raw, view, *, frame=None, current=None):
        return score_proposal(raw, view, current_view=current if current is not None else view,
                              current_frame=frame if frame is not None else view.source,
                              stopped=self.stopped, clock=self.clock)

    def test_landscape_portrait_odd_edge_and_no_upscale(self):
        from PIL import Image

        for size, expected in (((101, 67), (32, 21)), ((67, 101), (21, 32)),
                               ((119, 11), (32, 3)), ((33, 1), (32, 1)),
                               ((17, 19), (17, 19))):
            with self.subTest(source=size):
                frame = synthetic(*size)
                view = self.view(frame)
                self.assertIs(view.source, frame)
                self.assertEqual((view.width, view.height), expected)
                with Image.open(io.BytesIO(view.png)) as png:
                    self.assertEqual(png.size, expected)
                    png.verify()
                if size == expected:
                    self.assertIs(view.png, frame.png)
                for x, y in ((0, 0), (view.width - 1, 0),
                             (0, view.height - 1), (view.width - 1, view.height - 1)):
                    result = self.score(click(x, y), view)
                    # Independent continuous pixel-center calculation.
                    self.assertEqual((result["x"], result["y"]),
                                     (int((x + .5) * size[0] / expected[0]),
                                      int((y + .5) * size[1] / expected[1])))
                    self.assertTrue(0 <= result["x"] < size[0] and 0 <= result["y"] < size[1])

    def test_mapping_rejects_outside_both_lower_and_upper_edges(self):
        view = self.view(synthetic(101, 67))
        for point in ((-1, 0), (0, -1), (view.width, 0), (0, view.height), (True, 0), (1.0, 0)):
            with self.subTest(point=point), self.assertRaisesRegex(ValueError, "invalid coordinate"):
                self.score(click(*point), view)
        for name in ("scroll_up", "scroll_down"):
            raw = click(view.width - 1, view.height - 1).replace('"click"', json.dumps(name))
            mapped = self.score(raw, view)
            self.assertEqual((mapped["action"], mapped["x"], mapped["y"]), (name, 99, 65))
        no_coordinates = dict(action="ask", evidence="uncertain", expected="clarify")
        self.assertEqual(self.score(json.dumps(no_coordinates), view), no_coordinates)

    def test_mismatched_png_geometry_fails_without_a_view(self):
        from PIL import UnidentifiedImageError

        frame = synthetic(31, 17)
        with self.assertRaisesRegex(ValueError, "mismatched RGB PNG"):
            self.view(replace(frame, width=17, height=31))
        with self.assertRaisesRegex(ValueError, "invalid PNG bounds"):
            self.view(replace(frame, width=20000))
        with self.assertRaises(UnidentifiedImageError):
            self.view(replace(frame, png=b"not a PNG"))

    def test_same_pixels_and_size_do_not_identify_request_or_capture(self):
        frame = synthetic(31, 17)
        first, next_view = self.view(frame), self.view(frame)
        same_bytes_new_frame = replace(frame)
        self.assertEqual(first.png, next_view.png)
        self.assertEqual(frame, same_bytes_new_frame)
        with self.assertRaisesRegex(ValueError, "stale image binding"):
            self.score(click(0, 0), first, current=next_view)
        with self.assertRaisesRegex(ValueError, "stale image binding"):
            self.score(click(0, 0), first, frame=same_bytes_new_frame)

    def test_expired_future_and_cancelled_frames_have_no_mapping(self):
        frame = synthetic(31, 17)
        view = self.view(frame)
        for now, cancelled in ((80, False), (49.99, False), (51, True)):
            with self.subTest(now=now, cancelled=cancelled):
                self.now, self.cancelled = now, cancelled
                with self.assertRaisesRegex(ValueError, "retired original frame"):
                    self.view(frame)
                with self.assertRaisesRegex(ValueError, "retired original frame"):
                    self.score(click(0, 0), view)

    def test_expiry_during_encoding_or_reply_parse_is_not_admitted(self):
        frame = synthetic(101, 67)
        view = self.view(frame)
        with self.assertRaisesRegex(ValueError, "retired original frame"):
            make_view(frame, 32, stopped=self.stopped, clock=Mock(side_effect=[51, 80]))
        with self.assertRaisesRegex(ValueError, "retired original frame"):
            score_proposal(click(0, 0), view, current_view=view, current_frame=frame,
                           stopped=Mock(side_effect=[False, True]), clock=self.clock)

    def test_existing_loop_keeps_original_frame_and_stale_reply_never_reviews(self):
        frame = synthetic(101, 67)
        screen = Mock()
        screen.capture.return_value = frame
        screen.review_target_is_current.return_value = True
        # No dispatch (including accidental dispatch) is allowed by this test.
        screen.apply.side_effect = AssertionError("unexpected input")
        confirm = Mock(return_value=False)

        def decide(_goal, observed, _history):
            self.assertIs(observed, frame)
            view = self.view(observed)
            return json.dumps(self.score(click(31, 20), view))

        def late_decide(_goal, observed, _history):
            view = self.view(observed)
            self.now = 80
            return json.dumps(self.score(click(31, 20), view))

        def control(decision):
            return run("fictional view", screen, decision, confirm, self.stopped,
                       clock=self.clock, pause=lambda _: None, steps=1)

        self.assertEqual(control(decide), "stopped")
        self.assertIs(screen.review_target_is_current.call_args.args[0], frame)
        self.assertEqual((confirm.call_args.args[0]["x"], confirm.call_args.args[0]["y"]), (99, 65))
        for mocked in (screen.review_target_is_current, confirm):
            mocked.reset_mock()
        self.assertEqual(control(late_decide), "stale")
        screen.review_target_is_current.assert_not_called()
        confirm.assert_not_called()
        screen.apply.assert_not_called()

    def test_two_different_precise_targets_can_be_identical_in_a_smaller_view(self):
        a, b = synthetic(9, 9, (0, 0)), synthetic(9, 9, (2, 2))
        self.assertNotEqual(a.png, b.png)
        self.assertEqual(self.view(a, 3).png, self.view(b, 3).png)
        self.assertEqual(max_axis_error(9, 3), 1)
        self.assertEqual(max_axis_error(17, 17), 0)


if __name__ == "__main__":
    unittest.main()
