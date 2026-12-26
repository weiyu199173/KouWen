"""Only a real authorized native parent may request the original Portal store.

No credential/token value is ever read by Python. The worker uses the original
Freefall Store only after proving its actual desktop app identity on the OS.
"""
from dataclasses import dataclass
from pathlib import Path
import hashlib
import os
import stat
import threading

TOKEN='remote-desktop-monitor.token'
_STATES=frozenset(('disabled','unavailable','remembered','remembered_token_sent','not_remembered'))

@dataclass(frozen=True,repr=False)
class PortalRestoreProfile:
    profile: object
    file_id: tuple
    path: Path
    directory: Path
    directory_id: tuple
    revoked: threading.Event

    @staticmethod
    def create(profile):
        # Actual Assistant profile, never a model, renderer, or arbitrary
        # user text path. Different profile incarnations have isolated tokens.
        from desktop.assistant.session import Assistant
        from desktop.assistant.official_memory import ExistingMemoryAssistant,_identity
        if type(profile) not in (Assistant,ExistingMemoryAssistant):return None
        try:
            src=profile.path
            ident=profile._opened_file_id
            if type(profile) is ExistingMemoryAssistant and _identity(src)!=ident:return None
            if (not src.is_absolute() or src.resolve(strict=True)!=src or not profile._profile_file_current(src)
                    or not isinstance(ident,tuple) or len(ident)!=2):return None
            parent=src.parent.stat()
            if not stat.S_ISDIR(parent.st_mode) or parent.st_uid!=os.getuid() or parent.st_mode&0o077:return None
            suffix=hashlib.sha256((str(src)+'\0'+str(ident)).encode()).hexdigest()
            directory=src.parent/('portal-restore-'+suffix)
            directory.mkdir(mode=0o700,exist_ok=True)
            obj=directory.lstat()
            if (directory.resolve(strict=True)!=directory or not stat.S_ISDIR(obj.st_mode)
                    or obj.st_uid!=os.getuid() or obj.st_mode&0o077):return None
            return PortalRestoreProfile(profile,ident,src,directory,(obj.st_dev,obj.st_ino),threading.Event())
        except (OSError,ValueError,RuntimeError):return None

    def current(self):
        try:
            from desktop.assistant.official_memory import ExistingMemoryAssistant,_identity
            if type(self.profile) is ExistingMemoryAssistant and _identity(self.path)!=self.file_id:return False
            d=self.directory
            st=d.lstat()
            return (not self.revoked.is_set() and self.profile._opened_file_id==self.file_id
                    and self.profile._profile_file_current(self.path)
                    and d.resolve(strict=True)==d and stat.S_ISDIR(st.st_mode)
                    and st.st_uid==os.getuid() and not st.st_mode&0o077 and (st.st_dev,st.st_ino)==self.directory_id)
        except (OSError,ValueError,RuntimeError):return False

    def wire_directory(self):
        return str(self.directory) if self.current() else None

    def forget(self, *, revoke=True):
        # Exact fixed filename in the original app's private directory. No
        # reading or exposing the opaque portal token; symlink never followed.
        if revoke:self.revoked.set()
        fd=None
        try:
            fd=os.open(self.directory,os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
            st=os.fstat(fd)
            if st.st_uid!=os.getuid() or st.st_mode&0o077 or (st.st_dev,st.st_ino)!=self.directory_id:return False
            try:os.unlink(TOKEN,dir_fd=fd)
            except FileNotFoundError:pass
            return True
        except OSError:return False
        finally:
            if fd is not None:os.close(fd)
