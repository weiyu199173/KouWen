"""KouWen's direct official whole-final ASR, independent of DSH.

Only the exact original ContinuousSpeechSource's sealed segment, on an active
explicit direct-ASR scope, can issue one POST. A returned string is not a
ListeningFinal, model answer, task or execution grant; the original source
creates/claims its own receipt. No media, credential or provider error is
written to disk, IPC, stdout or a second provider.
"""
from dataclasses import dataclass, field
from hashlib import sha256
from http.client import HTTPSConnection
from io import BytesIO
import json
import math
import socket
import ssl
from threading import Event, Lock, Thread, Timer
import time
import unicodedata
import uuid
import wave

from .ordinary_audio_consent import ListeningFixtureApproval, ListeningSegment, _ListeningGeneration
from .persistent_interaction_consent import InteractionReceiver

HOST = "api.deepseek.com"
PORT = 443
PATH = "/v1/tools/asr"
ENDPOINT = "https://" + HOST + PATH
# Public stable route/format identity only. Never a hash of the selected key.
CONFIGURATION = sha256(b"kou-wen:direct-official-asr:v1:api.deepseek.com/v1/tools/asr:pcm16le-16000-mono:final-only").hexdigest()
TIMEOUT = 30.0
MAX_RESPONSE = 64 * 1024
MAX_PCM = 666 * 960  # original continuous listening cap, below official 120s/8MiB
POLL = .05


def direct_recipient():
    return InteractionReceiver("deepseek-direct-asr", ENDPOINT, CONFIGURATION)


def _valid_key(key):
    return (type(key) is str and 0 < len(key) <= 4096 and key.isascii()
            and all(33 <= ord(c) <= 126 for c in key))


def _multipart(pcm):
    if type(pcm) is not bytes or not 0 < len(pcm) <= MAX_PCM or len(pcm) % 960:
        raise ValueError("invalid complete segment")
    out = BytesIO()
    with wave.open(out, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(pcm)
    # Same one-file contract as the installed RC.1 ASR provider, not a
    # sequence of overlapping prefix uploads or a streaming ASR protocol.
    boundary = "kouwen-speech-" + uuid.uuid4().hex
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="recording.wav"\r\n'
            'Content-Type: audio/wav\r\n\r\n').encode("ascii") + out.getvalue() + f"\r\n--{boundary}--\r\n".encode("ascii")
    return body, "multipart/form-data; boundary=" + boundary


def _pairs(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate response field")
    return result


def _invalid_constant(_):
    raise ValueError("invalid JSON constant")


def _parse(raw, key):
    # Actual official RC.1 speech-to-text-deepseek/lib/index.js:
    # recognized = z.object({text: z.string(), duration_ms: z.number().optional()})
    # request_id is NOT required. Optional metadata does not become output.
    if not 0 < len(raw) <= MAX_RESPONSE:
        return None
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_invalid_constant)
        if type(obj) is not dict or "error" in obj:
            return None
        if "duration_ms" in obj and (type(obj["duration_ms"]) not in (int, float)
                                     or not math.isfinite(obj["duration_ms"]) or obj["duration_ms"] < 0):
            return None
        text = obj.get("text")
        if (type(text) is not str or not text.strip() or len(text) > 2000
                or any(unicodedata.category(c).startswith("C") or unicodedata.category(c) in ("Zl", "Zp") for c in text)
                or key in text):
            return None
        return text
    except (ValueError, TypeError, UnicodeError, OverflowError, RecursionError):
        return None


def _remaining(deadline):
    left = deadline - time.monotonic()
    if not math.isfinite(left) or left <= 0:
        raise TimeoutError
    return left


def _tls_context():
    # create_default_context() honors SSLKEYLOGFILE in the environment.
    # Opt out of TLS secret logging while keeping normal system trust and SNI.
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_default_certs()
    return ctx


def _shutdown(sock):
    if sock is None:
        return
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    try:
        sock.close()
    except OSError:
        pass


@dataclass(eq=False, repr=False)
class _Attempt:
    cancelled: Event = field(default_factory=Event)
    socket: object = None


