"""Paired original black-hole keyboard and the official Desktop application.

An explicit one-shot local text preview only. Calls the existing original
Host, real native ball, official already-installed plugin and user's official
configured provider. It never reads a Key or owner cookie. No second DSH.
Production use is gated behind exact package/route review and user approval.
"""
import argparse,hashlib,json,os,secrets,stat,subprocess,sys,tempfile,threading,time
from pathlib import Path
from desktop.assistant import Assistant
from desktop.assistant.official_desktop_link import OfficialDesktopLink
from desktop.host import Host,make_server,serve_native,_prepare_native,_check_web_assets

SIZE=411320769
SHA=("08016a7678625a02b691cdc0ca8a6835b361a744697c986bdde653df98bd58f9cd8533865"
     "b4ff2e5ccb0e28ee382f6682b3a5e688eef1ee8ec85480476f014e0")

class CompanionHost(Host):
    def __init__(self,*args,plain_keyboard=False,**kwargs):
        if type(plain_keyboard) is not bool or plain_keyboard and kwargs.get("dsh_text_only") is not True:
            raise ValueError("Invalid one-text preview")
        self._plain_keyboard=plain_keyboard
        super().__init__(*args,**kwargs)

    def snapshot(self,*,native=False):
        value=super().snapshot(native=native)
        if self._plain_keyboard:
            # Remaining local admission only, not a provider-ready claim.
            value["officialTextPreview"]={"available":self.dsh.can_accept() is True}
        return value

    def command(self,payload):
        if not self._plain_keyboard or not isinstance(payload,dict) or payload.get("kind")!="text":
            return super().command(payload)
        # The explicitly selected original native text preview accepts one
        # arbitrary typed goal, not a local command, tool, or voice draft.
        # Preserve the original HTTP _TextSubmission object (and its actual
        # receipt slots); the private prefix is only the existing fresh-task
        # dispatcher, stripped by Host before the actual model sees the text.
        if set(payload)!={"kind","text"} or type(payload.get("text")) is not str:return False
        raw=payload["text"];text=raw.strip()
        prefix="DSH 新任务 "
        if not text or len(prefix+text)>2000 or "\x00" in text:return False
        try:
            if len(text.encode("utf-8"))>8000:return False
        except UnicodeError:return False
        with self.lock:
            # Reject exhausted/unknown single-shot attempts before the old
            # Host command can clear its previous genuine reply or history.
            # Same original Host lock serializes two local text submissions.
            if self._closing or self.dsh.can_accept() is not True:return False
            payload["text"]=prefix+text
            try:return super().command(payload)
            finally:payload["text"]=raw

    def _ask_dsh_locked(self,prompt,note=None,**kw):
        # Only the original user's plain typed, new task, once. An exhausted
        # batch does not overwrite the current receipt or create new DSH work.
        if not isinstance(prompt,str) or not prompt.strip() or len(prompt.encode())>8000 or note is not None or kw.get("source","text")!="text" or kw.get("revise") is not None or kw.get("voice_current") is not None:return False
        if not self.dsh.reserve():return False
        return super()._ask_dsh_locked(prompt,note,**kw)

def _image(path):
    try:
        if not path.is_absolute() or path.resolve()!=path or path.is_symlink():return False
        with path.open("rb") as stream:
            s=os.fstat(stream.fileno())
            return stat.S_ISREG(s.st_mode) and s.st_size==SIZE and bool(s.st_mode&0o111) and hashlib.file_digest(stream,"sha512").hexdigest()==SHA
    except OSError:return False

