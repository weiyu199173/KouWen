"""A denied local lease cannot reach screen capture or a model request."""
from contextlib import redirect_stderr, redirect_stdout
import io
import os
import sys
import unittest
from unittest.mock import patch

from desktop.control.cli import main


@unittest.skipUnless(sys.platform == "linux", "Linux entry point")
class LeaseStartupTest(unittest.TestCase):
    def test_local_lease_socket_refusal_does_not_open_display(self):
        with patch.dict(os.environ, {"DISPLAY": ":90", "DEEPSEEK_API_KEY": "synthetic-key"}, clear=True), \
                patch("desktop.control.cli.socket.socket", side_effect=PermissionError) as lease, \
                patch("desktop.control.cli.X11") as display, \
                patch("desktop.control.model.HTTPSConnection") as request, \
                redirect_stderr(io.StringIO()) as errors, redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["--provider", "deepseek", "--send-screen", "--steps", "1"]), 2)
        lease.assert_called_once()
        display.assert_not_called()
        request.assert_not_called()
        self.assertIn("未采集", errors.getvalue())
        self.assertNotIn("synthetic-key", errors.getvalue() + output.getvalue())
        self.assertNotIn("将向", output.getvalue())
