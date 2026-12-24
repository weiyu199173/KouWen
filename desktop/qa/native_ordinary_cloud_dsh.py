"""New separately authorized ordinary DeepSeek audio -> original DSH QA.

No default invocation. This is one fresh direct-open microphone test, not
Siri-like standby, a production speech/control mode, or a continuation of
the older text-only no-raw-audio approval. No local ASR/KWS model is loaded.
Only a new actual masked native confirmation, the person's own original
mic command, exact fresh Capture proof/complete receipt and existing
original DSH scope can make any official request.
"""
from threading import Event,Lock,Thread
import time

from desktop.assistant.ordinary_audio_consent import OrdinaryAudioApproval
from desktop.assistant.ordinary_asr_official import OfficialAsrAccess,OrdinaryAudioTranscript


class OrdinaryAudioWorker:
    """One source consumer. Never an independent task runtime or decoder."""
    def __init__(self,session,source,approval,owner):
        from desktop.assistant.continuous_voice import ContinuousFixtureSession
        from desktop.voice.continuous import ContinuousSpeechSource
        from desktop.assistant.dsh import DshGateway
        if (type(approval) is not OrdinaryAudioApproval or type(owner) is not object
                or not approval.native_current(owner) or type(session) is not ContinuousFixtureSession
                or type(source) is not ContinuousSpeechSource
                or session._ordinary_audio is not approval or session._ordinary_owner is not owner
                or source._ordinary_approval is not approval or source._ordinary_owner is not owner
                or source._decode is not None or source._detect_wake is not None
                or type(session.host.dsh) is not DshGateway
                or not approval.dsh_current(owner,session.host.dsh._natural_access)
                or session.host._pet_preview._platform is not None):
            raise ValueError("new actual direct source and exact original DSH approval required")
        self._session,self._source,self._approval,self._owner=session,source,approval,owner
        self._lock=Lock();self._stop=Event();self._done=Event();self._worker=None
        self._access=None;self._proof_bound=False;self._handed=False;self._failure=None

    def start(self):
        with self._lock:
            if self._stop.is_set() or self._worker is not None:return False
            self._worker=Thread(target=self._run,name="kw-direct-ordinary-audio-owner",daemon=True)
            self._worker.start()
            return True

    def _fail(self,kind):
        with self._lock:
            if self._failure is None:self._failure=kind
        self._approval.revoke(self._owner)
        self._session.withdraw()

    def _run(self):
        a=self._approval;owner=self._owner
        proof=grant=access=None
        try:
            while not self._stop.is_set() and a.is_current(owner):
                if proof is None:
                    proof=self._source.take_ordinary_audio_proof(owner)
                    if proof is None:
                        self._stop.wait(.02);continue
                    grant=a.bind_capture(owner,proof)
                    if grant is None:
                        self._fail("direct_source_unconfirmed");return
                    # Constructor itself does not connect. Only the exact
                    # new native consent, source grant, and actual snapshot
                    # can make the fixed ASR transport's sole POST attempt.
                    access=OfficialAsrAccess(a,owner,grant)
                    with self._lock:self._access=access;self._proof_bound=True
                if not a.current(owner,grant):
                    self._fail("audio_scope_retired");return
                snapshot=self._source.take_ordinary_audio_snapshot(owner,proof)
                if snapshot is None:
                    self._stop.wait(.02);continue
                if not a.snapshot_current(owner,grant,snapshot):
                    # An optional provisional snapshot can legitimately be
                    # superseded before a request by the actual final. We
                    # never send that old data or infer a complete endpoint.
                    if snapshot.complete:
                        self._fail("complete_source_unconfirmed");return
                    continue
                interim=access.send_snapshot(owner,snapshot)
                if access.report()["retired"]:
                    self._fail("asr_unconfirmed");return
                if interim is not None:
                    if type(interim) is not OrdinaryAudioTranscript or interim.final is not False:
                        self._fail("asr_unconfirmed");return
                    if access.caption_current(owner,interim):
                        # A final/source onset may supersede an interim
                        # between the checks. Rejection is not a task.
                        self._session._on_ordinary_direct_partial(access,interim,grant)
                if not snapshot.complete:continue
                receipt=access.take_final(owner)
                if (type(receipt) is not OrdinaryAudioTranscript or receipt.final is not True
                        or not access.candidate_current(owner,receipt)):
                    self._fail("complete_transcript_unconfirmed");return
                if self._session._on_ordinary_direct_final(access,receipt,grant) is not True:
                    self._fail("host_acceptance_unconfirmed");return
                with self._lock:self._handed=True
                # The original Host task has its own life. Do not revoke
                # its voice receipt merely because this one ASR worker has
                # finished. User close or true source/expiry still vetoes.
                return
            if not self._stop.is_set() and not a.is_current(owner):
                a.revoke(owner) # expiry must also release transport/key
        except Exception:
            self._fail("audio_worker_unconfirmed")
        finally:self._done.set()

    def stop(self,timeout=3.):
        self._stop.set();self._approval.veto(self._owner)
        self._approval.revoke(self._owner)
        with self._lock:worker=self._worker;access=self._access
        if worker is not None:worker.join(timeout)
        return (worker is None or not worker.is_alive()) and (access is None or access.report()["drained"] is True)

    def report(self):
        with self._lock:
            access=self._access;bound=self._proof_bound;handed=self._handed
            failed=self._failure;worker=self._worker
        return {"source_proof_bound":bound,"asr_created":access is not None,
                "complete_handed_to_original_host":handed,"audio_worker_failure":failed,
                "audio_worker_exited":worker is None or self._done.is_set() and not worker.is_alive(),
                "asr":None if access is None else access.report()}


