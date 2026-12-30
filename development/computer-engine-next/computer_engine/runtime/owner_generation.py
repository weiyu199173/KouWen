"""One parent-owned upstream brain and native client per computer-mode generation.

No credential lookup or existing port/process adoption. The App gives the
selected provider and explicit provider environment, scoped runtime home and
its real desktop environment. The native worker receives no provider key.
"""
from __future__ import annotations
import asyncio, hashlib, secrets, sys
from pathlib import Path
from .native_owner_process import NativeOwnerProcess,NativeOwnerLaunchError
from .native_control import open_control

_NATIVE_ENV = frozenset({
    'HOME','USER','LOGNAME','PATH','LANG','LC_ALL','LC_CTYPE','TZ',
    'DISPLAY','WAYLAND_DISPLAY','XDG_RUNTIME_DIR','XDG_SESSION_TYPE',
    'XDG_CURRENT_DESKTOP','DBUS_SESSION_BUS_ADDRESS','XAUTHORITY',
    'SYSTEMROOT','SystemRoot','WINDIR','TEMP','TMP',
})
def _check_python(path, digest):
    p=Path(path)
    # An installed venv's python can be a symlink; resolve for integrity only.
    # Execute its original path so Python still selects the installed venv.
    if not p.is_absolute() or not p.is_file():raise ValueError('installed brain python required')
    with p.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
    if actual!=digest:raise ValueError('brain python digest mismatch')
    return p

def _spec(value):
    if not isinstance(value,str) or not value or any(c.isspace() for c in value) or value.startswith('-'):
        raise ValueError('explicit upstream provider specification required')
    return value

def _platform_profiles(native_env, brain_env, desktop_env, home, *, windows):
    """Preserve genuine native Windows recipient consent without exposing that
    profile to the isolated brain. No OS environment fallback or consent write."""
    if not windows:
        return
    profile=desktop_env.get('USERPROFILE')
    if not isinstance(profile,str) or not profile:
        raise ValueError('trusted Windows desktop USERPROFILE required')
    native_home=Path(profile)
    if not native_home.is_absolute() or not native_home.is_dir():
        raise ValueError('valid Windows desktop USERPROFILE required')
    if native_home.resolve()==home.resolve():
        raise ValueError('isolated Windows brain runtime home required')
    native_env['USERPROFILE']=str(native_home)
    brain_env['USERPROFILE']=str(home)

class _BrainExitedBeforeNative(RuntimeError):
    """Internal signal; not proof until the exact owned child is reaped."""


class BrainStartupExited(RuntimeError):
    """The original brain exited; it was reaped/drained before any native client launch.

    Only OwnerGeneration's early-listener failure path issues this signal. No
    model request, screen permission or native input has been acquired here.
    """


class OwnerLaunchStageError(RuntimeError):
    """Fixed actual startup stage; unlike BrainStartupExited, not retryable."""
    STAGES=frozenset(("activationBeforeBrain","activationBeforeNative","activationAfterNative",
                      "brainSpawnRuntime","brainWaitRuntime","brainDrainRuntime","nativeLaunchRuntime"))
    def __init__(self,stage):
        if stage not in self.STAGES:raise ValueError("invalid owner launch diagnostic")
        self.stage=stage
        super().__init__(stage)


