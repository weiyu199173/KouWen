"""No-bus typed protocol and local FD ownership tests; not a Portal test."""
import errno
import os
import socket
import time
import unittest
from unittest.mock import patch

try:
    from gi.repository import Gio, GLib
except ImportError:
    Gio = GLib = None

from desktop.native.linux_window_portal_contract import (
    ProtocolRejected, WindowPortalContract, _LocalFD,
)

CLIENT = ":1.14"
SERVICE = ":1.44"
PORTAL = "org.freedesktop.portal.Desktop"


@unittest.skipIf(Gio is None, "optional system PyGObject unavailable")
class WindowPortalContractTests(unittest.TestCase):
    def contract(self):
        c = WindowPortalContract(client=CLIENT, service=SERVICE,
                                 parent_window="x11:ab",
                                 deadline=time.monotonic() + 30)
        self.addCleanup(c.close)
        return c

    def properties(self, c, *, version=6, source=3, cursor=1):
        c.properties(SERVICE, GLib.Variant("(a{sv})", ({
            "version": GLib.Variant("u", version),
            "AvailableSourceTypes": GLib.Variant("u", source),
            "AvailableCursorModes": GLib.Variant("u", cursor),
        },)))

    def finish(self, c, req, fields, *, response_first=False, status=0):
        value = GLib.Variant("(ua{sv})", (status, fields))
        result = GLib.Variant("(o)", (req.path,))
        if response_first:
            c.response(SERVICE, req.path, value)
            c.request_return(SERVICE, result)
        else:
            c.request_return(SERVICE, result)
            c.response(SERVICE, req.path, value)

    def before_start(self, c):
        self.properties(c)
        create = c.next_request()
        self.assertEqual(create.method, "CreateSession")
        self.assertEqual(create.parameters.get_type_string(), "(a{sv})")
        opts = create.parameters.unpack()[0]
        self.assertEqual(set(opts), {"handle_token", "session_handle_token"})
        session = "/org/freedesktop/portal/desktop/session/1_14/" + opts["session_handle_token"]
        self.assertTrue(create.path.endswith("/1_14/" + opts["handle_token"]))
        self.finish(c, create, {"session_handle": GLib.Variant("s", session)},
                    response_first=True)
        select = c.next_request()
        target, options = select.parameters.unpack()
        self.assertEqual(target, session)
        self.assertEqual(options, {"handle_token": select.path.rsplit("/", 1)[1],
                                   "types": 2, "multiple": False,
                                   "cursor_mode": 1, "persist_mode": 0})
        self.finish(c, select, {})
        start = c.next_request()
        self.assertEqual(start.parameters.unpack(), (
            session, "x11:ab", {"handle_token": start.path.rsplit("/", 1)[1]}))
        return session, start

    def stream(self, *, node=123, source=2, serial=777, source_signature="u",
               serial_signature="t"):
        metadata = {}
        if source is not None:
            metadata["source_type"] = GLib.Variant(source_signature, source)
        if serial is not None:
            metadata["pipewire-serial"] = GLib.Variant(serial_signature, serial)
        return node, metadata

    def remote(self, c):
        session, start = self.before_start(c)
        self.finish(c, start, {
            "streams": GLib.Variant("a(ua{sv})", [self.stream()]),
        })
        self.assertIsNone(c.observation())  # no FD, never a live source
        self.assertEqual(c.remote_parameters().unpack(), (session, {}))
        return session

    def assert_retired(self, c, *, reason=None):
        r = c.report()
        self.assertEqual(r["phase"], "retired")
        self.assertFalse(r["remoteCloseVerified"])
        if reason is not None:
            self.assertEqual(r["reason"], reason)
        with self.assertRaises(ProtocolRejected):
            c.observation()
        with self.assertRaises(ProtocolRejected):
            c.next_request()
        with self.assertRaises(ProtocolRejected):
            c.remote_parameters()

    def assert_fd_closed(self, fd):
        with self.assertRaises(OSError) as error:
            os.fstat(fd)
        self.assertEqual(error.exception.errno, errno.EBADF)

    def pipe(self):
        read, write = os.pipe()
        self.addCleanup(os.close, write)
        self.addCleanup(os.close, read)
        return read, write

    def fd_list(self, *fds):
        fd_list = Gio.UnixFDList.new()
        for fd in fds:
            fd_list.append(fd)
        copied = list(fd_list.peek_fds())
        self.assertEqual(len(copied), len(fds))
        return fd_list, copied

    def test_exact_one_window_requests_no_restore_or_input(self):
        c = self.contract()
        self.remote(c)
        self.assertEqual(c.report()["phase"], "remote_pending")
        self.assertIsNone(c.observation())
        with self.assertRaises(ProtocolRejected):
            c.remote_parameters()  # never a second open/selection
        self.assert_retired(c, reason="wrong_remote_phase")

    def test_prior_version_or_missing_capability(self):
        for kwargs in ({"version": 5}, {"source": 1}, {"cursor": 2}):
            with self.subTest(kwargs=kwargs):
                c = self.contract()
                with self.assertRaises(ProtocolRejected):
                    self.properties(c, **kwargs)
                self.assert_retired(c)

    def test_response_before_return_requires_exact_return_path(self):
        c = self.contract()
        self.properties(c)
        request = c.next_request()
        session = "/org/freedesktop/portal/desktop/session/1_14/" + (
            request.parameters.unpack()[0]["session_handle_token"])
        c.response(SERVICE, request.path, GLib.Variant("(ua{sv})", (
            0, {"session_handle": GLib.Variant("s", session)})))
        with self.assertRaises(ProtocolRejected):
            c.request_return(SERVICE, GLib.Variant("(o)", (request.path + "_other",)))
        self.assert_retired(c)

    def test_wrong_sender_old_response_duplicate_and_wrong_session(self):
        for case in ("sender", "path", "duplicate", "wrong-session"):
            with self.subTest(case=case):
                c = self.contract()
                self.properties(c)
                q = c.next_request()
                session = "/org/freedesktop/portal/desktop/session/1_14/" + (
                    q.parameters.unpack()[0]["session_handle_token"])
                response = GLib.Variant("(ua{sv})", (
                    0, {"session_handle": GLib.Variant(
                        "s", session if case != "wrong-session" else session + "_changed")}))
                with self.assertRaises(ProtocolRejected):
                    if case == "sender":
                        c.response(":1.99", q.path, response)
                    elif case == "path":
                        c.response(SERVICE, q.path + "_other", response)
                    elif case == "duplicate":
                        c.response(SERVICE, q.path, response)
                        c.response(SERVICE, q.path, response)
                    else:
                        c.request_return(SERVICE, GLib.Variant("(o)", (q.path,)))
                        c.response(SERVICE, q.path, response)
                self.assert_retired(c)

    def test_cancel_records_only_local_cleanup_intents(self):
        c = self.contract()
        self.properties(c)
        req = c.next_request()
        with self.assertRaises(ProtocolRejected):
            self.finish(c, req, {}, status=1)
        self.assert_retired(c, reason="cancelled_or_failed")
        self.assertEqual(c.report()["requestClose"], req.path)
        self.assertTrue(c.report()["sessionClose"])
        self.assertIsNone(c.report()["heldFdLocallyClosed"])

    def test_no_fd_for_invalid_or_multi_window_stream_or_restore_token(self):
        for rows in ([], [self.stream(source=1)], [self.stream(source=None)],
                     [self.stream(serial=None)], [self.stream(serial=0)],
                     [self.stream(serial_signature="u")], [self.stream(node=0)],
                     [self.stream(), self.stream(node=124)]):
            with self.subTest(rows=rows):
                c = self.contract()
                _, req = self.before_start(c)
                with self.assertRaises(ProtocolRejected):
                    self.finish(c, req, {"streams": GLib.Variant("a(ua{sv})", rows)})
                self.assert_retired(c)
        c = self.contract()
        _, req = self.before_start(c)
        with self.assertRaises(ProtocolRejected):
            self.finish(c, req, {
                "streams": GLib.Variant("a(ua{sv})", [self.stream()]),
                "restore_token": GLib.Variant("s", "fictional"),
            })
        self.assert_retired(c, reason="unexpected_restore_token")

    def test_duplicate_serial_field_in_actual_gvariant(self):
        c = self.contract()
        _, req = self.before_start(c)
        entry = lambda k, v: GLib.Variant.new_dict_entry(
            GLib.Variant("s", k), GLib.Variant("v", v))
        metadata = GLib.Variant.new_array(GLib.VariantType.new("{sv}"), [
            entry("source_type", GLib.Variant("u", 2)),
            entry("pipewire-serial", GLib.Variant("t", 777)),
            entry("pipewire-serial", GLib.Variant("t", 778)),
        ])
        item = GLib.Variant.new_tuple(GLib.Variant("u", 123), metadata)
        rows = GLib.Variant.new_array(GLib.VariantType.new("(ua{sv})"), [item])
        with self.assertRaises(ProtocolRejected):
            self.finish(c, req, {"streams": rows})
        self.assert_retired(c, reason="duplicate_field")

    def test_expiry_and_service_or_session_loss_are_permanent(self):
        for case in ("expiry", "owner", "session"):
            with self.subTest(case=case):
                c = self.contract()
                session = self.remote(c)
                if case == "expiry":
                    with patch("desktop.native.linux_window_portal_contract.time.monotonic",
                               return_value=c._deadline):
                        self.assertEqual(c.report()["phase"], "retired")
                elif case == "owner":
                    c.owner_changed(PORTAL, SERVICE, ":1.55")
                    c.owner_changed(PORTAL, ":1.55", SERVICE)  # no resurrection
                else:
                    c.session_closed(SERVICE, session, GLib.Variant("(a{sv})", ({},)))
                self.assert_retired(c)

    def test_actual_unixfdlist_ownership_close_once_no_bus(self):
        read, _ = self.pipe()
        fd_list, copied = self.fd_list(read)
        number, = fd_list.steal_fds()
        self.assertEqual(copied, [number])
        self.assertEqual(fd_list.get_length(), 0)
        local = _LocalFD(number)
        local.close()
        local.close()
        self.assertTrue(local.closed)
        self.assert_fd_closed(number)
        os.fstat(read)  # the sender's original FD is not closed

    def test_wrong_remote_descriptor_and_late_fd_cleanup(self):
        read, _ = self.pipe()
        for case in ("wrong-type", "too-many", "wrong-index", "late", "wrong-sender"):
            with self.subTest(case=case):
                c = self.contract()
                self.remote(c)
                if case == "late":
                    c.close()
                fd_list, copies = self.fd_list(*([read, read] if case == "too-many" else [read]))
                with self.assertRaises(ProtocolRejected):
                    c.remote_reply(":1.99" if case == "wrong-sender" else SERVICE,
                                   GLib.Variant("(h)", (1 if case == "wrong-index" else 0,)),
                                   fd_list)
                self.assertEqual(fd_list.get_length(), 0)
                for fd in copies:
                    self.assert_fd_closed(fd)
                self.assertEqual(c.report()["disposedFds"], len(copies))
                self.assertEqual(c.report()["unknownFdCloses"], 0)
                self.assert_retired(c)
        os.fstat(read)

    def test_local_socket_fd_held_then_closed_without_bus_or_pipewire(self):
        # A socketpair is wholly in-process; no listener/desktop bus/PipeWire.
        # It only proves ownership of descriptor copies and local retirement.
        try:
            a, b = socket.socketpair()
        except OSError as exc:
            self.skipTest("local socketpair unavailable: " + str(exc.errno))
        self.addCleanup(b.close)
        self.addCleanup(a.close)
        for case in ("close", "owner", "session", "duplicate-reply"):
            with self.subTest(case=case):
                c = self.contract()
                session = self.remote(c)
                fd_list, copies = self.fd_list(a.fileno())
                c.remote_reply(SERVICE, GLib.Variant("(h)", (0,)), fd_list)
                self.assertEqual(c.report()["phase"], "fd_held")
                self.assertEqual(fd_list.get_length(), 0)
                self.assertEqual(c.observation().serial, 777)
                self.assertEqual(c.observation().node, 123)
                self.assertFalse(os.get_inheritable(copies[0]))
                if case == "close":
                    c.close()
                elif case == "owner":
                    c.owner_changed(PORTAL, SERVICE, "")
                elif case == "session":
                    c.session_closed(SERVICE, session, GLib.Variant("(a{sv})", ({},)))
                else:
                    late, more = self.fd_list(a.fileno())
                    with self.assertRaises(ProtocolRejected):
                        c.remote_reply(SERVICE, GLib.Variant("(h)", (0,)), late)
                    self.assertEqual(late.get_length(), 0)
                    self.assert_fd_closed(more[0])
                self.assert_fd_closed(copies[0])
                self.assertTrue(c.report()["heldFdLocallyClosed"])
                self.assertEqual(c.report()["disposedFds"], 2 if case == "duplicate-reply" else 1)
                self.assert_retired(c)


if __name__ == "__main__":
    unittest.main()
