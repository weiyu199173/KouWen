"""One approved synthetic frame -> read-only decision; no transport or persistence."""
from base64 import b64encode
from dataclasses import dataclass, field
from json import dumps, loads
from re import fullmatch
from struct import unpack
from time import monotonic
from zlib import crc32, decompressobj, error as ZlibError

MAX_PNG = 256 * 1024
MAX_EDGE = 1024
MAX_TEXT = 1024
MAX_REPLY = 768
PNG = b"\x89PNG\r\n\x1a\n"


def _png(data):
    # Deliberately reject metadata, animation, palettes, interlace and WebP.
    # Size and decode are bounded independently, before a data URL is made.
    if type(data) is not bytes or not (45 <= len(data) <= MAX_PNG) or not data.startswith(PNG):
        raise ValueError("unsupported synthetic PNG")
    pos, head, parts = 8, None, []
    while pos + 12 <= len(data):
        size, kind = unpack(">I4s", data[pos:pos + 8])
        stop = pos + size + 12
        if stop > len(data):
            break
        payload = data[pos + 8:stop - 4]
        if crc32(kind + payload) != unpack(">I", data[stop - 4:stop])[0]:
            break
        if head is None and kind == b"IHDR" and size == 13:
            w, h, depth, color, compression, filter_method, interlace = unpack(">IIBBBBB", payload)
            if not (0 < w <= MAX_EDGE and 0 < h <= MAX_EDGE and depth == 8 and
                    color in (2, 6) and compression == filter_method == interlace == 0):
                break
            head = (w * (3 if color == 2 else 4) + 1, h)
        elif head is not None and kind == b"IDAT" and size:
            parts.append(payload)
        elif head is not None and parts and kind == b"IEND" and size == 0 and stop == len(data):
            row, height = head
            expected = row * height
            try:
                z = decompressobj()
                pixels = z.decompress(b"".join(parts), expected + 1)
            except ZlibError:
                break
            if (len(pixels) == expected and z.eof and not z.unconsumed_tail and not z.unused_data
                    and all(pixels[i] <= 4 for i in range(0, expected, row))):
                return
            break
        else:
            break
        pos = stop
    raise ValueError("invalid synthetic PNG")


def _valid_id(value):
    return type(value) is str and fullmatch(r"[A-Za-z0-9_-]{1,48}", value) is not None


def _allowlist(ids):
    if (type(ids) is not tuple or not 1 <= len(ids) <= 16 or
            not all(_valid_id(x) for x in ids) or len(set(ids)) != len(ids)):
        raise ValueError("invalid fixture candidate IDs")


def user_message(frame, text):
    """A serialized user message (not model/backend configuration)."""
    _png(frame)
    if (type(text) is not str or not text.strip() or len(text.encode("utf-8")) > MAX_TEXT
            or any(ord(c) < 32 and c not in "\t\n" for c in text)):
        raise ValueError("invalid short synthetic instruction")
    return dumps({"role": "user", "content": [
        {"type": "text", "text": text},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64encode(frame).decode("ascii")}},
    ]}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


@dataclass(frozen=True, slots=True)
class Stamp:
    source: str
    revision: int
    turn: int  # Host-minted, strictly increasing across sources in this gate.

    def __post_init__(self):
        if (not _valid_id(self.source) or any(type(n) is not int or not 0 < n < 2**53
                                              for n in (self.revision, self.turn))):
            raise ValueError("invalid evidence stamp")


@dataclass(frozen=True, slots=True)
class Decision:
    candidate: str | None
    reason: str


def decode(raw, ids):
    _allowlist(ids)
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_REPLY:
        raise ValueError("invalid decision length")

    def unique(items):
        value = dict(items)
        if len(value) != len(items):
            raise ValueError("duplicate decision field")
        return value

    try:
        value = loads(raw.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, RecursionError) as exc:
        raise ValueError("invalid decision JSON") from exc
    if type(value) is dict and set(value) == {"kind", "candidate", "reason"}:
        kind, candidate, reason = value["kind"], value["candidate"], value["reason"]
        if kind == "candidate" and _valid_id(candidate) and candidate in ids and reason == "visible":
            return Decision(candidate, reason)
        if kind == "wait" and candidate is None and reason in ("ambiguous", "not_visible", "unreadable"):
            return Decision(None, reason)
    raise ValueError("unrecognized decision")


@dataclass(frozen=True, slots=True, eq=False)
class SyntheticFixture:
    """Only from the trusted fixture catalog; never a native capture."""
    stamp: Stamp
    frame: bytes = field(repr=False)
    text: str = field(repr=False)
    candidates: tuple[str, ...]


@dataclass(frozen=True, slots=True, eq=False)
class Grant:
    stamp: Stamp
    deadline: float


