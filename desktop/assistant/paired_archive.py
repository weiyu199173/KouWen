"""Explicit, private local archive for the existing paired Desktop launcher.

This is local retention, not a session/permission/capability store. Only a
new empty directory or the exact archive created by this entry is accepted.
No official profile files, existing unrelated DBs, credentials or raw media
are opened by the binding check.
"""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat

from .session import Assistant
from .official_desktop_navigation import _DesktopProfile


_DB = "state.sqlite3"
_BINDING = ".paired-archive-v1"
# Files the original paired Host/SQLite/host_life may leave behind, including
# on abrupt exit. Do not clean them, import other files, or replay old Stop.
_GENERATED = re.compile(
    r"(?:state\.sqlite3(?:-journal|-wal|-shm)?"
    r"|\.dsh-life-[0-9a-f]{32}\.(?:lock(?:-journal|-wal|-shm)?|pulse)"
    r"|\.dsh-veto-[0-9a-f]{32}-[1-9][0-9]{0,15}-(?:pause|stop))\Z")


def _identity(info):
    return info.st_dev, info.st_ino


def _directory(info):
    return (stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) == 0o700)


def _file(info):
    return (stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
            and info.st_nlink == 1 and stat.S_IMODE(info.st_mode) == 0o600)


def _stat(fd, name):
    info = os.stat(name, dir_fd=fd, follow_symlinks=False)
    if not _file(info):
        raise ValueError("unsafe archive file")
    return info


def _binding(profile, directory, database):
    # Bind this exact local archive to the already selected official home
    # and desktop profile instances. The local file has only this digest,
    # not any personal path, selected credential, session ID or task content.
    metadata = (str(profile.home), profile.home_identity, profile.profile_identity,
                directory, database)
    return hashlib.sha256(b"kouwen-paired-archive-v1:"+json.dumps(metadata,
        ensure_ascii=True,separators=(",",":")).encode("ascii")).hexdigest().encode("ascii")+b"\n"


class _Archive:
    def __init__(self, path, profile, fd):
        self.path, self.profile, self.fd = path, profile, fd
        self.identity = _identity(os.fstat(fd))
        self.database = self.marker = None
        self.retired = False

    def current(self):
        if self.retired:return False
        try:
            info = self.path.lstat()
            valid = (_directory(info) and self.path.resolve(strict=True) == self.path
                and _identity(info) == self.identity == _identity(os.fstat(self.fd))
                and self.profile.current())
            if valid and self.database is not None:
                valid = _identity(_stat(self.fd,_DB)) == self.database
            if valid and self.marker is not None:
                valid = _identity(_stat(self.fd,_BINDING)) == self.marker
            if valid:return not self.retired
        except (OSError, ValueError, RuntimeError):
            pass
        # An observed replacement/permission failure cannot be undone into
        # authority by restoring the old path during this launch.
        self.retired = True
        return False


class _ArchiveAssistant(Assistant):
    # Same original Assistant, SQLite schema, Host, delegation and history.
    # Extend the original exact-file check only for this explicit archive.
    def __init__(self, archive):
        self._paired_archive=archive
        super().__init__(archive.path/_DB)

    def _profile_file_current(self, path):
        return (self._paired_archive.current()
                and super()._profile_file_current(path))


@contextmanager
def paired_archive(path, profile):
    """Hold one local-archive lease for the complete native pairing lifespan.

    Linux private-directory flock is a cooperative process exclusion, not an
    isolation claim against arbitrary same-UID programs. Crash releases the
    kernel lock; old task authority still requires its original live Host.
    """
    if (type(profile) is not _DesktopProfile or not profile.current()
            or not isinstance(path,Path) or not path.is_absolute()
            or path.resolve()!=path or path == profile.home
            or path in profile.home.parents or profile.home in path.parents):
        raise ValueError("exact private archive and selected official profile required")
    # Only create the selected leaf. Never create/migrate arbitrary ancestors.
    try:path.mkdir(mode=0o700)
    except FileExistsError:pass
    if path.resolve(strict=True)!=path or not _directory(path.lstat()):
        raise ValueError("unsafe archive directory")
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    archive=app=None
    try:
        info=os.fstat(fd)
        if not _directory(info) or _identity(info)!=_identity(path.lstat()):
            raise ValueError("archive directory changed")
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        archive=_Archive(path,profile,fd)
        if not archive.current():raise ValueError("archive changed")
        names=set(os.listdir(fd))
        # Empty directory is the only new-admission path. A failed/partial
        # prior initialization or unrelated existing files remain untouched.
        if names:
            if not {_BINDING,_DB} <= names:raise ValueError("not a paired archive")
            for name in names:
                if name!=_BINDING and not _GENERATED.fullmatch(name):
                    raise ValueError("unexpected archive file")
                _stat(fd,name)
            archive.database=_identity(_stat(fd,_DB))
            expected=_binding(profile,archive.identity,archive.database)
            archive.marker=_identity(_stat(fd,_BINDING))
            with os.fdopen(os.open(_BINDING,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC,
                                    dir_fd=fd),"rb") as source:
                info=os.fstat(source.fileno())
                if (not _file(info) or _identity(info)!=archive.marker
                        or source.read(len(expected)+1)!=expected):
                    raise ValueError("archive/profile binding mismatch")
        if not names:
            # Never let the generic Assistant open an existing unrelated DB
            # at this name even during first initialization.
            state_fd=os.open(_DB,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,
                             0o600,dir_fd=fd)
            try:
                info=os.fstat(state_fd)
                if not _file(info):raise ValueError("archive DB unsafe")
                archive.database=_identity(info)
            finally:os.close(state_fd)
        if not archive.current():raise ValueError("archive changed")
        app=_ArchiveAssistant(archive)
        opened=_identity(_stat(fd,_DB))
        if app._opened_file_id!=opened or archive.database not in (None,opened):
            raise ValueError("archive DB changed")
        archive.database=opened
        if not names:
            # O_EXCL keeps a partial or conflicting initialization fail closed.
            # Do not overwrite a marker or an existing database.
            with os.fdopen(os.open(_BINDING,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,
                                    0o600,dir_fd=fd),"wb") as target:
                info=os.fstat(target.fileno())
                if not _file(info):raise ValueError("archive binding unsafe")
                archive.marker=_identity(info)
                target.write(_binding(profile,archive.identity,opened))
                target.flush();os.fsync(target.fileno())
            os.fsync(fd)
        if not app._profile_file_current(app.path):
            raise ValueError("archive changed")
        yield app
    finally:
        if archive is not None:archive.retired=True
        try:
            # Normal Host shutdown already closes its exact owner. If startup
            # or the native runner failed, close ONLY this Assistant's own
            # local witness before releasing the directory. No durable Stop
            # retry or fabricated terminal receipt.
            owner=getattr(app,"_dsh_live_creator",None)
            if owner is not None:owner.close()
        finally:os.close(fd)
