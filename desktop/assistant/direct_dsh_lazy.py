"""Source-only lazy D-only official RC1 transport for the original Host.

No ASR, first Brain, task registry, provider, DSH profile discovery or eager
metadata loop. Explicit metadata setup yields an authenticated descriptor
candidate, not permission. A future reviewed D-enabled native scope and the
original Host's exact claimed D target are required for any actual launch.

The original OfficialFirstDshOwner owns Session creation/revision/receipt
CAS; OfficialOwnerAccess remains the only signed goal/observe/Stop carrier.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass,field
import hashlib
import os
from pathlib import Path
import secrets
import stat
import subprocess
import threading

from .dsh_reviewed_descriptor import (D_ENDPOINT,D_SELECTION,reviewed_d_descriptor_sha256,
    scope_d_descriptor_sha256,valid_d_workspace_selection)
from .official_desktop_link import OfficialDesktopLink,_kept_dir
from .official_owner_access import OfficialOwnerAccess
from .official_first_dsh import OfficialDshConfiguration,OfficialFirstDshOwner
from .first_decision_host import DshDispatchReceipt,HostFirstTicket
from .official_dsh_observation import unavailable

# Exact official stable RC.1 previously verified AppImage. Not a relaxed
# version matcher and not the old alpha.1 launcher's artifact lock.
RC1_SIZE=411_676_750
RC1_SHA512=("ec1716ae3b53832ffbb05207ea472eb6b65f6e5074ff5560a75a166ad24bc8ae3d066390c2a61ad2b63fea264235345d4afaaea4e3534ef9be76a571eec204c6")
from desktop.native.input_method_env import DESKTOP_IM_ENV_KEYS
_DESKTOP_ALLOWED=("PATH","HOME","USERPROFILE","SHELL","LANG","LANGUAGE","LC_ALL",
    "XDG_RUNTIME_DIR","XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_CACHE_HOME","XDG_STATE_HOME",
    "XDG_CURRENT_DESKTOP","XDG_SESSION_TYPE","WAYLAND_DISPLAY","DISPLAY","XAUTHORITY",
    "DBUS_SESSION_BUS_ADDRESS",*DESKTOP_IM_ENV_KEYS)
_DECLINED={"status":"not_admitted","session_ref":None,"proof":None}


@dataclass(frozen=True,slots=True,repr=False)
class DshSetupSelection:
    workspace_id:str
    workspace_path:str
    agent_preset:str
    def __post_init__(self):
        # No default workspace, model or discovery of user DSH home.
        if not valid_d_workspace_selection(self.workspace_id,self.workspace_path,self.agent_preset):
            raise ValueError("explicit selected workspace and preset required")

    def describe_fields(self,receiver):
        if type(receiver) is not dict or set(receiver)!={"provider","model","reasoningEffort","endpoint","configuration"}:
            raise ValueError("exact official receiver metadata required")
        return dict(workspaceId=self.workspace_id,workspacePath=self.workspace_path,agentPreset=self.agent_preset,
            provider=receiver["provider"],model=receiver["model"],reasoningEffort=receiver["reasoningEffort"])


@dataclass(frozen=True,slots=True,repr=False)
class DshSetupCandidate:
    """The actual selected nonsecret metadata, not a permission/session."""
    config:OfficialDshConfiguration
    digest:str
    def __post_init__(self):
        if type(self.config) is not OfficialDshConfiguration or self.digest!=reviewed_d_descriptor_sha256(self.descriptor()):
            raise ValueError("exact canonical D-only descriptor required")
        if type(self.digest) is not str:raise ValueError("unconfirmed D descriptor")

    def descriptor(self):
        c=self.config
        return dict(workspaceId=c.workspace_id,workspacePath=c.workspace_path,agentPreset=c.agent_preset,
                    provider=c.provider,model=c.model,reasoningEffort=c.reasoning_effort,
                    endpoint=c.endpoint,configuration=c.configuration)

    def selection(self):
        d=self.descriptor()
        return {k:d[k] for k in D_SELECTION}

    @classmethod
    def from_descriptor(cls,d):
        # Only the original signed setup response or a positively verified
        # durable reviewed descriptor may be supplied by the trusted caller.
        digest=reviewed_d_descriptor_sha256(d)
        if digest is None:raise ValueError("invalid actual D descriptor")
        c=OfficialDshConfiguration(d["workspaceId"],d["workspacePath"],d["agentPreset"],
             d["provider"],d["model"],d["reasoningEffort"],d["configuration"],d["endpoint"])
        return cls(c,digest)


def _current(callback):
    try:return callable(callback) and callback() is True
    except Exception:return False


def _link_current(link,digest):
    from .dsh import DshGateway
    try:
        return (type(link) is OfficialDesktopLink and link.native_d_only is True and link.listening_native is False
                and link.d_scope_sha256==digest and not link._cancel.is_set() and _kept_dir(link.root)
                and not DshGateway._natural_leader_exited(link.process))
    except (AttributeError,RuntimeError,OSError,ValueError):return False


def _actual_candidate(access,selection,current):
    if type(access) is not OfficialOwnerAccess or not _current(current):return None
    status=access.status(current)
    if (type(status) is not dict or status.get("first") is not None
            or status.get("dService") is not True or not _current(current)):
        return None
    receiver=status.get("dReceiver")
    try:
        args=selection.describe_fields(receiver)
        d=access.describe_d(args,current)
        if (type(d) is not dict or any(d.get(k)!=v for k,v in receiver.items())
                or any(d.get(k)!=v for k,v in args.items()) or not _current(current)):return None
        return DshSetupCandidate.from_descriptor(d)
    except (TypeError,ValueError,KeyError):return None


async def discover_d_only_setup(access,selection,current):
    """One explicit optional setup action; metadata-only signed pairing.

    No startup is implicit. Return a candidate for native review, never a
    durable approval or bearer capability, and do not create any Session.
    """
    if (type(access) is not OfficialOwnerAccess or type(selection) is not DshSetupSelection
            or not _link_current(access.link,None)):return None
    return await asyncio.to_thread(_actual_candidate,access,selection,
                                   lambda:_link_current(access.link,None) and _current(current))


@dataclass(frozen=True,slots=True,repr=False)
class DOnlyLaunchSelection:
    appimage:Path
    official_home:Path
    runtime_dir:Path
    ozone_platform:str
    def __post_init__(self):
        # Pure syntactic construction; even an A-only process configuring
        # this dormant option never reads the official install or home.
        if (not all(isinstance(p,Path) and p.is_absolute() and ".." not in p.parts
                    for p in (self.appimage,self.official_home,self.runtime_dir))
                or self.ozone_platform not in ("x11","wayland")):
            raise ValueError("explicit official installed selection required")


def _rc1_image_current(path):
    try:
        if path.resolve()!=path or path.is_symlink():return False
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        with os.fdopen(fd,"rb") as f:
            s=os.fstat(f.fileno())
            if not stat.S_ISREG(s.st_mode) or s.st_size!=RC1_SIZE or not s.st_mode&0o111:return False
            if hashlib.file_digest(f,"sha512").hexdigest()!=RC1_SHA512:return False
            now=path.stat()
            return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(
                        now.st_dev,now.st_ino,now.st_size,now.st_mtime_ns,now.st_ctime_ns)
    except (OSError,ValueError):return False


def _existing_owner_directory(path):
    try:
        s=path.lstat()
        return (path.resolve()==path and stat.S_ISDIR(s.st_mode) and not path.is_symlink()
                and s.st_uid==os.getuid())
    except OSError:return False


def d_only_child_environment(selection,root,pair_id,secret,scope_sha256,desktop_env):
    """Whitelist original desktop environment; never inherit KouWen Key."""
    if (type(selection) is not DOnlyLaunchSelection or type(desktop_env) is not dict
            or root!=selection.runtime_dir/("kouwen-dsh-"+pair_id)):
        raise ValueError("exact private launch options required")
    from .dsh_reviewed_descriptor import D_HEX
    if (type(pair_id) is not str or len(pair_id)!=32 or any(c not in "0123456789abcdef" for c in pair_id)
            or type(secret) is not str or not D_HEX.fullmatch(secret)
            or scope_sha256 is not None and (type(scope_sha256) is not str or not D_HEX.fullmatch(scope_sha256))):
        raise ValueError("exact D-only pairing required")
    env={k:desktop_env[k] for k in _DESKTOP_ALLOWED if type(desktop_env.get(k)) is str}
    if env.get("XDG_RUNTIME_DIR")!=str(selection.runtime_dir):raise ValueError("actual selected runtime differs")
    if (selection.ozone_platform=="x11" and (not env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"))
            or selection.ozone_platform=="wayland" and not env.get("WAYLAND_DISPLAY")):
        raise ValueError("actual selected desktop differs")
    env.update(DSH_HOME=str(selection.official_home),DSH_KOUWEN_PAIR_ID=pair_id,DSH_KOUWEN_PAIR_SECRET=secret,
               APPIMAGE_EXTRACT_AND_RUN="1",DSH_KOUWEN_NATIVE_D_ONLY="1")
    if scope_sha256 is not None:env["DSH_KOUWEN_D_SCOPE_SHA256"]=scope_sha256
    return env


class DOnlyPairLauncher:
    """Actual explicit verified RC.1 pairing factory, never eager.

    normal_exit_current: trusted local positive witness existing normal
    official app is fully exited for this selected Home. A plain previously
    opened unpaired app cannot be silently attached/killed/replaced. The
    future native launcher supplies this after one explicit D setup. The
    factory never discovers or reads user's private profile.
    """
    def __init__(self,selection,*,normal_exit_current):
        if type(selection) is not DOnlyLaunchSelection or not callable(normal_exit_current):
            raise ValueError("explicit official D-only launch selection and owner witness")
        self.selection=selection;self._exit=normal_exit_current;self._lock=threading.Lock();self._attempted=False
        self._link=None;self._root_identity=None;self._process=None

    def launch(self,scope_sha256,current):
        with self._lock:
            if self._attempted:return None
            self._attempted=True
        s=self.selection
        if (not _current(current) or not _current(self._exit) or not _rc1_image_current(s.appimage)
                or not _existing_owner_directory(s.official_home) or not _existing_owner_directory(s.runtime_dir)):
            return None
        root=None;process=None
        try:
            # Preserve the original official AppImage Linux sandbox
            # preflight. It is explicit D/setup work, not A/C startup;
            # never fall back to --no-sandbox.
            subprocess.run(["unshare","-Ur","true"],stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL,check=True,timeout=5,
                           env={k:v for k,v in os.environ.items() if k in ("PATH","LANG","LC_ALL")})
            if not _current(current) or not _current(self._exit):return None
            pair_id=secrets.token_hex(16);secret=secrets.token_hex(32)
            root=s.runtime_dir/("kouwen-dsh-"+pair_id)
            root.mkdir(mode=0o700);r=root.lstat();self._root_identity=(r.st_dev,r.st_ino)
            env=d_only_child_environment(s,root,pair_id,secret,scope_sha256,dict(os.environ))
            if not _current(current) or not _current(self._exit) or not _kept_dir(root):return None
            # Same original official AppImage/profile and own new session;
            # never signal another app, nor forward the first/ASR API key.
            process=subprocess.Popen([str(s.appimage),"--ozone-platform="+s.ozone_platform],
                    env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
            with self._lock:self._process=process
            link=OfficialDesktopLink(root,secret,process,native_d_only=True,d_scope_sha256=scope_sha256)
            with self._lock:self._link=link
            return link
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):return None
        finally:
            # Do not signal an official launched application on uncertainty.
            # Only empty private pre-launch scratch may be removed here.
            if root is not None and process is None:
                try:root.rmdir()
                except OSError:pass

    def retire(self):
        # The official workbench and its actual Sessions are independent;
        # retire only this exact private carrier, never its full process.
        with self._lock:link=self._link
        if link is None:return
        link.reset()
        try:
            r=link.root.lstat()
            if _kept_dir(link.root) and (r.st_dev,r.st_ino)==self._root_identity:
                # Leave in-flight exact socket/temporary cleanup to the
                # actual OfficialOwnerAccess lane. No private data touched.
                if any(os.path.lexists(link.root/name) for name in ("grant.json","grant.tmp","bridge.sock")):return
                for f in link.root.iterdir():
                    if not f.name.startswith("used-") or len(f.name)!=69 or any(c not in "0123456789abcdef" for c in f.name[5:]):continue
                    info=f.lstat()
                    if stat.S_ISREG(info.st_mode) and info.st_uid==os.getuid() and info.st_nlink==1 and stat.S_IMODE(info.st_mode)==0o600:
                        f.unlink()
                link.root.rmdir()
        except OSError:pass


class LazyDshOwner:
    """Dormant approved candidate + actual original owner transport.

    review_current(candidate) checks the future independent durable D-only
    scope, never the currently-open microphone generation. candidate_current
    supplied to run_claimed_target authenticates the exact original Host
    claim before D starts. No model selection or task authority here.
    """
    def __init__(self,candidate,*,review_current,launch):
        if type(candidate) is not DshSetupCandidate or not callable(review_current) or not callable(launch):
            raise ValueError("selected D-only descriptor and trusted callbacks required")
        self.candidate=candidate;self._review=review_current;self._launch=launch
        self._guard=threading.RLock();self._prepare=asyncio.Lock()
        self._closed=False;self._attempted=False;self._launch_job=None
        self._link=None;self._access=None;self._live=None

    def _review_current(self):
        try:return self._review(self.candidate) is True
        except Exception:return False

    def candidate_configuration(self):
        # Only an approved candidate to be classified D, not live D readiness.
        # NO official process/status/describe/Session/ASR query on A or C.
        with self._guard:
            if self._closed:return None
        return self.candidate.config if self._review_current() else None

    def _current_access(self,*,attested=True):
        with self._guard:link,access,live,closed=self._link,self._access,self._live,self._closed
        return access if (not closed and type(access) is OfficialOwnerAccess and access.link is link
                          and _link_current(link,self.candidate.digest) and (not attested or live==self.candidate.config)) else None

    def live_configuration(self):
        # The original OfficialFirstDshOwner's actual callback; read only
        # positively attested exact existing pair, no launch or polling.
        return self.candidate.config if self._current_access() is not None else None

    def _remember_launch(self,job):
        try:link=job.result()
        except (Exception,asyncio.CancelledError):return
        if not _link_current(link,self.candidate.digest):return
        access=link.native_owner_access()
        if type(access) is not OfficialOwnerAccess:return
        with self._guard:
            if self._closed:
                link.reset();return
            if self._link is None:self._link=link;self._access=access
            elif self._link is not link:link.reset()

    async def _prepare_claim(self,current):
        # Exactly one attempt in this owner lifetime. Unknown launch/exit
        # never starts a second official workbench automatically.
        async with self._prepare:
            if not _current(current) or not self._review_current():return False
            with self._guard:
                if self._closed:return False
                if self._launch_job is None and not self._attempted:
                    self._attempted=True
                    self._launch_job=asyncio.create_task(asyncio.to_thread(self._launch,self.candidate.digest,current))
                    self._launch_job.add_done_callback(self._remember_launch)
                job=self._launch_job
            if job is not None:
                try:await asyncio.shield(job)
                except asyncio.CancelledError:raise
                except Exception:return False
                self._remember_launch(job)
            access=self._current_access(attested=False)
            if access is None or not _current(current):return False
            c=self.candidate.config
            check=lambda:self._current_access(attested=False) is access and _current(current) and self._review_current()
            # Give the actual selected D priority over an existing remote
            # read-only Session observation, without interrupting Stop or
            # another D submission. Read-only attestation is still real.
            if not await asyncio.to_thread(access.yield_d_observation,check):return False
            actual=await asyncio.to_thread(_actual_candidate,access,DshSetupSelection(c.workspace_id,c.workspace_path,c.agent_preset),check)
            valid=(actual==self.candidate and _current(current) and self._review_current()
                   and self._current_access(attested=False) is access)
            with self._guard:
                valid=valid and not self._closed
                self._live=actual.config if valid else None
            return valid

    async def run_claimed_target(self,owner,ticket,claim,current,*,candidate_current):
        """First invocation after an exact authentic v2 D selected claim.

        candidate_current must attest the original selected ticket/claim and
        independently reviewed D scope without requiring an already-open
        official process. Original _reserve/_target_current recheck actual
        live service and same claim before dispatch; no second authority.
        """
        from computer_engine.runtime.multi_target_wire import VerifiedTargetReceipt
        if (type(owner) is not OfficialFirstDshOwner or type(ticket) is not HostFirstTicket
                or type(claim) is not VerifiedTargetReceipt or not callable(candidate_current)
                or owner._describe!=self.live_configuration or owner._dispatch!=self.dispatch
                or owner._target_current is None or owner.host.assistant is not ticket.profile
                or OfficialFirstDshOwner._keyed_selection(ticket,claim) is None
                or not self.candidate.config.receiver_matches(ticket.scope)):
            return DshDispatchReceipt("not_admitted")
        def eligible():
            try:
                return (current() is True and owner._grant(ticket) is True and self._review_current()
                        and candidate_current(ticket,claim) is True)
            except Exception:return False
        if not eligible() or not await self._prepare_claim(eligible) or not eligible():
            return DshDispatchReceipt("not_admitted")
        return await owner.run_target(ticket,claim,eligible)

    async def dispatch(self,scope,goal,current,*,admit,configuration=None):
        # Reuse original actual official one-use admit/receipt. No launch
        # here (only exact clicked/spoken selected D claim can prepare).
        access=self._current_access()
        if (access is None or scope_d_descriptor_sha256(scope,execution=True)!=self.candidate.digest
                or not self._review_current() or not _current(current)):return dict(_DECLINED)
        return await access.dispatch(scope,goal,lambda:self._current_access() is access and
             self._review_current() and _current(current),admit=admit,configuration=configuration)

    async def observe_d(self,scope,current):
        # Actual previously owned task only; don't reopen an unpaired app.
        access=self._current_access()
        if access is None or scope_d_descriptor_sha256(scope)!=self.candidate.digest or not _current(current):return unavailable()
        return await access.observe_d(scope,lambda:self._current_access() is access and _current(current))

    async def stop_d(self,scope,stop_id,current,*,admit):
        # Stop is the original exact own-task permission, not a new D grant.
        # A withdrawn review never authorizes new dispatch and need not
        # prevent an independently authorized own Stop on an existing pair.
        access=self._current_access()
        if access is None or scope_d_descriptor_sha256(scope)!=self.candidate.digest or not _current(current):
            return unavailable("not_admitted")
        return await access.stop_d(scope,stop_id,lambda:self._current_access() is access and _current(current),admit=admit)

    def original_owner(self,host,*,grant_current,target_current,observation_current,schedule):
        """One existing original official Session owner, no second registry."""
        return OfficialFirstDshOwner(host,describe=self.live_configuration,dispatch=self.dispatch,
             grant_current=grant_current,target_current=target_current,observe=self.observe_d,
             stop=self.stop_d,observation_current=observation_current,schedule=schedule)

    def close(self):
        with self._guard:self._closed=True;self._live=None;link=self._link
        if link is not None:link.reset()
