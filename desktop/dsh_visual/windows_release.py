"""Windows-specific conservative held-input fence, not an input executor.

A fixed, data-free write-ahead marker is shared across this user's KouWen
profiles and process restarts. It is NOT an effect receipt or permission.
Only the same trusted attempt may clear its own marker after known local UP
submission, or proof that native dispatch never began/never reached DOWN.
No automatic recovery of a marker left by a previous process. No key/point/
goal/model data is serialized. Existing native receiver/owner/receipt and
cross-process desktop lease remain required.
"""
from contextlib import contextmanager
from dataclasses import dataclass
import os
from pathlib import Path
import stat
import threading

_MARKER_NAME="native-windows-release.pending"
_MARKER_BODY=b"kou-wen: native release not yet established\n"
_ACTIONS=frozenset(("click","key","scroll_up","scroll_down"))
_PRESS=frozenset(("click","key"))


def _reparse(info):
    return bool(getattr(info,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0x400))


class _Marker:
    def __init__(self,profile_root):
        self.root=Path(profile_root)
        if not self.root.is_absolute():raise ValueError("absolute private native safety directory required")
        self.path=self.root/_MARKER_NAME

    @staticmethod
    def _directory(path):
        info=path.lstat()
        return stat.S_ISDIR(info.st_mode) and not _reparse(info)

    def _root_ok(self,create=False):
        # This root is the existing app's default *user* directory, not the
        # currently selected project/profile. Reject links/reparse directories.
        if not self._directory(self.root.parent):return False
        try:return self._directory(self.root)
        except FileNotFoundError:
            if not create:return True
            self.root.mkdir(mode=0o700,exist_ok=True)
            return self._directory(self.root)

    def absent(self):
        try:
            if not self._root_ok():return False
            try:self.path.lstat()
            except FileNotFoundError:return True
            return False  # any extant entry (including malformed/link) vetoes
        except OSError:return False

    @staticmethod
    def _identity(info):
        if not stat.S_ISREG(info.st_mode) or _reparse(info) or not info.st_ino:return None
        return info.st_dev,info.st_ino

    def create(self):
        """Exclusive write-ahead marker. Any partial creation remains a veto."""
        if not self._root_ok(create=True):raise OSError("private native safety directory unavailable")
        flags=os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_BINARY",0)
        fd=os.open(self.path,flags,0o600)
        try:
            identity=self._identity(os.fstat(fd))
            if identity is None:raise OSError("native safety marker identity unknown")
            if os.write(fd,_MARKER_BODY)!=len(_MARKER_BODY):raise OSError("native safety marker write incomplete")
            os.fsync(fd)
            if not self.current(identity):raise OSError("native safety marker replaced")
            return identity
        finally:os.close(fd)

    def current(self,identity):
        try:
            return identity is not None and self._root_ok() and self._identity(self.path.lstat())==identity
        except OSError:return False

    def clear_owned(self,identity):
        # Never remove an old, replaced, or otherwise unowned marker. The
        # normal caller also holds the existing process desktop lease. This
        # protects cooperative app instances, not a malicious local account.
        if not self.current(identity):return False
        try:self.path.unlink();return True
        except OSError:return False


@dataclass(slots=True,eq=False)
class _Attempt:
    action:str
    marker_identity:tuple|None
    attempted:bool=False
    in_flight:bool=False
    cleanup_enqueued:bool=False


class WindowsReleaseFence:
    """Process-wide, nonblocking device admission + crash-surviving marker.

    Call guard before current-frame recapture, reserve before the original
    final owner/SQLite writer challenge, and begin_dispatch immediately
    before the existing SendInput. Do not write marker from a final short
    lease or perform native delivery through this class. A sticky unknown
    cannot be cleared by this object, task replacement, or profile switch.
    """
    def __init__(self,profile_root):
        self._marker=_Marker(profile_root)
        self._lock=threading.Lock()
        self._owner=None
        self._attempt=None
        self._blocked=False

    def _owned(self):
        return self._owner is threading.current_thread()

    def available(self):
        if self._blocked:return False
        if self._owned():
            a=self._attempt
            if a is not None:
                return not a.in_flight and (self._marker.current(a.marker_identity)
                    if a.marker_identity is not None else self._marker.absent())
            return self._marker.absent()
        if not self._lock.acquire(blocking=False):return False
        try:return not self._blocked and self._marker.absent()
        finally:self._lock.release()

    @contextmanager
    def guard(self):
        if not self._lock.acquire(blocking=False):
            yield False;return
        try:
            if self._blocked or not self._marker.absent():
                yield False;return
            self._owner=threading.current_thread()
            yield True
        finally:
            self._owner=None
            self._lock.release()

    @contextmanager
    def reserve(self,action):
        if (not self._owned() or self._blocked or self._attempt is not None
                or type(action) is not str or action not in _ACTIONS or not self._marker.absent()):
            yield False;return
        identity=None
        if action in _PRESS:
            try:identity=self._marker.create()
            except Exception:
                # No SendInput attempted; keep any partial/existing marker.
                self._blocked=True
                yield False;return
        a=self._attempt=_Attempt(action,identity)
        try:yield True
        finally:
            # For a press, known exact UP insertion/no DOWN is the only local
            # native result that permits retiring this specific marker.
            if identity is not None:
                if not a.attempted or a.cleanup_enqueued:
                    if not self._marker.clear_owned(identity):self._blocked=True
                else:self._blocked=True
            self._attempt=None

    def begin_dispatch(self,action):
        a=self._attempt
        # The marker was durably created and rechecked by ready() BEFORE
        # the final owner-current assertion. No filesystem call after it.
        if (a is None or not self._owned() or self._blocked or a.action!=action
                or a.attempted):
            raise RuntimeError("Windows native input admission no longer current")
        a.attempted=a.in_flight=True
        return a

    def cleanup_enqueued(self,attempt):
        a=self._attempt
        if (a is not attempt or not self._owned() or not a.in_flight or a.marker_identity is None):
            raise RuntimeError("unowned native release result")
        a.cleanup_enqueued=True

    def end_dispatch(self,attempt):
        a=self._attempt
        if a is not attempt or not self._owned() or not a.in_flight:
            raise RuntimeError("unowned native result")
        a.in_flight=False

    def status(self):
        """Fixed read-only diagnostic state, no device query or effects."""
        if self._blocked:return "release_unknown"
        if not self._lock.acquire(blocking=False):return "busy"
        try:return "available" if self._marker.absent() else "release_unknown"
        finally:self._lock.release()


_DEFAULT_LOCK=threading.Lock()
_DEFAULT=None


def windows_release_fence():
    # All project profiles on the same app user/session use the same guard.
    # No directory created or file written until an already reviewed press.
    global _DEFAULT
    with _DEFAULT_LOCK:
        if _DEFAULT is None:_DEFAULT=WindowsReleaseFence(Path.home()/".xukong-blackhole")
        return _DEFAULT
