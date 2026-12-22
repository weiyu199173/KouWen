"""Offline A/B: in-process fragments, production parser and read-only review sink."""
from dataclasses import replace
import json
import unittest
from unittest.mock import Mock, patch

from desktop.control import loop
from desktop.control.proposal_stream import (
    MAX_STREAM_BYTES, MAX_STREAM_PARTS, Fragment, ProposalStream, StreamInvalid, StreamRetired,
)
from desktop.control.test_model_admission import http, reply
from desktop.control.model import _assistant_reply


def text(evidence, expected, action="ask"):
    return "  " + json.dumps(dict(action=action, evidence=evidence, expected=expected),
                              ensure_ascii=False) + "\n"


SETTINGS = text("合成设置已选夜间", "请核对是否需要白底")
NOTES = text("示意稿件中有两条备注", "请指定要查看的备注")


def split(stream, parts):
    for i, octets in enumerate(parts):
        yield Fragment(stream.generation, i, octets)
    yield Fragment(stream.generation, len(parts), b"", True)


class ProposalStreamTest(unittest.TestCase):
    def setUp(self):
        self.frame = loop.Frame(b"synthetic frame", 12, 8, 91, 100)
        self.now = 101
        self.enterContext(patch("socket.socket", side_effect=AssertionError("offline test only")))
        self.start = lambda deadline=105: ProposalStream(self.frame, deadline)

    def make(self, deadline=105):
        stream = self.start(deadline)
        self.live = stream.generation
        return stream

    def receive(self, stream, parts):
        return stream.read_final(parts, current=lambda: self.live, clock=lambda: self.now)

    def drive(self, decide, *, stopped=lambda: False, expected_error=None):
        screen = Mock()
        screen.capture.return_value = self.frame
        screen.review_target_is_current.return_value = True
        screen.apply.side_effect = AssertionError("offline review must never use input")
        review = Mock(return_value=False)
        with patch.object(loop, "proposal", wraps=loop.proposal) as parser:
            if expected_error:
                with self.assertRaises(expected_error):
                    loop.run("synthetic", screen, decide, review, stopped,
                             steps=1, clock=lambda: self.now)
                status = None
            else:
                status = loop.run("synthetic", screen, decide, review, stopped,
                                  steps=1, clock=lambda: self.now)
        screen.apply.assert_not_called()
        return status, parser, review

    def deny(self, stream, parts, error=StreamInvalid):
        _, parser, review = self.drive(lambda *args: self.receive(stream, parts), expected_error=error)
        parser.assert_not_called()
        review.assert_not_called()

    def test_unicode_at_every_split_preserves_the_complete_existing_reply(self):
        for raw in (SETTINGS, NOTES):
            data = raw.encode()
            wire = http(json.dumps(reply(choices=[dict(finish_reason="stop", message=dict(
                role="assistant", content=raw))]), ensure_ascii=False).encode())
            with wire:
                canonical, _, _ = _assistant_reply(wire, legacy_local=False)
            self.assertEqual(canonical, raw)
            for i in range(1, len(data)):
                stream = self.make()
                self.assertEqual(self.receive(stream, split(stream, [data[:i], data[i:]])), canonical)
            stream = self.make()
            parts = split(stream, [bytes([b]) for b in data])
            status, parser, review = self.drive(lambda *args: self.receive(stream, parts))
            self.assertEqual(status, "needs_user")
            parser.assert_called_once_with(raw, self.frame)
            review.assert_called_once_with(json.loads(raw))
            with self.assertRaises(StreamInvalid):
                self.receive(stream, split(stream, [data]))

    def test_terminal_is_not_the_end_of_transport_and_malformed_parts_never_reach_review(self):
        data = SETTINGS.encode()
        for fault in ("missing_terminal", "duplicate_terminal", "trailing_content",
                      "reorder", "missing_part", "invalid_utf8", "bad_terminal",
                      "replayed_content", "wrong_generation", "incomplete_utf8"):
            with self.subTest(fault=fault):
                stream = self.make()
                first, second, terminal = split(stream, [data[:9], data[9:]])
                faults = {
                    "missing_terminal": (first, second),
                    "duplicate_terminal": (first, second, terminal, terminal),
                    "trailing_content": (first, second, terminal, replace(first, index=3)),
                    "reorder": (second, first, terminal),
                    "missing_part": (first, terminal),
                    "invalid_utf8": (replace(first, octets=b"\xff"), second, terminal),
                    "bad_terminal": (first, second, replace(terminal, octets=b"0")),
                    "replayed_content": (first, first, second, terminal),
                    "wrong_generation": (first, replace(second, generation=object()), terminal),
                    "incomplete_utf8": (first, replace(second, octets=b"\xe4\xbe"), terminal),
                }
                self.deny(stream, faults[fault])
                with self.assertRaises(StreamInvalid):
                    self.receive(stream, split(stream, [data]))

    def test_existing_proposal_rules_still_control_complete_messages(self):
        for raw in ('{"action":"click","evidence":"x","expected":"y","x":1234,"y":0}', '{"action":"ask"'):
            stream = self.make()
            _, parser, review = self.drive(
                lambda *args: self.receive(stream, split(stream, [raw.encode()])),
                expected_error=ValueError)
            parser.assert_called_once_with(raw, self.frame)
            review.assert_not_called()

    def test_cancel_before_fragment_or_at_eof_never_promotes_a_prefix(self):
        for cancel_on_eof in (False, True):
            with self.subTest(cancel_on_eof=cancel_on_eof):
                stream = self.make()
                stopped = [False]
                first, terminal = split(stream, [SETTINGS.encode()])

                def late():
                    yield first
                    if cancel_on_eof:
                        yield terminal
                    self.live = None
                    stopped[0] = True
                    if not cancel_on_eof:
                        yield terminal

                status, parser, review = self.drive(lambda *args: self.receive(stream, late()),
                                                     stopped=lambda: stopped[0])
                self.assertEqual(status, "stopped")
                parser.assert_not_called()
                review.assert_not_called()

    def test_old_generation_late_fragment_is_not_delivered_and_new_goal_gets_own_review(self):
        old = self.make()
        next_frame = loop.Frame(b"new synthetic frame", 12, 8, 92, 100.5)
        newer = ProposalStream(next_frame, 105)
        first, terminal = split(old, [SETTINGS.encode()])

        def late():
            yield first
            self.live = newer.generation
            yield terminal
            self.fail("retired stream should not keep draining the producer")

        self.deny(old, late(), StreamRetired)
        self.frame = next_frame
        status, parser, review = self.drive(
            lambda *args: self.receive(newer, split(newer, [NOTES.encode()])))
        self.assertEqual(status, "needs_user")
        parser.assert_called_once_with(NOTES, self.frame)
        review.assert_called_once_with(json.loads(NOTES))

    def test_deadline_backwards_clock_and_frame_ttl_are_checked_even_waiting_for_eof(self):
        for later, deadline in ((105, 105), (99, 105), (130, 150)):
            with self.subTest(later=later, deadline=deadline):
                self.now = 101
                stream = self.make(deadline)

                def late():
                    yield from split(stream, [SETTINGS.encode()])
                    self.now = later

                with self.assertRaises(StreamRetired):
                    self.receive(stream, late())
                self.now = 101
                stream = self.make(deadline)
                if later in (99, 130):
                    status, parser, review = self.drive(lambda *args: self.receive(stream, late()))
                    self.assertEqual(status, "stale")
                    parser.assert_not_called()
                    review.assert_not_called()
                else:
                    self.deny(stream, late(), StreamRetired)

    def test_bounded_bytes_and_fragment_count_and_no_transport_error_leak(self):
        for chunks in ([b"a" * (MAX_STREAM_BYTES + 1)], [b"a"] * MAX_STREAM_PARTS):
            stream = self.make()
            self.deny(stream, split(stream, chunks))
        stream = self.make()

        def bad():
            yield Fragment(stream.generation, 0, b"first")
            raise IOError("raw reply must not escape")

        with self.assertRaises(StreamInvalid) as cm:
            self.receive(stream, bad())
        self.assertTrue(cm.exception.__suppress_context__)
        self.assertNotIn("raw reply", str(cm.exception))

    def test_first_fragment_and_terminal_are_not_review_ready(self):
        stream = self.make()
        receipt = []
        data = NOTES.encode()
        parts = list(split(stream, [data[:7], data[7:]]))

        def produce():
            self.now = 101.005
            yield parts[0]
            receipt.append(self.now)
            self.now = 101.017
            yield parts[1]
            self.now = 101.030
            yield parts[2]
            receipt.append(self.now)
            self.now = 101.040

        status, _, review = self.drive(lambda *args: self.receive(stream, produce()))
        self.assertEqual(status, "needs_user")
        self.assertEqual([round((x - 101) * 1000) for x in [*receipt, self.now]], [5, 30, 40])
        review.assert_called_once_with(json.loads(NOTES))


if __name__ == "__main__":
    unittest.main()