def _summary(access,session,source,worker,*,returned,joined,groups_reaped,worker_joined):
    state=session.view();audio=worker.report();report=audio["asr"]
    # Keep it content-free, never an inferred provider fee, user text,
    # request ID, credential, raw audio, or device/permission claim.
    return dict(native_returned=returned,source_opened=state["sourceOpened"],source_joined=joined,
        release_known=source.release_known,worker_groups_inactive=groups_reaped,
        audio_worker_joined=worker_joined,audio=audio,
        raw_audio_post_attempts=0 if report is None else report["postAttempts"],
        host_accepted_turns=state["naturalAcceptedTurns"],host_accepted_replies=state["naturalReplies"],
        host_failed_replies=state["naturalFailures"],real_model_wire=access.report(),
        termination_diagnostics=access.termination_diagnostics(),screen=0,input=0)


def _success(summary):
    audio=summary["audio"];report=audio["asr"];wire=summary["real_model_wire"]
    return (all(summary[k] is True for k in ("native_returned","source_opened","source_joined",
            "release_known","worker_groups_inactive","audio_worker_joined"))
            and audio["source_proof_bound"] is True and audio["complete_handed_to_original_host"] is True
            and audio["audio_worker_exited"] is True and audio["audio_worker_failure"] is None
            and type(report) is dict and report["drained"] is True and 1<=report["validated"]<=2
            and summary["host_accepted_turns"]==1 and summary["host_accepted_replies"]==1
            and summary["host_failed_replies"]==0 and wire["search_attempted"]==0
            and wire["messages_attempted"]==1 and wire["messages_validated"]==1
            and wire["completed_text"]==1)