class _Resolver:
    """An OS DNS lookup can block longer than a socket timeout.

    Only a fixed public hostname/port is resolved by this daemon, never a
    speech segment or key. The caller's absolute budget and cancellation
    still hold. Reuse any in-progress lookup within this adapter so slow DNS
    cannot accumulate lookup workers over successive segments.
    """
    def __init__(self):
        self._lock = Lock()
        self._pending = None

    def resolve(self, deadline, current):
        with self._lock:
            if self._pending is None:
                done, addresses = Event(), []
                self._pending = (done, addresses)

                def lookup():
                    try:
                        addresses.extend(socket.getaddrinfo(HOST, PORT, type=socket.SOCK_STREAM))
                    except Exception:
                        pass
                    finally:
                        done.set()
                        with self._lock:
                            self._pending = None

                Thread(target=lookup, daemon=True).start()
            else:
                done, addresses = self._pending
        while current() and not done.wait(min(POLL, _remaining(deadline))):
            pass
        if current() and done.is_set() and addresses:
            return tuple(addresses)
        raise TimeoutError


class _FixedConnection(HTTPSConnection):
    """One explicit HTTPS connection; never proxy, redirect or auto-reopen."""
    def __init__(self, resolver, deadline, current, attach):
        super().__init__(HOST, PORT, timeout=_remaining(deadline), context=_tls_context())
        self.set_debuglevel(0)
        self.auto_open = 0  # never reconnect if Stop closed the original socket
        self._resolver, self._deadline, self._current, self._attach = resolver, deadline, current, attach

    def connect(self):
        # Only TCP address selection can fail before any request bytes exist.
        # No second TCP/TLS connection after the first successful TCP connect.
        for family, kind, proto, _, address in self._resolver.resolve(self._deadline, self._current):
            if not self._current():
                raise OSError
            raw = socket.socket(family, kind, proto)
            if not self._attach(raw):
                raise OSError
            try:
                raw.settimeout(_remaining(self._deadline))
                raw.connect(address)
            except OSError:
                _shutdown(raw)
                continue
            try:
                if not self._current():
                    raise OSError
                tls = self._context.wrap_socket(raw, server_hostname=HOST, do_handshake_on_connect=False)
                if not self._attach(tls):
                    raise OSError
                self.sock = tls
                tls.settimeout(_remaining(self._deadline))
                tls.do_handshake()
                if not self._current():
                    raise OSError
                return
            except BaseException:
                _shutdown(self.sock)
                _shutdown(raw)
                raise
        raise OSError


def _read_response(response, sock, deadline, current, key):
    if response.status != 200:
        return None  # no redirects, retry or provider error text
    headers = {}
    for name, value in response.getheaders():
        name = name.lower()
        if name not in ("content-type", "content-length", "content-encoding", "transfer-encoding"):
            continue
        if name in headers or any(ord(c) < 32 or ord(c) == 127 for c in value):
            return None
        headers[name] = value.strip().lower()
    ct = [x.strip() for x in headers.get("content-type", "").split(";")]
    if ct not in (["application/json"], ["application/json", "charset=utf-8"], ["application/json", 'charset="utf-8"']):
        return None
    if headers.get("content-encoding", "identity") != "identity":
        return None
    length, transfer = headers.get("content-length"), headers.get("transfer-encoding")
    expected = None
    if length is not None:
        if transfer is not None or not length.isascii() or not length.isdecimal() or len(length) > 5:
            return None
        expected = int(length)
        if not 0 < expected <= MAX_RESPONSE:
            return None
    elif transfer != "chunked":
        return None
    data = bytearray()
    while expected is None or len(data) < expected:
        if not current():
            return None
        sock.settimeout(_remaining(deadline))
        limit = MAX_RESPONSE + 1 - len(data)
        if expected is not None:
            limit = min(limit, expected - len(data))
        chunk = response.read1(min(4096, limit))
        if not chunk:
            break
        data.extend(chunk)
        if len(data) > MAX_RESPONSE:
            return None
    if not current() or expected is not None and expected != len(data):
        return None
    # http.client only sets the remaining length to zero/None after the actual
    # final framing. It throws on truncated chunked transfer decoding.
    return _parse(data, key)