class OwnerGeneration:
    def __init__(self,brain,stdout_task,client):
        self.brain=brain;self._stdout_task=stdout_task;self.client=client
        self.owner=client.owner
        self._reap_lock=asyncio.Lock()

    @classmethod
    async def launch(cls,*,python,python_sha256,native,native_sha256,
                     runtime_home,desktop_env,provider,decider,provider_env,
                     port,mode,drive_selected=False,display=None,private=None,
                     on_event=lambda e:None,timeout=12.,direct_selection=None,
                     direct_activation_current=None,direct_review=None,local_timing_sink=None,
                     c3_max_actions=None,c3_max_seconds=None):
        if local_timing_sink is not None and (not callable(local_timing_sink) or direct_selection is None):
            raise ValueError("local aggregate timing needs the selected direct owner")
        p=_check_python(python,python_sha256)
        if type(port) is not int or not 1<=port<=65535:raise ValueError('explicit loopback brain port required')
        url=f'ws://127.0.0.1:{port}/v1/session'
        selection=dict(brain_url=url,mode=mode,drive_selected=drive_selected,display=display,private=private)
        if direct_review is not None:selection["direct_review"]=direct_review
        open_control(**selection)
        provider,decider=_spec(provider),_spec(decider)
        if direct_selection is not None:
            from .direct_owner_bootstrap import DirectOwnerSelection,KEY_SLOT,NAME
            from .chained_trial import is_chain_trial,is_c3_trial,is_direct_trial,valid_c3_budget,C3_POINTER_PROFILE
            if (type(direct_selection) is not DirectOwnerSelection or not callable(direct_activation_current)
                    or provider!=NAME or decider!="local"
                    or direct_review is None or direct_review["receiver"]["owner_generation"]!=direct_selection.generation
                    or set(provider_env)!={KEY_SLOT} or not isinstance(provider_env[KEY_SLOT],str) or not provider_env[KEY_SLOT]):
                raise ValueError("explicit reviewed direct first activation and independently configured key required")
            if is_direct_trial(direct_selection.c_trial) and (
                    mode!="drive" or drive_selected is not True or display is None
                    or direct_review["screen"]!="selected-display" or direct_review["input"]!="selected-display"
                    or not direct_review.get("target_signature")):
                raise ValueError("scroll trial requires exact reviewed display Drive")
            if is_c3_trial(direct_selection.c_trial):
                from .native_key_nav import C3_KEY_NAV_PROFILE
                if (direct_review.get("action_profile") not in (C3_POINTER_PROFILE,C3_KEY_NAV_PROFILE) or "c2_focus" in direct_review
                        or direct_selection.c3_action_profile is not None and direct_selection.c3_action_profile!=direct_review["action_profile"]):
                    raise ValueError("exact C3 native action profile required")
            elif ("action_profile" in direct_review
                    or is_chain_trial(direct_selection.c_trial) and direct_review.get("c2_focus") is not True
                    or not is_chain_trial(direct_selection.c_trial) and "c2_focus" in direct_review):
                raise ValueError("exact C2 native focus review required")
            if is_c3_trial(direct_selection.c_trial):
                if (not valid_c3_budget(c3_max_actions,c3_max_seconds)
                        or (c3_max_actions,c3_max_seconds)!=(direct_selection.c3_max_actions,direct_selection.c3_max_seconds)):
                    raise ValueError("exact reviewed C3 launcher resources required")
            elif c3_max_actions is not None or c3_max_seconds is not None:
                raise ValueError("C3 resources only on selected C3 owner")
            if direct_activation_current() is not True:raise OwnerLaunchStageError("activationBeforeBrain")
        elif direct_activation_current is not None or direct_review is not None or c3_max_actions is not None or c3_max_seconds is not None:raise ValueError("missing actual direct owner selection")
        home=Path(runtime_home)
        if not home.is_absolute() or not home.is_dir():
            raise ValueError('dedicated installed engine runtime home required')
        # No os.environ copy; no DSH profile, credential store, remote
        # listening switch, custom arbitrary commands or externally supplied
        # owner token. Provider env comes only from the selected App settings.
        env={k:v for k,v in desktop_env.items() if k in _NATIVE_ENV and isinstance(v,str)}
        native_env=dict(env)
        token=secrets.token_hex(32)
        owner={'FREEFALL_OWNER_TOKEN':token,'FREEFALL_OWNER_BRAIN':url}
        native_env.update(owner)
        brain_env={k:v for k,v in env.items() if k not in ('DISPLAY','WAYLAND_DISPLAY','XAUTHORITY','DBUS_SESSION_BUS_ADDRESS')}
        _platform_profiles(native_env,brain_env,desktop_env,home,windows=sys.platform=='win32')
        for k,v in provider_env.items():
            if not isinstance(k,str) or not isinstance(v,str) or not (k.endswith('_API_KEY') or k.endswith('_BASE_URL') or k.endswith('_API_TOKEN')) or k.startswith('FREEFALL_'):
                raise ValueError('explicit provider key or endpoint variable required')
            brain_env[k]=v
        brain_env.update(HOME=str(home),XDG_CONFIG_HOME=str(home/'config'),XDG_DATA_HOME=str(home/'data'),XDG_CACHE_HOME=str(home/'cache'),**owner)
        if direct_selection is not None:
            from .direct_owner_bootstrap import DIRECT_MARKER,GENERATION_SLOT,CLOCK_SLOT,CAP_SLOT,TRIAL_SLOT,C3_ACTION_SLOT,C3_SECONDS_SLOT,C3_PROFILE_SLOT
            if local_timing_sink is not None:
                from .direct_timing import MARKER
                brain_env[MARKER]="1"
                # Nonsecret, explicit measurement-only native flag. It is
                # deliberately not inherited from desktop_env.
                native_env["KOUWEN_LOCAL_PORTAL_REPORT_V1"]="1"
            brain_env.update({DIRECT_MARKER:"1",GENERATION_SLOT:str(direct_selection.generation),CLOCK_SLOT:direct_selection.clock_ref,CAP_SLOT:str(direct_selection.max_tokens)})
            if direct_selection.c_trial is not None:brain_env[TRIAL_SLOT]=direct_selection.c_trial
            if is_c3_trial(direct_selection.c_trial):
                if desktop_env.get("KOUWEN_CORE_METRICS")=="1":
                    native_env["KOUWEN_CORE_METRICS"]="1"
                brain_env[C3_ACTION_SLOT]=str(c3_max_actions)
                brain_env[C3_SECONDS_SLOT]=str(c3_max_seconds)
                if direct_selection.c3_action_profile is not None:brain_env[C3_PROFILE_SLOT]=direct_selection.c3_action_profile
            if direct_activation_current() is not True:raise OwnerLaunchStageError("activationBeforeBrain")
        args=(str(p),'-I','-B','-m','freefall','serve','--host','127.0.0.1',
              '--port',str(port),f'--provider={provider}',f'--decider={decider}',
              '--stt=off','--only-named-hosted')
        try:
            brain=await asyncio.create_subprocess_exec(*args,stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL,
                env=brain_env,cwd=str(home))
        except RuntimeError:raise OwnerLaunchStageError("brainSpawnRuntime") from None
        ready=asyncio.get_running_loop().create_future()
        prefix=f'brain listening on {url} '.encode()
        async def consume():
            try:
                while True:
                    line=await brain.stdout.readline()
                    if not line:break
                    # Official CLI emits this only after the real listeners
                    # bound. Never probe/use an arbitrary existing process.
                    if line.startswith(prefix) and not ready.done():ready.set_result(True)
                    elif local_timing_sink is not None and ready.done():
                        from .direct_timing import checked_summary
                        summary=checked_summary(line)
                        if summary is not None:
                            try:local_timing_sink(summary)
                            except Exception:pass  # diagnostic cannot own or block release
            finally:
                if not ready.done():ready.set_exception(_BrainExitedBeforeNative('brain exited before listening'))
        drain=asyncio.create_task(consume())
        stage="brainWaitRuntime"
        try:
            await asyncio.wait_for(asyncio.shield(ready),timeout)
            if brain.returncode is not None:raise _BrainExitedBeforeNative('brain exited before native launch')
            if direct_selection is not None and direct_activation_current() is not True:
                raise OwnerLaunchStageError("activationBeforeNative")
            stage="nativeLaunchRuntime"
            client=await NativeOwnerProcess.launch(executable=native,expected_sha256=native_sha256,
                owner_env=native_env,selection=selection,on_event=on_event)
            generation=cls(brain,drain,client)
            if local_timing_sink is not None:
                # Explicit opt-in, original verified subprocess handles only.
                # Not exported over native IPC; not a task or permission grant.
                generation.owner._kouwen_timing_children=(brain,client.process)
            if direct_selection is not None and direct_activation_current() is not True:
                try:closed=await generation.close()
                except (OSError,RuntimeError):closed=None
                if closed is None:
                    # A veto cannot abandon a still-live native child.
                    # Keep this same owner handle through actual reaping;
                    # launcher remains busy and no replacement is possible.
                    await generation.wait_exit()
                raise OwnerLaunchStageError("activationAfterNative")
            return generation
        except BaseException as exc:
            if not ready.done():ready.cancel()
            if await cls._terminate_owned(brain,timeout=2.) is None:
                await brain.wait()
            try:await drain
            except RuntimeError:raise OwnerLaunchStageError("brainDrainRuntime") from None
            # Proven startup-only failure, never a guess from an arbitrary
            # RuntimeError message. Both raising sites above precede native
            # launch; our child is now actually reaped and its pipe drained.
            if type(exc) is _BrainExitedBeforeNative and brain.returncode is not None and drain.done():
                raise BrainStartupExited("Brain exited before native launch") from None
            if isinstance(exc,RuntimeError) and not isinstance(exc,(OwnerLaunchStageError,NativeOwnerLaunchError)):
                raise OwnerLaunchStageError(stage) from None
            raise

    @staticmethod
    async def _terminate_owned(proc,timeout):
        # Process handle belongs to the child we spawned, never name/PID/port
        # discovery. Normal termination only; leave a delayed process visible.
        if proc.returncode is None:
            try:proc.terminate()
            except ProcessLookupError:pass
        try:return await asyncio.wait_for(proc.wait(),timeout)
        except TimeoutError:return None

    async def _retire_brain(self):
        async with self._reap_lock:
            # Native input release/offline local Stop precedes brain shutdown.
            return await self._terminate_owned(self.brain,timeout=2.)

    async def wait_exit(self,timeout=None):
        code=await self.client.wait_exit(timeout)
        if code is None:return None
        if await self._retire_brain() is None:
            # App may continue ordinary work but not create a second owner
            # until this same process is really reaped.
            if timeout is not None:return None
            await self.brain.wait()
        await self._stdout_task
        return code

    async def close(self,timeout=2.):
        code=await self.client.close(timeout)
        if code is None:return None
        return await self.wait_exit(timeout)
