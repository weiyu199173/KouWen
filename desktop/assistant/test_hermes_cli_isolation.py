"""CLI role/address validation only. No listener, network payload, model or profile."""
from contextlib import ExitStack, redirect_stderr
from io import StringIO
import unittest
from unittest.mock import patch

from desktop import host
from desktop.assistant.hermes_gateway import HERMES_LOOPBACK_PORT


class AdmissionReached(Exception):
    pass


class HermesCLIIsolation(unittest.TestCase):
    def launch(self, *args, reject=False):
        with ExitStack() as stack:
            stack.enter_context(patch.object(host.sys, "argv", ["desktop.host", "--no-browser", *args]))
            stack.enter_context(patch.dict("os.environ", {"XUKONG_HERMES_KEY":"fictional-fixture"}, clear=True))
            out = stack.enter_context(redirect_stderr(StringIO()))
            ordinary = stack.enter_context(patch.object(host, "ChatEndpoint"))
            gateway = stack.enter_context(patch.object(host, "HermesGateway"))
            assistant = stack.enter_context(patch.object(host, "Assistant", side_effect=AdmissionReached))
            serve = stack.enter_context(patch.object(host, "make_server"))
            client_socket = stack.enter_context(patch("socket.create_connection", side_effect=AssertionError("network")))
            server_socket = stack.enter_context(patch("socket.socket", side_effect=AssertionError("network")))
            if reject:
                with self.assertRaises(SystemExit) as caught:
                    host.main()
                self.assertEqual(caught.exception.code, 2)
                ordinary.assert_not_called()
                gateway.assert_not_called()
                assistant.assert_not_called()
            else:
                with self.assertRaises(AdmissionReached):
                    host.main()
                assistant.assert_called_once()
            serve.assert_not_called()
            client_socket.assert_not_called()
            server_socket.assert_not_called()
            return out.getvalue(), ordinary, gateway

    def test_conflicting_port_rejects_before_constructing_any_service(self):
        for hostname in ("127.0.0.1", "[::1]"):
            with self.subTest(hostname=hostname):
                url = f"http://{hostname}:{HERMES_LOOPBACK_PORT}/v1/chat/completions"
                out, _, _ = self.launch("--hermes", "--local-endpoint", url,
                                         "--local-model", "fixture-only", reject=True)
                self.assertIn("普通聊天必须使用不同的本机端口", out)
                self.assertNotIn(url, out)

    def test_distinct_addresses_reach_only_the_intended_configurations(self):
        other = f"http://127.0.0.1:{HERMES_LOOPBACK_PORT+1}/v1/chat/completions"
        _, ordinary, gateway = self.launch("--hermes","--local-endpoint",other,"--local-model","fixture-only")
        ordinary.assert_called_once_with(other,"fixture-only")
        gateway.assert_called_once_with("fictional-fixture")

    def test_ordinary_port_is_not_reserved_if_hermes_is_off(self):
        url = f"http://127.0.0.1:{HERMES_LOOPBACK_PORT}/v1/chat/completions"
        _, ordinary, gateway = self.launch("--local-endpoint",url,"--local-model","fixture-only")
        ordinary.assert_called_once_with(url,"fixture-only")
        gateway.assert_not_called()

    def test_hermes_only_does_not_construct_ordinary_adapter(self):
        _, ordinary, gateway = self.launch("--hermes")
        ordinary.assert_not_called()
        gateway.assert_called_once_with("fictional-fixture")
