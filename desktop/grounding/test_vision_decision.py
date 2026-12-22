import unittest
from base64 import b64decode
from dataclasses import replace
from json import loads
from struct import pack
from threading import RLock
from unittest.mock import patch
from zlib import compress, crc32

from desktop.grounding import vision_decision as codec
from desktop.grounding.vision_decision import (
    MAX_EDGE, MAX_PNG, MAX_REPLY, PNG, Decision, DecisionGate, Stamp, SyntheticFixture, decode, user_message,
)


def chunk(kind, data):
    return pack(">I", len(data)) + kind + data + pack(">I", crc32(kind + data))


def sample(rgb=b"\xe1\xce\x9b", *, scan=None, metadata=b"", wh=(1,1)):
    return b"".join((PNG, chunk(b"IHDR",pack(">IIBBBBB",*wh,8,2,0,0,0)), metadata,
                     chunk(b"IDAT",compress(b"\x00"+rgb if scan is None else scan)),
                     chunk(b"IEND",b"")))


A = b'{"kind":"candidate","candidate":"A-017","reason":"visible"}'
B = b'{"kind":"candidate","candidate":"B-025","reason":"visible"}'
IDS = ("A-017","B-025")


class CodecTests(unittest.TestCase):
    def test_wire_contains_only_one_user_frame_and_original_text(self):
        pixels = sample()
        wire = loads(user_message(pixels, "选这条　\n"))
        self.assertEqual(set(wire), {"role","content"})
        self.assertEqual(wire["role"], "user")
        self.assertEqual(wire["content"][0], {"type":"text","text":"选这条　\n"})
        self.assertEqual(len(wire["content"]),2)
        img=wire["content"][1]
        self.assertEqual((img["type"],list(img["image_url"])),("image_url",["url"]))
        prefix, data = img["image_url"]["url"].split(",",1)
        self.assertEqual((prefix,b64decode(data)), ("data:image/png;base64",pixels))

    def test_bad_frames_reject_before_transport(self):
        ok=sample()
        variants=(bytearray(ok), b"RIFF\x00\x00\x00\x00WEBP", ok+ok, ok[:-1], ok+b" ",
                  ok[:-1]+bytes([ok[-1]^1]), sample(metadata=chunk(b"tEXt",b"hidden")),
                  sample(scan=b"\x00"*100_000), sample(scan=b"\x05abc"),
                  sample(wh=(MAX_EDGE+1,1)), ok+b"\0"*MAX_PNG)
        for i, frame in enumerate(variants):
            with self.subTest(i=i), self.assertRaises(ValueError):
                user_message(frame,"选这条")
        for text in (" ", "选"*400, "A\rB", {"role":"assistant"}):
            with self.subTest(text_type=type(text)), self.assertRaises(ValueError):
                user_message(ok,text)

    def test_results_strict_exact_and_allowlisted(self):
        self.assertEqual(decode(A,IDS),Decision("A-017","visible"))
        self.assertEqual(decode(b'{"kind":"wait","candidate":null,"reason":"ambiguous"}',IDS),
                         Decision(None,"ambiguous"))
        invalid=(A.replace(b"A-017",b"C-031"), A.replace(b"visible",b"click"),
                 A[:-1]+b',"execute":true}', A[:-1]+b',"candidate":"B-025"}',
                 A+A, b'{"kind":"wait","candidate":"A-017","reason":"ambiguous"}',
                 b'{"kind":"wait","candidate":null,"reason":"unknown"}',
                 b"\xff", A+b" "*MAX_REPLY, A.replace(b"A-017",b"<script>"))
        for i, response in enumerate(invalid):
            with self.subTest(i=i), self.assertRaises(ValueError):
                decode(response,IDS)
        with self.assertRaises(ValueError):
            decode(A,("A-017","A-017"))


