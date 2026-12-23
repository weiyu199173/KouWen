"""Explicit local Team authorization negatives, no actual provider or key."""
import unittest
from unittest import mock

from desktop.assistant.team_consent import TeamCloudConsent
from desktop.assistant.dsh import DshGateway
from desktop.assistant.team_observation import normalize_team
from desktop.assistant.test_team_observation import example, IDENTITY

APPROVED="虚构团队文字任务"
CONFIRM="同意本轮DeepSeek团队费用"


class TeamConsentTest(unittest.TestCase):
    def test_no_key_or_cli_flag_is_consent_and_fake_never_selects_real(self):
        for goal,confirmation in ((APPROVED,""),("",CONFIRM),("续办旧内容",CONFIRM)):
            with self.assertRaises(ValueError):
                TeamCloudConsent(goal,confirmation)
        with mock.patch("sys.stdin.isatty",return_value=False),self.assertRaises(ValueError):
            TeamCloudConsent.from_terminal()
        consent=TeamCloudConsent(APPROVED,CONFIRM)
        for options in (dict(key="offline-fixture",native_text_only=True),
                        dict(key="",native_text_only=True),
                        dict(key="synthetic-not-a-real-key",native_text_only=False),
                        dict(key="synthetic-not-a-real-key",native_text_only=True,fixture_port=9)):
            with self.assertRaises(ValueError):
                DshGateway(team_consent=consent,**options)

    def test_exact_goal_expires_and_binds_only_one_host_identity(self):
        now=[0]
        scope=TeamCloudConsent(APPROVED,CONFIRM,clock=lambda:now[0])
        self.assertTrue(scope.can_accept(APPROVED))
        self.assertFalse(scope.can_accept(APPROVED+"!"))
        self.assertFalse(scope.bind(APPROVED,"b"*24,2,3))
        self.assertTrue(scope.bind(APPROVED,*IDENTITY))
        self.assertFalse(scope.bind(APPROVED,"b"*32,2,3))
        self.assertFalse(scope.can_accept(APPROVED))
        self.assertTrue(scope.can_send_bound(*IDENTITY))
        self.assertFalse(scope.can_send_bound("b"*32,2,3))
        self.assertFalse(scope.allow_payload(APPROVED+"!",*IDENTITY,consume=True))
        self.assertTrue(scope.allow_payload(APPROVED,*IDENTITY,consume=True))
        self.assertFalse(scope.allow_payload(APPROVED,*IDENTITY,consume=True))
        expired=TeamCloudConsent(APPROVED,CONFIRM,clock=lambda:now[0])
        now[0]=120
        self.assertFalse(expired.bind(APPROVED,*IDENTITY))
        self.assertFalse(scope.can_send_bound(*IDENTITY))

    def test_wrong_goal_or_retired_currentness_never_starts_real_worker(self):
        consent=TeamCloudConsent(APPROVED,CONFIRM)
        gateway=DshGateway("synthetic-not-a-real-key",native_text_only=True,team_consent=consent)
        with mock.patch.object(gateway,"_start") as start:
            for text,current in ((APPROVED+"!",lambda:True),(APPROVED,lambda:False)):
                with self.assertRaises(ValueError):
                    gateway.ask("owner","a"*24,text,lambda:True,task_id=IDENTITY[0],revision=IDENTITY[1],
                                team_turn=IDENTITY[2],current=current,on_team_progress=lambda _:None)
            with self.assertRaises(ValueError):
                gateway._exchange("owner","a"*24,{"goal":APPROVED},lambda:True,task_id=IDENTITY[0],revision=IDENTITY[1],
                                  team_turn=IDENTITY[2],current=lambda:True,on_team_progress=lambda _:None)
            start.assert_not_called()
        self.assertTrue(consent.can_accept(APPROVED))

    def test_real_source_requires_trusted_route_never_promotes_fixture(self):
        raw=example()
        raw["source"]="deepseek_team"
        self.assertIsNone(normalize_team(raw,*IDENTITY))
        valid=normalize_team(raw,*IDENTITY,source="deepseek_team")
        self.assertIsNotNone(valid)
        self.assertEqual(valid["source"],"deepseek_team")
        raw["source"]="dsh_local_fixture"
        self.assertIsNone(normalize_team(raw,*IDENTITY,source="deepseek_team"))
