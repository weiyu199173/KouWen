"""No real application or device; actual companion command -> fixed launcher."""
import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from desktop.assistant import Assistant
from desktop.assistant.official_desktop_link import OfficialDesktopLink
from desktop.qa import native_official_companion_text as native


class OfficialWorkbenchFocus(unittest.TestCase):
    def test_exact_command_only_fixed_canonical_launcher(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/'pair';root.mkdir(mode=0o700)
            link=OfficialDesktopLink(root,'a'*64,object())
            host=native.CompanionHost(Assistant(Path(t)/'profile.sqlite3'),dsh=link,dsh_text_only=True,canonical_workbench=True)
            with patch.object(native,'_canonical_workbench_available',return_value=True), \
                patch.object(native.subprocess,'run') as launch, \
                patch.dict(os.environ,{'DEEPSEEK_API_KEY':'synthetic-not-a-key','DSH_KOUWEN_PAIR_SECRET':'synthetic-not-a-pair','XDG_DATA_HOME':str(root/'private-profile-data')}):
                self.assertTrue(host.snapshot()['officialWorkbench']['available'])
                self.assertEqual(launch.call_count,0)
                self.assertFalse(host.command({'kind':'official_workbench_focus','argv':['other']}))
                self.assertFalse(host.command({'kind':'official_workbench_focus','sessionId':'any'}))
                self.assertTrue(host.command({'kind':'official_workbench_focus'}))
                self.assertEqual(launch.call_count,1)
                args,kw=launch.call_args
                self.assertEqual(args[0],['/usr/bin/gtk-launch','deepseek-harness-kouwen'])
                self.assertNotIn('DEEPSEEK_API_KEY',kw['env']);self.assertNotIn('DSH_KOUWEN_PAIR_SECRET',kw['env'])
                self.assertEqual(kw['env']['XDG_DATA_HOME'],str(Path.home()/'.local/share'))
                self.assertFalse(link.used);self.assertEqual(link.model_posts,0)
                host.begin_shutdown()
                self.assertFalse(host.command({'kind':'official_workbench_focus'}))
                self.assertEqual(launch.call_count,1)

    def test_canonical_entry_is_ordinary_desktop_data_not_private_profile(self):
        with tempfile.TemporaryDirectory() as t:
            home=Path(t);ordinary=home/'.local/share/applications';ordinary.mkdir(parents=True)
            private=home/'private-data/applications';private.mkdir(parents=True)
            name='deepseek-harness-kouwen.desktop'
            (private/name).write_text('synthetic noncanonical entry')
            with patch.object(native.Path,'home',return_value=home), \
                patch.object(native.os,'access',return_value=True), \
                patch.dict(os.environ,{'XDG_DATA_HOME':str(private.parent)}):
                self.assertFalse(native._canonical_workbench_available())
                entry=ordinary/name;entry.write_text('synthetic canonical entry');entry.chmod(0o644)
                self.assertTrue(native._canonical_workbench_available())
                entry.chmod(0o666);self.assertFalse(native._canonical_workbench_available())

    def test_fixture_disabled_and_launch_failure_not_retried(self):
        with tempfile.TemporaryDirectory() as t:
            for fixture,enabled in ((True,True),(False,False),(False,True)):
                with self.subTest(fixture=fixture,enabled=enabled):
                    root=Path(tempfile.mkdtemp(dir=t));link=OfficialDesktopLink(root,'b'*64,object(),fixture=fixture)
                    host=native.CompanionHost(Assistant(root/'profile.sqlite3'),dsh=link,dsh_text_only=True,canonical_workbench=enabled)
                    with patch.object(native,'_canonical_workbench_available',return_value=True), \
                        patch.object(native.subprocess,'run',side_effect=OSError('synthetic failure')) as launch:
                        self.assertFalse(host.command({'kind':'official_workbench_focus'}))
                        self.assertEqual(launch.call_count,int(enabled and not fixture))
                    host.begin_shutdown()

if __name__=='__main__':unittest.main()
