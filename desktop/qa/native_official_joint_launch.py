"""Explicit one-ball, one official Desktop, ordered text then voice test lane.
No auto-submit. Alpha.1 only; original P7/official plugin and app/profile must
already be configured. Actual dual-slot App/Unix/GUI acceptance still pending.
"""
import argparse,hashlib,hmac,json,os,re,secrets,sqlite3,stat,subprocess,sys,tempfile,threading,time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from desktop.assistant import Assistant
from desktop.assistant.official_desktop_link import OfficialDesktopLink,_mac,_pairs,_kept_dir
from desktop.assistant.official_desktop_navigation import capture_desktop_profile
from desktop.qa import native_official_companion_text as p7
from desktop.qa.native_official_joint import JointCompanionHost
from desktop.host import make_server,serve_native,_check_web_assets

_BATCH_SECONDS=240
_HEX=re.compile(r"[a-f0-9]{64}\Z")
_ENV=("PATH","HOME","USERPROFILE","SHELL","LANG","LANGUAGE","LC_ALL","XDG_RUNTIME_DIR","XDG_CONFIG_HOME","XDG_DATA_HOME",
      "XDG_CACHE_HOME","XDG_STATE_HOME","XDG_CURRENT_DESKTOP","XDG_SESSION_TYPE","WAYLAND_DISPLAY","DISPLAY","XAUTHORITY","DBUS_SESSION_BUS_ADDRESS")

@dataclass(frozen=True,slots=True,repr=False)
class _SelectedExistingMemory:
    # Exactly one user-selected original Assistant archive. This is not
    # an authorisation for another App, model, remote peer or old task.
    assistant:object
    repo:Path
    identity:tuple[int,int]

    def current(self):
        from desktop.assistant.official_memory import _identity
        try:return (_identity(self.assistant.path)==self.identity
                    and self.assistant._profile_file_current(self.assistant.path))
        except (OSError,ValueError,sqlite3.Error):return False

    def official_environment(self):
        if not self.current():raise ValueError("selected original archive changed")
        # Protected DSH_ names survive the actual Desktop login-shell
        # environment merge. No model key, note text, audio or old grant.
        return {"DSH_KOUWEN_MEMORY_REPO":str(self.repo),
                "DSH_KOUWEN_MEMORY_PROFILE":str(self.assistant.path),
                "DSH_KOUWEN_MEMORY_IDENTITY":f"{self.identity[0]}:{self.identity[1]}"}


def select_existing_memory(path):
    """Validate the explicitly chosen existing file, never discover/create one."""
    if path is None:return None
    from desktop.assistant.official_memory import ExistingMemoryAssistant,_identity
    if type(path) is not type(Path()):raise ValueError("exact selected file required")
    identity=_identity(path)
    repo=Path(__file__).resolve(strict=True).parents[2]
    entry=repo/"desktop"/"assistant"/"official_memory.py"
    if entry.resolve(strict=True)!=entry or not entry.is_file():raise ValueError("exact original memory helper required")
    assistant=ExistingMemoryAssistant(path,identity)
    selected=_SelectedExistingMemory(assistant,repo,identity)
    if not selected.current():raise ValueError("selected original archive changed")
    return selected


@contextmanager
def joint_assistant(selected):
    """Leave the legacy temporary default unchanged; never remove selected data."""
    if selected is None:
        with tempfile.TemporaryDirectory(prefix="kw-native-joint-") as directory:
            yield Assistant(Path(directory)/"state.sqlite3")
        return
    if type(selected) is not _SelectedExistingMemory or not selected.current():
        raise ValueError("selected original archive changed")
    yield selected.assistant