@dataclass(frozen=True, slots=True, eq=False)
class Ticket:
    grant: Grant
    candidates: tuple[str, ...]

    @property
    def stamp(self):
        return self.grant.stamp


class DecisionGate:
    """Trusted Host supplies its lock, current stamp and synthetic-only catalog.

    This API is not an HTTP command. The trusted lookup returns a tuple of
    (exact immutable SyntheticFixture, zero-argument live permit), only for
    a human-approved turn from a synthetic catalog, not native capture. The
    permit is state only, latched false on revoke, and does not retain the
    fixture. Permission changes use this lock. A constructed Grant cannot
    substitute for the exact one registered by authorize.
    """
    def __init__(self, lock, current, *, synthetic_lookup=None, enabled=False, clock=monotonic):
        self._lock, self._current, self._clock = lock, current, clock
        self._lookup = synthetic_lookup
        self._enabled = enabled is True
        self._last_turn = 0
        self._draft = self._active = self._body = self._shown = None
        self._taken = self._withdrawn = False

    def _live(self, grant, permit):
        try:
            return (self._clock() < grant.deadline and self._current() == grant.stamp
                    and permit() is True)
        except Exception:
            return False

    def _clear_active(self):
        self._active = self._body = None
        self._taken = self._withdrawn = False

    def _prune(self):
        if self._draft and not self._live(self._draft[0], self._draft[2]):
            self._draft = None
        if self._active and not self._live(self._active[0].grant, self._active[1]):
            if self._taken:
                self._withdrawn = True  # Never revive an observed dead grant.
            else:
                self._clear_active()
        if self._shown and not self._live(self._shown[0].grant, self._shown[1]):
            self._shown = None

    def authorize(self, stamp):
        if not self._enabled or not callable(self._lookup):
            return None
        with self._lock:
            self._prune()
            if (type(stamp) is not Stamp or self._draft or self._active or self._current() != stamp
                    or stamp.turn <= self._last_turn):
                return None
            selected = self._lookup(stamp)
            if type(selected) is not tuple or len(selected) != 2:
                return None
            fixture, permit = selected
            if type(fixture) is not SyntheticFixture or fixture.stamp != stamp or not callable(permit):
                return None
            grant = Grant(stamp, self._clock() + 10)
            if not self._live(grant, permit):
                return None
            self._last_turn = stamp.turn
            self._draft = grant, fixture, permit
            return grant

    def admit(self, grant):
        with self._lock:
            self._prune()
            draft = self._draft
            if not draft or draft[0] is not grant:
                return None
            _, fixture, permit = draft
        try:
            _allowlist(fixture.candidates)
            body = user_message(fixture.frame, fixture.text)
        except ValueError:
            body = None
        with self._lock:
            self._prune()
            if self._draft is not draft:
                return None
            self._draft = None
            if body is None:
                return None
            ticket = Ticket(grant, fixture.candidates)
            self._active, self._body, self._shown = (ticket, permit), body, None
            return ticket

    def take_message(self, ticket):
        """Once-only send admission, not proof of provider receipt."""
        with self._lock:
            self._prune()
            if not self._active or self._active[0] is not ticket or self._taken:
                return None
            self._taken = True
            body, self._body = self._body, None
            return body

    def withdraw(self, capability):
        """Revoke exact local capability; a taken transport occupies until drain."""
        with self._lock:
            if self._draft and self._draft[0] is capability:
                self._draft = None
                return True
            if self._active:
                ticket, _ = self._active
                if (ticket is capability or ticket.grant is capability) and not self._withdrawn:
                    if self._taken:
                        self._withdrawn = True
                    else:
                        self._clear_active()
                    return True
            if self._shown:
                ticket = self._shown[0]
                if ticket is capability or ticket.grant is capability:
                    self._shown = None
                    return True
            return False

    def settle(self, ticket, for_stamp, raw):
        """One confirmed transport drain, with no assertion of remote cancel."""
        if type(ticket) is not Ticket or for_stamp != ticket.stamp:
            return None
        try:
            result = decode(raw, ticket.candidates) if raw is not None else None
        except ValueError:
            result = None
        with self._lock:
            if not self._active or self._active[0] is not ticket or not self._taken:
                return None
            _, permit = self._active
            withdrawn = self._withdrawn
            self._clear_active()
            if withdrawn or result is None or not self._live(ticket.grant, permit):
                return None
            # Ticket, Grant, and permit contain no frame, text, or wire body.
            self._shown = ticket, permit, result
            return True  # Only view() exposes the decision and rechecks permission.

    def view(self):
        with self._lock:
            self._prune()
            return self._shown[2] if self._shown else None