class DirectListeningAsrAccess:
    def __init__(self, approval, owner, key):
        a = getattr(approval, "activation", None)
        if (type(approval) is not ListeningFixtureApproval or approval.real is not True
                or getattr(approval, "direct_asr", None) is not True or approval.native_link is not None
                or a is None or a.scope.audio_receiver != direct_recipient()
                or not approval.authority_current(owner) or not _valid_key(key)):
            raise ValueError("exact direct ASR approval and current credential required")
        self._approval, self._owner, self._key = approval, owner, key
        self._lock = Lock()
        self._active = self._last = None
        self._closed = False
        self._resolver = _Resolver()

    def provider_ready(self):
        return (not self._closed and _valid_key(self._key)
                and self._approval.current(self._owner)
                and self._approval.activation.scope.audio_receiver == direct_recipient())

    def _cancel(self, attempt):
        with self._lock:
            if self._active is not attempt:
                return
            attempt.cancelled.set()
            sock = attempt.socket
        _shutdown(sock)

    def _attach(self, attempt, sock):
        with self._lock:
            accepted = self._active is attempt and not self._closed and not attempt.cancelled.is_set()
            if accepted:
                attempt.socket = sock
        if not accepted:
            _shutdown(sock)
        return accepted

    def retire(self):
        with self._lock:
            self._closed = True
            self._key = None
            attempt = self._active
        if attempt is not None:
            self._cancel(attempt)

    def __call__(self, segment, source_current):
        from desktop.voice.continuous import ContinuousSpeechSource

        if type(segment) is not ListeningSegment or not callable(source_current):
            return None
        source = segment.source
        lease = getattr(source, "_listening", None)
        if (type(source) is not ContinuousSpeechSource or type(lease) is not _ListeningGeneration
                or lease._source is not source or lease.approval is not self._approval
                or source._stream_transcribe is not self or source._listening_owner is not self._owner
                or segment.generation != lease.generation or type(segment.pcm) is not bytes
                or not 0 < len(segment.pcm) <= MAX_PCM or len(segment.pcm) % 960):
            return None

        def source_live():
            try:
                return (self.provider_ready() and lease.current(self._owner)
                        and source.listening_segment_current(self._owner, segment) is True
                        and source_current() is True)
            except Exception:
                return False

        if not source_live() or not self._approval.authority_current(self._owner):
            return None
        order = (segment.generation, segment.epoch, segment.ordinal)
        attempt = _Attempt()
        with self._lock:
            last = self._last
            if (self._closed or self._active is not None or last is not None and
                    (order[0] < last[0] or order[0] == last[0] and (order[1] != last[1] or order[2] <= last[2]))):
                return None
            # Consume before DNS/POST, including uncertain/failed attempts.
            self._active, self._last = attempt, order
            key = self._key
        try:
            if not lease.register_transport(self._owner, source, attempt, lambda: self._cancel(attempt)):
                return None
            deadline = min(lease.deadline, time.monotonic() + TIMEOUT)

            def current():
                return (not attempt.cancelled.is_set() and time.monotonic() < deadline
                        and source_live() and not attempt.cancelled.is_set() and time.monotonic() < deadline)

            return self._exchange(attempt, segment.pcm, key, deadline, current)
        except Exception:
            return None
        finally:
            lease.clear_transport(self._owner, source, attempt)
            _shutdown(attempt.socket)
            with self._lock:
                if self._active is attempt:
                    self._active = None

    def _exchange(self, attempt, pcm, key, deadline, current):
        body, content_type = _multipart(pcm)
        if not current():
            return None
        conn = None
        done = Event()

        def watch():
            while not done.wait(POLL):
                if not current():
                    self._cancel(attempt)
                    return

        timer = Timer(_remaining(deadline), lambda: self._cancel(attempt))
        timer.daemon = True
        watcher = Thread(target=watch, daemon=True)
        try:
            timer.start()
            watcher.start()
            conn = _FixedConnection(self._resolver, deadline, current,
                                    lambda sock: self._attach(attempt, sock))
            conn.connect()
            if not current() or not self._approval.authority_current(self._owner) or not current():
                return None
            sock = conn.sock  # keep original even if response detaches conn.sock
            sock.settimeout(_remaining(deadline))
            conn.request("POST", PATH, body=body, headers={
                "Authorization": "Bearer " + key, "Content-Type": content_type,
                "Content-Length": str(len(body)), "Accept": "application/json",
                "Accept-Encoding": "identity", "Connection": "close",
            })
            if not current():
                return None
            sock.settimeout(_remaining(deadline))
            with conn.getresponse() as response:
                result = _read_response(response, sock, deadline, current, key)
            if current() and self._approval.authority_current(self._owner) and current():
                return result
            return None
        finally:
            done.set()
            timer.cancel()
            _shutdown(attempt.socket)
            if conn is not None:
                conn.close()
            if watcher.is_alive():watcher.join(.2)
