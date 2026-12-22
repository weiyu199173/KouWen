"""Private Xvfb provenance for repository-owned Linux visual QA, not an input API."""
from dataclasses import dataclass
import os
from pathlib import Path
import re
import shutil
import stat
import sys

_DESKTOP_ENV = frozenset((
    "DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY", "WAYLAND_SOCKET",
    "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR", "XDG_SESSION_TYPE",
))


def without_desktop_session(environ=None):
    return {k: v for k, v in (os.environ if environ is None else environ).items()
            if k not in _DESKTOP_ENV}


@dataclass(frozen=True)
class PrivateFixtureDisplay:
    name: str
    authority: str
    server_pid: int

    def _check_current(self):
        if require_private_xvfb() != self:
            raise RuntimeError("private Xvfb changed during trial")

    def child_env(self):
        self._check_current()
        return dict(without_desktop_session(), DISPLAY=self.name, XAUTHORITY=self.authority)

    def grab(self, box):
        from PIL import ImageGrab

        self._check_current()
        # A named xdisplay deliberately disables Pillow's Linux desktop-tool fallback.
        return ImageGrab.grab(bbox=box, xdisplay=self.name)


def _args(path):
    return tuple(os.fsdecode(item) for item in (path / "cmdline").read_bytes().split(b"\0") if item)


def _display_lock_pid(name, uid):
    # Only a locator; the PID is authenticated against actual process state below.
    fd = os.open(f"/tmp/.X{name[1:]}-lock", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        metadata = os.fstat(fd)
        if metadata.st_uid != uid or not stat.S_ISREG(metadata.st_mode) or not 0 < metadata.st_size <= 32:
            raise ValueError("invalid X server lock")
        pid = os.read(fd, 32).strip()
        if re.fullmatch(rb"[1-9][0-9]{0,9}", pid) is None:
            raise ValueError("invalid X server PID")
        return int(pid)
    finally:
        os.close(fd)


def _xvfb_child(proc, pid, parent, exe, name, authority, uid):
    try:
        child = proc / str(pid)
        if child.stat().st_uid != uid or not (child / "exe").samefile(exe):
            return False
        status = (child / "status").read_text(encoding="ascii")
        if [line.split()[1:] for line in status.splitlines() if line.startswith("PPid:")] != [[str(parent)]]:
            return False
        args = _args(child)
        flags = tuple(zip(args[2:], args[3:]))
        return (args[1:2] == (name,) and ("-nolisten", "tcp") in flags
                and tuple(value for flag, value in flags if flag == "-auth") == (authority,)
                and "-ac" not in args[2:] and "-listen" not in args[2:])
    except OSError:
        # Other short-lived wrapper subprocesses can have exited already.
        return False


def require_private_xvfb():
    """Prove the named display belongs to a same-user sibling started by xvfb-run."""
    message = "private Xvfb launch not verified; no display accessed"
    name = os.environ.get("DISPLAY", "")
    authority = os.environ.get("XAUTHORITY", "")
    if not sys.platform.startswith("linux") or re.fullmatch(r":[1-9][0-9]{0,4}", name) is None:
        raise RuntimeError(message)
    try:
        xvfb, wrapper = shutil.which("Xvfb"), shutil.which("xvfb-run")
        if not xvfb or not wrapper:
            raise RuntimeError(message)
        uid = os.getuid()
        auth = Path(authority)
        metadata = auth.lstat()
        directory = auth.parent.stat()
        if (not auth.is_absolute() or not stat.S_ISREG(metadata.st_mode)
                or metadata.st_uid != uid or directory.st_uid != uid or directory.st_mode & 0o077):
            raise RuntimeError(message)
        proc = Path("/proc")
        parent = os.getppid()
        owner = proc / str(parent)
        if (owner.stat().st_uid != uid
                or os.path.realpath(wrapper) not in (os.path.realpath(a) for a in _args(owner)[:2])):
            raise RuntimeError(message)
        pid = _display_lock_pid(name, uid)
        if not _xvfb_child(proc, pid, parent, xvfb, name, authority, uid):
            raise RuntimeError(message)
    except (OSError, ValueError):
        raise RuntimeError(message) from None
    return PrivateFixtureDisplay(name, authority, pid)
