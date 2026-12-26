"""Real GDBus messages/Unix-FDs on one owned private test daemon, never desktop."""
import os
import shutil
import socket
import subprocess
import threading
import time
import unittest
from contextlib import contextmanager

try:
    from gi.repository import Gio, GLib
except ImportError:
    Gio = GLib = None

from .linux_window_portal_contract import ProtocolRejected, _PATH, _PORTAL
from .linux_window_portal_transport import WindowPortalTransport, _REQUEST, _SESSION, _receive_reply

_XML = """<node>
<interface name="org.freedesktop.portal.ScreenCast">
  <method name="CreateSession"><arg type="a{sv}" direction="in"/><arg type="o" direction="out"/></method>
  <method name="SelectSources"><arg type="o" direction="in"/><arg type="a{sv}" direction="in"/><arg type="o" direction="out"/></method>
  <method name="Start"><arg type="o" direction="in"/><arg type="s" direction="in"/><arg type="a{sv}" direction="in"/><arg type="o" direction="out"/></method>
  <method name="OpenPipeWireRemote"><arg type="o" direction="in"/><arg type="a{sv}" direction="in"/><arg type="h" direction="out"/></method>
  <property name="version" type="u" access="read"/>
  <property name="AvailableSourceTypes" type="u" access="read"/>
  <property name="AvailableCursorModes" type="u" access="read"/>
</interface>
<interface name="org.freedesktop.portal.Request">
  <method name="Close"/><signal name="Response"><arg type="u"/><arg type="a{sv}"/></signal>
</interface>
<interface name="org.freedesktop.portal.Session">
  <method name="Close"/><signal name="Closed"><arg type="a{sv}"/></signal>
</interface>
</node>"""


