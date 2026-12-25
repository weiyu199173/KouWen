"""Independent launch-plan preflight boundaries. No actual AppImage invocation."""
import contextlib
import io
import sys
import unittest
from unittest.mock import patch
from desktop.qa import native_official_revision_desktop_fixture as runner


class OfficialRevisionRunnerPreflightIndependent(unittest.TestCase):
    def test_preflight_only_never_archives_starts_or_installs_even_when_ready(self):
        for valid in (True, False):
            with (self.subTest(valid=valid),
                patch.object(sys, "argv", ["fixture", "--appimage",
                    "/tmp/nonexistent-fictional.AppImage", "--preflight-only"]),
                patch.object(runner, "_preflight", return_value={"linux":True,
                    "tools":{"bwrap":True},"privateDiskCapacity":True,"exactOfficialArtifact":valid,
                    "realProvider":0,"device":0}),
                patch.object(runner, "_source_archive", side_effect=AssertionError("preflight cannot archive")),
                patch.object(runner, "_outer_command", side_effect=AssertionError("preflight cannot start namespace")),
                patch.object(runner.subprocess, "Popen", side_effect=AssertionError("preflight cannot start any process")) as spawned,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(runner.main(), 0 if valid else 2)
                self.assertFalse(spawned.called)


if __name__=="__main__":
    unittest.main()