class GateTests(unittest.TestCase):
    def setUp(self):
        self.now = 0.
        self.permissions, self.fixtures = {}, {}
        self.select("fixture-A", 1)
        self.gate = DecisionGate(RLock(), lambda: self.stamp, synthetic_lookup=self.lookup,
                                 enabled=True, clock=lambda: self.now)

    def select(self, label, turn):
        stamp = self.stamp = Stamp(label, 1, turn)
        self.fixtures[stamp] = SyntheticFixture(stamp, sample(), "选这条", IDS)
        self.permissions[stamp] = True

    def lookup(self, stamp):
        return self.fixtures[stamp], lambda: self.permissions[stamp]

    def admit(self):
        return self.gate.admit(self.gate.authorize(self.stamp))

    def test_default_off_and_no_native_fallback(self):
        def unexpected(*_):
            raise AssertionError("must not run")
        self.assertIsNone(DecisionGate(RLock(), unexpected, synthetic_lookup=unexpected).authorize(self.stamp))
        invalid = DecisionGate(RLock(), lambda: self.stamp, enabled=True,
                               synthetic_lookup=lambda _: (sample(), lambda: True))
        self.assertIsNone(invalid.authorize(self.stamp))
        self.permissions[self.stamp] = False
        self.assertIsNone(self.gate.authorize(self.stamp))

    def test_only_issued_capability_and_same_transport_can_publish(self):
        cap = self.gate.authorize(self.stamp)
        self.assertIsNone(self.gate.admit(replace(cap)))
        ticket = self.gate.admit(cap)
        self.assertIsNone(self.gate.take_message(replace(ticket)))
        self.assertIsNone(self.gate.settle(ticket, self.stamp, A))
        self.assertIsNotNone(self.gate.take_message(ticket))
        self.assertIsNone(self.gate.take_message(ticket))
        self.assertIsNone(self.gate.settle(ticket, Stamp("fixture-B", 1, 2), A))
        self.assertIsNone(self.gate.settle(replace(ticket), self.stamp, A))
        self.assertIs(self.gate.settle(ticket, self.stamp, A), True)
        self.assertEqual(self.gate.view(), Decision("A-017","visible"))
        self.assertIsNone(self.gate.authorize(self.stamp))

    def test_auth_loss_without_stamp_change_before_take_does_not_release_body(self):
        stamp = self.stamp
        ticket = self.admit()
        self.permissions[stamp] = False
        self.assertEqual(self.stamp, stamp)
        self.assertIsNone(self.gate.take_message(ticket))
        self.assertIsNone(self.gate._body)
        self.assertIsNone(self.gate._active)
        self.permissions[stamp] = True
        self.assertIsNone(self.gate.take_message(ticket))
        self.assertIsNone(self.admit())

    def test_auth_loss_without_stamp_change_after_take_drops_reply(self):
        stamp = self.stamp
        ticket = self.admit()
        self.assertIsNotNone(self.gate.take_message(ticket))
        self.assertIsNone(self.gate._body)
        self.assertFalse(hasattr(ticket,"message") or hasattr(ticket,"_message"))
        self.permissions[stamp] = False
        self.assertEqual(self.stamp, stamp)
        self.assertIsNone(self.gate.settle(ticket, stamp, A))
        self.assertIsNone(self.gate.view())
        self.permissions[stamp] = True
        self.assertIsNone(self.gate.view())

    def test_observed_loss_after_take_cannot_revive_on_faulty_permit(self):
        ticket = self.admit()
        self.assertIsNotNone(self.gate.take_message(ticket))
        self.permissions[self.stamp] = False
        self.assertIsNone(self.gate.view())
        self.permissions[self.stamp] = True
        self.assertIsNone(self.gate.settle(ticket, self.stamp, A))
        self.assertIsNone(self.gate.view())

    def test_view_rechecks_same_stamp_after_success(self):
        ticket = self.admit()
        self.assertIsNotNone(self.gate.take_message(ticket))
        self.assertTrue(self.gate.settle(ticket, self.stamp, A))
        self.assertEqual(self.gate.view(), Decision("A-017","visible"))
        self.permissions[self.stamp] = False
        self.assertIsNone(self.gate.view())
        self.permissions[self.stamp] = True
        self.assertIsNone(self.gate.view())

    def test_permission_loss_during_encode_prevents_admission(self):
        grant = self.gate.authorize(self.stamp)
        def load_then_revoke(*args):
            value = user_message(*args)
            self.permissions[self.stamp] = False
            return value
        with patch.object(codec, "user_message", side_effect=load_then_revoke):
            self.assertIsNone(self.gate.admit(grant))
        self.assertIsNone(self.gate._body)
        self.assertIsNone(self.gate._draft)

    def test_withdraw_before_take_and_after_take_separate(self):
        grant = self.gate.authorize(self.stamp)
        a = self.gate.admit(grant)
        self.assertTrue(self.gate.withdraw(grant))
        self.assertIsNone(self.gate.take_message(a))
        self.select("fixture-B", 2)
        b = self.admit()
        self.assertIsNotNone(self.gate.take_message(b))
        self.assertTrue(self.gate.withdraw(b))
        self.select("fixture-C", 3)
        self.assertIsNone(self.admit())
        self.assertIsNone(self.gate.settle(b,b.stamp,B))
        self.assertIsNotNone(self.admit())

    def test_expired_malformed_and_changed_evidence(self):
        a = self.admit()
        self.assertIsNotNone(self.gate.take_message(a))
        self.now = 10.
        self.assertIsNone(self.gate.settle(a,a.stamp,A))
        self.select("fixture-B",2)
        b = self.admit()
        self.assertIsNotNone(self.gate.take_message(b))
        self.select("fixture-A",3)
        self.assertIsNone(self.gate.settle(b,b.stamp,B))
        c = self.admit()
        self.assertIsNotNone(self.gate.take_message(c))
        self.assertIsNone(self.gate.settle(c,c.stamp,b"{"))
        self.assertIsNone(self.gate.view())