class Fixture:
    """Only fake service values; actual private daemon/FD transfer/dispatch."""
    def __init__(self, address, mode="ok"):
        self.address, self.mode = address, mode
        self.ready, self.ended, self.got_remote = (threading.Event() for _ in range(3))
        self.stop = threading.Event()
        self.methods = []
        self.request_close = self.session_close = 0
        self.error = None
        self.sockets = socket.socketpair()
        self.worker = threading.Thread(target=self.run, daemon=True)

    def run(self):
        ctx = GLib.MainContext.new()
        ctx.push_thread_default()
        self.ctx = ctx
        conn = None
        try:
            conn = Gio.DBusConnection.new_for_address_sync(
                self.address, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT |
                Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
            conn.set_exit_on_close(False)
            conn.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus",
                           "org.freedesktop.DBus", "RequestName",
                           GLib.Variant("(su)", (_PORTAL, 4)), None,
                           Gio.DBusCallFlags.NONE, 1000, None)
            self.conn = conn
            info = Gio.DBusNodeInfo.new_for_xml(_XML)
            self.info = info
            conn.register_object(_PATH, info.interfaces[0], self.call, self.prop, None)
            self.ready.set()
            while not self.stop.is_set():
                while ctx.pending():
                    ctx.iteration(False)
                time.sleep(.005)
        except BaseException as exc:
            self.error = exc
            self.ready.set()
        finally:
            if conn is not None:
                conn.close_sync(None)
            ctx.pop_thread_default()
            self.ended.set()

    def prop(self, _conn, _sender, _path, _interface, prop):
        return GLib.Variant("u", {"version":6, "AvailableSourceTypes":3,
                                  "AvailableCursorModes":1}[prop])

    def call(self, conn, sender, path, interface, method, value, invocation):
        self.methods.append((interface, method, value.unpack()))
        try:
            if method == "Close":
                if interface == _SESSION:
                    self.session_close += 1
                    if self.mode == "close_error":
                        invocation.return_dbus_error("org.freedesktop.DBus.Error.Failed", "fixture")
                        return
                    conn.emit_signal(sender, path, _SESSION, "Closed", GLib.Variant("(a{sv})", ({},)))
                else:
                    self.request_close += 1
                invocation.return_value(GLib.Variant("()", ()))
                return
            if method == "OpenPipeWireRemote":
                self.got_remote.set()
                if self.mode == "held_remote":
                    self.pending_remote=invocation
                    return
                fds=Gio.UnixFDList.new()
                index=fds.append(self.sockets[0].fileno())
                if self.mode == "extra_fd":
                    fds.append(self.sockets[0].fileno())
                invocation.return_value_with_unix_fd_list(GLib.Variant("(h)", (index,)), fds)
                self.sockets[0].close()  # only receiver's actual transferred FD remains
                return
            args=value.unpack()
            opts=args[-1]
            component=sender[1:].replace(".", "_")
            request=f"{_PATH}/request/{component}/{opts['handle_token']}"
            conn.register_object(request, self.info.interfaces[1], self.call, None, None)
            fields={}
            code=0
            if method=="CreateSession":
                self.session=f"{_PATH}/session/{component}/{opts['session_handle_token']}"
                conn.register_object(self.session, self.info.interfaces[2], self.call, None, None)
                fields["session_handle"]=GLib.Variant("s",self.session)
            elif method=="SelectSources":
                if self.mode=="cancel":
                    code=1
            elif method=="Start":
                fields["streams"]=GLib.Variant("a(ua{sv})", [(37, {
                    "source_type":GLib.Variant("u",1 if self.mode=="monitor" else 2),
                    "pipewire-serial":GLib.Variant("t",4444)})])
            # Response-before-Return is intentional; the original contract
            # requires both exact. Actual bus sends the signal first.
            if self.mode=="held_request" and method=="SelectSources":
                invocation.return_value(GLib.Variant("(o)",(request,)))
                return
            conn.emit_signal(sender,request,_REQUEST,"Response",GLib.Variant("(ua{sv})",(code,fields)))
            invocation.return_value(GLib.Variant("(o)",(request,)))
        except BaseException as exc:
            self.error=exc
            invocation.return_dbus_error("org.freedesktop.DBus.Error.Failed","fixture")

    def lose_name(self):
        # The same real connection loses the well-known name while its unique
        # ID still exists. A transport must not address a replacement.
        self.conn.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus",
                            "org.freedesktop.DBus", "ReleaseName",
                            GLib.Variant("(s)", (_PORTAL,)), None,
                            Gio.DBusCallFlags.NONE,1000,None)

    def close(self):
        self.stop.set()
        self.worker.join(2)
        for sock in self.sockets:sock.close()
        if self.error:raise self.error
        if not self.ended.is_set():raise RuntimeError("fixture did not stop")


