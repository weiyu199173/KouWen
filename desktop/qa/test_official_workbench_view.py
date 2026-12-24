"""No-window, no-network test of the exact official login and UI load contract."""
import unittest
from unittest.mock import patch

from desktop.qa.official_workbench_view import (
    _PageGate,
    _same_origin_resource,
    show_official_workbench,
    valid_login_url,
)


ORIGIN = "http://127.0.0.1:38127"
# Public fabricated syntax only: no real credential used.
LOGIN = ORIGIN + "/?token=" + "a" * 43


class OfficialWorkbenchContract(unittest.TestCase):
    def test_exact_origin_and_single_token(self):
        self.assertTrue(valid_login_url(ORIGIN, LOGIN))
        for origin, uri in (
            ("http://localhost:38127", LOGIN),
            ("http://127.0.0.1:0", LOGIN),
            ("http://127.0.0.1:65536", LOGIN),
            (ORIGIN + "/", LOGIN),
            (ORIGIN, LOGIN + "&token=" + "b" * 43),
            (ORIGIN, LOGIN + "#fragment"),
            (ORIGIN, LOGIN.replace("/?token=", "/connect?token=")),
            (ORIGIN, LOGIN.replace("127.0.0.1", "127.0.0.2")),
            (ORIGIN, LOGIN.replace(":38127/", ":38128/")),
            (ORIGIN, LOGIN.replace("http://", "https://")),
            (ORIGIN, LOGIN.replace("token=a", "token=%61", 1)),
            (ORIGIN, LOGIN[:-1]),
            (ORIGIN, LOGIN + "x"),
        ):
            self.assertFalse(valid_login_url(origin, uri))

    def test_login_once_then_clean_200_html_not_a_gui_claim(self):
        gate = _PageGate(ORIGIN, LOGIN)
        self.assertFalse(gate.navigation(ORIGIN + "/"))
        self.assertTrue(gate.navigation(LOGIN))
        self.assertFalse(gate.navigation(LOGIN))
        self.assertFalse(gate.finished(ORIGIN + "/"))
        self.assertFalse(gate.response(LOGIN, 200, "text/html"))
        self.assertTrue(gate.response(LOGIN, 303, None))
        self.assertTrue(gate.navigation(ORIGIN + "/"))
        self.assertFalse(gate.response(ORIGIN + "/", 401, "text/html"))
        self.assertFalse(gate.finished(ORIGIN + "/"))
        self.assertFalse(gate.response(ORIGIN + "/", 200, "text/plain"))
        self.assertFalse(gate.finished(ORIGIN + "/"))
        self.assertTrue(gate.response(ORIGIN + "/", 200, "text/html"))
        self.assertTrue(gate.finished(ORIGIN + "/"))
        self.assertFalse(gate.navigation(LOGIN))
        self.assertFalse(gate.navigation(ORIGIN + "/different"))
        self.assertTrue(gate.navigation(ORIGIN + "/"))
        self.assertFalse(gate.finished(ORIGIN + "/"))
        gate.forget()
        self.assertFalse(gate.finished(ORIGIN + "/"))
        gate = _PageGate(ORIGIN, LOGIN)
        gate.forget()
        self.assertFalse(gate.navigation(None))

    def test_only_exact_origin_for_resource_observation(self):
        self.assertTrue(_same_origin_resource(ORIGIN, ORIGIN + "/plugins/x/client.js?revision=a"))
        for uri in ("http://127.0.0.1:38128/a", "https://127.0.0.1:38127/a",
                    ORIGIN + ".evil/a", "http://127.0.0.1:38127@evil/a",
                    "file:///tmp/a", "http://localhost:38127/a", ORIGIN + "/\n"):
            self.assertFalse(_same_origin_resource(ORIGIN, uri))

    def test_no_default_or_stale_caller_before_importing_gtk_socket(self):
        # A failed gate must not even look at a display or bind a port.
        with patch("socket.socket", side_effect=AssertionError("No network setup")):
            for kwargs, expected in (
                ({"current": lambda: True}, "setup_failed"),
                ({"fixture_only": True, "current": lambda: False}, "retired"),
                ({"fixture_only": True, "current": lambda: 1}, "retired"),
                ({"fixture_only": True, "current": lambda: True, "timeout_seconds": 181}, "setup_failed"),
                ({"fixture_only": True, "current": lambda: True, "timeout_seconds": True}, "setup_failed"),
            ):
                result = show_official_workbench(LOGIN, ORIGIN, **kwargs)
                self.assertEqual(result.reason, expected)
                self.assertEqual((result.window_opened, result.clean_index_loaded,
                                  result.window_closed, result.proxy_configured),
                                 (False, False, False, False))


if __name__ == "__main__":
    unittest.main()