def ready(link,epoch,voice_root,deadline,timeout=45.):
    """Signed local availability, not real OS peer or model authority."""
    end=time.monotonic()+timeout
    path=link.root/"joint-ready.json"
    expected={"kind":"kouwen-joint-ready-v1","epoch":epoch,"textPair":link.root.name,"voicePair":voice_root.name,"deadline":deadline}
    while time.monotonic()<end and not link._cancel.is_set():
        try:fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        except FileNotFoundError:link._cancel.wait(.1);continue
        except OSError:return False
        try:
            s=os.fstat(fd)
            if (not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_nlink!=1
                    or stat.S_IMODE(s.st_mode)!=0o600 or not 0<s.st_size<=512):return False
            body=os.read(fd,513);item=json.loads(body,object_pairs_hook=_pairs)
            proof=item.pop("proof",None)
            if (len(body)!=s.st_size or item!=expected or not isinstance(proof,str) or not _HEX.fullmatch(proof)
                    or not hmac.compare_digest(proof,_mac(link.secret,list(expected.values())))):return False
            return not link._cancel.is_set()
        except (TypeError,ValueError,OSError,AttributeError):return False
        finally:os.close(fd)
    return False

def asset_plan(args):
    if sys.platform!="linux":raise ValueError("当前仅锁本人Linux alpha.1原官应用。")
    issue=p7._image_issue(args.appimage)
    if issue is not None:raise ValueError(p7._IMAGE_ERRORS[issue])
    _check_web_assets(timeline=False)
    if (args.orb_renderer=="three")!=(args.three_archive is not None) or args.orb_renderer!="three" and args.orb_quality is not None:
        raise ValueError("Three视觉选项必须完整明确。")
    if args.orb_renderer=="three":
        from desktop.pet.three_renderer import prepare_paired_three_assets
        return prepare_paired_three_assets(args.three_archive,quality=args.orb_quality or "balanced")
    return None

def private_roots(runtime):
    roots=[]
    try:
        for _ in range(2):
            path=runtime/("kouwen-dsh-"+secrets.token_hex(16));path.mkdir(mode=0o700);roots.append(path)
        return roots
    except OSError:
        for root in roots:
            try:root.rmdir()
            except OSError:pass
        raise

def clean_roots(roots):
    allowed={"grant.json","grant.tmp","bridge.sock","speech.sock","speech-grant.json","speech-grant.tmp",
             "speech-provider-status.json","speech-provider-status.tmp","joint-ready.json","joint-ready.tmp",
             "joint-handoff.json","joint-handoff.tmp","memory-owner-ready.json","memory-owner-ready.tmp",
             "memory-grant.json","memory-grant.tmp","memory.sock"}
    for root in roots:
        if not _kept_dir(root):continue
        for path in root.iterdir():
            if (path.name in allowed or re.fullmatch(r"used-[a-f0-9]{64}",path.name)) and not path.is_dir():
                path.unlink(missing_ok=True)
        try:root.rmdir()
        except OSError:pass

def configure_joint_three(server,plan):
    # Exact production Three handler, separate explicit Host type. Do not
    # loosen the old launcher's exact CompanionHost type guard or add assets
    # to a generic server.
    from desktop.host import Handler
    from desktop.pet.three_renderer import paired_three_ready,PairedThreeHandler
    if (type(server.core) is not JointCompanionHost or type(server.core.dsh) is not OfficialDesktopLink
            or not paired_three_ready(plan) or server.RequestHandlerClass is not Handler
            or getattr(server,"paired_three_assets",None) is not None):
        raise ValueError("exact joint official companion renderer required")
    server.paired_three_assets=plan
    server.RequestHandlerClass=PairedThreeHandler

