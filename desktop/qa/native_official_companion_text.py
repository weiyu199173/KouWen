"""Paired original black-hole keyboard and the official Desktop application.

Default remains an explicit one-shot local text preview. A separate
voice preview is a new direct-audio scope and requires its own native consent. Calls the existing original
Host, real native ball, official already-installed plugin and user's official
configured provider. It never reads a Key or owner cookie. No second DSH.
Production use is gated behind exact package/route review and user approval.
"""
import argparse,hashlib,json,os,re,secrets,stat,subprocess,sys,tempfile,threading,time
from pathlib import Path
from desktop.assistant import Assistant
from desktop.assistant.official_desktop_link import OfficialDesktopLink
from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
from desktop.assistant.official_appearance import read_official_appearance
from desktop.assistant.official_desktop_navigation import capture_desktop_profile,_DesktopProfile
from desktop.host import Host,make_server,serve_native,_prepare_native,_check_web_assets

SIZE=411320769
SHA=("08016a7678625a02b691cdc0ca8a6835b361a744697c986bdde653df98bd58f9cd8533865"
     "b4ff2e5ccb0e28ee382f6682b3a5e688eef1ee8ec85480476f014e0")

DEFAULT_OFFICIAL_VERSION="0.4.0-alpha.1"
CANDIDATE_OFFICIAL_VERSION="0.4.0-alpha.2"
ALPHA2_SIZE=411627755
ALPHA2_SHA=("28df15bde7f286eb6874f0d6e4ec0d0f932ba7de4b1fba82553b3241a86729fc4552"
            "c09cbb900308cc45a712fa52a452a60dbbf596581e07eb3d6dee1f536737")
RC1_OFFICIAL_VERSION="0.4.0-rc.1"
RC1_SIZE=411660475
RC1_SHA=("ca9b80f09bf4727821df53fde981f1cbf011757225f8c4b6da32d4bd6abc03386a56bb2d700f6e30a8d"
         "677b2d9bdf5a26a3e30c487848b3741b6a75ef26ca599")



# Only the owner's already-registered canonical Desktop launcher. This
# opens/focuses (or normally cold-starts) that single official application,
# never a session, task, model request, URL or arbitrary command.
_WORKBENCH_ARGV=("/usr/bin/gtk-launch","deepseek-harness-kouwen")
_WORKBENCH_ENV=("PATH","HOME","USERPROFILE","SHELL","LANG","LANGUAGE","LC_ALL",
    "XDG_RUNTIME_DIR","XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_CACHE_HOME","XDG_STATE_HOME",
    "XDG_CURRENT_DESKTOP","XDG_SESSION_TYPE","WAYLAND_DISPLAY","DISPLAY","XAUTHORITY","DBUS_SESSION_BUS_ADDRESS")


def _canonical_workbench_available():
    try:
        item=Path.home()/".local/share/applications/deepseek-harness-kouwen.desktop"
        state=item.lstat()
        return (sys.platform=="linux" and os.access(_WORKBENCH_ARGV[0],os.X_OK)
                and stat.S_ISREG(state.st_mode) and state.st_uid==os.getuid()
                and not state.st_mode&0o022)
    except (OSError,ValueError):
        return False


def _open_canonical_workbench():
    if not _canonical_workbench_available():
        return False
    # The existing .desktop wrapper owns the approved profile. Do not pass
    # any model key, companion secret, target or arbitrary environment option.
    env={k:os.environ[k] for k in _WORKBENCH_ENV if k in os.environ}
    # The application profile has private XDG data; the canonical launcher
    # was registered in the ordinary application-menu data location. The
    # fixed wrapper—not this pet—selects the same official private profile.
    env["XDG_DATA_HOME"]=str(Path.home()/".local/share")
    try:
        subprocess.run(list(_WORKBENCH_ARGV),env=env,stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=4)
        return True # launcher accepted; not proof of an actually visible window
    except (OSError,subprocess.SubprocessError):
        return False


