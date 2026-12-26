"""Data-free same-login QA exclusion/unknown-release latch, not authority."""
import os
from pathlib import Path
import stat
from desktop.dsh_visual.windows_release import _Marker


class QAPointerRelease(_Marker):
    """Reuse existing native write-ahead identity/no automatic clear.

    Private runtime directory, same uid only; retained across process crashes
    in this login session. Not a system-wide input lock or a device receipt.
    """
    def __init__(self,runtime):
        self.runtime=Path(runtime)
        if not self.runtime.is_absolute():raise ValueError("absolute runtime required")
        super().__init__(self.runtime/"kouwen-owned-pointer-qa")
        self.path=self.root/"native-seat-release.pending"
    @staticmethod
    def _private(path):
        s=path.lstat()
        return stat.S_ISDIR(s.st_mode) and s.st_uid==os.getuid() and not s.st_mode&0o077
    def _root_ok(self,create=False):
        if not self._private(self.runtime):return False
        try:return self._private(self.root)
        except FileNotFoundError:
            if not create:return True
            self.root.mkdir(mode=0o700,exist_ok=True)
            return self._private(self.root)
    def create(self):
        identity=super().create()
        fd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:os.fsync(fd)
        finally:os.close(fd)
        return identity