@unittest.skipIf(Gio is None or shutil.which("dbus-daemon") is None, "system GDBus unavailable")
class ActualPrivatePortalTransport(unittest.TestCase):
    @contextmanager
    def exchange(self, mode="ok", current=lambda:True):
        # Use only privately spawned local daemon. Never use the workstation's
        # bus, DISPLAY, Portal, compositor, screen, API or real window.
        daemon=subprocess.Popen([shutil.which("dbus-daemon"),"--session","--nofork","--print-address=1"],
                                env={"PATH":"/usr/bin:/bin","HOME":"/nonexistent"},
                                stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        service=transport=None
        try:
            import select
            self.assertTrue(select.select([daemon.stdout],[],[],3)[0],"owned daemon not ready")
            address=daemon.stdout.readline().strip()
            if not address:
                daemon.wait(.5)
                error=daemon.stderr.read(512)
                if "Failed to open socket: Operation not permitted" in error:
                    self.skipTest("owned private bus socket denied by execution environment")
                self.fail("owned private bus did not start")
            self.assertTrue(address.startswith("unix:"))
            service=Fixture(address,mode)
            service.worker.start()
            self.assertTrue(service.ready.wait(2))
            if service.error:raise service.error
            transport=WindowPortalTransport(address=address, parent_window="x11:ab",
                                            deadline=time.monotonic()+10,current=current)
            yield service,transport
        finally:
            try:
                if transport:self.assertTrue(transport.stop())
                if service:service.close()
            finally:
                daemon.terminate()
                try:daemon.wait(2)
                except subprocess.TimeoutExpired:
                    daemon.kill();daemon.wait(2)
                daemon.stdout.close();daemon.stderr.close()

    def wait_retired(self,transport):
        end=time.monotonic()+3
        while time.monotonic()<end and transport.status().phase!="retired":time.sleep(.01)
        self.assertEqual(transport.status().phase,"retired")
        return transport.status()

    def after_fd(self,service):
        service.sockets[1].settimeout(1)
        self.assertEqual(service.sockets[1].recv(1), b"")

    def test_real_transport_window_only_fd_and_remote_close(self):
        with self.exchange() as (service,t):
            t.start()
            self.assertEqual(t.wait_prepared(4).phase,"fd_held")
            self.assertEqual([v[1] for v in service.methods],
                             ["CreateSession","SelectSources","Start","OpenPipeWireRemote"])
            opts=service.methods[1][2][-1]
            self.assertEqual({k:v for k,v in opts.items() if k!="handle_token"},
                             dict(types=2,multiple=False,cursor_mode=1,persist_mode=0))
            self.assertTrue(t.stop())
            status=t.status()
            self.assertTrue(status.session_close_ack)
            self.assertTrue(status.fd_closed)
            self.assertTrue(status.connection_closed)
            self.assertEqual(service.session_close,1)
            self.after_fd(service)
            with self.assertRaises(ProtocolRejected):t.start()

    def test_cancel_or_monitor_reject_never_open_remote_or_retry(self):
        for mode in ("cancel","monitor"):
            with self.subTest(mode=mode),self.exchange(mode) as (service,t):
                t.start();status=self.wait_retired(t)
                self.assertFalse(service.got_remote.is_set())
                self.assertEqual(service.request_close,1)
                self.assertEqual(service.session_close,1)
                self.assertTrue(status.request_close_ack)
                self.assertTrue(status.session_close_ack)
                self.assertEqual([v[1] for v in service.methods].count("CreateSession"),1)

    def test_extra_fd_is_closed_and_no_prepared_publication(self):
        with self.exchange("extra_fd") as (service,t):
            t.start()
            status=self.wait_retired(t)
            self.assertEqual(status.reason,"wrong_remote_reply")
            self.assertTrue(status.session_close_ack)
            self.after_fd(service)

    def test_owner_loss_never_contacts_old_or_replacement_and_closes_fd(self):
        with self.exchange() as (service,t):
            t.start()
            self.assertEqual(t.wait_prepared(4).phase,"fd_held")
            service.lose_name()
            status=self.wait_retired(t)
            self.assertTrue(status.fd_closed)
            self.assertFalse(status.session_close_ack)
            self.assertEqual(service.session_close,0)
            self.after_fd(service)

    def test_stop_before_or_during_request_and_failed_close_are_honest(self):
        with self.exchange(current=lambda:False) as (service,t):
            with self.assertRaises(ProtocolRejected):t.start()
            self.assertEqual(service.methods,[])
        for mode in ("held_request","close_error"):
            with self.subTest(mode=mode),self.exchange(mode) as (service,t):
                t.start()
                if mode=="close_error":
                    self.assertEqual(t.wait_prepared(4).phase,"fd_held")
                else:
                    end=time.monotonic()+3
                    while len(service.methods)<2 and time.monotonic()<end:time.sleep(.01)
                    self.assertEqual(service.methods[-1][1],"SelectSources")
                self.assertTrue(t.stop())
                status=t.status()
                self.assertEqual(service.session_close,1)
                if mode=="close_error":
                    self.assertFalse(status.session_close_ack)
                    self.assertTrue(status.fd_closed)
                    self.after_fd(service)
                else:
                    self.assertTrue(status.request_close_ack)
                    self.assertTrue(status.session_close_ack)
                    self.assertFalse(service.got_remote.is_set())

    def test_scope_withdrawal_retires_without_new_request(self):
        grant=threading.Event();grant.set()
        with self.exchange(current=grant.is_set) as (service,t):
            t.start()
            self.assertEqual(t.wait_prepared(4).phase,"fd_held")
            grant.clear()
            status=self.wait_retired(t)
            self.assertTrue(status.fd_closed and status.session_close_ack)
            grant.set()
            self.assertEqual(t.status().phase,"retired")
            self.after_fd(service)


@unittest.skipIf(Gio is None, "system GDBus unavailable")
class ActualReplyBoundary(unittest.TestCase):
    def reply(self, *, sender=":1.44", serial=9, body=None, fds=()):
        response=Gio.DBusMessage.new()
        response.set_message_type(Gio.DBusMessageType.METHOD_RETURN)
        response.set_sender(sender)
        response.set_reply_serial(serial)
        if body is not None:
            response.set_body(body)
        fdlist=Gio.UnixFDList.new()
        for fd in fds:fdlist.append(fd)
        response.set_unix_fd_list(fdlist)
        return response,fdlist

    def test_no_approved_scope_never_connects_and_cannot_reopen(self):
        # A deliberately fictional address; start is denied before GI or bus
        # activation. No real session bus or socket request can occur.
        t=WindowPortalTransport(address="unix:path=/nonexistent/kouwen-test",
                                parent_window="x11:ab",deadline=time.monotonic()+10,
                                current=lambda:False)
        with self.assertRaises(ProtocolRejected):t.start()
        self.assertEqual(t.status().phase,"retired")
        self.assertTrue(t.stop())
        with self.assertRaises(ProtocolRejected):t.start()

    def test_actual_sender_serial_signature_and_unexpected_fds_close(self):
        good=GLib.Variant("(o)",("/fixture",))
        reply,_=self.reply(body=good)
        self.assertEqual(_receive_reply(reply,":1.44",9,"(o)",lambda:None).unpack(),("/fixture",))
        a,b=socket.socketpair()
        try:
            for kw in (dict(sender=":1.45"),dict(serial=10),dict(body=GLib.Variant("(s)",("x",))),
                       dict()):
                args={"body":good,"fds":[a.fileno()]};args.update(kw)
                reply,fds=self.reply(**args)
                number,=fds.peek_fds()
                with self.assertRaises(ProtocolRejected):
                    _receive_reply(reply,":1.44",9,"(o)",lambda:None)
                self.assertEqual(fds.get_length(),0)
                with self.assertRaises(OSError):os.fstat(number)
            os.fstat(a.fileno())
        finally:
            a.close();b.close()

    def test_actual_remote_reply_same_contract_and_late_veto(self):
        from .test_linux_window_portal_contract import WindowPortalContractTests
        from .linux_window_portal_contract import WindowPortalContract
        helper=WindowPortalContractTests()
        a,b=socket.socketpair()
        self.addCleanup(b.close)
        with a:
            # Use socketpair instead of opening a PipeWire remote. The peer
            # can be absent: the original contract only checks socket type.
            for mode in ("ok","veto","wrong_sender"):
                with self.subTest(mode=mode):
                    c=WindowPortalContract(client=":1.14",service=":1.44",parent_window="x11:ab",
                                           deadline=time.monotonic()+10)
                    try:
                        helper.remote(c)
                        reply,fds=self.reply(sender=":1.45" if mode=="wrong_sender" else ":1.44",
                                             body=GLib.Variant("(h)",(0,)),fds=[a.fileno()])
                        number,=fds.peek_fds()
                        def current():
                            if mode=="veto":raise ProtocolRejected("withdrawn")
                        if mode=="ok":
                            _receive_reply(reply,":1.44",9,"(h)",current,c)
                            self.assertEqual(c.observation().serial,777)
                            os.fstat(number)
                            c.close()
                            self.assertTrue(c.report()["heldFdLocallyClosed"])
                            # Local descriptor retirement alone in the original
                            # contract is not a real remote Close ACK.
                            self.assertFalse(c.report()["remoteCloseVerified"])
                        else:
                            with self.assertRaises(ProtocolRejected):
                                _receive_reply(reply,":1.44",9,"(h)",current,c)
                            self.assertIsNone(c.observation())
                        self.assertEqual(fds.get_length(),0)
                        with self.assertRaises(OSError):os.fstat(number)
                    finally:
                        c.close()



if __name__=="__main__":
    unittest.main()