def submit_fixed_text(core,gateway):
    # Same trusted ordinary Host.command path as keyboard text, fixed one
    # generic fictional goal only. Never reads user's official UI/profile.
    accepted=core.command(dict(kind="text",text="DSH 用一句话解释事件视界")) is True
    deadline=time.monotonic()+90
    terminal=False;reply=False
    if accepted:
        while time.monotonic()<deadline:
            with core.lock:
                phase=core.phase
                if phase in ("done","error"):
                    terminal=True;reply=phase=="done" and gateway.model_posts==1 and gateway.session_id is not None
                    break
            time.sleep(.1)
    print(json.dumps(dict(oneFixedTextAccepted=accepted,hostTerminal=terminal,hostReply=reply,
        sameOfficialTask=reply,sessionFrameReceived=gateway.session_id is not None,modelPosts=gateway.model_posts,localDiagnostic=getattr(gateway,"diagnostic",None),screen=0,input=0,voice=0),separators=(",",":")),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--appimage",required=True,type=Path)
    p.add_argument("--official-dsh-home",required=True,type=Path)
    p.add_argument("--confirmed-one-official-text-preview",action="store_true")
    p.add_argument("--existing-official-app-normally-exited",action="store_true")
    p.add_argument("--submit-once",action="store_true",help="Send only the fixed fictional one-line event-horizon question through the original Host, once")
    args=p.parse_args()
    if (sys.platform!="linux" or not args.confirmed_one_official_text_preview or
            not args.existing_official_app_normally_exited or not _image(args.appimage)):return 2
    # This is the already-configured official Home selected by the owner,
    # not a new official profile. Check metadata only; do not read files.
    dsh_home=args.official_dsh_home
    if not dsh_home.is_absolute() or dsh_home.resolve()!=dsh_home or dsh_home.is_symlink() or not dsh_home.is_dir():return 2
    runtime=Path(os.environ.get("XDG_RUNTIME_DIR",""))
    if not runtime.is_absolute() or runtime.resolve()!=runtime or not runtime.is_dir() or runtime.stat().st_uid!=os.getuid():return 2
    if not os.environ.get("WAYLAND_DISPLAY"):return 2
    data=Path(os.environ.get("XDG_DATA_HOME",str(Path.home()/".local/share")))
    workspace=data/"kouwen"/"desktop-text-workspace"
    workspace.mkdir(parents=True,mode=0o700,exist_ok=True)
    if workspace.resolve()!=workspace or workspace.is_symlink() or workspace.stat().st_uid!=os.getuid() or stat.S_IMODE(workspace.stat().st_mode)!=0o700 or any(workspace.iterdir()):return 2
    pair=secrets.token_hex(16);secret=secrets.token_hex(32)
    root=runtime/("kouwen-dsh-"+pair);root.mkdir(mode=0o700)
    # Existing official app settings and credential storage remain exactly
    # where the user configured them. No environment API key is read/copied.
    allowed=("PATH","HOME","USERPROFILE","SHELL","LANG","LANGUAGE","XDG_RUNTIME_DIR","XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_CACHE_HOME","XDG_STATE_HOME",
             "XDG_CURRENT_DESKTOP","XDG_SESSION_TYPE","WAYLAND_DISPLAY","DISPLAY","XAUTHORITY","DBUS_SESSION_BUS_ADDRESS")
    env={k:os.environ[k] for k in allowed if k in os.environ}
    env.update(DSH_HOME=str(dsh_home),DSH_KOUWEN_PAIR_ID=pair,DSH_KOUWEN_PAIR_SECRET=secret,APPIMAGE_EXTRACT_AND_RUN="1",XDG_DATA_HOME=str(data))
    try:
        subprocess.run(["unshare","-Ur","true"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=5)
        _check_web_assets(timeline=False);runner=_prepare_native()
    except (OSError,RuntimeError,subprocess.SubprocessError):
        root.rmdir();return 2
    # The owner explicitly confirmed the previous normal app fully exited.
    # Launch the same trusted official AppImage and same existing Home, once.
    process=subprocess.Popen([str(args.appimage),"--ozone-platform=wayland"],env=env,
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
    gateway=OfficialDesktopLink(root,secret,process)
    try:
        with tempfile.TemporaryDirectory(prefix="kw-native-paired-text-") as local:
            core=CompanionHost(Assistant(Path(local)/"state.sqlite3"),dsh=gateway,dsh_text_only=True,
                               plain_keyboard=not args.submit_once)
            with make_server(core) as server:
                if args.submit_once:
                    # Native UI is still the original app. No synthetic
                    # keyboard/input injection or alternate model client.
                    worker=threading.Thread(target=submit_fixed_text,args=(core,gateway),daemon=True)
                    worker.start()
                serve_native(server,runner)
    finally:
        gateway.reset()
        # Delete only this new randomly named local pairing directory, not
        # official app/profile/workspace. The official app stays available
        # for the user; no whole-process kill on a companion Stop.
        for path in root.iterdir():
            if path.name in ("bridge.sock","grant.json","grant.tmp") or path.name.startswith("used-"):
                if not path.is_dir():path.unlink(missing_ok=True)
        try:root.rmdir()
        except OSError:pass
    return 0

if __name__=="__main__":raise SystemExit(main())