def main():
    q=argparse.ArgumentParser(description=__doc__)
    q.add_argument("--appimage",type=Path,required=True)
    modes=q.add_mutually_exclusive_group(required=True)
    modes.add_argument("--verify-joint-assets",action="store_true")
    modes.add_argument("--confirmed-joint-text-then-voice",action="store_true",help="Explicit separate two-task scope, not P8 correction")
    q.add_argument("--official-dsh-home",type=Path)
    q.add_argument("--existing-memory-state",type=Path,help="Explicit existing original private state.sqlite3; no discovery, creation or migration")
    q.add_argument("--confirmed-joint-new-memory-preview",action="store_true",help="Separate explicit one new local fact save and one lookup before the voice slot; no existing memory exposure or model read")
    q.add_argument("--existing-official-app-normally-exited",action="store_true")
    q.add_argument("--orb-renderer",choices=("webp","three"),default="webp")
    q.add_argument("--three-archive",type=Path)
    q.add_argument("--orb-quality",choices=("balanced","high"))
    q.add_argument("--orb-input-region",choices=("xshape","gdk"),default="xshape")
    a=q.parse_args()
    def refuse(message):return p7._startup_refused(message)
    if a.verify_joint_assets:
        if a.official_dsh_home is not None or a.existing_official_app_normally_exited or a.orb_input_region!="xshape":
            return refuse("联合离线核验不允许官档案或真实输入区参数。")
    elif a.official_dsh_home is None or not a.existing_official_app_normally_exited:
        return refuse("须明确同一已配置官档案、已正常退出原App及本次联合范围。")
    try:plan=asset_plan(a)
    except Exception:return refuse("原官alpha.1锁或小球本地资源未通过；不会自动下载。")
    try:selected=select_existing_memory(a.existing_memory_state)
    except (OSError,TypeError,ValueError,sqlite3.Error):
        return refuse("明确选择的原本机私有档案不可用；未创建、迁移、切换或读取记忆正文。")
    if a.confirmed_joint_new_memory_preview and selected is None:
        return refuse("明确的新记忆联验需要本人选定原有私有档案，未创建新档。")
    if a.verify_joint_assets:
        print("联合候选本地资产已核；不证明官插件/双槽、Unix、GUI或设备。")
        if selected is not None:print(json.dumps({"sharedMemoryProfileSelected":selected.current(),"officialMemoryOwnerReady":None}))
        return 0
    home=a.official_dsh_home
    runtime=Path(os.environ.get("XDG_RUNTIME_DIR",""))
    data=Path(os.environ.get("XDG_DATA_HOME",str(Path.home()/".local/share")))
    try:
        if not home.is_absolute() or home.resolve(strict=True)!=home or not home.is_dir():raise ValueError()
        if not runtime.is_absolute() or runtime.resolve(strict=True)!=runtime or not runtime.is_dir() or runtime.stat().st_uid!=os.getuid():raise ValueError()
        if not os.environ.get("WAYLAND_DISPLAY") or not data.is_absolute():raise ValueError()
        workspace=data/"kouwen"/"desktop-text-workspace";workspace.mkdir(parents=True,mode=0o700,exist_ok=True)
        if not _kept_dir(workspace) or any(workspace.iterdir()):raise ValueError()
        subprocess.run(["unshare","-Ur","true"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=5)
        prepare=getattr(p7,"_prepare_paired_native",None)
        if callable(prepare):runner=prepare(a.orb_input_region)
        elif a.orb_input_region=="xshape":runner=p7._prepare_native()
        else:raise ValueError()
        nav=capture_desktop_profile(home)
        roots=private_roots(runtime)
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
        return refuse("原官档案、私有工作区、Wayland、沙箱或原生资源不可用。")
    textroot,voiceroot=roots;epoch=secrets.token_hex(16);tsecret=secrets.token_hex(32);vsecret=secrets.token_hex(32)
    deadline=int(time.time()*1000)+_BATCH_SECONDS*1000;mono=time.monotonic()+_BATCH_SECONDS
    env={k:os.environ[k] for k in _ENV if k in os.environ}
    env.update(DSH_HOME=str(home),XDG_DATA_HOME=str(data),APPIMAGE_EXTRACT_AND_RUN="1",
               DSH_KOUWEN_JOINT_EPOCH=epoch,DSH_KOUWEN_JOINT_TEXT_ID=textroot.name.removeprefix("kouwen-dsh-"),
               DSH_KOUWEN_JOINT_TEXT_SECRET=tsecret,DSH_KOUWEN_JOINT_VOICE_ID=voiceroot.name.removeprefix("kouwen-dsh-"),
               DSH_KOUWEN_JOINT_VOICE_SECRET=vsecret,DSH_KOUWEN_JOINT_DEADLINE=str(deadline))
    text=voice=core=audio_worker=audio_session=audio_source=None;timer=None
    try:
        if selected is not None:env.update(selected.official_environment())
        if a.confirmed_joint_new_memory_preview:env["DSH_KOUWEN_JOINT_MEMORY_PREVIEW"]="1"
        process=subprocess.Popen([str(a.appimage),"--ozone-platform=wayland"],env=env,
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        text=OfficialDesktopLink(textroot,tsecret,process);voice=OfficialDesktopLink(voiceroot,vsecret,process,voice_preview=True)
        confirmed=ready(text,epoch,voiceroot,deadline)
        print(json.dumps({"officialJointCarrierReady":confirmed,"rawAudioOpened":False,"realProvider":0,"device":0}),flush=True)
        if not confirmed:return 2
        from gi.repository import GLib
        from desktop.assistant.ordinary_audio_consent import present_native_desktop_audio_approval
        from desktop.qa.native_ordinary_cloud_dsh import OrdinaryAudioWorker
        # Revalidate after actual launch readiness. The same original file
        # is used by this Host and the opted-in official command plugin.
        # Merely selecting it does not prove an actual owner/peer ingress.
        with joint_assistant(selected) as assistant:
            if selected is not None:
                print(json.dumps({"sharedMemoryProfileSelected":True,"officialMemoryOwnerReady":None}),flush=True)
            core=JointCompanionHost(assistant,text_link=text,voice_link=voice,
                epoch=epoch,batch_deadline=mono,canonical_workbench=True,appearance_data_root=data,official_nav_profile=nav,
                memory_selected=selected if a.confirmed_joint_new_memory_preview else None)
            stop=threading.Event()
            def expiry():
                if not stop.wait(max(0,mono-time.monotonic())):core.close_remaining("expired")
            threading.Thread(target=expiry,daemon=True,name="kw-joint-expiry").start()
            published=None
            def next_slot():
                nonlocal published,audio_session,audio_source,audio_worker
                if stop.is_set() or time.monotonic()>=mono:return False
                with core.lock:
                    if core._joint_phase=="closed" or core._closing:return False
                    failed=core.phase=="error" and core._joint_phase=="text"
                if failed:
                    core.close_remaining("first_unconfirmed");return False
                proof=core.text_completion()
                if proof is None:return True
                if published is None:
                    if not core.publish_second_slot_handoff(proof):
                        core.close_remaining("first_unconfirmed");return False
                    published=proof
                memory=core._joint_memory
                if memory is not None and memory.state!="complete":
                    if memory.state in ("unknown","closed"):
                        core.close_remaining("memory_unconfirmed");return False
                    return True
                if not (voiceroot/"speech-provider-status.json").exists():return True
                if voice.wait_voice_provider(timeout=.2) is not True:
                    core.close_remaining("voice_unavailable");return False
                # Actual separate original native recording scope. No audio
                # opens until the user's later original mic gesture.
                owner=object();approval=present_native_desktop_audio_approval(owner,voice)
                if approval is None:
                    core.close_remaining("voice_declined");return False
                bound=core.activate_voice(proof,approval,owner)
                if bound is None:
                    approval.revoke(owner);core.close_remaining("voice_unavailable");return False
                audio_session,audio_source=bound
                audio_worker=OrdinaryAudioWorker(audio_session,audio_source,approval,owner);audio_worker.start()
                return False
            try:
                with make_server(core) as server:
                    if plan is not None:configure_joint_three(server,plan)
                    timer=GLib.timeout_add(250,next_slot)
                    serve_native(server,runner)
            finally:
                stop.set()
                if timer is not None:
                    try:GLib.source_remove(timer)
                    except Exception:pass
                if audio_worker is not None:audio_worker.stop()
                if audio_session is not None:audio_session.withdraw();audio_session.join(3)
                if audio_source is not None:audio_source.stop();audio_source.join(3)
        return 0
    except (OSError,ValueError,RuntimeError):return refuse("本次联合配对未确认，未自动重试。")
    finally:
        if text is not None:text.reset()
        if voice is not None:voice.reset()
        clean_roots(roots) # original official app deliberately stays available

if __name__=="__main__":raise SystemExit(main())
