"""Private D-Bus transport for the existing WINDOW-only Portal contract.

Internal, one-shot source preparation owned by the future native scope runner.
No default caller, environment/bus discovery, public FD, pixel, input, second
workbench or model. A Portal WINDOW serial is not a physical Surface owner.
"""
from dataclasses import dataclass
import math
from threading import Event, Lock, Thread
import time

from .linux_window_portal_contract import (
    ProtocolRejected, WindowPortalContract, _LocalFD, _PATH, _PORTAL, _gi, _type,
)

_DBUS = "org.freedesktop.DBus"
_DBUS_PATH = "/org/freedesktop/DBus"
_SCREENCAST = _PORTAL + ".ScreenCast"
_REQUEST = _PORTAL + ".Request"
_SESSION = _PORTAL + ".Session"
_PROPERTIES = "org.freedesktop.DBus.Properties"


@dataclass(frozen=True)
class PortalTransportStatus:
    """Local observation only, deliberately not a capture or release permit."""
    phase: str
    reason: str | None = None
    request_close_ack: bool | None = None
    session_close_ack: bool | None = None
    fd_closed: bool | None = None
    connection_closed: bool = False
    session_closed_observed: bool = False


def _receive_reply(reply, dest, serial, signature, before_accept, remote_contract=None, *, body_limit=65_536):
    """Validate the actual GDBus reply and consume/close all UnixFDList copies.

    This is the sole acceptance boundary shared by the real transport and
    isolated real-message tests. A method ACK never proves physical release.
    """
    Gio, _ = _gi()
    fds = reply.get_unix_fd_list()
    try:
        value = reply.get_body()
        if (reply.get_sender() != dest or reply.get_reply_serial() != serial
                or reply.get_message_type() != Gio.DBusMessageType.METHOD_RETURN
                or (value.get_type_string() if value is not None else "()") != signature
                or type(body_limit) is not int or body_limit not in (65_536, 4*1024*1024+1024)
                or value is not None and value.get_size() > body_limit):
            raise ProtocolRejected("unexpected_bus_reply")
        if remote_contract is None and fds is not None and fds.get_length():
            raise ProtocolRejected("unexpected_bus_fds")
        before_accept()
        if remote_contract is not None:
            remote_contract.remote_reply(dest, value, fds)
        return value
    finally:
        if fds is not None:
            for number in fds.steal_fds():
                _LocalFD(number).close()