class CompanionHost(Host):
    def __init__(self,*args,canonical_workbench=False,appearance_data_root=None,plain_keyboard=False,official_nav_profile=None,**kwargs):
        if type(plain_keyboard) is not bool or plain_keyboard and kwargs.get("dsh_text_only") is not True:
            raise ValueError("Invalid one-text preview")
        self._plain_keyboard=plain_keyboard;self._ordinary_dispatch=None
        self._ordinary_voice=None
        self._visual_voice_pending=None;self._visual_voice_worker=None
        self._independent_root=None
        super().__init__(*args,**kwargs)
        if type(self.dsh) is OfficialOrdinaryLink and not self.dsh.bind_host_wire_lock(self.lock):raise ValueError("Original ordinary Host lock unavailable")
        self._canonical_workbench=(canonical_workbench is True and type(self.dsh) in (OfficialDesktopLink,OfficialOrdinaryLink)
                                  and self.dsh.is_loopback_fixture is False)
        self._workbench_pending=False
        # Only the actual paired launcher can provide its pre-launch selected
        # profile metadata. No public route, availability or navigation yet.
        self._official_nav_profile=(official_nav_profile if self._canonical_workbench
            and type(official_nav_profile) is _DesktopProfile and official_nav_profile.current() else None)
        self._official_nav_launch=((self.dsh,self.dsh.process,self._official_nav_profile)
            if self._official_nav_profile is not None else None)
        # Only the actual paired launcher knows its official data root.
        # This is four cosmetic values, not a task or permission source.
        self._appearance_data_root=(appearance_data_root if self._canonical_workbench
            and isinstance(appearance_data_root,Path) and appearance_data_root.is_absolute() else None)

    def bind_independent_root(self,model,*,authorized,authorize_dsh,share_recent=False,share_task=False,web=None,visual=None,portal_authorized=None):
        # Trusted in-process binding only. The public command cannot select
        # a model, declare consent, mint a task ID, or supply a proposal.
        from desktop.assistant.independent_root import IndependentRootOwner
        with self.lock:
            if (not self._plain_keyboard or type(self.dsh) is not OfficialOrdinaryLink or self._closing
                    or self._independent_root is not None or self._local_reply is not None):return False
            try:self._independent_root=IndependentRootOwner(self,model,authorized=authorized,
                authorize_dsh=authorize_dsh,share_recent=share_recent,share_task=share_task,web=web,visual=visual,portal_authorized=portal_authorized)
            except ValueError:return False
            return True

    def _stop_local_reply_locked(self,reply_id):
        owner=self._independent_root
        if owner is not None and owner.schedule is not None and owner.schedule.withdraw_review_locked(reply_id):return True
        if owner is not None and owner.stop_original_freefall_task_locked(reply_id):
            self.phase="stopping";self.detail="Freefall 正在停止当前任务。";return True
        pending=self._local_reply
        stopped=super()._stop_local_reply_locked(reply_id)
        if stopped and self._independent_root is not None:
            local=self._independent_root.stop_pending_work(pending)
            if local is not None:
                self.detail="本机已阻断继续操作，正在核对资源释放。" if local else "本机已阻断继续操作，停止结果仍需核对。"
        return stopped

    def bind_ordinary_voice(self,native_consent=None,*,click_to_authorize=False,original_freefall_asr=False,original_freefall_early="auto",original_voice_intent=False):
        from desktop.assistant.official_ordinary_voice import OrdinaryVoiceController
        with self.lock:
            if (type(self.dsh) is not OfficialOrdinaryLink or self._ordinary_voice is not None
                    or self._continuous_voice is not None or self._closing or not self._plain_keyboard):return False
            profile=self.assistant;project=self.dsh_project
            self._ordinary_voice=OrdinaryVoiceController(self.dsh,submit_voice=self._submit_ordinary_voice,
                owner_current=lambda:not self._closing and (self._independent_root is not None or self._dsh_unknown_stop is None)
                    and self.assistant is profile and self.dsh_project==project
                    and ((self._independent_root is not None and self._independent_root._original_portal_only()
                          and self._independent_root.work is not None and self._independent_root.work.status=="running"
                          and self._independent_root._portal_owner_current()) or profile._profile_file_current(profile.path)),
                native_consent=native_consent,click_to_authorize=click_to_authorize,original_freefall_asr=original_freefall_asr,original_freefall_early=original_freefall_early,
                submit_provisional=self._submit_original_voice_intent if original_voice_intent else None,
                finish_provisional=self._finish_original_voice_intent if original_voice_intent else None)
            return True

    def _submit_original_voice_intent(self,receipt):
        from desktop.assistant.official_ordinary_voice import OriginalVoiceIntentReceipt
        with self.lock:
            owner=self._independent_root
            if (type(receipt) is not OriginalVoiceIntentReceipt or receipt.controller is not self._ordinary_voice or receipt.link is not self.dsh
                    or self._closing or owner is None or not receipt.current() or not owner.can_accept()):return False
            return owner.submit(receipt.text,voice=receipt,original_partial=True) is True

    def _finish_original_voice_intent(self,receipt,partial):
        with self.lock:
            owner=self._independent_root
            if self._closing or owner is None:return False
            result=owner.finish_original_voice_intent(receipt,partial)
        return self._submit_ordinary_voice(receipt) if result is None else result

    def _submit_ordinary_voice(self,receipt):
        from desktop.assistant.official_ordinary_voice import OrdinaryVoiceReceipt
        if type(receipt) is not OrdinaryVoiceReceipt or receipt.controller is not self._ordinary_voice or receipt.link is not self.dsh:return False
        # One already-selected complete utterance may wait for the prior
        # ordinary task to settle. No automatic duplicate/resend, no prompt
        # while busy, no Host lock held while waiting. A new onset, mic
        # closure or Stop invalidates this exact unadmitted candidate.
        while receipt.current():
            with self.lock:
                if self._closing or (self._independent_root is None and self._dsh_unknown_stop is not None) or not receipt.current():return False
                if self._independent_root is not None:
                    owner=self._independent_root
                    if owner.can_accept():return owner.submit(receipt.text,voice=receipt)
                    work=owner.work
                    if ((work is not None and work.kind=="visual" and work.job.turn is self._local_reply
                            and work.status=="running" and not work.revoked) or
                            self._local_reply is not None and self._local_reply.dsh and owner.active is not None):
                        # Do not block the real ASR decoder on a human/system
                        # authorization dialog. One newest *unadmitted* sealed
                        # receipt may wait; existing visual task keeps authority.
                        from desktop.voice.continuous import ORDINARY_FINAL_DEFERRED
                        self._visual_voice_pending=receipt
                        if self._visual_voice_worker is None:
                            self._visual_voice_worker=threading.Thread(target=self._drain_visual_voice,name="kw-root-visual-voice",daemon=True)
                            self._visual_voice_worker.start()
                        return ORDINARY_FINAL_DEFERRED
                elif self._local_reply is None and self.dsh.can_accept():
                    return self._ask_dsh_locked(receipt.text,source="voice",fresh=False,voice_current=receipt.current)
            time.sleep(.05)
        return False

    def _drain_visual_voice(self):
        from desktop.assistant.visual_voice_control import (interpret_visual_voice,VisualVoiceAnswer,
            VisualVoiceReplacement,publish_visual_voice_answer_locked,publish_visual_voice_replacement_locked)
        attempted=None;answer=None
        while True:
            receipt=None;accepted=False;control=None
            with self.lock:
                r=self._visual_voice_pending;owner=self._independent_root
                if r is None:
                    self._visual_voice_worker=None;return
                if self._closing or not r.current() or owner is None:
                    self._visual_voice_pending=None;receipt=r
                elif owner.can_accept():
                    self._visual_voice_pending=None;receipt=r
                    if type(answer) is VisualVoiceAnswer and answer.receipt is r:
                        accepted=publish_visual_voice_answer_locked(self,answer,r)
                    elif type(answer) is VisualVoiceReplacement and answer.answer.receipt is r:
                        accepted=publish_visual_voice_replacement_locked(self,answer,r)
                    else:accepted=owner.submit(r.text,voice=r) is True
                elif attempted is not r and owner.work is not None and owner.work.kind=="visual" and owner.work.job.turn is self._local_reply and owner.work.status=="running":
                    attempted=r;answer=None;control=(owner,owner.work,r)
            if control is not None:
                outcome=interpret_visual_voice(self,*control)
                with self.lock:
                    if self._visual_voice_pending is control[2]:
                        if type(outcome) is bool:
                            receipt=self._visual_voice_pending;self._visual_voice_pending=None;accepted=outcome
                        elif type(outcome) in (VisualVoiceAnswer,VisualVoiceReplacement):answer=outcome
            if receipt is not None:receipt.controller.deferred_result(receipt,accepted)
            elif control is None:time.sleep(.05)

    def mute_voice(self):
        voice=self._ordinary_voice
        if voice is not None:
            if self._closing:voice.withdraw()
            else:
                old=voice.capture_view()
                if old["active"]:voice.request_capture(False,old["captureRevision"])
        return super().mute_voice()

    def begin_shutdown(self,*,wait_for_voice=False):
        with self.lock:
            if self._independent_root is not None:self._independent_root.close()
        worker=super().begin_shutdown(wait_for_voice=wait_for_voice)
        if wait_for_voice and self._ordinary_voice is not None and not self._ordinary_voice.shutdown_confirmed():
            print("麦克风释放尚未核实。",file=sys.stderr)
        return worker

    def snapshot(self,*,native=False):
        with self.lock:
            owner=self._independent_root
            if owner is not None and owner.schedule is not None:owner.schedule.refresh_locked()
            memory_view=owner.memory.refresh_locked() if owner is not None else None
        state=super().snapshot(native=native)
        with self.lock:
            root=self._appearance_data_root if not self._closing else None
        # Local read only; do not delay Stop under the Host lock. Bad/missing
        # cache supplies no new value, not a default or an accepted command.
        appearance=read_official_appearance(root) if root is not None else None
        voice=self._ordinary_voice
        voice_view=voice.capture_view() if voice is not None else None
        with self.lock:
            state["officialWorkbench"]={"available":self._canonical_workbench and not self._closing
                and not self._workbench_pending and _canonical_workbench_available()}
            if (appearance is not None and not self._closing and self._canonical_workbench
                    and root is self._appearance_data_root):
                state["officialAppearance"]=appearance
            if type(self.dsh) is OfficialOrdinaryLink:
                from desktop.assistant.official_ordinary_navigation import view_locked
                nav=view_locked(self)
                observed=state.get("dshTextTurn")
                if nav is not None and type(observed) is dict and observed.get("status")=="reply" and all(nav[k]==observed.get(k) for k in ("taskId","revision","turn")):
                    state["officialTaskNavigation"]=nav
                state["officialOrdinaryInput"]={"available":not self._closing and self._local_reply is None and self.dsh.can_accept(),
                    "connected":not self._closing and self.dsh.available(),
                    "voiceAvailable":voice_view is not None and voice_view["available"]}
                if self._independent_root is not None:
                    self._independent_root.memory.guard_snapshot_locked(state,memory_view)
                    state["officialOrdinaryInput"]["available"]=self._independent_root.can_accept()
                    state["officialOrdinaryInput"]["connected"]=self._independent_root.available()
                    state["independentRoot"]=True
                    state["independentRootDiagnostic"]=self._independent_root._root_diagnostic
                    state["independentReadAloudDiagnostic"]=dict(self._independent_root._tts_diagnostic)
                    if self._independent_root.parallel.available():
                        state["independentParallelTasks"]=self._independent_root.parallel.public_briefs_locked()
                    if self._independent_root.schedule is not None:
                        state["independentScheduleBriefs"]=self._independent_root.schedule.public_briefs_locked()
                    reply=self._independent_root.reply_view(state)
                    if reply is not None:state["independentRootReply"]=reply
                    reading=self._independent_root.clarification_view()
                    if reading is not None:state["independentClarificationSpeech"]=reading
                    work=self._independent_root.work_view(state)
                    if work is not None:state["independentRootWork"]=work
                    state["independentDesktopPermission"]=self._independent_root.desktop_permission_state()
                    # Content-free native setup diagnosis only. Never a
                    # permission-grant, device action, task/goal/code or
                    # provider readiness claim for the page.
                    from desktop.dsh_visual.official_desktop_vision import OfficialNativeDesktopCapability
                    from desktop.dsh_visual.original_rust_portal import OriginalRustPortalCapability
                    visual=self._independent_root.visual
                    if type(visual) in (OfficialNativeDesktopCapability,OriginalRustPortalCapability):
                        state["independentDesktopDiagnostic"]=visual.setup_diagnostic()
                        result=visual.result_diagnostic()
                        if type(result) is dict and set(result)=={"protocol","proposal_route","submitted_route","submitted","new_frame","changed","app_focus","model_readback","terminal","native_effect","native_refusal","provider_failure"}:
                            state["independentDesktopResultDiagnostic"]=result
                if voice_view is not None:state["voice"]=voice_view
            elif self._plain_keyboard:
                # Remaining local admission only, not a provider-ready claim.
                state["officialTextPreview"]={"available":not self._closing and self.dsh.can_accept() is True}
        return state

    def command(self,payload):
        if type(payload) is dict and payload.get("kind")=="official_task_open":
            from desktop.assistant.official_ordinary_navigation import open_current
            return open_current(self,payload,_open_canonical_workbench)
        if type(payload) is dict and payload.get("kind")=="independent_clarification_stop":
            with self.lock:
                return (set(payload)=={"kind","id"} and self._independent_root is not None and
                        self._independent_root.stop_clarification_locked(payload["id"]))
        if type(payload) is dict and payload=={"kind":"independent_desktop_stop"}:
            with self.lock:return self._independent_root is not None and self._independent_root.stop_desktop_permission_locked()
        if type(payload) is dict and payload.get("kind")=="voice_capture" and self._ordinary_voice is not None:
            return set(payload)=={"kind","enabled","captureRevision"} and self._ordinary_voice.request_capture(payload["enabled"],payload["captureRevision"])
        if type(payload) is dict and payload.get("kind")=="official_workbench_focus":
            # No arbitrary argv/session/paths accepted. This has no access to
            # the model channel or its spent task slot.
            with self.lock:
                if (set(payload)!={"kind"} or not self._canonical_workbench or self._closing
                        or self._workbench_pending or not _canonical_workbench_available()):
                    return False
                self._workbench_pending=True
            try:
                return _open_canonical_workbench()
            finally:
                with self.lock:self._workbench_pending=False
        if not self._plain_keyboard or not isinstance(payload,dict) or payload.get("kind")!="text":
            return super().command(payload)
        # The explicitly selected original native text preview accepts one
        # arbitrary typed goal, not a local command, tool, or voice draft.
        # Preserve the original HTTP _TextSubmission object (and its actual
        # receipt slots); the private prefix is only the existing fresh-task
        # dispatcher, stripped by Host before the actual model sees the text.
        ordinary=type(self.dsh) is OfficialOrdinaryLink
        explicit_new=payload.get("newSession",False)
        if (type(payload.get("text")) is not str or
                (set(payload)!={"kind","text"} and
                (not ordinary or set(payload)!={"kind","text","newSession"} or type(explicit_new) is not bool))):return False
        raw=payload["text"];text=raw.strip()
        prefix="DSH " if ordinary else "DSH 新任务 "
        if not text or len(prefix+text)>2000 or "\x00" in text:return False
        try:
            if len(text.encode("utf-8"))>8000:return False
        except UnicodeError:return False
        with self.lock:
            # Reject exhausted/unknown single-shot attempts before the old
            # Host command can clear its previous genuine reply or history.
            # Same original Host lock serializes two local text submissions.
            if self._independent_root is not None:
                return self._independent_root.submit(text,explicit_new=explicit_new)
            if self._closing or type(self.dsh) is OfficialOrdinaryLink and self._local_reply is not None or self.dsh.can_accept() is not True:return False
            payload["text"]=prefix+text
            had_new="newSession" in payload
            if had_new:payload.pop("newSession")
            if ordinary:self._ordinary_dispatch=(payload,text,explicit_new)
            try:return super().command(payload)
            finally:
                self._ordinary_dispatch=None
                payload["text"]=raw
                if had_new:payload["newSession"]=explicit_new

    def _ask_dsh_locked(self,prompt,note=None,**kw):
        # Only the original user's plain typed, new task, once. An exhausted
        # batch does not overwrite the current receipt or create new DSH work.
        if not isinstance(prompt,str) or not prompt.strip() or len(prompt.encode())>8000 or note is not None or kw.get("revise") is not None:return False
        if type(self.dsh) is OfficialOrdinaryLink and kw.get("source")=="voice":
            from desktop.assistant.official_ordinary_voice import OrdinaryVoiceReceipt
            current=kw.get("voice_current")
            r=getattr(current,"__self__",None)
            if (type(r) is not OrdinaryVoiceReceipt or r.controller is not self._ordinary_voice
                    or r.link is not self.dsh or r.text!=prompt or current!=r.current
                    or type(kw.get("fresh")) is not bool or not self.dsh.reserve_voice(r)):return False
        elif type(self.dsh) is OfficialDesktopLink and self.dsh.voice_preview:
            from desktop.assistant.continuous_voice import ContinuousFixtureSession
            session=self._continuous_voice
            if (type(session) is not ContinuousFixtureSession or not session.official_desktop_voice
                    or kw.get("source")!="voice" or kw.get("fresh") is not True
                    or not session.reserve_official_voice(prompt,kw.get("voice_current"))):return False
        else:
            if kw.get("source","text")!="text" or kw.get("voice_current") is not None:return False
            if not self.dsh.reserve():return False
        result=super()._ask_dsh_locked(prompt,note,**kw)
        if type(self.dsh) is OfficialOrdinaryLink and not result:self.dsh.reset()
        return result

