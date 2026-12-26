"""Original Portal restore store for the real per-user KouWen desktop app.

The fixed XDG state directory is independent of memories and task archives.
The trusted launcher alone opts in. Python never reads a token value.
Freefall's native worker independently verifies the real desktop app identity
and uses its original Store; actual OS permission or refusal remains final.
"""
from dataclasses import dataclass
from pathlib import Path
import os
import stat
import threading

TOKEN='remote-desktop-monitor.token'
_APP_ID='io.github.weiyu199173.KouWen'
_STATES=frozenset(('disabled','unavailable','remembered','remembered_token_sent','not_remembered'))


def _owned_directory(path, *, private):
    st=path.lstat()
    if (path.resolve(strict=True)!=path or not stat.S_ISDIR(st.st_mode)
            or st.st_uid!=os.getuid() or st.st_mode & (0o077 if private else 0o022)):
        raise ValueError('unproved desktop state directory')
    return st.st_dev,st.st_ino


def _state_directory():
    # This is the process's standard OS user-configuration location, not a
    # caller-supplied path. No selected SQLite/profile path is consulted.
    value=os.environ.get('XDG_STATE_HOME')
    path=Path(value) if value else Path.home()/'.local'/'state'
    if not path.is_absolute() or path.resolve(strict=False)!=path:
        raise ValueError('unproved desktop state root')
    missing=[];existing=path
    while not existing.exists():
        missing.append(existing);existing=existing.parent
    _owned_directory(existing,private=False)
    for part in reversed(missing):
        part.mkdir(mode=0o700,exist_ok=True)
        _owned_directory(part,private=False)
    _owned_directory(path,private=False)
    return path


@dataclass(frozen=True,repr=False)
class PortalRestoreProfile:
    app_directory: Path
    app_directory_id: tuple
    directory: Path
    directory_id: tuple
    revoked: threading.Event

    @staticmethod
    def create():
        try:
            app_directory=_state_directory()/_APP_ID
            app_directory.mkdir(mode=0o700,exist_ok=True)
            app_id=_owned_directory(app_directory,private=True)
            directory=app_directory/'portal-restore'
            directory.mkdir(mode=0o700,exist_ok=True)
            ident=_owned_directory(directory,private=True)
            return PortalRestoreProfile(app_directory,app_id,directory,ident,threading.Event())
        except (OSError,ValueError,RuntimeError):return None

    def _same_directory(self):
        return (_owned_directory(self.app_directory,private=True)==self.app_directory_id
                and _owned_directory(self.directory,private=True)==self.directory_id)

    def current(self):
        try:return not self.revoked.is_set() and self._same_directory()
        except (OSError,ValueError,RuntimeError):return False

    def wire_directory(self):
        return str(self.directory) if self.current() else None

    def forget(self, *, revoke=True):
        # Exact fixed filename in the original app's private directory. No
        # reading or exposing the opaque portal token; symlink never followed.
        if revoke:self.revoked.set()
        fd=None
        try:
            if not self._same_directory():return False
            fd=os.open(self.directory,os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
            st=os.fstat(fd)
            if st.st_uid!=os.getuid() or st.st_mode&0o077 or (st.st_dev,st.st_ino)!=self.directory_id:return False
            try:os.unlink(TOKEN,dir_fd=fd)
            except FileNotFoundError:pass
            return True
        except (OSError,ValueError,RuntimeError):return False
        finally:
            if fd is not None:os.close(fd)
