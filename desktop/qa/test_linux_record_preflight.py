import contextlib
import io
import json
import unittest
from unittest.mock import patch

from desktop.qa import linux_record_trial as trial


class LinuxRecordPreflightTest(unittest.TestCase):
    def test_checks_names_without_starting_display(self):
        with patch.object(trial.subprocess, "run") as launch:
            result = trial.preflight(platform="linux", which={"xauth": True, "tesseract": True}.get,
                                     module={"tkinter": True, "PIL": True}.get)
        self.assertEqual(result, {
            "platformSupported": True, "missingCommands": ["xvfb-run", "Xvfb"],
            "missingModules": ["Xlib"], "testedDisplay": False, "testedReadback": False,
        })
        launch.assert_not_called()

    def test_both_entrypoints_stop_before_launch_when_dependencies_missing(self):
        result = trial.preflight(platform="linux", which=lambda _: None, module=lambda _: True)
        for args in ([], ["--preflight"]):
            with self.subTest(args=args), patch.object(trial, "preflight", return_value=result), \
                    patch.object(trial.subprocess, "run") as launch, contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(trial.main(args), 2)
                self.assertEqual(json.loads(out.getvalue()), result)
                launch.assert_not_called()

    def test_ready_preflight_never_counts_as_readback(self):
        result = trial.preflight(platform="linux", which=lambda _: True, module=lambda _: True)
        with patch.object(trial, "preflight", return_value=result), patch.object(trial.subprocess, "run") as launch, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(trial.main(["--preflight"]), 0)
            output = json.loads(out.getvalue())
            self.assertFalse(output["testedDisplay"])
            self.assertFalse(output["testedReadback"])
            launch.assert_not_called()
