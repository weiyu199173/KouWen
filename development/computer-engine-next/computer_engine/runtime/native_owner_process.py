"""Launch the packaged native owner as the App's private inherited-pipe child.

The existing brain is supplied by the parent; this never starts a second brain,
selects a model, opens a microphone or reads another application's credentials.
"""
from __future__ import annotations
import asyncio,hashlib
from pathlib import Path
from .native_control import NativePipeOwner,MAX_CONTROL

def verify_native_executable(path,expected_sha256:str)->Path:
    p=Path(path)
    if not p.is_absolute() or p.is_symlink() or not p.is_file():
        raise ValueError('use the exact packaged native owner executable')
    with p.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
    if digest!=expected_sha256:raise ValueError('native owner artifact digest mismatch')
    return p

class NativeOwnerProcess:
    def __init__(self,process,*,on_event=lambda e:None):
        if process.stdin is None or process.stdout is None:raise ValueError('private inherited streams required')
        self.process=process
        self.owner=NativePipeOwner(process.stdout,process.stdin,on_event=on_event)
        self._exited=asyncio.create_task(process.wait())
    @classmethod
    async def launch(cls,*,executable,expected_sha256,owner_env,selection,on_event=lambda e:None):
        p=verify_native_executable(executable,expected_sha256)
        # The App supplies its existing, verified brain generation. The
        # secret is inherited privately, never serialized in the open message.
        env=dict(owner_env)
        token=env.get('FREEFALL_OWNER_TOKEN','')
        if not isinstance(token,str) or len(token)<32 or env.get('FREEFALL_OWNER_BRAIN')!=selection.get('brain_url'):
            raise ValueError('same existing native owner brain required')
        proc=await asyncio.create_subprocess_exec(str(p),'--owner-pipe',
            stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,env=env,cwd=str(p.parent),limit=MAX_CONTROL+1)
        self=cls(proc,on_event=on_event)
        try:await self.owner.start(**selection)
        except BaseException:
            try:await self.owner.close()
            except (BrokenPipeError,ConnectionError,OSError):pass
            # The launcher retains a real child handle until it has exited.
            # Otherwise a failed Open could abandon a prior native owner.
            await self.wait_exit()
            raise
        return self
    async def wait_exit(self,timeout=None):
        """Actual process exit code, None if still stopping. No force kill."""
        if timeout is None:return await asyncio.shield(self._exited)
        try:return await asyncio.wait_for(asyncio.shield(self._exited),timeout)
        except TimeoutError:return None
    async def close(self,timeout=2.0):
        # Native local Stop and inherited EOF precede waiting for exit.
        try:await self.owner.close()
        except (BrokenPipeError,ConnectionError,OSError):pass
        return await self.wait_exit(timeout)

