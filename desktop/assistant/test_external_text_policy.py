"""Pure policy tests. No provider, TLS session, service credentials or UI."""
from dataclasses import FrozenInstanceError, replace
import unittest

from .external_text_policy import (
    AcceptedMockText, AcceptedText, MockTextPreview, PublicTextProvider, SessionTextConsent, TextMode, TurnRef,
)

PROVIDER = "openai_text"
SESSION = "0123456789abcdef"*2


class SessionTextPolicyTests(unittest.TestCase):
    def setUp(self):
        self.state = SessionTextConsent(SESSION)

    def configure(self):
        self.state.configure(TextMode.EXTERNAL_TEXT,PROVIDER)

    def test_only_documented_fixed_destination(self):
        self.assertEqual(list(PublicTextProvider),[PublicTextProvider.OPENAI_TEXT])
        endpoint = PublicTextProvider.OPENAI_TEXT
        self.assertEqual(endpoint.provider_id,PROVIDER)
        self.assertEqual(endpoint.origin,"https://api.openai.com")
        self.assertEqual(endpoint.path,"/v1/chat/completions")
        with self.assertRaises(AttributeError):
            endpoint.origin = "https://custom.invalid"
        for supplied in ("https://api.openai.com", "https://custom.invalid/v1/chat/completions",
                         "http://127.0.0.1", "https://localhost", "openai_text "):
            with self.subTest(supplied=supplied), self.assertRaises(ValueError):
                self.state.configure(TextMode.EXTERNAL_TEXT,supplied)
            self.assertIs(self.state.mode,TextMode.OFF)

    def test_off_local_and_mock_are_not_real_consent(self):
        self.assertIs(self.state.mode,TextMode.OFF)
        self.assertIsNone(self.state.prepare("不能外发"))
        for mode in (TextMode.LOCAL,TextMode.MOCK,TextMode.OFF):
            self.state.configure(mode)
            self.assertIsNone(self.state.prepare("不能外发"))
            self.assertIsNone(self.state.accept(TurnRef(SESSION,self.state.generation,1)))
            self.assertIsNone(self.state.pending)
        with self.assertRaises(ValueError):
            self.state.configure(TextMode.MOCK,PROVIDER)
        self.assertIs(self.state.mode,TextMode.OFF)

    def test_frozen_exact_text_and_ack_once(self):
        self.configure()
        draft = self.state.prepare("  合成文字\n第二行\t")
        with self.assertRaises(FrozenInstanceError):
            draft.text = "被更换的文字"
        self.assertIsNone(self.state.prepare("不得覆盖等待确认的文字"))
        self.assertFalse(self.state.current(draft.ref))
        result = self.state.accept(draft.ref)
        self.assertEqual(result,AcceptedText(draft.ref,draft.provider,"  合成文字\n第二行\t"))
        self.assertNotIn("合成文字",repr(draft)+repr(result))
        self.assertTrue(self.state.current(draft.ref))
        self.assertIsNone(self.state.pending)
        self.assertIsNone(self.state.accept(draft.ref))
        self.assertFalse(self.state.decline(draft.ref))

    def test_same_provider_reconfigured_still_invalidates_pending_and_accepted(self):
        self.configure()
        initial = self.state.prepare("过期预览")
        gen = self.state.generation
        self.configure()
        self.assertGreater(self.state.generation,gen)
        self.assertIsNone(self.state.pending)
        self.assertIsNone(self.state.accept(initial.ref))
        second = self.state.prepare("新预览")
        self.assertIsNotNone(self.state.accept(second.ref))
        self.configure()
        self.assertFalse(self.state.current(second.ref))

    def test_invalid_configuration_fails_closed(self):
        self.configure()
        stale = self.state.prepare("不能沿用之前的配置")
        with self.assertRaises(ValueError):
            self.state.configure(TextMode.EXTERNAL_TEXT,"https://api.openai.com:444")
        self.assertIs(self.state.mode,TextMode.OFF)
        self.assertIsNone(self.state.pending)
        self.assertIsNone(self.state.accept(stale.ref))
        self.assertFalse(self.state.current(stale.ref))

    def test_cross_session_stale_serial_and_boolean_fields_do_not_match(self):
        self.configure()
        first=self.state.prepare("本次")
        other=SessionTextConsent("f"*32)
        other.configure(TextMode.EXTERNAL_TEXT,PROVIDER)
        other.prepare("另一会话")
        self.assertIsNone(other.accept(first.ref))
        self.assertIsNone(self.state.accept(replace(first.ref,generation=True,serial=True)))
        self.assertIsNone(self.state.accept(replace(first.ref,serial=2)))
        self.assertTrue(self.state.decline(first.ref))
        self.assertIsNone(self.state.accept(first.ref))
        fresh=self.state.prepare("另一次")
        self.assertIsNone(self.state.accept(first.ref))
        self.assertEqual(self.state.accept(fresh.ref).text,"另一次")

    def test_late_previous_answer_cannot_replace_new_preview(self):
        self.configure()
        old=self.state.prepare("旧请求")
        self.state.accept(old.ref)
        self.assertTrue(self.state.current(old.ref))
        fresh=self.state.prepare("新请求尚未同意")
        self.assertFalse(self.state.current(old.ref))
        self.assertFalse(self.state.current(fresh.ref))
        self.assertTrue(self.state.decline(fresh.ref))
        self.assertFalse(self.state.current(old.ref))

    def test_cancel_only_this_accepted_turn_and_keeps_provider(self):
        self.configure()
        first = self.state.prepare("旧确认")
        self.state.accept(first.ref)
        second = self.state.prepare("取消本轮")
        self.state.accept(second.ref)
        self.assertFalse(self.state.cancel(first.ref))
        self.assertTrue(self.state.current(second.ref))
        self.assertTrue(self.state.cancel(second.ref))
        self.assertFalse(self.state.cancel(second.ref))
        self.assertFalse(self.state.current(second.ref))
        self.assertIs(self.state.mode,TextMode.EXTERNAL_TEXT)
        third = self.state.prepare("新请求仍需确认")
        self.assertFalse(self.state.current(third.ref))
        self.assertIsNotNone(self.state.accept(third.ref))
        self.assertTrue(self.state.current(third.ref))

    def test_only_bounded_plain_text_can_be_previewed(self):
        self.configure()
        for invalid in (None,True,"","   ","核\x00对","a\x7fb","a\u202eb","x\ud800","a"*1001,"🚀"*801):
            with self.subTest(value=repr(invalid)[:50]):
                self.assertIsNone(self.state.prepare(invalid))
        accepted = self.state.prepare("🚀"*800)
        self.assertIsNotNone(accepted)
        self.assertEqual(self.state.accept(accepted.ref).text.encode("utf-8"),"🚀".encode()*800)


    def test_live_dispatch_and_first_terminal_completion_are_distinct_single_claims(self):
        self.configure()
        preview = self.state.prepare("本轮合成批准文字")
        self.assertFalse(self.state.claim_live_dispatch(preview))
        self.assertFalse(self.state.claim_live_completion(preview.ref))
        accepted = self.state.accept(preview.ref)
        with self.assertRaises(FrozenInstanceError):
            accepted.ref.serial = 9
        # Freshness and approval alone are neither a dispatch nor a completion.
        self.assertTrue(self.state.current(accepted.ref))
        self.assertFalse(self.state.claim_live_completion(accepted))
        self.assertTrue(self.state.claim_live_dispatch(accepted))
        self.assertFalse(self.state.claim_live_dispatch(accepted))
        self.assertTrue(self.state.claim_live_completion(accepted))
        self.assertFalse(self.state.claim_live_completion(accepted))
        self.assertFalse(self.state.claim_live_dispatch(accepted))
        self.assertFalse(self.state.current(accepted.ref))
        self.assertFalse(self.state.cancel(accepted.ref))
        self.assertIs(self.state.mode,TextMode.EXTERNAL_TEXT)
        self.assertIsNone(self.state.accept(preview.ref))

    def test_equal_copy_or_other_policy_cannot_claim_even_with_same_values(self):
        self.configure()
        approved = self.state.accept(self.state.prepare("仅这份同意").ref)
        restored = replace(approved)
        substituted = replace(approved,text="替换文字不获批准")
        other = SessionTextConsent(SESSION)
        other.configure(TextMode.EXTERNAL_TEXT,PROVIDER)
        independent = other.accept(other.prepare("仅这份同意").ref)
        self.assertEqual(approved,restored)
        self.assertEqual(approved,independent)
        for wrong in (restored,substituted,independent,None,approved.ref):
            self.assertFalse(self.state.claim_live_dispatch(wrong))
        self.assertTrue(self.state.claim_live_dispatch(approved))
        for wrong in (restored,substituted,independent,None,approved.ref):
            self.assertFalse(self.state.claim_live_completion(wrong))
        self.assertTrue(self.state.claim_live_completion(approved))
        self.assertFalse(other.claim_live_completion(approved))
        self.assertTrue(other.claim_live_dispatch(independent))

    def test_late_callback_cannot_take_new_or_reconfigured_turn(self):
        self.configure()
        pending = self.state.prepare("相同合成文字")
        allowed = self.state.accept(pending.ref)
        self.assertTrue(self.state.claim_live_dispatch(allowed))
        new = self.state.prepare(pending.text)
        self.assertFalse(self.state.claim_live_completion(allowed))
        second = self.state.accept(new.ref)
        self.assertTrue(self.state.claim_live_dispatch(second))
        self.configure()
        self.assertFalse(self.state.claim_live_completion(second))
        self.assertFalse(self.state.claim_live_dispatch(second))
        third = self.state.accept(self.state.prepare(pending.text).ref)
        self.assertTrue(self.state.claim_live_dispatch(third))
        self.assertFalse(self.state.claim_live_completion(allowed))
        self.assertTrue(self.state.claim_live_completion(third))

    def test_cancel_and_terminal_failure_never_auto_retry(self):
        self.configure()
        for already_claimed in (False,True):
            with self.subTest(already_claimed=already_claimed):
                ticket = self.state.accept(self.state.prepare("用户可再明确同意").ref)
                if already_claimed:
                    self.assertTrue(self.state.claim_live_dispatch(ticket))
                self.assertTrue(self.state.cancel(ticket.ref))
                self.assertFalse(self.state.claim_live_dispatch(ticket))
                self.assertFalse(self.state.claim_live_completion(ticket))
        failed = self.state.accept(self.state.prepare("假定失败的单次尝试").ref)
        self.assertTrue(self.state.claim_live_dispatch(failed))
        # Failure and success both consume the terminal slot before Host decides
        # what to display. A repeated callback cannot turn a failure into success.
        self.assertTrue(self.state.claim_live_completion(failed))
        self.assertFalse(self.state.claim_live_completion(failed))
        self.assertFalse(self.state.claim_live_dispatch(failed))

    def test_mock_cannot_claim_live_dispatch_or_completion(self):
        self.state.configure(TextMode.MOCK)
        mocked = self.state.accept_mock(self.state.prepare_mock("本机模拟","a"*24).ref)
        self.assertFalse(self.state.claim_live_dispatch(mocked))
        self.assertFalse(self.state.claim_live_completion(mocked))
        self.assertTrue(self.state.current_mock(mocked.ref))
        self.assertTrue(self.state.cancel_mock(mocked.ref))
        self.assertFalse(self.state.current_mock(mocked.ref))

    def test_mock_preview_has_own_immutable_acceptance_and_no_live_identity(self):
        self.state.configure(TextMode.MOCK)
        self.assertIsNone(self.state.prepare("模拟绝不能生成真实预览"))
        mock = self.state.prepare_mock("  模拟文字 ", "1"*24)
        self.assertIs(type(mock),MockTextPreview)
        self.assertIsNone(self.state.accept(mock.ref))
        self.assertFalse(self.state.current(mock.ref))
        self.assertIsNone(self.state.prepare_mock("不得覆盖", "2"*24))
        with self.assertRaises(FrozenInstanceError):
            mock.text = "被替换"
        consumed = self.state.accept_mock(mock.ref)
        self.assertEqual(consumed,AcceptedMockText(mock.ref,"1"*24,"  模拟文字 "))
        self.assertFalse(hasattr(consumed,"provider"))
        self.assertIsNone(self.state.accept_mock(mock.ref))
        self.assertFalse(self.state.current(mock.ref))
        self.assertFalse(self.state.cancel(mock.ref))
        self.assertTrue(self.state.current_mock(mock.ref))
        self.assertTrue(self.state.cancel_mock(mock.ref))
        self.assertFalse(self.state.current_mock(mock.ref))

    def test_mock_and_live_invalidated_on_cross_mode_generation_changes(self):
        self.state.configure(TextMode.MOCK)
        retry = self.state.prepare_mock("模拟", "1"*24)
        previous = self.state.accept_mock(retry.ref)
        self.configure()
        real = self.state.prepare("仅用于代际测试的文字")
        self.assertIsNotNone(real)
        self.assertFalse(self.state.current_mock(previous.ref))
        self.assertIsNone(self.state.accept_mock(previous.ref))
        self.assertIsNone(self.state.accept_mock(real.ref))
        self.assertIsNone(self.state.prepare_mock("禁止从真实类型调用模拟", "1"*24))
        self.state.configure(TextMode.MOCK)
        next_mock = self.state.prepare_mock("用相同模拟编号仍是另一次", "1"*24)
        self.assertIsNotNone(next_mock)
        self.assertIsNone(self.state.accept_mock(retry.ref))
        self.assertIsNone(self.state.accept(real.ref))
        self.assertTrue(self.state.decline(next_mock.ref))
        self.assertIsNone(self.state.accept_mock(next_mock.ref))

    def test_mock_request_id_and_non_mock_modes_fail_closed(self):
        for mode in (TextMode.OFF,TextMode.LOCAL):
            self.state.configure(mode)
            self.assertIsNone(self.state.prepare_mock("禁止", "1"*24))
        self.state.configure(TextMode.MOCK)
        for invalid in ("1"*25,"Z"*24,"1"*23,None,True):
            self.assertIsNone(self.state.prepare_mock("禁止",invalid))
        self.assertIsNone(self.state.prepare_mock("不可提交\x00", "1"*24))
        self.assertIsNone(self.state.pending)


if __name__ == "__main__":
    unittest.main()