def _run_preview(node_root,root):
    # Import real native controls only for the explicitly chosen new flag.
    import json,os
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from desktop.assistant import Assistant
    from desktop.assistant.dsh import DshGateway
    from desktop.assistant.ordinary_audio_consent import present_native_audio_approval
    from desktop.host import Host,make_server,serve_native,_prepare_native
    from desktop.qa.native_ordinary_direct_audio import prepare_direct_audio_session
    from gi.repository import Gtk,GLib

    runner=_prepare_native()
    owner=object()
    approval=present_native_audio_approval(owner)
    if type(approval) is not OrdinaryAudioApproval or approval.real is not True or not approval.is_current(owner):
        print("未同意本次新声音范围或未输入有效本机密钥。未开麦、未调用 API。",flush=True)
        return 2
    try:
        with TemporaryDirectory(prefix="kw-ordinary-cloud-",dir=root) as folder:
            old_temp={k:os.environ.get(k) for k in ("TMPDIR","TEMP","TMP")}
            for k in old_temp:os.environ[k]=folder
            try:
                # Same fresh masked input, separate one-use local capabilities.
                # The approval constructs and binds the exact original DSH relay.
                access=approval.make_dsh_access(owner)
                if access is None or not approval.bind_dsh_access(owner,access):return 2
                with access:
                    gateway=DshGateway("offline-fixture",fixture_port=access.port,runtime_root=node_root,
                                       native_text_only=True,natural_access=access)
                    core=Host(Assistant(Path(folder)/"state.sqlite3"),dsh=gateway,dsh_text_only=True)
                    try:
                        session,src=prepare_direct_audio_session(core,approval,owner)
                        worker=OrdinaryAudioWorker(session,src,approval,owner)
                    except Exception:
                        core.begin_shutdown();raise
                    # If the actual direct source/receipt adapter is absent,
                    # do not open a window or microphone or pretend ready.
                    if (not callable(getattr(session,"_on_ordinary_direct_final",None))
                            or approval.prefix_allowed and not callable(getattr(session,"_on_ordinary_direct_partial",None))):
                        session.withdraw();core.begin_shutdown();return 2
                    with core.lock:
                        core.detail="本次普通云端直开麦许可已确认。麦克风仍关闭；本人点击开启，通过初始安静门再说一句完整委托。仅 DeepSeek 音频与文字，不搜索、不读屏、不操作电脑。"
                    print("本次音频与文字范围已确认，正在打开原小黑球，麦克风仍关闭，等待本人点击。",flush=True)
                    returned=False
                    def run(server):
                        # Independent UI expiry for this native QA; current
                        # source/ASR/DSH already have their own fixed gates.
                        end=GLib.timeout_add(max(1,int((approval.deadline-time.monotonic())*1000)),
                                            lambda:(Gtk.main_quit(),False)[1])
                        finished=[None]
                        def health():
                            state=session.view()
                            if state["status"] in ("source_retired","expired","withdrawn","owner_changed","unconfirmed"):
                                if finished[0] is None:finished[0]=time.monotonic()
                                elif time.monotonic()-finished[0]>=8:Gtk.main_quit();return False
                            return True
                        timer=GLib.timeout_add(200,health)
                        try:return runner(server)
                        finally:
                            for item in (end,timer):
                                if GLib.MainContext.default().find_source_by_id(item):GLib.source_remove(item)
                    try:
                        if not worker.start():return 2
                        with make_server(core) as server:serve_native(server,run)
                        returned=True
                    finally:
                        # Latch before any possibly slow worker/UI/driver
                        # cleanup, then use the original source/Host stop.
                        approval.veto(owner);approval.revoke(owner)
                        session.withdraw()
                        core.begin_shutdown(wait_for_voice=True)
                        worker_joined=worker.stop(3)
                        joined=session.shutdown_confirmed(3)
                        groups_reaped=gateway.natural_shutdown_confirmed(3)
                        summary=_summary(access,session,src,worker,returned=returned,joined=joined,
                                         groups_reaped=groups_reaped,worker_joined=worker_joined)
                        print(json.dumps(summary,ensure_ascii=False,separators=(",",":")),flush=True)
                    return 0 if _success(summary) else 2
            finally:
                for k,value in old_temp.items():
                    if value is None:os.environ.pop(k,None)
                    else:os.environ[k]=value
    finally:
        approval.revoke(owner)


def _check_direct_gate():
    from desktop.qa.native_ordinary_direct_audio import prepare_direct_audio_session
    from desktop.assistant.continuous_voice import ContinuousFixtureSession
    if (not callable(prepare_direct_audio_session)
            or not callable(getattr(ContinuousFixtureSession,"_on_ordinary_direct_final",None))
            or not callable(getattr(ContinuousFixtureSession,"_on_ordinary_direct_partial",None))):
        raise ValueError("ordinary direct source/Host receipt gate missing")


def main(argv=None):
    import argparse,json,resource,sys
    from pathlib import Path
    from desktop.qa.native_continuous_dsh import _check_runtime
    from desktop.qa.native_continuous_local_recognition import memory_root

    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--node-root",type=Path)
    selection=p.add_mutually_exclusive_group(required=True)
    selection.add_argument("--check-assets",action="store_true",help="no window, key, microphone or API")
    selection.add_argument("--confirmed-ordinary-raw-audio-preview",action="store_true",
                           help="only after separate user's authorization of this new one-sentence raw-audio QA")
    a=p.parse_args(argv)
    if sys.platform!="linux":return 2
    try:
        root=memory_root()
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        _check_runtime(a.node_root);_check_direct_gate()
        if a.check_assets:
            print(json.dumps(dict(locked_runtime=True,private_tmpfs=True,direct_source_gate=True,local_asr=0,local_kws=0,
                                  window=0,mic=0,api=0,screen=0,input=0)));return 0
        return _run_preview(a.node_root,root)
    except Exception:
        # No details from credentials, provider, local source or user data.
        print("本次普通云端语音测试未确认完成；没有自动重试。请核对本机状态与实际回执。",flush=True)
        return 2


if __name__=="__main__":raise SystemExit(main())
