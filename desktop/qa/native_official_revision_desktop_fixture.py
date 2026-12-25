"""One isolated installed official Desktop two-final software acceptance.

The only runnable outer entry creates fresh private HOME/XDG/DSH_HOME,
a separate PID/network/mount/IPC namespace and a private Xvfb; it never
uses an existing official profile, credential, display or audio device.
No API, user microphone, screen read or keyboard/mouse operation.
"""
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event,Lock,Thread
from types import SimpleNamespace
import argparse,fcntl,hashlib,hmac,json,os,re,secrets,select,shutil,signal,socket,sqlite3,stat,struct,subprocess,sys,tarfile,time

from desktop.assistant import Assistant,delegation
from desktop.assistant.dsh import DshGateway
from desktop.assistant.official_desktop_link import _kept_dir,_mac,_pairs,_ID
from desktop.assistant.official_revision_host import OfficialRevisionDesktopLink,RevisionHostBinding
from desktop.assistant.official_revision_transport import RevisionSocketTransport
from desktop.assistant.official_revision_worker import RevisionVoiceWorker
from desktop.assistant.official_voice_revision_pair import RevisionSpeechPair
from desktop.assistant.ordinary_audio_consent import revision_fixture_approval
from desktop.host import Host
from desktop.voice.continuous import ContinuousSpeechSource
from desktop.voice.test_continuous import Driver,wait
from desktop.qa.test_native_continuous_dsh import sse
from desktop.qa.native_dsh_official_web_probe import _stop_owned

BUILD="30555dc7f7cc1e0e88573621ef7839e155cd7deb"
APP_SIZE=411320769
APP_SHA=("08016a7678625a02b691cdc0ca8a6835b361a744697c986bdde653df98bd58f9cd8533865"
         "b4ff2e5ccb0e28ee382f6682b3a5e688eef1ee8ec85480476f014e0")
COMPANION="@kouwen/dsh-companion-bridge"
VERSION="0.1.0-preview.8"
PACKAGE_SIZE=34358
PACKAGE_SHA="9f72387cda3d1c878cbdcf8d18f4f47c452c5fbed0047f74cd2e5f170e9e505d"
VOICE_BUNDLE="@deepseek-ai/dsh-experimental-voice-input-bundle"
VOICE_PATCH_SHA="a657462c130e156edd2ba9d8eefa96c24f75b7fddcf0a989449d8912dbac4e63"
CLI_REL=Path("resources/runtime/cli/bin/dsh")
ASAR_REL=Path("resources/app.asar")
FIRST="请用一句话形容水面上的月光。"
SECOND="现在改用一句话形容窗外的雨。"
ANSWER="本机合成答复：窗外的雨轻轻落下。"
PERSONA="你是虚空叩问。直接回答本人本次明确文字目标；没有看到、执行或独立核验的事情不得声称完成。"
FIXTURE_KEY="offline-fixture"
INNER_ROOT=Path("/fixture/work")
INNER_APP=Path("/fixture/official.AppImage")
INNER_SOURCE=Path("/fixture/source")
REPO=Path(__file__).resolve().parents[2]
MAX_BODY=666*960+44+4096


def fail():raise RuntimeError("Unconfirmed isolated official revision software fixture")


