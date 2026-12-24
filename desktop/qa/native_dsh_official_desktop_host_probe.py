"""One actual official 0.4.0-alpha.1 Desktop + original synthetic Host task.

Only inside a caller-owned network-isolated Linux fixture with a private
mount/home and the existing approved desktop display socket. Requires the
exact checked official preview AppImage, a separate disposable Desktop
profile and an explicit flag. Not an installer, production plugin or real
provider test. No owner credential exchange or second DSH runtime.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import stat
import struct
import subprocess
import sys
import time
from threading import Lock, Thread
from unittest import TestSuite, TextTestRunner

from desktop.assistant.dsh import DshGateway, _AGENT_PACKAGE
from desktop.qa.native_dsh_official_web_host_probe import OriginalSourceWeb, GOAL
from desktop.qa.native_dsh_official_web_probe import _stop_owned

BUILD="30555dc7f7cc1e0e88573621ef7839e155cd7deb"
LENGTH=411320769
SHA512=("08016a7678625a02b691cdc0ca8a6835b361a744697c986bdde653df98bd58f9cd8533865"
        "b4ff2e5ccb0e28ee382f6682b3a5e688eef1ee8ec85480476f014e0")
ORIGIN=re.compile(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})\Z")
READY_KEYS={"kind","nonce","origin","protocol"}


def _isolated_network():
    """Reject an ordinary shell: visible network interfaces must be only lo."""
    if sys.platform!="linux" or os.geteuid()==0:return False
    try:
        if {name for _,name in socket.if_nameindex()}!={"lo"}:return False
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as local:
            flags=struct.unpack_from("H",fcntl.ioctl(local.fileno(),0x8913,
                struct.pack("16s",b"lo")+b"\0"*24),16)[0]
        if flags&0x9!=0x9:return False # IFF_UP and IFF_LOOPBACK
        rows=Path("/proc/self/net/route").read_text().splitlines()[1:]
        return all(x.split()[0]=="lo" and x.split()[1]!="00000000" for x in rows if x.strip())
    except (OSError,IndexError,ValueError):return False


def _artifact(path):
    if not path.is_absolute() or path.is_symlink() or path.resolve()!=path:return None
    try:
        with path.open("rb") as stream:
            before=os.fstat(stream.fileno())
            if (not stat.S_ISREG(before.st_mode) or before.st_size!=LENGTH
                    or not before.st_mode&0o111):return None
            if hashlib.file_digest(stream,"sha512").hexdigest()!=SHA512:return None
            after=os.fstat(stream.fileno())
            current=path.stat()
        def key(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        return key(current) if key(before)==key(after)==key(current) else None
    except OSError:return None


def _pairs(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError("Duplicate private ready field")
        result[k]=v
    return result


def _ready(line,nonce):
    try:
        if type(line) is not bytes or not 0<len(line)<=4096 or not line.endswith(b"\n"):return None
        data=json.loads(line,object_pairs_hook=_pairs)
        if (type(data) is not dict or set(data)!=READY_KEYS or data["kind"]!="ready"
                or data["protocol"]!="official-desktop-alpha1" or type(data["nonce"]) is not str
                or not secrets.compare_digest(data["nonce"],nonce)):return None
        origin=data["origin"];m=ORIGIN.fullmatch(origin) if type(origin) is str else None
        return origin if m is not None and int(m[1])<=65535 else None
    except (TypeError,ValueError,UnicodeError):return None


def _owned_peer(peer,process):
    # The one private official Host is a member of the exact app invocation
    # we started (Popen leader still retained, no PID-only reconnect).
    try:
        pid,uid,_=struct.unpack("3i",peer.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
        return (pid>0 and pid!=process.pid and uid==os.getuid()
            and not DshGateway._natural_leader_exited(process)
            and os.getsid(process.pid)==os.getpgid(process.pid)==process.pid
            and os.getsid(pid)==os.getpgid(pid)==process.pid)
    except (OSError,RuntimeError,ValueError):return False


class _SocketOutput:
    def __init__(self,conn):
        self.conn=conn;self.file=conn.makefile("wb")
    def write(self,data):return self.file.write(data)
    def flush(self):return self.file.flush()
    def close(self):
        # Closing only a makefile while another reference owns the socket
        # would not communicate EOF to the official plugin.
        try:self.conn.shutdown(socket.SHUT_WR)
        except OSError:pass
        self.file.close()


class _StartupObservation:
    """Only fixed content-free native/loader symptoms; never log raw lines."""
    _patterns={
        "sandboxFailure":(b"no usable sandbox",b"running as root without --no-sandbox",b"failed to move to new namespace"),
        "displayFailure":(b"missing x server",b"failed to connect to wayland display",b"failed to connect to wayland",b"failed to initialize wayland"),
        "hostFailure":(b"desktop host failed",b"desktop host exited",b"failed to start the host"),
        "pluginAdmissionRejected":(b"private synthetic desktop bridge required",b"unowned desktop local channel"),
        "pluginLoadFailure":(b"cannot find module",b"cannot find package",b"failed to load plugin"),
    }
    _stages={"environment_rejected","waiting_pipe","ready","owned_pipe","session_created","follow_opened","prompt_accepted",
             "matched_input","matched_answer","completed"}
    def __init__(self):
        self.lock=Lock();self.flags={k:False for k in self._patterns};self.threads=[]
    def attach(self,stream):
        def drain():
            try:
                while True:
                    chunk=stream.readline(8193)
                    if not chunk:break
                    data=chunk.lower()
                    with self.lock:
                        for k,patterns in self._patterns.items():
                            if any(p in data for p in patterns):self.flags[k]=True
            except (OSError,ValueError):pass
            finally:stream.close()
        thread=Thread(target=drain,name="desktop-startup-fixed-observation",daemon=True)
        self.threads.append(thread);thread.start()
    def summary(self,path,process):
        with self.lock:result=dict(self.flags)
        result.update(pluginStage=None,pluginFailed=None,leaderExited=False)
        if process is not None:
            try:result["leaderExited"]=DshGateway._natural_leader_exited(process)
            except (OSError,RuntimeError):pass
        try:
            if not path.is_symlink() and path.stat().st_size<=4096:
                proof=json.loads(path.read_bytes())
                if type(proof) is dict and proof.get("stage") in self._stages and type(proof.get("failed")) is bool:
                    result.update(pluginStage=proof["stage"],pluginFailed=proof["failed"])
                    if proof["stage"]=="environment_rejected":
                        fields=("cwd","home","marker","fakeKey","modelOrigin","electronNode")
                        checks=proof.get("checks")
                        if type(checks) is dict and set(checks)==set(fields) and all(type(checks[k]) is bool for k in fields):
                            result["environmentChecks"]={k:checks[k] for k in fields}
        except (OSError,ValueError,TypeError):pass
        return result


class OriginalSourceDesktop(OriginalSourceWeb):
    fixture_root_parent="/tmp"
    image=None;image_identity=None;observe_seconds=0

    def _desktop_prepare(self,*,hold):
        self.prepare(hold=hold)
        self.desktop_process=None;self.desktop_peer=None;self.desktop_reader=None
        self.gateway_attached=False;self.desktop_origin=None
        self.startup_observation=_StartupObservation()
        self.addCleanup(self._desktop_cleanup)
        try:self._start_desktop()
        except Exception:
            print(json.dumps(dict(desktopStartup=self.startup_observation.summary(self.report_file,self.desktop_process),
                                  realProvider=0,device=0)),flush=True)
            raise

    def _desktop_cleanup(self):
        # Any failure before the original gateway took ownership still has
        # this one explicitly owned group; no orphaned startup process.
        self.access.revoke();self.model.release.set()
        if self.desktop_peer is not None:
            try:self.desktop_peer.shutdown(socket.SHUT_RDWR)
            except OSError:pass
            self.desktop_peer.close()
        if self.desktop_reader is not None:
            try:self.desktop_reader.close()
            except OSError:pass
        if self.desktop_process is None:return
        if self.gateway_attached:
            self._emergency_cleanup()
            self.assertTrue(self.h.dsh.natural_shutdown_confirmed(3),"Desktop group not known inactive")
        else:
            self.assertTrue(_stop_owned(self.desktop_process),"Unclaimed Desktop group not known inactive")

    def _start_desktop(self):
        self.assertTrue(_isolated_network(),"External networking is not isolated")
        self.assertIsNotNone(self.image_identity)
        now=self.image.stat()
        self.assertTrue((now.st_dev,now.st_ino,now.st_size,now.st_mtime_ns,now.st_ctime_ns)==self.image_identity,
                        "Official artifact changed")
        self.assertFalse(self.access.real)
        profile=self.root/"dsh-home"/"profiles"/"desktop"
        profile.mkdir(parents=True,mode=0o700)
        dirs={name:self.root/name for name in ("home","dsh-home","workspace","cache","config","data","tmp","state")}
        dirs["tmp"].mkdir(mode=0o700);dirs["state"].mkdir(mode=0o700)
        path=self.root/"bridge.sock"
        nonce=secrets.token_hex(32)
        origin=f"http://127.0.0.1:{self.model.server_port}"
        plugin=_AGENT_PACKAGE/"experiments/native-workbench/official-desktop-host-bridge.mjs"
        self.assertTrue(plugin.is_file())
        p=[{"id":name,"disabled":True} for name in ("session-title-llm","session-log-deepseek",
           "plugin-package-inventory-deepseek","llm-retry","session-telemetry-otel",
           "desktop-product-telemetry","product-analytics")]+[
           {"id":"web-runtime","config":{"surfaceContext":False,"printUrl":False,"openBrowser":False}},
           {"id":"llm-deepseek","config":{"baseURL":origin,"apiKeyEnv":"DEEPSEEK_API_KEY",
                                        "maxTokens":1024,"reasoningEffort":"off"}},
           {"insert":[{"id":"kouwen-official-desktop-host-bridge-proof","name":plugin.as_uri(),
             "config":{"root":str(self.root),"workspace":str(dirs["workspace"]),
                       "reportFile":str(self.report_file),"socketPath":str(path),
                       "nonce":nonce,"modelOrigin":origin}}]}]
        # Official Desktop initProfile creates its own manifest/bundles,
        # preserving an existing final cordis.patch.yml in this empty QA
        # profile. Never change any installed or ordinary DSH profile.
        patchfile=profile/"cordis.patch.yml"
        patchfile.write_text(json.dumps(p),encoding="utf-8");patchfile.chmod(0o600)
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as listener:
            listener.bind(str(path));path.chmod(0o600);listener.listen(1);listener.settimeout(65)
            env={"PATH":os.defpath,"HOME":str(dirs["home"]),"USERPROFILE":str(dirs["home"]),
                 "DSH_HOME":str(dirs["dsh-home"]),"TMPDIR":str(dirs["tmp"]),"TMP":str(dirs["tmp"]),
                 "TEMP":str(dirs["tmp"]),"XDG_CACHE_HOME":str(dirs["cache"]),
                 "XDG_CONFIG_HOME":str(dirs["config"]),"XDG_DATA_HOME":str(dirs["data"]),
                 "XDG_STATE_HOME":str(dirs["state"]),"DEEPSEEK_API_KEY":"offline-fixture",
                 "DEEPSEEK_BASE_URL":origin,"DSH_TELEMETRY_MODE":"DISABLED","DSH_TELEMETRY_DISABLED":"1",
                 "DSH_PERMISSION_MODE":"read-only","APPIMAGE_EXTRACT_AND_RUN":"1",
                 "DSH_XK_OFFICIAL_DESKTOP_BRIDGE_PROBE":BUILD}
            # Only the pre-approved, outer-isolated local display carrier.
            # No browser credentials, session bus, ambient model keys or
            # user's XDG config/home are inherited.
            self.assertTrue(bool(os.environ.get("XDG_RUNTIME_DIR") and os.environ.get("WAYLAND_DISPLAY")),
                            "Explicit isolated Wayland carrier required")
            for key in ("XDG_RUNTIME_DIR","WAYLAND_DISPLAY","LANG","LC_ALL"):
                if key in os.environ:env[key]=os.environ[key]
            env["XDG_SESSION_TYPE"]="wayland"
            self.desktop_process=subprocess.Popen([str(self.image),"--ozone-platform=wayland"],cwd=dirs["workspace"],env=env,
                stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                close_fds=True,start_new_session=True)
            self.launched.append(self.desktop_process)
            self.startup_observation.attach(self.desktop_process.stdout)
            self.startup_observation.attach(self.desktop_process.stderr)
            peer,_=listener.accept()
            self.desktop_peer=peer
            self.assertTrue(_owned_peer(peer,self.desktop_process),"Desktop peer is not the owned process group")
            peer.settimeout(6)
            reader=peer.makefile("rb");self.desktop_reader=reader
            self.desktop_origin=_ready(reader.readline(4097),nonce)
            self.assertIsNotNone(self.desktop_origin,"No exact private official Desktop ready")
            self.assertTrue(_owned_peer(peer,self.desktop_process))
            peer.settimeout(None)
            # Never accept another peer, stale handshake or alternate token.
            self.desktop_process.stdin=_SocketOutput(peer)
            self.desktop_process.stdout=reader
            print(json.dumps(dict(desktopPrivateReady=True,ownedPeer=True,realProvider=0,device=0)),flush=True)

    def _web_start(self):
        # Gateway's normal current/admit/finish and exact process group
        # ownership stay authoritative. Desktop has already booted without
        # any model request before the original complete synthetic utterance.
        assert not self.gateway_attached and len(self.launched)==1
        assert self.access.real is False and self.access.search_allowed is False and self.access.max_turns==1
        launch=self.access.launch_config()
        assert launch["searchAllowed"] is False
        with self.access._lock:
            grant=self.access._active
            assert grant is not None and grant.token==launch["token"] and grant.scope[1]==1 and grant.goal==GOAL
            self.model.ticket=grant.token;self.model.scope=grant.scope
        assert _owned_peer(self.desktop_peer,self.desktop_process)
        self.gateway_attached=True
        return self.desktop_process

    def test_original_source_official_desktop(self):
        self._desktop_prepare(hold=False)
        self.assertEqual(self.model.attempts,0)
        self._submit_complete_source()
        proof=self._completed_proof()
        self.assertEqual(proof["origin"],self.desktop_origin)
        print(json.dumps(dict(case="same_official_desktop_session",desktopBridgeReady=True,
            sameTaskAndRequest=True,actualFollowTerminal=True,officialListed=True,
            hostReply=1,localDesktopModelAttempts=1,localDesktopModelValidated=1,
            oldRelayMessages=0,realProvider=0,device=0,visibleSessionIndependentlyVerified=False)),flush=True)
        # Optional short observation only of the actual official application
        # window, never a claim that the user saw this session or a new grant.
        until=min(time.monotonic()+self.observe_seconds,self.proof.deadline-1.)
        while time.monotonic()<until and not DshGateway._natural_leader_exited(self.desktop_process):
            time.sleep(.1)
        self._close_known()
        print(json.dumps(dict(groupInactive=True,sourceReleased=True)),flush=True)

    def test_original_stop_official_desktop_held(self):
        self._desktop_prepare(hold=True)
        self.assertEqual(self.model.attempts,0)
        self._submit_complete_source()
        self.assertTrue(self._wait_source(self.model.entered.is_set))
        self.assertEqual(self.model.attempts,1)
        self.assertTrue(self.h.command(dict(kind="dsh_stop",taskId=self.task[0],revision=self.task[1])))
        self.assertIsNone(self.access.context(self.model.ticket))
        self.model.release.set();self.assertTrue(self.model.done.wait(4))
        self.assertEqual((self.model.attempts,self.model.validated,self.model.rejected),(1,0,1))
        self.assertEqual(self.session.view()["naturalReplies"],0)
        self._close_known()
        print(json.dumps(dict(case="held_official_desktop_stop",desktopBridgeReady=True,
            exactLocalVeto=True,lateRejected=1,hostReply=0,localDesktopModelValidated=0,
            oldRelayMessages=0,groupInactive=True,sourceReleased=True,realProvider=0,device=0)),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--appimage",required=True,type=Path)
    p.add_argument("--confirmed-synthetic-official-desktop-host",action="store_true")
    p.add_argument("--case",choices=("complete","held-stop"),default="complete")
    p.add_argument("--observe-seconds",type=int,choices=range(0,16),default=0)
    args=p.parse_args()
    if not args.confirmed_synthetic_official_desktop_host:return 2
    if not _isolated_network():
        print(json.dumps(dict(isolatedNetwork=False,realProvider=0,device=0)));return 2
    # The official AppRun may otherwise use an automatic no-sandbox fallback.
    # Never request that fallback; the outer isolated environment must still
    # support nested Chromium user namespaces before running the AppImage.
    unshare=shutil.which("unshare",path=os.defpath)
    try:
        sandbox_ok=unshare is not None and subprocess.run([unshare,"-Ur","true"],
            env={"PATH":os.defpath},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=4).returncode==0
    except (OSError,subprocess.TimeoutExpired):sandbox_ok=False
    if not sandbox_ok:
        print(json.dumps(dict(nestedUserNamespace=False,realProvider=0,device=0)));return 2
    identity=_artifact(args.appimage)
    if identity is None:
        print(json.dumps(dict(officialArtifactVerified=False,realProvider=0,device=0)));return 2
    print(json.dumps(dict(isolatedNetwork=True,nestedUserNamespace=True,officialArtifactVerified=True,
        realProvider=0,device=0)),flush=True)
    OriginalSourceDesktop.image=args.appimage;OriginalSourceDesktop.image_identity=identity
    OriginalSourceDesktop.observe_seconds=args.observe_seconds
    method="test_original_source_official_desktop" if args.case=="complete" else "test_original_stop_official_desktop_held"
    result=TextTestRunner(verbosity=1).run(TestSuite([OriginalSourceDesktop(method)]))
    return 0 if result.wasSuccessful() and result.testsRun==1 and not result.skipped else 2


if __name__=="__main__":raise SystemExit(main())