def configure_paired_three(server,plan):
    # Only this already-bound original official companion lane chooses the
    # renderer. Exact fixture instances can test this same static seam.
    # Nothing here opens a device, expands a scope or changes command allowlists.
    from desktop.host import Handler
    from desktop.pet.three_renderer import paired_three_ready,PairedThreeHandler
    if (type(server.core) is not CompanionHost or type(server.core.dsh) not in (OfficialDesktopLink,OfficialOrdinaryLink)
            or not paired_three_ready(plan) or server.RequestHandlerClass is not Handler
            or getattr(server,"paired_three_assets",None) is not None):
        raise ValueError("Exact original official companion renderer required")
    server.paired_three_assets=plan
    server.RequestHandlerClass=PairedThreeHandler


def _image_issue(path,version=DEFAULT_OFFICIAL_VERSION):
    """Closed diagnostics from the original exact official artifact gate.

    Inspect only the explicitly supplied artifact; never scan installations
    or execute it. Reject nonregular paths before opening/reading.
    """
    if version==DEFAULT_OFFICIAL_VERSION:size,digest=SIZE,SHA
    elif version==CANDIDATE_OFFICIAL_VERSION:size,digest=ALPHA2_SIZE,ALPHA2_SHA
    elif version==RC1_OFFICIAL_VERSION:size,digest=RC1_SIZE,RC1_SHA
    else:return "version"
    try:
        if not path.is_absolute():return "path"
        before=path.lstat()
        if path.resolve(strict=True)!=path or not stat.S_ISREG(before.st_mode):return "path"
        if not before.st_mode&0o111:return "executable"
        if before.st_size!=size:return "version"
        with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as stream:
            actual=os.fstat(stream.fileno())
            if (not stat.S_ISREG(actual.st_mode) or (before.st_dev,before.st_ino)!=(actual.st_dev,actual.st_ino)):
                return "path"
            if not actual.st_mode&0o111:return "executable"
            if actual.st_size!=size or hashlib.file_digest(stream,"sha512").hexdigest()!=digest:return "version"
        return None
    except FileNotFoundError:return "missing"
    except (OSError,ValueError,RuntimeError):return "unreadable"