def regular(path,size=None,digest=None,algorithm="sha256",executable=False):
    try:
        if not path.is_absolute() or path.resolve()!=path or path.is_symlink():return False
        with path.open("rb") as f:
            before=os.fstat(f.fileno())
            if not stat.S_ISREG(before.st_mode) or size is not None and before.st_size!=size or executable and not before.st_mode&0o111:return False
            if digest is not None and hashlib.file_digest(f,algorithm).hexdigest()!=digest:return False
            after=os.fstat(f.fileno());last=path.stat()
        def identity(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        return identity(before)==identity(after)==identity(last)
    except (OSError,ValueError):return False


def _isolated_network():
    if sys.platform!="linux" or os.geteuid()==0:return False
    try:
        if {name for _,name in socket.if_nameindex()}!={"lo"}:return False
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as local:
            flags=struct.unpack_from("H",fcntl.ioctl(local.fileno(),0x8913,struct.pack("16s",b"lo")+b"\0"*24),16)[0]
        if flags&0x9!=0x9:return False
        return all(row.split()[0]=="lo" and row.split()[1]!="00000000"
                   for row in Path("/proc/self/net/route").read_text().splitlines()[1:] if row.strip())
    except (OSError,IndexError,ValueError):return False


def _inner_isolation():
    # Independent evidence, not an assertion that this probe alone creates
    # isolation. The only outer launcher below binds a new host-owned /etc,
    # private /tmp, PID namespace, clean HOME and only the verified artifacts.
    try:
        return (_isolated_network() and os.environ.get("KOUWEN_OWNED_REVISION_SANDBOX")=="1"
                and os.environ.get("HOME")==str(INNER_ROOT/"home")
                and os.environ.get("DSH_HOME")==str(INNER_ROOT/"dsh-home")
                and os.environ.get("XDG_RUNTIME_DIR")==str(INNER_ROOT/"runtime")
                and not any(os.environ.get(k) for k in ("DISPLAY","WAYLAND_DISPLAY","XAUTHORITY","DBUS_SESSION_BUS_ADDRESS","SSH_AUTH_SOCK"))
                and not any(Path(p).exists() for p in ("/dev/snd","/dev/input","/dev/dri","/run/user"))
                and not any(x for x in Path("/home").iterdir())
                and Path("/etc/passwd").read_text().splitlines()==[f"root:x:0:0:root:/root:/bin/sh",f"fixture:x:{os.getuid()}:{os.getgid()}:fixture:{INNER_ROOT}/home:/bin/sh"]
                and _kept_dir(INNER_ROOT))
    except (OSError,ValueError):return False


def _json_bytes(value):return json.dumps(value,ensure_ascii=False,separators=(",",":")).encode()


class OwnedModelReceiver(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self):
        super().__init__(("127.0.0.1",0),Receiver)
        self.guard=Lock();self.first_entered=Event();self.first_peer_closed=Event();self.release=Event()
        self.pair=None;self.link=None;self.asr_attempts=self.asr_validated=self.model_attempts=self.model_validated=self.model_completed=self.metadata=self.rejected=0
        self.first_session=None;self.second_session=None
    def handle_error(self,request,client_address):
        with self.guard:self.rejected+=1 # no raw fixture request or exception output
    @property
    def origin(self):return f"http://127.0.0.1:{self.server_port}"
    def facts(self):
        with self.guard:
            return dict(asrAttempts=self.asr_attempts,asrValidated=self.asr_validated,modelPosts=self.model_attempts,
                modelValidated=self.model_validated,modelCompleted=self.model_completed,metadataGets=self.metadata,
                rejectedLocalRequests=self.rejected,oldPeerClosed=self.first_peer_closed.is_set(),
                sameWireSession=self.first_session is not None and self.first_session==self.second_session)


def _wav_part(content_type,body):
    match=re.fullmatch(r"multipart/form-data; boundary=(dsh-speech-[a-f0-9-]+)",content_type or "")
    if not match:return None
    b=match[1].encode("ascii")
    prefix=b"--"+b+b'\r\nContent-Disposition: form-data; name="file"; filename="recording.wav"\r\nContent-Type: audio/wav\r\n\r\n'
    suffix=b"\r\n--"+b+b"--\r\n"
    if not body.startswith(prefix) or not body.endswith(suffix):return None
    wave=body[len(prefix):-len(suffix)]
    if not 44+960<=len(wave)<=44+666*960 or (len(wave)-44)%960:return None
    n=len(wave);header=struct.pack("<4sI4s4sIHHIIHH4sI",b"RIFF",n-8,b"WAVE",b"fmt ",16,1,1,16000,32000,2,16,b"data",n-44)
    return wave if wave[:44]==header else None


def _model_body(body,revision):
    if type(body) is not dict or set(body)-{"model","stream","messages","max_tokens","thinking","system","tools","temperature","stop_sequences"}:return False
    if body.get("model")!="deepseek-flash" or body.get("stream") is not True or body.get("max_tokens")!=1024 or body.get("thinking")!={"type":"disabled"}:return False
    if body.get("system") not in (None,PERSONA) or body.get("tools",[])!=[] or body.get("stop_sequences",[])!=[]:return False
    if "temperature" in body and (type(body["temperature"]) not in (int,float) or not 0<=body["temperature"]<=2):return False
    texts=[FIRST] if revision==1 else [FIRST,SECOND]
    return body.get("messages")==[{"role":"user","content":[{"type":"text","text":t} for t in texts]}]


class Receiver(BaseHTTPRequestHandler):
    def log_message(self,*_):pass
    def setup(self):
        super().setup();self.connection.settimeout(5)
    def _reply(self,status,data,typ="application/json"):
        self.send_response(status);self.send_header("Content-Type",typ);self.send_header("Content-Length",str(len(data)));self.end_headers();self.wfile.write(data)
    def _rejected(self):
        with self.server.guard:self.server.rejected+=1
        try:self._reply(409,b'{"error":"isolated fixture rejected"}')
        except OSError:pass
    def _key(self,purpose):
        x=self.headers.get_all("x-api-key",[]);a=self.headers.get_all("Authorization",[])
        if purpose=="asr":return not x and a==["Bearer "+FIXTURE_KEY]
        if purpose=="model":return x==[FIXTURE_KEY] and not a
        return x==[FIXTURE_KEY] and not a or not x and a==["Bearer "+FIXTURE_KEY]
    def do_GET(self):
        srv=self.server
        try:
            if self.client_address[0]!="127.0.0.1" or self.path!="/models" or not self._key("metadata"):fail()
            with srv.guard:
                srv.metadata+=1
                if srv.metadata>16:fail()
            self._reply(200,_json_bytes({"data":[{"id":"deepseek-flash","name":"Fixture DeepSeek Flash",
                "input_modalities":["text"],"output_modalities":["text"],"context_window":32768,"max_output_tokens":1024,
                "api_capabilities":{"anthropic_messages":{}}}]}))
        except Exception:self._rejected()
    def do_POST(self):
        srv=self.server
        try:
            if self.client_address[0]!="127.0.0.1" or self.headers.get("Transfer-Encoding") is not None:fail()
            lengths=self.headers.get_all("Content-Length",[])
            if len(lengths)!=1 or not lengths[0].isdigit():fail()
            n=int(lengths[0])
            if not 0<n<=MAX_BODY:fail()
            raw=self.rfile.read(n)
            if len(raw)!=n:fail()
            if self.path=="/v1/tools/asr":
                with srv.guard:srv.asr_attempts+=1;rev=srv.asr_attempts
                if rev not in (1,2) or not self._key("asr") or srv.pair is None:fail()
                wave=_wav_part(self.headers.get("Content-Type"),raw)
                with srv.pair._lock:request=srv.pair._pending
                if (wave is None or request is None or request.revision!=rev or request.wav!=wave or
                        not srv.pair._source_current(request)):fail()
                with srv.guard:srv.asr_validated+=1
                self._reply(200,_json_bytes({"text":FIRST if rev==1 else SECOND,"duration_ms":((len(wave)-44)//960)*30}))
                return
            if self.path!="/v1/messages":fail()
            with srv.guard:srv.model_attempts+=1;rev=srv.model_attempts
            if rev not in (1,2) or not self._key("model") or n>24576 or self.headers.get("Content-Type")!="application/json":fail()
            sid=self.headers.get("x-deepseek-harness-session-id")
            if not isinstance(sid,str) or not _ID.fullmatch(sid) or srv.link is None:fail()
            if not _model_body(json.loads(raw,object_pairs_hook=_pairs),rev):fail()
            if rev==2 and not srv.first_peer_closed.wait(1):fail()
            with srv.guard:
                if srv.asr_validated!=rev:fail()
                if rev==1:srv.first_session=sid
                elif srv.first_session!=sid or not srv.first_peer_closed.is_set():fail()
                else:srv.second_session=sid
                srv.model_validated+=1
            if rev==1:
                # Hold actual first official HTTPS-shape request before
                # returning headers. A later complete source correction
                # must cause the old provider TCP peer to close.
                srv.first_entered.set()
                end=time.monotonic()+25
                while time.monotonic()<end and not srv.release.is_set():
                    if select.select([self.connection],[],[],.05)[0]:
                        try:
                            if not self.connection.recv(1,socket.MSG_PEEK):
                                srv.first_peer_closed.set();return
                            fail()
                        except (ConnectionResetError,BrokenPipeError):
                            srv.first_peer_closed.set();return
                if not srv.release.is_set():fail()
                return
            self._reply(200,sse(text=ANSWER,serial=2),"text/event-stream")
            with srv.guard:srv.model_completed+=1
        except Exception:self._rejected()


def _archive_manifest(extracted):
    """Verify fixed actual shipped build/voice package through ASAR header.

    The public AppImage digest covers every archived byte. Inspect only the
    public package metadata/voice patch; never touch an existing profile.
    """
    asar=extracted/ASAR_REL
    if not regular(asar,247321534):fail()
    with asar.open("rb") as f:
        a,b,c,j=struct.unpack("<IIII",f.read(16))
        if (a,b,c,j)!=(4,6123744,6123740,6123736):fail()
        tree=json.loads(f.read(j));base=8+b
        def node(path):
            n=tree
            for part in path.split("/"):n=n["files"][part]
            return n
        def member(path,limit=262144):
            n=node(path)
            if n.get("unpacked") or "link" in n:fail()
            size=n["size"];offset=int(n["offset"])
            if type(size) is not int or not 0<size<=limit or not 0<=offset or base+offset+size>247321534:fail()
            f.seek(base+offset);raw=f.read(size)
            if len(raw)!=size:fail()
            integrity=n.get("integrity")
            if type(integrity) is not dict or integrity.get("algorithm")!="SHA256" or integrity.get("hash")!=hashlib.sha256(raw).hexdigest():fail()
            return raw
        info=json.loads(member("package.json"))
        if info.get("name")!="@deepseek-ai/dsh-desktop" or info.get("version")!="0.4.0-alpha.1" or info.get("dshBuildCommit")!=BUILD or info.get("dshBuildDirty") is not False:fail()
        # Locate the actual archive's single bundled optional Voice Input
        # manifest by exact package suffix, not an assumed pnpm store path.
        paths=[]
        def walk(n,prefix=""):
            for k,x in n.get("files",{}).items():
                p=prefix+k
                if p.endswith("/@deepseek-ai/dsh-experimental-voice-input-bundle/package.json") and "size" in x:paths.append(p)
                elif "files" in x:walk(x,p+"/")
        walk(tree)
        if len(paths)!=1:fail()
        v=json.loads(member(paths[0]))
        if v.get("name")!=VOICE_BUNDLE or v.get("version")!="0.4.0-alpha.1":fail()
        patch=v.get("dsh",{}).get("bundle",{}).get("patch")
        if patch not in ("./cordis.patch.yml","cordis.patch.yml"):fail()
        raw=member(paths[0].rsplit("/",1)[0]+"/cordis.patch.yml")
        if hashlib.sha256(raw).hexdigest()!=VOICE_PATCH_SHA:fail()
        return True


def _command(argv,*,cwd,env,timeout=30,output=False):
    # All callers are isolated. Retain the exact group leader until group
    # inactivity, even on timeout; no general process-name killing.
    import tempfile
    with tempfile.TemporaryFile(dir=INNER_ROOT/"tmp") as log:
        proc=subprocess.Popen(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=log if output else subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL,start_new_session=True,close_fds=True)
        try:
            end=time.monotonic()+timeout
            while time.monotonic()<end:
                if DshGateway._natural_leader_exited(proc) and not DshGateway._natural_group_live(proc.pid):
                    code=proc.wait(timeout=.1)
                    if code!=0:fail()
                    if output:
                        log.seek(0);raw=log.read(257)
                        if len(raw)>256:fail()
                        return raw
                    return None
                time.sleep(.04)
            fail()
        finally:
            if proc.returncode is None and not _stop_owned(proc):fail()


class StartupFacts:
    _patterns={
        "sandboxFailure":(b"no usable sandbox",b"running as root without --no-sandbox",b"failed to move to new namespace"),
        "displayFailure":(b"missing x server",b"failed to connect to wayland",b"failed to initialize wayland"),
        "hostFailure":(b"desktop host failed",b"desktop host exited",b"failed to start the host"),
        "pluginLoadFailure":(b"cannot find module",b"cannot find package",b"failed to load plugin"),
    }
    def __init__(self):
        self.guard=Lock();self.flags={k:False for k in self._patterns}
    def attach(self,stream):
        def run():
            try:
                while True:
                    chunk=stream.readline(8193)
                    if not chunk:return
                    data=chunk.lower()
                    with self.guard:
                        for k,patterns in self._patterns.items():
                            if any(x in data for x in patterns):self.flags[k]=True
            except (OSError,ValueError):pass
            finally:stream.close()
        Thread(target=run,daemon=True).start()
    def facts(self):
        with self.guard:return dict(self.flags)


def _sandbox_intact(process):
    # Only inspect exact owned process-group cmdlines inside the new private
    # PID namespace. Never read stdout, env, personal process or secret.
    try:
        observed=False
        for p in Path("/proc").iterdir():
            if not p.name.isdecimal():continue
            try:
                fields=(p/"stat").read_bytes().rsplit(b")",1)[1].split()
                if len(fields)<4 or int(fields[3])!=process.pid or fields[0] in (b"Z",b"X"):continue
                args=(p/"cmdline").read_bytes().split(b"\0")
            except (FileNotFoundError,ProcessLookupError):continue
            observed=True
            if b"--no-sandbox" in args or b"--disable-sandbox" in args:return False
        return observed and not DshGateway._natural_leader_exited(process)
    except (OSError,ValueError,IndexError,RuntimeError):return False


def _launch_app(env,cwd,observation):
    # Exact original official executable. No DevTools, screenshot,
    # user Wayland/X11 socket, --no-sandbox or real provider.
    proc=subprocess.Popen([str(INNER_APP),"--ozone-platform=x11","--disable-gpu"],cwd=cwd,env=env,stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True,close_fds=True)
    observation.attach(proc.stdout);observation.attach(proc.stderr);return proc


def _profile_manifest(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size>65536:return None
    try:
        data=json.loads(path.read_bytes(),object_pairs_hook=_pairs)
        bundles=data["dsh"]["profile"]["bundles"]
        if (type(data) is not dict or data.get("private") is not True or type(data.get("dependencies")) is not dict or
                not isinstance(bundles,list) or not all(type(x) is str for x in bundles) or
                "@deepseek-ai/dsh-desktop-host" not in bundles or "@deepseek-ai/dsh-web-app" not in bundles):return None
        return data
    except (OSError,KeyError,ValueError,TypeError):return None


def _fixture_patch(origin,installed=False):
    p=[{"id":name,"disabled":True} for name in ("session-title-llm","session-log-deepseek","plugin-package-inventory-deepseek",
       "llm-retry","session-telemetry-otel","desktop-product-telemetry","product-analytics")]
    p += [{"id":"web-runtime","config":{"surfaceContext":False,"printUrl":False,"openBrowser":False}},
          {"id":"llm-deepseek","config":{"baseURL":origin,"apiKeyEnv":"DEEPSEEK_API_KEY","maxTokens":1024,"reasoningEffort":"off"}}]
    if installed:p.append({"id":"kouwen-companion-bridge","config":{"fixtureOrigin":origin}})
    return p


def _write_private(path,value):
    # All such paths are generated in a new owned private profile.
    if path.is_symlink():fail()
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as f:f.write(_json_bytes(value)+b"\n")


def _verify_install(profile,source):
    manifest=_profile_manifest(profile/"package.json")
    if manifest is None or COMPANION not in manifest["dependencies"] or manifest["dsh"]["profile"]["bundles"].count(COMPANION)!=1:fail()
    installed=(profile/"node_modules"/COMPANION).resolve()
    if not installed.is_dir() or not installed.is_relative_to(profile.resolve()):fail()
    original=source/"packages/dsh-companion-bridge"
    metadata=json.loads((original/"package.json").read_bytes())
    if metadata.get("name")!=COMPANION or metadata.get("version")!=VERSION:fail()
    for name in ("package.json",*metadata["files"]):
        if "/" in name or not regular(installed/name) or (installed/name).read_bytes()!=(original/name).read_bytes():fail()
    # The optional voice bundle is already present in the exact shipped
    # ASAR. Select it only in this new disposable stopped Desktop profile
    # by the original official writeProfileBundles manifest shape.
    bundles=manifest["dsh"]["profile"]["bundles"]
    if bundles.count(VOICE_BUNDLE)>1:fail()
    if VOICE_BUNDLE not in bundles:bundles.append(VOICE_BUNDLE)
    _write_private(profile/"package.json",manifest)
    actual=_profile_manifest(profile/"package.json")
    if actual is None or actual["dsh"]["profile"]["bundles"].count(VOICE_BUNDLE)!=1 or actual["dsh"]["profile"]["bundles"].count(COMPANION)!=1:fail()
    return True


def _ready(root,secret,process,limit=65):
    end=time.monotonic()+limit;path=root/"speech-provider-status.json"
    while time.monotonic()<end and not DshGateway._natural_leader_exited(process):
        try:fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        except FileNotFoundError:time.sleep(.10);continue
        except OSError:return False
        try:
            st=os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_nlink!=1 or stat.S_IMODE(st.st_mode)!=0o600 or not 0<st.st_size<=512:return False
            raw=os.read(fd,513);item=json.loads(raw,object_pairs_hook=_pairs)
            return (len(raw)==st.st_size and type(item) is dict and set(item)=={"kind","ready","proof"}
                and item["kind"]=="speech-provider-status" and item["ready"] is True and type(item["proof"]) is str and
                hmac.compare_digest(item["proof"],_mac(secret,["kouwen-speech-provider-status-v1",True])))
        except (OSError,ValueError,TypeError):return False
        finally:os.close(fd)
    return False


def _feed(driver,values):
    for v in values:driver.push(driver.frame(v),missing=True)


def _wait_feed(driver,predicate,seconds,*,value=0):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        if predicate():return True
        _feed(driver,[value]);time.sleep(.025)
    return bool(predicate())


def _rows(profile):
    with sqlite3.connect(profile.path) as c:
        return c.execute("SELECT task_id,revision,status,text_events FROM observed_dsh_turn ORDER BY revision").fetchall()


def _run_original_pair(root,process,secret,receiver,case,summary):
    profile=Assistant(INNER_ROOT/"state.sqlite3");reservation=delegation.reserve_revision_voice_root(profile,None)
    owner=object();approval=revision_fixture_approval(owner)
    pair=RevisionSpeechPair(root,secret,process,approval,owner,reservation.task_id,fixture_only=True)
    transport=RevisionSocketTransport(pair,fixture_only=True)
    link=OfficialRevisionDesktopLink(pair,transport,fixture_only=True)
    core=Host(profile,dsh=link,dsh_text_only=True)
    binding=RevisionHostBinding(core,reservation,link,fixture_only=True)
    receiver.pair=pair;receiver.link=link
    source=worker=None
    with ExitStack() as stack:
        # Same original audited driver used by the previous actual
        # synthetic source/ASR tests; never imports real PortAudio.
        driver=Driver(SimpleNamespace(enterContext=stack.enter_context),rate=44100,ordered=True);driver.device.time=0.
        onsets=[]
        def onset(token,ordinal,begin):
            onsets.append((ordinal,pair._first_task.veto.is_set() if pair._first_task else None));return True
        source=ContinuousSpeechSource(decode=None,on_open=lambda token,deadline:source.attend(token),on_onset=onset,
            on_final=lambda *_:fail(),on_retire=lambda *_:None,on_incomplete=lambda *_:True,read_mode="ordered_pcm",
            chat_only=True,diagnostics=True,ordinary_audio=(approval,owner))
        worker=RevisionVoiceWorker(source,binding,fixture_only=True)
        try:
            if driver.device.names() or source.start(authorized=False) is not None:fail()
            if not worker.start():fail()
            if source.start(authorized=True,seconds=60.) is None or not wait(lambda:source._awake):fail()
            _feed(driver,[0]*38)
            if not _wait_feed(driver,lambda:approval._grant is not None,4):fail()
            _feed(driver,[0]*6+[3200]*42+[0]*35+[3300]*18+[0]*54)
            def held():
                with core.lock:
                    brief=core._native_text_brief
                    return (receiver.first_entered.is_set() and worker.accepted==1 and link.session_id is not None and
                            brief is not None and "model_step" in brief[3])
            if not _wait_feed(driver,held,18):fail()
            with core.lock:old=core._dsh_task
            if old is None or old.revision!=1 or old.source!="voice" or old.goal!=FIRST:fail()
            summary["firstActualOfficialModelHeld"]=True
            if case=="held-stop":
                if not core.command({"kind":"dsh_stop","taskId":old.task_id,"revision":old.revision}):fail()
                if not receiver.first_peer_closed.wait(5):fail()
                with core.lock:
                    if core._dsh_completed is not None or core._dsh_task is not None:fail()
                summary["localStopVeto"]=True
            else:
                _feed(driver,[0]*6+[4100]*20)
                if not _wait_feed(driver,lambda:binding._onset_witness is not None,5,value=4100):fail()
                if onsets!=[(1,None),(2,True)] or not delegation.revision_pause_confirmed(profile,old):fail()
                if [(r[1],r[2]) for r in _rows(profile)]!=[(1,"withdrawn")]:fail()
                if receiver.facts()["modelPosts"]!=1 or receiver.facts()["asrAttempts"]!=1:fail()
                summary["localOldVetoBeforeSecondFinal"]=True
                _feed(driver,[4100]*40+[0]*54)
                if not _wait_feed(driver,lambda:core._dsh_completed is not None,18):fail()
                with core.lock:
                    task=core._dsh_task
                    if (task is None or task.task_id!=old.task_id or task.revision!=2 or task.goal!=SECOND or task.original_goal!=FIRST
                            or core._dsh_completed is not task or core._reply_source!="dsh_text_reply"
                            or not core.detail.endswith(ANSWER) or worker.accepted!=2 or worker.failure is not None):fail()
                    rows=_rows(profile)
                if ([r[:3] for r in rows]!=[(old.task_id,1,"withdrawn"),(old.task_id,2,"reply")]
                        or json.loads(rows[1][3])!=["accepted","handoff","sdk_received","model_step","text_formed","reply"]
                        or not receiver.first_peer_closed.is_set() or receiver.first_session!=link.session_id or receiver.second_session!=link.session_id):fail()
                summary.update(originalHostSameTask=True,officialSameSession=True,latestReply=True,oldReplyObserved=False,
                               sqliteRevisions=[1,2],actualTerminal=True,knownOldTerminal=True)
                if not core.command({"kind":"dsh_stop","taskId":task.task_id,"revision":task.revision}):fail()
        finally:
            worker.stop();source.stop();summary["workerClosed"]=worker.done.wait(4)
            summary["sourceReleased"]=source.join(4) and source.release_known is True
            summary["captureOpenClose"]=[driver.device.names().count("open"),driver.device.names().count("close")]
            core.begin_shutdown()
    if not summary["workerClosed"] or not summary["sourceReleased"] or summary["captureOpenClose"]!=[1,1]:fail()


def _inside(case):
    summary={"case":case,"isolatedNetwork":False,"artifactVerified":False,"officialBuildVerified":False,
             "privateVirtualDisplay":False,"coldProfileInitialized":False,"officialBundledCliVersion":False,
             "officialOfflineInstalled":False,"voiceBundleSelected":False,"signedOfficialVoiceReady":False,
             "allOwnedGroupsInactive":False,"realProvider":0,"realMicrophone":0,"realScreen":0,"input":0}
    stage="isolation";receiver=None;receiver_thread=None;app=None;xvfb=None;good=False;groups=True
    startup=StartupFacts()
    try:
        if not _inner_isolation():fail()
        summary["isolatedNetwork"]=True
        stage="artifact"
        if not regular(INNER_APP,APP_SIZE,APP_SHA,"sha512",True):fail()
        summary["artifactVerified"]=True
        root=INNER_ROOT
        env={"PATH":os.defpath,"HOME":str(root/"home"),"USERPROFILE":str(root/"home"),"USER":"fixture","LOGNAME":"fixture",
             "SHELL":"/bin/sh","DSH_HOME":str(root/"dsh-home"),"XDG_RUNTIME_DIR":str(root/"runtime"),
             "XDG_CACHE_HOME":str(root/"cache"),"XDG_CONFIG_HOME":str(root/"config"),"XDG_DATA_HOME":str(root/"data"),
             "XDG_STATE_HOME":str(root/"state"),"DSH_DESKTOP_USER_DATA_DIR":str(root/"electron-data"),
             "TMPDIR":str(root/"tmp"),"TMP":str(root/"tmp"),"TEMP":str(root/"tmp"),"LANG":"C.UTF-8","LC_ALL":"C.UTF-8",
             "DSH_TELEMETRY_MODE":"DISABLED","DSH_TELEMETRY_DISABLED":"1","DSH_PERMISSION_MODE":"read-only"}
        for name in ("home","dsh-home","runtime","cache","config","data","state","electron-data","tmp","workspace","extract","packages"):
            (root/name).mkdir(mode=0o700)
        # Chromium must keep its original namespace sandbox. Never fall
        # back to the AppRun automatic no-sandbox path.
        stage="nested_namespace";_command(["/usr/bin/unshare","-Ur","true"],cwd=root,env=env,timeout=5)
        summary["nestedUserNamespace"]=True
        stage="package"
        _command(["/usr/bin/python3",str(INNER_SOURCE/"packages/dsh-companion-bridge/pack_local.py"),str(root/"packages")],cwd=INNER_SOURCE,env=env,timeout=10)
        package=root/"packages"/f"kouwen-dsh-companion-bridge-{VERSION}.tgz"
        if not regular(package,PACKAGE_SIZE,PACKAGE_SHA):fail()
        summary["exactCompanionPackage"]=True
        stage="extract"
        _command([str(INNER_APP),"--appimage-extract"],cwd=root/"extract",env=env,timeout=140)
        extracted=root/"extract/squashfs-root"
        if not extracted.is_dir() or extracted.resolve()!=extracted or not _archive_manifest(extracted):fail()
        summary["officialBuildVerified"]=True
        cli=extracted/CLI_REL
        if not regular(cli,executable=True):fail()
        stage="virtual_display"
        auth=root/"Xauthority"
        auth.touch(mode=0o600)
        _command(["/usr/bin/xauth","-f",str(auth),"add",":99",".",secrets.token_hex(16)],cwd=root,env=env,timeout=5)
        xvfb=subprocess.Popen(["/usr/bin/Xvfb",":99","-screen","0","1024x768x24","-nolisten","tcp","-auth",str(auth)],
            cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True,close_fds=True)
        if not wait(lambda:Path("/tmp/.X11-unix/X99").is_socket(),5) or DshGateway._natural_leader_exited(xvfb):fail()
        env.update(DISPLAY=":99",XAUTHORITY=str(auth),XDG_SESSION_TYPE="x11",APPIMAGE_EXTRACT_AND_RUN="1")
        summary["privateVirtualDisplay"]=True
        stage="owned_receiver";receiver=OwnedModelReceiver()
        receiver_thread=Thread(target=receiver.serve_forever,kwargs={"poll_interval":.03},daemon=True);receiver_thread.start()
        env.update(DEEPSEEK_API_KEY=FIXTURE_KEY,DEEPSEEK_BASE_URL=receiver.origin)
        profile=root/"dsh-home/profiles/desktop";profile.mkdir(parents=True,mode=0o700)
        patchfile=profile/"cordis.patch.yml"
        _write_private(patchfile,_fixture_patch(receiver.origin))
        stage="cold_profile"
        app=_launch_app(env,root/"workspace",startup)
        end=time.monotonic()+55
        while time.monotonic()<end and not DshGateway._natural_leader_exited(app):
            manifest=_profile_manifest(profile/"package.json")
            if manifest is not None and (profile/"pnpm-workspace.yaml").is_file() and patchfile.is_file():
                # Existing official initProfile creates these exact files.
                time.sleep(2)
                if not DshGateway._natural_leader_exited(app) and _sandbox_intact(app):break
            time.sleep(.1)
        else:fail()
        if not _stop_owned(app):groups=False;fail()
        app=None
        if _profile_manifest(profile/"package.json") is None or receiver.facts()["modelPosts"] or receiver.facts()["asrAttempts"]:fail()
        summary["coldProfileInitialized"]=True
        stage="bundled_cli"
        raw=_command([str(cli),"--version"],cwd=root/"workspace",env={k:v for k,v in env.items() if k!="APPIMAGE_EXTRACT_AND_RUN"},timeout=20,output=True)
        if raw.strip() not in (b"0.4.0-alpha.1",b"dsh 0.4.0-alpha.1"):fail()
        summary["officialBundledCliVersion"]=True
        stage="official_offline_install"
        _command([str(cli),"plugin","--profile","desktop","add",str(package),"--offline","--ignore-scripts"],
                 cwd=root/"workspace",env={k:v for k,v in env.items() if k!="APPIMAGE_EXTRACT_AND_RUN"},timeout=60)
        if not _verify_install(profile,INNER_SOURCE):fail()
        summary.update(officialOfflineInstalled=True,voiceBundleSelected=True)
        _write_private(patchfile,_fixture_patch(receiver.origin,installed=True))
        workspace=root/"data/kouwen/desktop-text-workspace";workspace.mkdir(parents=True,mode=0o700)
        pair_id=secrets.token_hex(16);secret=secrets.token_hex(32)
        pair_root=root/"runtime"/("kouwen-dsh-"+pair_id);pair_root.mkdir(mode=0o700)
        stage="official_signed_ready"
        paired_env=dict(env,DSH_KOUWEN_PAIR_ID=pair_id,DSH_KOUWEN_PAIR_SECRET=secret,DSH_KOUWEN_REVISION_FIXTURE="1")
        app=_launch_app(paired_env,root/"workspace",startup)
        if not _ready(pair_root,secret,app,65) or not _sandbox_intact(app):fail()
        summary["sandboxIntactObserved"]=True
        if receiver.facts()["modelPosts"] or receiver.facts()["asrAttempts"]:fail()
        summary["signedOfficialVoiceReady"]=True
        stage="actual_original_unix_pair"
        _run_original_pair(pair_root,app,secret,receiver,case,summary)
        result=receiver.facts()
        if case=="held-correction":
            if (result["asrAttempts"],result["asrValidated"],result["modelPosts"],result["modelValidated"],
                result["modelCompleted"],result["rejectedLocalRequests"])!=(2,2,2,2,1,0) or not result["sameWireSession"]:fail()
        elif (result["asrAttempts"],result["asrValidated"],result["modelPosts"],result["modelValidated"],
              result["modelCompleted"],result["rejectedLocalRequests"])!=(1,1,1,1,0,0):fail()
        good=True;stage="completed"
    except (Exception,KeyboardInterrupt):
        good=False
    finally:
        if receiver is not None:receiver.release.set()
        if app is not None:
            groups=_stop_owned(app) and groups
        if xvfb is not None:
            groups=_stop_owned(xvfb) and groups
        if receiver is not None:
            receiver.shutdown();receiver.server_close()
            if receiver_thread is not None:receiver_thread.join(3);groups=groups and not receiver_thread.is_alive()
            summary.update(receiver.facts())
        summary["allOwnedGroupsInactive"]=groups
        summary["startupObserved"]=startup.facts()
        summary["stage"]=stage;summary["passed"]=good and groups
        print(json.dumps(summary,separators=(",",":")),flush=True)
    return 0 if good and groups else 2


def _source_archive(root):
    # Only versioned public project files are read. Never mount a live
    # checkout (which could contain user data, untracked keys or history).
    tar=root/"public-source.tar";src=root/"source";src.mkdir(mode=0o700)
    with tar.open("wb") as out:
        p=subprocess.run(["git","-C",str(REPO),"archive","--format=tar","HEAD","desktop","packages/dsh-companion-bridge"],
                         stdout=out,stderr=subprocess.DEVNULL,env={"PATH":os.defpath},timeout=30)
    if p.returncode!=0:fail()
    with tarfile.open(tar,"r") as t:t.extractall(src,filter="data")
    tar.unlink()
    if not (src/"desktop/qa/native_official_revision_desktop_fixture.py").is_file():fail()
    # The runner and installed package come from exactly the archived tree.
    if (src/"desktop/qa/native_official_revision_desktop_fixture.py").read_bytes()!=Path(__file__).read_bytes():fail()
    return src


def _outer_command(root,src,app):
    """One explicit fresh namespace, no user home or live display mounts."""
    work=root/"work";work.mkdir(mode=0o700)
    etc=root/"etc";etc.mkdir(mode=0o700)
    (etc/"passwd").write_text(f"root:x:0:0:root:/root:/bin/sh\nfixture:x:{os.getuid()}:{os.getgid()}:fixture:/fixture/work/home:/bin/sh\n")
    (etc/"group").write_text(f"root:x:0:\nfixture:x:{os.getgid()}:\n")
    (etc/"hosts").write_text("127.0.0.1 localhost\n::1 localhost\n")
    (etc/"nsswitch.conf").write_text("passwd: files\ngroup: files\nhosts: files\n")
    (etc/"profile").write_text("# isolated fixture: no shell startup settings\n")
    (etc/"resolv.conf").touch()
    (etc/"machine-id").write_text(secrets.token_hex(16)+"\n")
    if Path("/etc/fonts").exists():(etc/"fonts").mkdir()
    if Path("/etc/ld.so.cache").exists():(etc/"ld.so.cache").touch()
    argv=["/usr/bin/bwrap","--unshare-net","--unshare-pid","--unshare-ipc","--unshare-uts","--die-with-parent","--new-session",
          "--hostname","kouwen-revision-fixture","--clearenv","--proc","/proc","--dev","/dev","--tmpfs","/dev/shm","--tmpfs","/tmp",
          "--tmpfs","/run","--dir","/home","--dir","/root","--dir","/fixture",
          "--ro-bind","/usr","/usr","--ro-bind",str(etc),"/etc",
          "--ro-bind",str(src),str(INNER_SOURCE),"--ro-bind",str(app),str(INNER_APP),"--bind",str(work),str(INNER_ROOT)]
    for p in ("/bin","/sbin","/lib","/lib64","/lib32","/libx32"):
        if Path(p).exists():argv+=["--ro-bind",p,p]
    for p in ("/etc/fonts","/etc/ld.so.cache"):
        if Path(p).exists():argv+=["--ro-bind",p,p]
    argv += ["--setenv","PATH",os.defpath,"--setenv","HOME",str(INNER_ROOT/"home"),
        "--setenv","DSH_HOME",str(INNER_ROOT/"dsh-home"),"--setenv","XDG_RUNTIME_DIR",str(INNER_ROOT/"runtime"),
        "--setenv","KOUWEN_OWNED_REVISION_SANDBOX","1","--setenv","LANG","C.UTF-8","--chdir",str(INNER_SOURCE),
        "/usr/bin/python3","-B","-m","desktop.qa.native_official_revision_desktop_fixture","--inside"]
    return argv


def _preflight(app):
    tools={k:Path("/usr/bin",k).is_file() and os.access(Path("/usr/bin",k),os.X_OK)
           for k in ("bwrap","unshare","Xvfb","xauth","python3","git")}
    disk=shutil.disk_usage("/tmp").free>=3*1024**3
    return dict(linux=sys.platform=="linux" and os.geteuid()!=0,tools=tools,privateDiskCapacity=disk,
                exactOfficialArtifact=regular(app,APP_SIZE,APP_SHA,"sha512",True),realProvider=0,device=0)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--appimage",type=Path)
    p.add_argument("--case",choices=("held-correction","held-stop"),default="held-correction")
    p.add_argument("--preflight-only",action="store_true")
    p.add_argument("--confirmed-isolated-official-revision-fixture",action="store_true")
    p.add_argument("--inside",action="store_true",help=argparse.SUPPRESS)
    args=p.parse_args()
    if args.inside:return _inside(args.case)
    if args.appimage is None or not args.preflight_only and not args.confirmed_isolated_official_revision_fixture:return 2
    if args.appimage.is_symlink() or not args.appimage.is_absolute():return 2
    facts=_preflight(args.appimage)
    print(json.dumps({"preflight":facts},separators=(",",":")),flush=True)
    good=facts["linux"] and all(facts["tools"].values()) and facts["privateDiskCapacity"] and facts["exactOfficialArtifact"]
    if not good:return 2
    if args.preflight_only:return 0
    # New workspace only; bounded bwrap leader terminates its private PID
    # namespace on timeout, with no fallback to an ordinary desktop.
    try:
        with TemporaryDirectory(prefix="kw-official-revision-desktop-",dir="/tmp") as scratch:
            root=Path(scratch);src=_source_archive(root);argv=_outer_command(root,src,args.appimage)+["--case",args.case]
            proc=subprocess.Popen(argv,stdin=subprocess.DEVNULL,env={"PATH":os.defpath},start_new_session=True)
            try:
                code=proc.wait(470)
                return 0 if code==0 else 2
            except (subprocess.TimeoutExpired,KeyboardInterrupt):
                proc.terminate()
                try:proc.wait(5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait(5)
                print(json.dumps({"isolatedFixtureTimeout":True,"realProvider":0,"device":0}),flush=True);return 2
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
        print(json.dumps({"isolatedFixtureSetupUnconfirmed":True,"realProvider":0,"device":0}),flush=True);return 2


if __name__=="__main__":raise SystemExit(main())
