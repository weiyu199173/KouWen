"""Formal native CLI and same original Host grant binding, no SDK start
or API. Real generic runtime separately exercised via strict local fixture."""
import os
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase,mock,skipUnless
from desktop import host
from desktop.assistant.dsh import DshGateway
from desktop.assistant.team_consent import TeamCloudConsent
from desktop.native.test_linux_dsh_text import LinuxNativeText as TextTests
from desktop.assistant.test_team_consent import APPROVED,CONFIRM

@skipUnless(sys.platform=="linux","Linux native entry only")
class TeamConsentEntry(TestCase):
    request=TextTests.request
    finish=TextTests.finish

    def test_cli_refuses_unapproved_or_fake_before_private_worker(self):
        for argv,key in ((["--native","--dsh-team"],"synthetic-not-a-real-key"),
                         (["--native","--dsh","--dsh-team","--dsh-project","old"],"synthetic-not-a-real-key"),
                         (["--native","--dsh","--dsh-team"],"offline-fixture")):
            with mock.patch.object(sys,"argv",["desktop.host",*argv]),mock.patch.dict(os.environ,{"DEEPSEEK_API_KEY":key},clear=True),\
                 mock.patch.object(host,"_prepare_native",return_value=lambda _:self.fail("opened unauthorized window")),\
                 mock.patch.object(TeamCloudConsent,"from_terminal") as confirm, mock.patch.object(DshGateway,"_start") as start:
                with self.assertRaises(SystemExit):host.main()
                confirm.assert_not_called();start.assert_not_called()

    def test_original_host_binds_one_goal_only_no_network(self):
        consent=TeamCloudConsent(APPROVED,CONFIRM)
        def runner(server):
            state=self.request(server)
            self.assertIs(state["dshTeamMode"],True)
            self.assertEqual(state["dshTextReceiver"],"deepseek")
            self.assertNotIn("dshTeamTurn",state)
            self.request(server,"text",expected=409,text="DSH "+APPROVED+"!",dshTeamMode=True)
            self.request(server,"text",expected=409,text="DSH "+APPROVED+"!")
            start.assert_not_called()
            result=self.request(server,"text",text="DSH "+APPROVED)
            state=self.finish(server)
            self.assertEqual(state["phase"],"error") # disabled test worker never reaches provider
            self.assertNotEqual(state.get("replySource"),"dsh_text_reply")
            self.assertEqual(consent._bound,(result["dshDisplay"]["taskId"],result["dshDisplay"]["revision"],result["dshTextTurn"]))
            self.request(server,"text",expected=409,text="DSH "+APPROVED)
            start.assert_called_once()
        with TemporaryDirectory() as folder, mock.patch.object(sys,"argv",["desktop.host","--native","--dsh","--dsh-team","--profile",folder]),\
             mock.patch.dict(os.environ,{"DEEPSEEK_API_KEY":"synthetic-not-a-real-key"},clear=True),\
             mock.patch.object(host,"_prepare_native",return_value=runner),\
             mock.patch.object(TeamCloudConsent,"from_terminal",return_value=consent),\
             mock.patch.object(DshGateway,"_start",side_effect=RuntimeError("test: no external transport")) as start:
            host.main()