_IMAGE_ERRORS={
    "path":"请选择官方 AppImage 的绝对普通文件路径（不使用符号链接）。",
    "executable":"官方 AppImage 尚不可执行，请先核对本地文件的执行权限。",
    "version":"AppImage 的长度或 SHA512 与锁定的官方 Desktop 0.4.0-alpha.1 Linux x64 预览版不一致。",
    "missing":"指定的官方 AppImage 不存在，请先取得项目锁定的官方版本。",
    "unreadable":"无法读取指定的官方 AppImage，请检查本地文件权限。",
}


_DESKTOP_ENTRY_NOTICE=False

def _startup_refused(message):
    detail=message+" 未启动官方应用或本次任务，不会自动下载。"
    print(detail,file=sys.stderr)
    if _DESKTOP_ENTRY_NOTICE:
        from .linux_kouwen_launcher import show_startup_failure
        show_startup_failure(detail)
    return 2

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


def _prepare_paired_native(input_region):
    if input_region=="xshape":return _prepare_native()
    if input_region!="gdk" or sys.platform!="linux":raise RuntimeError("原生点击区域模式不可用。")
    from desktop.native.linux_overlay import prepare_startup
    return prepare_startup(input_region="gdk")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--appimage",required=True,type=Path)
    p.add_argument("--official-desktop-version",choices=(DEFAULT_OFFICIAL_VERSION,CANDIDATE_OFFICIAL_VERSION,RC1_OFFICIAL_VERSION),
        default=DEFAULT_OFFICIAL_VERSION,help="alpha.1 historical preview; alpha.2 historical asset verification; rc.1 current ordinary candidate")
    p.add_argument("--official-dsh-home",type=Path,help="Existing configured official Home; required for pairing, forbidden in asset-only verification")
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify-local-assets",action="store_true",
        help="Offline verification only: exact official AppImage and local orb assets; no profile, installation, app, device or task")
    mode.add_argument("--confirmed-one-official-text-preview",action="store_true")
    mode.add_argument("--confirmed-ordinary-chat","--confirmed-ordinary",dest="confirmed_ordinary_chat",action="store_true",
        help="Resident official Desktop with explicit user text or voice, original configured model, tools and official approvals; no automatic submit")
    p.add_argument("--enable-independent-schedule",action="store_true",help="Explicitly enable original root scheduled-task confirmation with official Automation")
    p.add_argument("--enable-root-clarification-read-aloud",action="store_true",
        help="Use the explicitly selected KouWen system/cloud/off speech preference for accepted short Root replies and genuine task status; no implicit cloud fallback. No microphone/screen opens automatically; suppress own audio from voice submission.")
    p.add_argument("--confirmed-independent-root",action="store_true",
        help="Explicit independent KouWen root on the selected existing private archive; send actual current text, authorized original dialogue history within the actual provider context and current or unresolved local task goal to the configured root model. Delegate only accepted work proposals to the official DSH capabilities.")
    p.add_argument("--confirmed-independent-web",action="store_true",
        help="Explicit independent lightweight public lookup using the current configured official web search service; actual public query only, no new provider/credential.")
    p.add_argument("--allow-manual-visual-key",action="store_true",
        help="Separate explicit legacy visual credential option if the selected official API-key route is unavailable")
    p.add_argument("--enable-computer-control",action="store_true",
        help="Opt-in independent Freefall whole-desktop capability. Explicit native desktop and official recipient consent before the first task; no automatic capture or input.")
    p.add_argument("--remember-desktop-permission",action="store_true",
        help="Use the original Freefall OS restore request only for this genuine KouWen desktop application identity; the OS retains permission authority. No screen opens automatically; explicit close revokes the saved choice.")
    p.add_argument("--confirmed-legacy-visual-release",
        help="One-time explicit owner/system review of an ended prior desktop share: exact TASK_ID:REV:EPOCH. Only after the actual old app and system share have ended; no replay, no new permission.")
    p.add_argument("--original-freefall-source",type=Path,
        help="Explicit verified original a85 Freefall source checkout for the first original Brain/Drive capability")
    p.add_argument("--original-freefall-deps",type=Path,
        help="Official original hash-locked Linux runtime dependency directory")
    p.add_argument("--original-freefall-desktop-policy",choices=("portal-original","gnome-protected"),
        help="Explicit original Freefall view: portal-original sends the full OS-shared screen, possibly including sensitive windows, to the already configured model; no extra Shell permission or masking. gnome-protected is the previous optional protective view. The real OS grant and original Stop always govern; no capture at launch.")
    p.add_argument("--original-freefall-decider",choices=("local","structured:deepseek:deepseek-flash"),default="local",
        help="Original Freefall decider for the explicitly selected configured DeepSeek ordinary route")
    p.add_argument("--desktop-worker",type=Path,help="Exact verified Freefall native worker ELF")
    p.add_argument("--desktop-worker-sha256",help="SHA256 of the exact native worker")
    p.add_argument("--ordinary-voice-diagnostics",action="store_true",help="Print changed fixed local microphone stages/aggregate counts, no audio or transcript")
    p.add_argument("--ordinary-preset",help="Use the owner's actual named official Agent preset; 'default' uses the current official default. Legacy ordinary launches without this flag keep chat.")
    p.add_argument("--ordinary-workspace",type=Path,help="Explicit existing canonical local directory selected by the owner for original official tools; never create or scan it.")
    p.add_argument("--enable-ordinary-voice",action="store_true",help="Configure the original signed ordinary speech service; audio remains off until the native microphone activation")
    p.add_argument("--existing-memory-state",type=Path,help="Explicit existing selected original archive; only used for ordinary Chat local task history")
    p.add_argument("--confirmed-ordinary-local-memory",action="store_true",help="Allow explicit local memory commands in the selected original private archive")
    mode.add_argument("--confirmed-one-official-voice-preview",action="store_true",
        help="Experimental one complete direct utterance; separate native raw-audio consent required")
    p.add_argument("--existing-official-app-normally-exited",action="store_true")
    p.add_argument("--submit-once",action="store_true",help="Send only the fixed fictional one-line event-horizon question through the original Host, once")
    p.add_argument("--orb-renderer",choices=("webp","three"),default="webp",help="Explicit experimental visual-only Three renderer; default original WebP")
    p.add_argument("--three-archive",type=Path,help="Exact verified offline Three.js r180 npm archive, required only for opted-in renderer")
    p.add_argument("--orb-quality",choices=("balanced","high"),help="Explicit local Three quality only; default balanced, high may demote on sustained slow draws")
    p.add_argument("--orb-input-region",choices=("xshape","gdk"),default="xshape",
        help="Explicit own GDK input-region mode (verified scale-one ABI only); default original XShape")
    p.add_argument("--original-freefall-early",choices=("auto","on","off"),default="auto",help="Original Freefall early STT; cloud on may cost another request after real continued speech. Auto keeps original local-only speculative rule.")
    p.add_argument("--desktop-entry-launch",action="store_true",
        help="Show fixed startup refusal visibly from a normal desktop menu; no permission or sandbox changes.")
    args=p.parse_args()
    global _DESKTOP_ENTRY_NOTICE
    _DESKTOP_ENTRY_NOTICE=args.desktop_entry_launch and not args.verify_local_assets
    if args.confirmed_independent_root and (not args.confirmed_ordinary_chat or args.existing_memory_state is None):
        return _startup_refused("独立叩问需要本人明确选择普通入口和同一个现有私有档案，不新建第二档案。")
    original_freefall=args.original_freefall_source is not None or args.original_freefall_deps is not None
    if (original_freefall and args.original_freefall_desktop_policy is None
            or not original_freefall and args.original_freefall_desktop_policy is not None):
        return _startup_refused("原Freefall需明确选定电脑视图：portal-original（真实系统共享的完整屏幕，可能含敏感内容，发送给已配置模型）或 gnome-protected（原可选遮挡保护）。未打开屏幕或改变原共享范围。")
    original_portal_only=original_freefall and args.original_freefall_desktop_policy=="portal-original"
    if args.remember_desktop_permission and (not original_freefall or not args.enable_computer_control or not args.confirmed_ordinary_chat or args.verify_local_assets):
        return _startup_refused("记住电脑权限仅适用于本人明确选择的原Freefall普通桌面入口；系统保留实际授权决定。")
    if args.original_freefall_early!="auto" and (not original_freefall or not args.enable_ordinary_voice):
        return _startup_refused("Freefall提前转写需本人明确选定的原Freefall及普通语音入口。")
    if original_freefall:
        if (args.original_freefall_source is None or args.original_freefall_deps is None
                or not args.enable_computer_control or not args.confirmed_independent_root or args.verify_local_assets):
            return _startup_refused("原Freefall需要明确选择已验证的原源码和锁定依赖、独立普通入口及电脑操作。")
        try:
            from desktop.assistant.freefall_runtime import inspect_original_freefall_runtime,enable_original_freefall_runtime
            enable_original_freefall_runtime(inspect_original_freefall_runtime(args.original_freefall_source,args.original_freefall_deps))
        except (OSError,ValueError,RuntimeError,ImportError):
            return _startup_refused("原Freefall源码或锁定依赖核验失败；没有打开电脑权限或另换执行路径。")
    if args.confirmed_legacy_visual_release is not None and (
            args.verify_local_assets or not args.confirmed_independent_root or not args.enable_computer_control
            or not args.existing_official_app_normally_exited
            or re.fullmatch(r"[0-9a-f]{32}:[1-9][0-9]{0,15}:[0-9a-f]{32}",args.confirmed_legacy_visual_release) is None):
        return _startup_refused("仅本人明确核对实际旧程序/系统桌面共享已经退出后，正式入口可凭确切旧任务记录一次系统释放核对。")
    if args.enable_root_clarification_read_aloud and (not args.confirmed_independent_root or not args.enable_ordinary_voice or args.verify_local_assets):
        return _startup_refused("自动朗读仅限本人明确选择的独立叩问正式入口及原语音通道；不打开麦克风或屏幕。")
    if args.allow_manual_visual_key:
        return _startup_refused("完整桌面操作使用已配置官API，不手填Key；原独立单窗候选仍保留旧版回退。")
    if args.enable_computer_control and (args.desktop_worker is None or args.desktop_worker_sha256 is None):
        return _startup_refused("完整桌面操作需要明确选择已验证的原生Freefall worker与SHA256。")
    if (args.enable_computer_control or args.confirmed_independent_web or args.enable_independent_schedule) and not args.confirmed_independent_root:
        return _startup_refused("独立查询/电脑操作/长期任务需独立叩问正式普通入口及单独许可。")
    if (args.ordinary_preset is not None or args.ordinary_workspace is not None) and not args.confirmed_ordinary_chat:
        return _startup_refused("只有普通正式入口可选择官原预设和已有工作区。")
    if args.ordinary_preset is not None and (not args.ordinary_preset or args.ordinary_preset.strip()!=args.ordinary_preset
            or len(args.ordinary_preset.encode("utf-8"))>256 or any(ord(c)<32 or ord(c)==127 for c in args.ordinary_preset)):
        return _startup_refused("请指定本人现有官方 Agent 预设名称，或 default。")
    if args.enable_ordinary_voice and not args.confirmed_ordinary_chat:
        return _startup_refused("持续语音只允许新普通聊天授权。")
    if args.confirmed_ordinary_local_memory and (not args.confirmed_ordinary_chat or args.existing_memory_state is None):
        return _startup_refused("普通记忆需要本人已选的唯一现有私有档案。")
    if args.existing_memory_state is not None and not args.confirmed_ordinary_chat:
        return _startup_refused("仅普通模式可选择已有本机档案。")
    if args.verify_local_assets:
        if args.orb_input_region!="xshape":
            return _startup_refused("离线资产核验不会选择或核验实际 GDK 点击区域；请在正式配对启动时明确选择。")
        if args.official_dsh_home is not None or args.submit_once or args.existing_official_app_normally_exited:
            return _startup_refused("离线资产核验不接受官配置目录、正式启动或提交任务参数。")
    else:
        if (args.confirmed_ordinary_chat and args.official_desktop_version!=RC1_OFFICIAL_VERSION
                or not args.confirmed_ordinary_chat and args.official_desktop_version!=DEFAULT_OFFICIAL_VERSION):
            return _startup_refused("普通聊天候选需要精确 rc.1；原 alpha.1 单次诊断及 alpha.2 离线核验保留。")
        if args.official_dsh_home is None:
            return _startup_refused("配对启动需要明确指定同一个已配置的官方目录（--official-dsh-home）。")
        if not args.existing_official_app_normally_exited or (args.confirmed_one_official_voice_preview or args.confirmed_ordinary_chat) and args.submit_once:
            return _startup_refused("配对启动需确认原官应用已正常退出；语音试验不能自动提交固定文字。")
    if ((args.orb_renderer=="three")!=(args.three_archive is not None) or
            args.orb_renderer!="three" and args.orb_quality is not None):
        return _startup_refused("Three 外观需明示选择并提供锁定 r180 离线包；原 WebP 不接受 Three 参数。")
    if sys.platform!="linux":
        return _startup_refused("当前配对候选仅锁定 Linux x64 官方 Desktop 预览版。")
    issue=_image_issue(args.appimage,args.official_desktop_version)
    if issue=="version":
        return _startup_refused("AppImage 的长度或 SHA512 与锁定的官方 Desktop "+args.official_desktop_version+" Linux x64 预览版不一致。")
    if issue is not None:return _startup_refused(_IMAGE_ERRORS[issue])
    # Same static asset validation for launch and offline check, before
    # any profile lookup, write, native startup or child process.
    try:_check_web_assets(timeline=False)
    except (OSError,RuntimeError):
        return _startup_refused("随附的小球界面资源缺少或无法读取；请核对当前完整代码或离线包。")
    three_plan=None
    if args.orb_renderer=="three":
        # Fail before creating private pairing/starting any official App,
        # not after the owner has opened the microphone or entered a task.
        import tarfile
        try:
            from desktop.pet.three_renderer import prepare_paired_three_assets
            three_plan=prepare_paired_three_assets(args.three_archive,quality=args.orb_quality or "balanced")
        except (OSError,ValueError,RuntimeError,KeyError,ImportError,tarfile.TarError):
            return _startup_refused("Three.js r180 离线包或渲染资源未通过锁定检查；可核对本地离线包，或保留原 WebP。")
    if args.verify_local_assets:
        look="原 WebP" if three_plan is None else ("Three 高画质" if args.orb_quality=="high" else "Three 平衡")
        print("本地资产核验通过：官方 Desktop "+args.official_desktop_version+" Linux x64、小球必要静态资源、"+look+"。")
        print("仅检查本地资产；尚未验证插件安装、官配置、实际原生界面或设备。未启动应用或任务。")
        if args.official_desktop_version==DEFAULT_OFFICIAL_VERSION:
            print("下一步：参见 desktop/qa/README.md 的 P7 安装和启动准备；真正配对仍需本人确认。")
        elif args.official_desktop_version==CANDIDATE_OFFICIAL_VERSION:
            print("alpha.2 配对仍关闭，保留原历史资产核验；不会更改或替换 alpha.1。")
        else:
            print("rc.1 仅完成官方原始资产核验；普通配对另需现有插件、原配置及本人明确授权。")
        return 0
    # This is the already-configured official Home selected by the owner,
    # not a new official profile. Check metadata only; do not read files.
    dsh_home=args.official_dsh_home
    try:
        profile_ok=(dsh_home.is_absolute() and dsh_home.resolve()==dsh_home
                    and not dsh_home.is_symlink() and dsh_home.is_dir())
    except (OSError,ValueError,RuntimeError):profile_ok=False
    if not profile_ok:
        return _startup_refused("请明确选择同一个已配置的官方目录（已有、绝对且非链接），不要创建另一套配置。")
    runtime=Path(os.environ.get("XDG_RUNTIME_DIR",""))
    try:
        runtime_ok=(runtime.is_absolute() and runtime.resolve()==runtime
                    and runtime.is_dir() and runtime.stat().st_uid==os.getuid())
    except (OSError,ValueError,RuntimeError):runtime_ok=False
    if not runtime_ok:
        return _startup_refused("本机当前用户的 XDG_RUNTIME_DIR 不可用或归属不符，请回到本人正常图形会话核对。")
    if not os.environ.get("WAYLAND_DISPLAY"):
        return _startup_refused("当前配对入口需要正常 Wayland 图形会话（WAYLAND_DISPLAY），请勿代填虚假显示地址。")
    data=Path(os.environ.get("XDG_DATA_HOME",str(Path.home()/".local/share")))
    workspace=args.ordinary_workspace if args.ordinary_workspace is not None else data/"kouwen"/"desktop-text-workspace"
    workspace_identity=None
    try:
        if args.ordinary_workspace is None:workspace.mkdir(parents=True,mode=0o700,exist_ok=True)
        info=workspace.lstat()
        workspace_ok=(workspace.is_absolute() and workspace.resolve()==workspace and stat.S_ISDIR(info.st_mode))
        if args.ordinary_workspace is None:
            workspace_ok=(workspace_ok and info.st_uid==os.getuid() and stat.S_IMODE(info.st_mode)==0o700
                and (args.confirmed_ordinary_chat and (args.ordinary_preset is not None or args.confirmed_independent_root) or not any(workspace.iterdir())))
        if workspace_ok:workspace_identity=(info.st_dev,info.st_ino)
    except (OSError,ValueError,RuntimeError):workspace_ok=False
    if not workspace_ok:
        return _startup_refused("请选择本人已明确允许的真实现有工作区；旧专用空目录须保持私有。未创建或清空所选用户目录。")
    def workspace_current():
        try:
            s=workspace.lstat()
            return (workspace.resolve()==workspace and stat.S_ISDIR(s.st_mode)
                    and (s.st_dev,s.st_ino)==workspace_identity)
        except (OSError,ValueError,RuntimeError):return False
    selected=None
    if args.existing_memory_state is not None:
        from desktop.qa.native_official_joint_launch import select_existing_memory
        try:selected=select_existing_memory(args.existing_memory_state)
        except (OSError,ValueError,RuntimeError):return _startup_refused("选中的本机档案无法核对；未启动。")
    pair=secrets.token_hex(16);secret=secrets.token_hex(32)
    root=runtime/(("kouwen-ordinary-" if args.confirmed_ordinary_chat else "kouwen-dsh-")+pair)
    try:root.mkdir(mode=0o700)
    except OSError:
        return _startup_refused("无法建立本次私有配对目录，请先核对当前图形会话的运行目录。")
    # Existing official app settings and credential storage remain exactly
    # where the user configured them. No environment API key is read/copied.
    allowed=("PATH","HOME","USERPROFILE","SHELL","LANG","LANGUAGE","XDG_RUNTIME_DIR","XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_CACHE_HOME","XDG_STATE_HOME",
             "XDG_CURRENT_DESKTOP","XDG_SESSION_TYPE","WAYLAND_DISPLAY","DISPLAY","XAUTHORITY","DBUS_SESSION_BUS_ADDRESS")
    env={k:os.environ[k] for k in allowed if k in os.environ}
    env.update(DSH_HOME=str(dsh_home),APPIMAGE_EXTRACT_AND_RUN="1",XDG_DATA_HOME=str(data))
    if args.confirmed_ordinary_chat:
        env.update(DSH_KOUWEN_ORDINARY_ID=pair,DSH_KOUWEN_ORDINARY_SECRET=secret,
            DSH_KOUWEN_ORDINARY_PRESET=args.ordinary_preset or ("default" if args.confirmed_independent_root else "chat"),
            DSH_KOUWEN_ORDINARY_WORKSPACE=str(workspace),
            DSH_KOUWEN_ORDINARY_WORKSPACE_IDENTITY=f"{workspace_identity[0]}:{workspace_identity[1]}")
        if args.confirmed_independent_root:env["DSH_KOUWEN_ROOT_MODEL"]="1"
        if args.enable_root_clarification_read_aloud:env["DSH_KOUWEN_ROOT_CLARIFICATION_TTS"]="1"
        if args.enable_independent_schedule:env["DSH_KOUWEN_SCHEDULE_OWNER"]="1"
        if args.confirmed_independent_web:env["DSH_KOUWEN_ROOT_WEB"]="1"
        if args.enable_computer_control:env["DSH_KOUWEN_ROOT_DESKTOP_VISUAL"]="1"
        if original_freefall:env["DSH_KOUWEN_ROOT_FREEFALL_V1"]="1"
        if original_freefall and args.original_freefall_early=="on" and args.original_freefall_decider=="structured:deepseek:deepseek-flash":env["DSH_KOUWEN_ROOT_FREEFALL_VOICE_INTENT_V1"]="1"
        if args.enable_ordinary_voice:env["DSH_KOUWEN_ORDINARY_VOICE"]="1"
        if args.confirmed_ordinary_local_memory:
            try:env.update(selected.official_environment(),DSH_KOUWEN_ORDINARY_MEMORY="1")
            except (ValueError,OSError):return _startup_refused("原本机记忆档案已改变；未启动。")
    else:env.update(DSH_KOUWEN_PAIR_ID=pair,DSH_KOUWEN_PAIR_SECRET=secret)
    if args.confirmed_one_official_voice_preview:env["DSH_KOUWEN_VOICE_PREVIEW"]="1"
    failure="当前普通用户的用户命名空间检查未通过；请核对官方应用的沙箱支持，不要禁用沙箱。"
    try:
        from .linux_kouwen_launcher import user_namespace_probe,namespace_failure_message
        namespace=user_namespace_probe()
        if namespace!="ready":
            failure=namespace_failure_message(namespace)
            raise RuntimeError("local namespace check failed")
        failure="原生浮球依赖未能准备（GTK/WebKitGTK/X11）；请核对本机原生入口的系统依赖。"
        if args.orb_input_region=="gdk":
            failure="原生 GDK 点击区域依赖或已核验的 PyGObject ABI 不可用；未自动切换后端。"
        runner=_prepare_paired_native(args.orb_input_region)
    except (OSError,RuntimeError,subprocess.SubprocessError):
        # Same cleanup as the original gate: attempt only this newly
        # created empty directory. Never delete existing data or force it.
        try:root.rmdir()
        except OSError:failure+=" 本次临时目录未确认清理，请保持原样核对。"
        return _startup_refused(failure)
    # The owner explicitly confirmed the previous normal app fully exited.
    # Launch the same trusted official AppImage and same existing Home, once.
    nav_profile=capture_desktop_profile(dsh_home)
    process=subprocess.Popen([str(args.appimage),"--ozone-platform=wayland"],env=env,
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
    gateway=(OfficialOrdinaryLink(root,secret,process,owner_scope_current=workspace_current) if args.confirmed_ordinary_chat else
        OfficialDesktopLink(root,secret,process,voice_preview=args.confirmed_one_official_voice_preview))
    audio_worker=audio_session=audio_source=root_model=visual=clarification_owner=None
    diagnostic_stop=threading.Event()
    try:
        with tempfile.TemporaryDirectory(prefix="kw-native-paired-voice-" if gateway.voice_preview else "kw-native-paired-text-") as local:
            core=CompanionHost(selected.assistant if selected is not None else Assistant(Path(local)/"state.sqlite3"),dsh=gateway,dsh_text_only=True,
                               canonical_workbench=True,appearance_data_root=data,plain_keyboard=not (args.submit_once or gateway.voice_preview),
                               official_nav_profile=nav_profile)
            if args.confirmed_ordinary_chat:
                end=time.monotonic()+45
                while not gateway.available() and time.monotonic()<end:time.sleep(.1)
                ready={"officialOrdinaryReady":gateway.available(),"rawAudioOpened":False}
                if args.confirmed_ordinary_local_memory:ready["officialOrdinaryMemoryReady"]=gateway.memory_available()
                print(json.dumps(ready,separators=(",",":")),flush=True)
                if not gateway.available():return 2
                if args.confirmed_independent_root:
                    from desktop.assistant.official_root_model import OfficialRootModelLink
                    root_model=OfficialRootModelLink(gateway)
                    while not root_model.available() and time.monotonic()<end:time.sleep(.1)
                    root_ready=root_model.available()
                    print(json.dumps({"independentRootReady":root_ready,"rawAudioOpened":False},separators=(",",":")),flush=True)
                    if not root_ready or not selected.current():return 2
                    # Explicit launch consent covers only current selected
                    # root dialogue/goal and normal delegated official scope;
                    # the official runtime's actual approvals remain in force.
                    portal_authorized=lambda:not core._closing and core.dsh is gateway and workspace_current() and gateway.available()
                    if args.enable_computer_control:
                        try:
                            from desktop.dsh_visual.official_desktop_vision import OfficialDesktopVisionLink,present_official_full_desktop,present_original_freefall_desktop
                            extra={}
                            if original_freefall:
                                from desktop.dsh_visual.official_freefall_brain import OfficialFreefallVisionLink
                                from desktop.dsh_visual.freefall_confirmation import confirm_original_freefall_on_main
                                official_visual=OfficialFreefallVisionLink(root_model,decider=args.original_freefall_decider)
                                factory=present_original_freefall_desktop
                                extra=dict(decider=args.original_freefall_decider,confirm=confirm_original_freefall_on_main,
                                    remember_desktop=args.remember_desktop_permission,original_portal_only=original_portal_only,
                                    on_event=lambda app,task,event,current:core._independent_root is not None and
                                        core._independent_root.original_freefall_event(app,task,event,current))
                            else:
                                official_visual=OfficialDesktopVisionLink(root_model);factory=present_official_full_desktop
                            until=time.monotonic()+5
                            while not official_visual.available() and time.monotonic()<until:time.sleep(.1)
                            visual=factory(core.assistant,root_model,executable=args.desktop_worker,
                                sha256=args.desktop_worker_sha256,owner_current=(lambda:portal_authorized() and (core._independent_root is None or core._independent_root._portal_owner_current())) if original_portal_only else
                                    (lambda:selected.current() and (core._independent_root is None or core._independent_root._owner_current())),
                                review_action=lambda app,task,command,policy,current:
                                  core._independent_root is not None and core._independent_root.review_native_action(app,task,command,policy,current),
                                authorize_app_launch=lambda app,task,intent,proposal:
                                  core._independent_root is not None and core._independent_root.authorize_native_app_launch(app,task,intent,proposal),**extra)
                            print(json.dumps({"officialVisualProviderReady":official_visual.available(),
                                "screenOpened":False,"inputOpened":False},separators=(",",":")),flush=True)
                        except Exception:visual=None
                        print(json.dumps({"independentVisualConfigured":visual is not None,
                            "originalFreefallDesktopPolicy":args.original_freefall_desktop_policy if original_freefall else None,
                            "screenOpened":False,"inputOpened":False},separators=(",",":")),flush=True)
                    if args.confirmed_independent_web:
                        print(json.dumps({"independentWebConfigured":root_model.web_available(),"webOpened":False},separators=(",",":")),flush=True)
                    if not core.bind_independent_root(root_model,authorized=selected.current,
                            authorize_dsh=lambda _intent,_proposal:selected.current() and workspace_current() and gateway.available(),
                            share_recent=True,share_task=True,web=root_model if args.confirmed_independent_web else None,
                            visual=visual,portal_authorized=portal_authorized if original_portal_only else None):return 2
                    if args.confirmed_legacy_visual_release is not None:
                        from desktop.assistant import task_history
                        from desktop.dsh_visual.official_desktop_vision import OfficialNativeDesktopCapability
                        owner=core._independent_root
                        def reviewed_fresh_release():
                            return (type(visual) is OfficialNativeDesktopCapability and selected.current()
                                and owner._owner_current() and visual.recovery_available()
                                and not any(visual.permission_state().values()))
                        reviewed=task_history.record_legacy_visual_release_review(
                            core.assistant,core.dsh_project,args.confirmed_legacy_visual_release,reviewed_fresh_release)
                        print(json.dumps({"legacyVisualReleaseReviewed":reviewed},separators=(",",":")),flush=True)
                    if args.enable_independent_schedule:
                        from desktop.assistant.native_schedule_approval import present_schedule_approval
                        owner=core._independent_root
                        if owner.bind_schedule(gateway,present_schedule_approval):
                            until=time.monotonic()+10
                            while owner.schedule.clock() is None and time.monotonic()<until:time.sleep(.1)
                        print(json.dumps({"independentScheduleReady":owner.schedule is not None and owner.schedule.clock() is not None,
                            "rawAudioOpened":False},separators=(",",":")),flush=True)

                if args.enable_ordinary_voice:
                    # Only configure capability/readiness. The actual own
                    # native mic button click opens the original source;
                    # no launch-time consent, capture, or automatic upload.
                    if not core.bind_ordinary_voice(click_to_authorize=True,original_freefall_asr=original_freefall,original_freefall_early=args.original_freefall_early,
                        original_voice_intent=original_freefall and args.original_freefall_early=='on' and args.original_freefall_decider=='structured:deepseek:deepseek-flash'):return 2
                    print(json.dumps({"ordinaryVoiceClickToAuthorize":True,"ordinaryVoiceOriginalFreefallASR":original_freefall,"ordinaryVoiceOriginalFreefallEarly":args.original_freefall_early,"officialOrdinaryVoiceProviderReady":
                        core._ordinary_voice._provider_ready(),"rawAudioOpened":False},separators=(",",":")),flush=True)
                    if args.enable_root_clarification_read_aloud:
                        from desktop.assistant.root_speech_output import RootSpeechOutputLink
                        speech_link=RootSpeechOutputLink(root_model)
                        owner=core._independent_root
                        if owner is not None and owner.bind_clarification_read_aloud(speech_link,core._ordinary_voice):
                            clarification_owner=owner
                            until=time.monotonic()+2
                            while not speech_link.available() and time.monotonic()<until:time.sleep(.1)
                        else:speech_link.close()
                        print(json.dumps({"independentClarificationReadAloudReady":clarification_owner is not None and speech_link.available(),"speakerOpened":False},
                            separators=(",",":")),flush=True)
            if gateway.voice_preview:
                # Same original official process, no additional window or
                # microphone. A missing loaded row must fail before consent
                # and source creation, not after the user has spoken.
                ready=gateway.wait_voice_provider()
                print(json.dumps(dict(officialVoiceProviderReady=ready,rawAudioOpened=False,realProvider=0,device=0),
                    separators=(",",":")),flush=True)
                if ready is not True:return 2
                from desktop.assistant.ordinary_audio_consent import present_native_desktop_audio_approval
                from desktop.qa.native_ordinary_direct_audio import prepare_direct_audio_session
                from desktop.qa.native_ordinary_cloud_dsh import OrdinaryAudioWorker
                owner=object();approval=present_native_desktop_audio_approval(owner,gateway)
                if approval is None:return 2
                audio_session,audio_source=prepare_direct_audio_session(core,approval,owner)
                audio_worker=OrdinaryAudioWorker(audio_session,audio_source,approval,owner)
                audio_worker.start() # source remains closed until original mic click
            if args.ordinary_voice_diagnostics and core._ordinary_voice is not None:
                def diagnostic():
                    last=last_root=None
                    while not diagnostic_stop.wait(1):
                        try:
                            sample=core._ordinary_voice.diagnostic_history()["current"]
                            if sample is not None:
                                current={k:v for k,v in sample.items() if k not in ("elapsedMs",)}
                                if current!=last:
                                    print(json.dumps({"ordinaryVoiceDiagnostic":sample},separators=(",",":")),flush=True)
                                    last=current
                            with core.lock:
                                root=core._independent_root
                                diag=({"independentRootDiagnostic":root._root_diagnostic,
                                    "independentReadAloudDiagnostic":dict(root._tts_diagnostic)} if root is not None else None)
                                if diag is not None and root.visual is not None:
                                    from desktop.dsh_visual.official_desktop_vision import OfficialNativeDesktopCapability
                                    if type(root.visual) is OfficialNativeDesktopCapability:
                                        diag["independentDesktopDiagnostic"]=root.visual.setup_diagnostic()
                                        result=root.visual.result_diagnostic()
                                        if type(result) is dict and set(result)=={"protocol","proposal_route","submitted_route","submitted","new_frame","changed","app_focus","model_readback","terminal","native_effect","native_refusal","provider_failure"}:
                                            diag["independentDesktopResultDiagnostic"]=result
                            if diag is not None and diag!=last_root:
                                print(json.dumps(diag,separators=(",",":")),flush=True);last_root=diag
                        except Exception:return
                threading.Thread(target=diagnostic,daemon=True).start()
            with make_server(core) as server:
                if three_plan is not None:configure_paired_three(server,three_plan)
                if args.submit_once:
                    # Native UI is still the original app. No synthetic
                    # keyboard/input injection or alternate model client.
                    worker=threading.Thread(target=submit_fixed_text,args=(core,gateway),daemon=True)
                    worker.start()
                serve_native(server,runner)
    finally:
        diagnostic_stop.set()
        if audio_worker is not None:audio_worker.stop()
        if audio_session is not None:audio_session.withdraw();audio_session.join(3)
        if audio_source is not None:audio_source.stop();audio_source.join(3)
        if visual is not None:
            visual.close()
            if not visual.join(17):print(json.dumps({"visualNativeWorkerExited":False},separators=(",",":")),flush=True)
        if clarification_owner is not None:
            with clarification_owner.host.lock:clarification_owner._stop_clarification_locked()
            if not clarification_owner.join_clarification(4):
                print(json.dumps({"clarificationOutputExited":False},separators=(",",":")),flush=True)
        if root_model is not None:root_model.close()
        if type(gateway) is OfficialOrdinaryLink:gateway.close()
        else:gateway.reset()
        # Delete only this new randomly named local pairing directory, not
        # official app/profile/workspace. The official app stays available
        # for the user; no whole-process kill on a companion Stop.
        # Revoke the original ready proof before the new Client's polling
        # loop can republish its title, then remove only own navigation artifacts.
        try:
            ready_file=root/"ordinary-ready.json"
            st=ready_file.lstat()
            if stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_nlink==1 and stat.S_IMODE(st.st_mode)==0o600:ready_file.unlink()
        except OSError:pass
        for path in root.iterdir():
            if path.name in ("ordinary-navigation-ready.json","ordinary-navigation-title.json","ordinary-navigation-grant.json","ordinary-navigation-diagnostic.json","ordinary-parallel-ready.json") or re.fullmatch(r"ordinary-navigation-result-[0-9a-f]{64}\.json|ordinary-navigation-title-[0-9a-f]{16}\.json|o-[0-9a-f]{16}\.(?:sock|json)|\.nav-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}",path.name):
                try:
                    st=path.lstat()
                    own_type=stat.S_ISSOCK(st.st_mode) if path.name.endswith(".sock") else stat.S_ISREG(st.st_mode)
                    if own_type and st.st_uid==os.getuid() and st.st_nlink==1 and stat.S_IMODE(st.st_mode)==0o600:path.unlink()
                except OSError:pass
                continue
            if path.name in ("ordinary-memory-ready.json","ordinary-ready.json","ordinary-grant.json","ordinary.sock","bridge.sock","grant.json","grant.tmp","speech.sock","speech-grant.json","speech-grant.tmp","speech-provider-status.json","speech-provider-status.tmp","root-model-ready.json","root-model-grant.json","root-model.sock","root-web-ready.json","root-visual-ready.json","root-visual-grant.json","root-visual.sock","root-freefall-provider-ready.json","root-freefall-provider-ready.next","root-freefall-provider-grant.json","root-freefall-provider.sock","root-desktop-visual-ready.json","root-desktop-visual-grant.json","root-desktop-visual-diagnostic.json","root-desktop-visual-diagnostic.next","root-desktop-visual.sock","root-speech-preferences.json","root-speech-preferences.next","root-clarification-tts-ready.json","root-clarification-tts-ready.next","root-clarification-tts-grant.json","root-clarification-tts.sock","speech-preview.sock","speech-preview-grant.json","speech-preview-grant.tmp","speech-preview-seal.json","speech-preview-status.json","speech-preview-status.tmp","speech-voice-decision-request.json","speech-voice-decision-ready.json","speech-voice-decision-ready.json.next","speech-voice-decision-result.json","speech-voice-decision-result.json.next") or path.name.startswith("used-"):
                if not path.is_dir():path.unlink(missing_ok=True)
        try:root.rmdir()
        except OSError:pass
    return 0

if __name__=="__main__":raise SystemExit(main())
