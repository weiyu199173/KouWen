"""Typed, local-only preparation for the Linux window-share Portal protocol.

No bus connection, Portal invocation, user/OS owner, frame, Surface, input,
remote device, permission, consumer or public launcher is implemented here.
A future separately reviewed adapter must obtain the real native action,
use its own private Gio connection, pin the service unique sender, subscribe
before calls, and continuously deliver its actual lifecycle events.
"""
from dataclasses import dataclass
import os
import re
import secrets
import stat
from threading import RLock
import time


_PORTAL = "org.freedesktop.portal.Desktop"
_PATH = "/org/freedesktop/portal/desktop"
_UNIQUE = re.compile(r":[0-9]+\.[0-9]+")


class ProtocolRejected(PermissionError):
    """The local protocol observation retired; no automatic retry."""


@dataclass(frozen=True)
class StreamObservation:
    # This is not a real window PID, owner, generation or capture permit.
    service: str
    client: str
    session_path: str
    node: int
    serial: int


@dataclass(frozen=True)
class Request:
    method: str
    path: str
    parameters: object


def _gi():
    from gi.repository import Gio, GLib
    return Gio, GLib


def _type(v, signature):
    _, GLib = _gi()
    return (isinstance(v, GLib.Variant) and v.get_type_string() == signature
            and v.get_size() <= 65_536)


def _field(v, key, signature):
    if not _type(v, "a{sv}"):
        raise ProtocolRejected("not_variant_dict")
    # GVariant dictionaries are arrays: duplicate fields are possible on
    # the wire. Never silently let lookup_value pick one of two values.
    if v.n_children() > 64:
        raise ProtocolRejected("too_many_fields")
    seen = set()
    for item in range(v.n_children()):
        name = v.get_child_value(item).get_child_value(0).unpack()
        if name in seen:
            raise ProtocolRejected("duplicate_field")
        seen.add(name)
    result = v.lookup_value(key, None)
    if not _type(result, signature):
        raise ProtocolRejected("absent_or_wrong_field")
    return result


class _LocalFD:
    """Own exactly one local descriptor copy; no consumer or read operation."""
    def __init__(self, number):
        if type(number) is not int or number < 0:
            raise ValueError("invalid_fd")
        self._number = number
        self.closed = False

    def close(self):
        if self._number is not None:
            number, self._number = self._number, None
            try:
                os.close(number)
            except OSError:
                # Unknown close outcome is not a reason to close a possibly
                # recycled descriptor number again.
                self.closed = False
            else:
                self.closed = True