class WindowPortalTransport:
    """Run the original typed contract on one exclusive private GDBus connection.

    The trusted caller must own the existing approved source scope; 'current'
    is its cheap local veto (never a consent creator). No caller obtains a raw
    descriptor or uses a received node/serial as a window identifier. This
    preparation deliberately stops at the Freefall native decoder boundary.
    """

    def __init__(self, *, address, parent_window, deadline, current):
        # No shared bus_get, DBUS_SESSION_BUS_ADDRESS discovery, nonlocal
        # transport, fallback service, activation, or user/model destination.
        now = time.monotonic()
        if (type(address) is not str or not address.startswith("unix:")
                or ";" in address or len(address) > 1024
                or type(deadline) not in (int, float) or not math.isfinite(deadline)
                or not now < deadline <= now + 120 or not callable(current)):
            raise ProtocolRejected("invalid_transport_context")
        self._address, self._parent, self._deadline = address, parent_window, deadline
        self._owner_current = current
        self._stop, self._settled, self._closed = Event(), Event(), Event()
        self._lock = Lock()
        self._thread = None
        self._cancel = None
        self._status = PortalTransportStatus("new")

    def _publish(self, status):
        with self._lock:
            self._status = status

    def status(self):
        with self._lock:
            return self._status

    def _active(self):
        if self._stop.is_set() or time.monotonic() >= self._deadline:
            return False
        try:
            allowed = self._owner_current() is True
        except Exception:
            return False
        return allowed and not self._stop.is_set() and time.monotonic() < self._deadline

    def start(self):
        """Called only after an explicit approved scope, never as a probe."""
        allowed = self._active()
        with self._lock:
            if self._thread is not None or self._stop.is_set():
                raise ProtocolRejected("transport_already_retired")
            if not allowed:
                self._status = PortalTransportStatus("retired", "owner_not_current")
                self._stop.set()
                self._closed.set()
                self._settled.set()
                raise ProtocolRejected("owner_not_current")
            Gio, _ = _gi()
            self._cancel = Gio.Cancellable.new()
            self._thread = Thread(target=self._run, daemon=True,
                                  name="kouwen-private-window-portal")
            self._thread.start()

    def wait_prepared(self, timeout):
        """Bounded status wait; a prepared FD is NOT a usable Surface."""
        if type(timeout) not in (int, float) or not 0 <= timeout <= 120:
            raise ValueError("bad_wait")
        self._settled.wait(timeout)
        return self.status()

    def stop(self):
        """Local veto first, cancel any bus I/O, then bounded owner join.

        A False result means teardown remains unknown. Even True says only the
        transport thread ended; inspect the actual acknowledgements separately.
        There is no running PipeWire worker or input backend here.
        """
        self._stop.set()
        with self._lock:
            cancel, thread = self._cancel, self._thread
            if thread is None:
                self._status = PortalTransportStatus("retired", "stopped_before_start")
                self._settled.set()
                self._closed.set()
        if cancel is not None:
            cancel.cancel()
        if thread is not None:
            thread.join(3.)
            return not thread.is_alive() and self._closed.is_set()
        return True

    def _run(self):
        Gio, GLib = _gi()
        context = GLib.MainContext.new()
        conn = contract = None
        service = None
        owner_changed = False
        closed_observed = False
        subs = []
        reason = None
        request_ack = session_ack = fd_closed = None
        connection_closed = False
        context.push_thread_default()

        def active():
            if not self._active():
                raise ProtocolRejected("scope_stopped_or_expired")
            if owner_changed or conn is not None and conn.is_closed():
                raise ProtocolRejected("portal_origin_lost")

        def drain():
            # Only this private context. Bounded so a flood never extends a
            # grant or prevents checking local Stop and the absolute deadline.
            for _ in range(64):
                if not context.pending():
                    return
                context.iteration(False)
            if context.pending():
                raise ProtocolRejected("portal_event_overflow")

        def call(dest, path, interface, method, body, signature, *, remote=False,
                 cleanup=False):
            if not cleanup:
                active()
            elif conn.is_closed() or owner_changed:
                raise ProtocolRejected("cleanup_origin_lost")
            message = Gio.DBusMessage.new_method_call(dest, path, interface, method)
            message.set_flags(Gio.DBusMessageFlags.NO_AUTO_START)
            if body is not None:
                message.set_body(body)
            end = max(1, min(600, int((self._deadline-time.monotonic())*1000)))
            reply, serial = conn.send_message_with_reply_sync(
                message, Gio.DBusSendMessageFlags.NONE, 600 if cleanup else end,
                None if cleanup else self._cancel)
            def before_accept():
                if not cleanup:
                    drain()
                    active()
            return _receive_reply(reply,dest,serial,signature,before_accept,
                                  contract if remote else None)

        def changed(_conn, sender, path, interface, member, body, *_):
            nonlocal owner_changed
            # Subscribe before GetNameOwner; any transition of this well-known
            # name during the one shot retires it, even a leave-and-return.
            owner_changed = True
            if (contract is not None and sender == _DBUS and path == _DBUS_PATH
                    and interface == _DBUS and member == "NameOwnerChanged"
                    and _type(body, "(sss)") and body.unpack()[0] == _PORTAL):
                contract.owner_changed(*body.unpack())

        def session_closed(_conn, sender, path, _interface, _member, body, *_):
            nonlocal closed_observed
            if (sender == service and path == contract._session and _type(body, "(a{sv})")):
                closed_observed = True
            contract.session_closed(sender, path, body)

        def response(_conn, sender, path, _interface, _member, body, *_):
            nonlocal reason
            try:
                contract.response(sender, path, body)
            except ProtocolRejected as exc:
                reason = str(exc)

        try:
            active()
            # Bounded asynchronous connection establishment: a stale or
            # unresponsive bus must not wedge the source worker on connect.
            connection_result = []
            def connected(_source, handle, *_):
                try:
                    value = Gio.DBusConnection.new_for_address_finish(handle)
                except Exception:
                    connection_result.append(None)
                else:
                    connection_result.append(value)
            Gio.DBusConnection.new_for_address(
                self._address, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT |
                Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
                None, self._cancel, connected, None)
            end = min(self._deadline,time.monotonic()+2.)
            while not connection_result and time.monotonic()<end and self._active():
                drain()
                self._stop.wait(.01)
            if not connection_result or connection_result[0] is None:
                self._cancel.cancel()
                # Finish the cancelled async request if available; never
                # expose a late connection or consider an unobserved close known.
                until=time.monotonic()+.3
                while not connection_result and time.monotonic()<until:
                    drain()
                    time.sleep(.01)
                if connection_result and connection_result[0] is not None:
                    conn=connection_result[0]
                raise ProtocolRejected("private_bus_unavailable")
            conn=connection_result[0]
            conn.set_exit_on_close(False)
            active()
            if not conn.get_unique_name() or not conn.get_capabilities() & Gio.DBusCapabilityFlags.UNIX_FD_PASSING:
                raise ProtocolRejected("private_fd_bus_unavailable")
            subs.append(conn.signal_subscribe(
                _DBUS, _DBUS, "NameOwnerChanged", _DBUS_PATH, _PORTAL,
                Gio.DBusSignalFlags.NONE, changed, None))
            owner = call(_DBUS, _DBUS_PATH, _DBUS, "GetNameOwner",
                         GLib.Variant("(s)", (_PORTAL,)), "(s)")
            service = owner.unpack()[0]
            contract = WindowPortalContract(client=conn.get_unique_name(), service=service,
                                            parent_window=self._parent, deadline=self._deadline)
            subs.append(conn.signal_subscribe(service, _SESSION, "Closed", contract._session,
                                              None, Gio.DBusSignalFlags.NONE, session_closed, None))
            result = call(service, _PATH, _PROPERTIES, "GetAll",
                          GLib.Variant("(s)", (_SCREENCAST,)), "(a{sv})")
            contract.properties(service, result)
            for _ in range(3):
                active()
                request = contract.next_request()
                sub = conn.signal_subscribe(service, _REQUEST, "Response", request.path,
                                            None, Gio.DBusSignalFlags.NONE, response, None)
                subs.append(sub)
                try:
                    result = call(service, _PATH, _SCREENCAST, request.method,
                                  request.parameters, "(o)")
                    contract.request_return(service, result)
                    while contract._pending is not None:
                        active()
                        drain()
                        if contract.report()["phase"] == "retired":
                            raise ProtocolRejected("portal_response_retired")
                        if contract._pending is not None:
                            self._stop.wait(.01)
                    if contract.report()["phase"] == "retired":
                        raise ProtocolRejected("portal_response_retired")
                finally:
                    conn.signal_unsubscribe(sub)
                    subs.remove(sub)
            call(service, _PATH, _SCREENCAST, "OpenPipeWireRemote",
                 contract.remote_parameters(), "(h)", remote=True)
            active()
            if contract.observation() is None:
                raise ProtocolRejected("missing_restricted_remote")
            self._publish(PortalTransportStatus("fd_held"))
            self._settled.set()
            # No decoder/frame until selected physical owner, source timing
            # and joinable decoder lifecycle are proved on this same source.
            while True:
                active()
                drain()
                if contract.report()["phase"] == "retired":
                    break
                self._stop.wait(.02)
        except ProtocolRejected as exc:
            reason = reason or str(exc)
        except Exception:
            reason = reason or "portal_transport_failed"
        finally:
            if contract is not None:
                contract.close()  # closes original held descriptor locally, first.
                report = contract.report()
                fd_closed = report["heldFdLocallyClosed"]
                reason = (report["reason"] if report["reason"] != "local_stop" else reason) or reason
                self._publish(PortalTransportStatus("closing", reason, fd_closed=fd_closed))
                # Cleanup is uncoupled from current permission and its cancelled
                # Gio token. No retry or contacting a replacement owner.
                for key, interface in (("requestClose", _REQUEST), ("sessionClose", _SESSION)):
                    path = report[key]
                    if path is None or key == "sessionClose" and closed_observed:
                        continue
                    ack = False
                    try:
                        drain()
                        # Recheck actual well-known owner via bus daemon, not
                        # a stale caller name; then call pinned unique service.
                        owner = call(_DBUS, _DBUS_PATH, _DBUS, "GetNameOwner",
                                     GLib.Variant("(s)", (_PORTAL,)), "(s)", cleanup=True)
                        if owner.unpack()[0] == service:
                            call(service, path, interface, "Close", None, "()", cleanup=True)
                            ack = True
                            drain()  # exact Session.Closed may accompany the method ACK
                    except Exception:
                        pass
                    if key == "requestClose":
                        request_ack = ack
                    else:
                        session_ack = ack
            if conn is not None:
                try:
                    for sub in subs:
                        conn.signal_unsubscribe(sub)
                    # Cancellation for the private disconnect itself is
                    # independent of the already cancelled operational token.
                    close_cancel=Gio.Cancellable.new()
                    from threading import Timer
                    timer=Timer(.4, close_cancel.cancel)
                    timer.daemon=True
                    timer.start()
                    try:
                        connection_closed=bool(conn.close_sync(close_cancel))
                    finally:
                        timer.cancel()
                except Exception:
                    connection_closed=conn.is_closed()
            context.pop_thread_default()
            self._publish(PortalTransportStatus("retired", reason or "local_stop",
                                                request_ack, session_ack, fd_closed,
                                                connection_closed, closed_observed))
            self._settled.set()
            self._closed.set()