class WindowPortalContract:
    """Observe one exact exchange; local fail-closed state only.

    Tokens/parameters are prepared but not sent. The supplied sender names
    and typed observations do not prove real D-Bus origin on their own.
    """
    def __init__(self, *, client, service, parent_window, deadline):
        now = time.monotonic()
        if (type(client) is not str or not _UNIQUE.fullmatch(client)
                or type(service) is not str or not _UNIQUE.fullmatch(service)
                or service == client
                or type(deadline) not in (int, float)
                or not now < deadline <= now + 120
                or type(parent_window) is not str
                or not re.fullmatch(r"(?:x11:[0-9a-fA-F]+|wayland:[A-Za-z0-9_+=/-]+)",
                                    parent_window)
                or len(parent_window) > 512):
            raise ProtocolRejected("invalid_context")
        self._lock = RLock()
        self._client = client
        self._service = service
        self._parent = parent_window   # chooser parent; never target identity
        self._deadline = deadline
        self._sender_component = client[1:].replace(".", "_")
        session_token = "kw" + secrets.token_hex(16)
        self._session_token = session_token
        self._session = f"{_PATH}/session/{self._sender_component}/{session_token}"
        self._phase = "properties"
        self._pending = None
        self._seen_paths = set()
        self._ack = False
        self._response = None
        self._observation = None
        self._fd = None
        self._reason = None
        self._started_create = False
        self._close_request = None
        self._disposed_fds = 0
        self._unknown_fd_closes = 0

    def _retire(self, reason):
        if self._phase != "retired":
            self._reason = reason
            self._close_request = self._pending.path if self._pending else None
            self._pending = self._response = self._observation = None
            self._phase = "retired"
            if self._fd is not None:
                self._dispose_fd(self._fd)
        return False

    def _dispose_fd(self, fd):
        fd.close()
        if fd.closed:
            self._disposed_fds += 1
        else:
            self._unknown_fd_closes += 1

    def _reject(self, reason):
        self._retire(reason)
        raise ProtocolRejected(reason)

    def _current(self):
        if self._phase == "retired":
            raise ProtocolRejected("retired")
        if time.monotonic() >= self._deadline:
            self._reject("expired")

    def _checked(self, callback):
        try:
            return callback()
        except ProtocolRejected as exc:
            self._retire(str(exc))
            raise
        except Exception:
            self._reject("malformed_observation")

    def properties(self, sender, result):
        """Typed Properties.GetAll reply; require modern strict WINDOW path."""
        with self._lock:
            def apply():
                self._current()
                if self._phase != "properties" or sender != self._service:
                    self._reject("wrong_properties_context")
                if not _type(result, "(a{sv})"):
                    self._reject("wrong_properties_type")
                props = result.get_child_value(0)
                version = _field(props, "version", "u").unpack()
                sources = _field(props, "AvailableSourceTypes", "u").unpack()
                cursor = _field(props, "AvailableCursorModes", "u").unpack()
                if version < 6 or not sources & 2 or not cursor & 1:
                    self._reject("window_serial_or_hidden_cursor_unavailable")
                self._phase = "create"
            self._checked(apply)

    def next_request(self):
        """One expected Request and its exact call parameters, not an RPC."""
        with self._lock:
            self._current()
            if self._pending is not None or self._phase not in ("create", "select", "start"):
                self._reject("unexpected_request")
            _, GLib = _gi()
            token = "kw" + secrets.token_hex(16)
            path = f"{_PATH}/request/{self._sender_component}/{token}"
            if path in self._seen_paths:
                self._reject("request_token_reused")
            self._seen_paths.add(path)
            opts = {"handle_token": GLib.Variant("s", token)}
            if self._phase == "create":
                method = "CreateSession"
                opts["session_handle_token"] = GLib.Variant("s", self._session_token)
                args = GLib.Variant("(a{sv})", (opts,))
                self._started_create = True
            elif self._phase == "select":
                method = "SelectSources"
                opts.update(types=GLib.Variant("u", 2),
                            multiple=GLib.Variant("b", False),
                            cursor_mode=GLib.Variant("u", 1),
                            persist_mode=GLib.Variant("u", 0))
                args = GLib.Variant("(oa{sv})", (self._session, opts))
            else:
                method = "Start"
                args = GLib.Variant("(osa{sv})", (self._session, self._parent, opts))
            self._pending = Request(method, path, args)
            self._ack = False
            self._response = None
            return self._pending

    def request_return(self, sender, value):
        """The method-return object path must match the pre-subscribed one."""
        with self._lock:
            self._current()
            if (sender != self._service or self._pending is None or self._ack
                    or not _type(value, "(o)") or value.unpack()[0] != self._pending.path):
                self._reject("wrong_request_return")
            self._ack = True
            self._finish_response()

    def response(self, sender, path, payload):
        """A signal can arrive before its method returns; never skip that check."""
        with self._lock:
            self._current()
            if (sender != self._service or self._pending is None
                    or path != self._pending.path or self._response is not None
                    or not _type(payload, "(ua{sv})")):
                self._reject("wrong_or_duplicate_response")
            self._response = payload
            self._finish_response()

    def _finish_response(self):
        if not self._ack or self._response is None:
            return
        def apply():
            self._current()
            result = self._response
            response_code = result.get_child_value(0).unpack()
            fields = result.get_child_value(1)
            if response_code != 0:
                self._reject("cancelled_or_failed")
            if self._phase == "create":
                path = _field(fields, "session_handle", "s").unpack()
                if path != self._session:
                    self._reject("wrong_session")
                self._phase = "select"
            elif self._phase == "select":
                self._phase = "start"
            elif self._phase == "start":
                streams = _field(fields, "streams", "a(ua{sv})")
                if fields.lookup_value("restore_token", None) is not None:
                    self._reject("unexpected_restore_token")
                if streams.n_children() != 1:
                    self._reject("not_exactly_one_stream")
                stream = streams.get_child_value(0)
                node = stream.get_child_value(0).unpack()
                metadata = stream.get_child_value(1)
                source_type = _field(metadata, "source_type", "u").unpack()
                serial = _field(metadata, "pipewire-serial", "t").unpack()
                if source_type != 2 or node <= 0 or serial <= 0:
                    self._reject("not_window_or_missing_serial")
                self._observation = StreamObservation(
                    self._service, self._client, self._session, node, serial)
                self._phase = "remote"
            else:
                self._reject("wrong_response_phase")
            self._pending = self._response = None
            self._ack = False
        self._checked(apply)

    def remote_parameters(self):
        """One pending OpenPipeWireRemote call; no actual FD access."""
        with self._lock:
            self._current()
            if self._phase != "remote":
                self._reject("wrong_remote_phase")
            _, GLib = _gi()
            self._phase = "remote_pending"
            return GLib.Variant("(oa{sv})", (self._session, {}))

    def remote_reply(self, sender, value, fd_list):
        """Take ownership of a real Gio.UnixFDList; dispose ALL on rejection.

        No descriptor or readable stream is returned. A socket descriptor
        alone does not establish a restricted PipeWire connection.
        """
        Gio, _ = _gi()
        if not isinstance(fd_list, Gio.UnixFDList):
            with self._lock:
                self._reject("wrong_fd_list")
        # Steal BEFORE the current check so a late reply cannot leak FDs.
        owned = []
        try:
            owned = [_LocalFD(fd) for fd in fd_list.steal_fds()]
            with self._lock:
                self._current()
                if (self._phase != "remote_pending" or sender != self._service
                        or not _type(value, "(h)") or value.unpack()[0] != 0
                        or len(owned) != 1):
                    self._reject("wrong_remote_reply")
                # Only the local descriptor type is checked here. This is
                # neither restricted-core proof nor a frame/owner witness.
                number = owned[0]._number
                if not stat.S_ISSOCK(os.fstat(number).st_mode):
                    self._reject("not_socket")
                os.set_inheritable(number, False)
                self._fd = owned.pop()
                self._phase = "fd_held"
        except ProtocolRejected:
            raise
        except Exception:
            with self._lock:
                self._reject("fd_ownership_unknown")
        finally:
            with self._lock:
                for fd in owned:
                    self._dispose_fd(fd)

    def observation(self):
        """Only a locally held stream observation, not access or authorization."""
        with self._lock:
            self._current()
            if self._phase != "fd_held":
                return None
            return self._observation

    def owner_changed(self, name, old_owner, new_owner):
        with self._lock:
            if name == _PORTAL:
                self._retire("portal_owner_changed")

    def session_closed(self, sender, path, payload):
        with self._lock:
            if sender != self._service or path != self._session or not _type(payload, "(a{sv})"):
                self._retire("untrusted_closed_observation")
            else:
                self._retire("session_closed")

    def close(self):
        with self._lock:
            self._retire("local_stop")

    def report(self):
        """Cleanup intent for a future adapter, not actual remote Close proof."""
        with self._lock:
            if self._phase != "retired" and time.monotonic() >= self._deadline:
                self._retire("expired")
            return {
                "phase": self._phase,
                "reason": self._reason,
                "requestClose": self._close_request,
                "sessionClose": self._session if self._started_create and self._phase == "retired" else None,
                "heldFdLocallyClosed": None if self._fd is None else self._fd.closed,
                "disposedFds": self._disposed_fds,
                "unknownFdCloses": self._unknown_fd_closes,
                "remoteCloseVerified": False,
            }
