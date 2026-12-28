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


_TIMING_MARKS=("proof_taken","proof_bound","prefix_taken","prefix_returned","prefix_caption",
               "final_taken","final_returned","host_handoff","host_accepted","failure","exit")
_READER_STAGES=frozenset(("not_open","waiting_quiet","ready","speech","waiting_tail","discarding","direct_sealed","closed_after_final"))
_DIRECT_RETIRE_KINDS=frozenset(("new_onset_after_prefix","new_onset_after_final",
    "incomplete_after_prefix","source_changed","source_unknown","frame_invalid",
    "sequence_changed","expired","withdrawn","backpressure","normal_release"))
_DIRECT_FLAGS=("directPrefixPublished","directFinalPublished","directPrefixTaken",
               "directFinalTaken","ordinaryCaptureBound")


def _ordinary_source_diagnostic(source):
    """One content-free bounded source observation, never raw driver text."""
    from desktop.qa.native_continuous_dsh import (
        _SOURCE_COUNTS,_INCOMPLETE_REASONS,_observed_count,_observed_reason)
    from desktop.voice.continuous import _REASONS
    from desktop.voice.mic import CAPTURE_FAILURE_KINDS
    try:raw=source.diagnostic_view()
    except Exception:raw=None
    if type(raw) is not dict:raw={}
    result={name:_observed_count(raw.get(name)) for name in _SOURCE_COUNTS}
    result["incompleteReason"]=_observed_reason(raw.get("incompleteReason"),_INCOMPLETE_REASONS)
    result["retireReason"]=_observed_reason(raw.get("retireReason"),_REASONS|{"complete_released"})
    result["captureFailureKind"]=_observed_reason(raw.get("captureFailureKind"),CAPTURE_FAILURE_KINDS)
    result["readerStage"]=_observed_reason(raw.get("readerStage"),_READER_STAGES)
    result["directLaneRetireKind"]=_observed_reason(raw.get("directLaneRetireKind"),_DIRECT_RETIRE_KINDS)
    for name in _DIRECT_FLAGS:
        result[name]=raw.get(name) if type(raw.get(name)) is bool else None
    for name in ("sourceElapsedMs","lastVoicedElapsedMs","hardFinalPublishedElapsedMs"):
        elapsed=raw.get(name)
        result[name]=elapsed if type(elapsed) is int and 0<=elapsed<=180000 else None
    result["hardFinalQuietFrames"]=_observed_count(raw.get("hardFinalQuietFrames"))
    result["directProfile"]=_observed_reason(raw.get("directProfile"),frozenset(("short","long")))
    return result


class OrdinaryAudioWorker:
    """One source consumer. Never an independent task runtime or decoder."""
    def __init__(self,session,source,approval,owner):
        from desktop.assistant.continuous_voice import ContinuousFixtureSession
        from desktop.voice.continuous import ContinuousSpeechSource
        from desktop.assistant.dsh import DshGateway
        if (type(approval) is not OrdinaryAudioApproval or type(owner) is not object
                or type(session) is not ContinuousFixtureSession or type(source) is not ContinuousSpeechSource
                or session._ordinary_audio is not approval or session._ordinary_owner is not owner
                or source._ordinary_approval is not approval or source._ordinary_owner is not owner
                or source._decode is not None or source._detect_wake is not None
                or session.host._pet_preview._platform is not None):
            raise ValueError("new actual direct source and exact original DSH approval required")
        if approval.official_desktop:
            from desktop.assistant.official_desktop_link import OfficialDesktopLink
            if (type(session.host.dsh) is not OfficialDesktopLink or not session.official_desktop_voice
                    or not approval.desktop_current(owner,session.host.dsh)):
                raise ValueError("exact official desktop speech owner required")
        elif (not approval.native_current(owner) or type(session.host.dsh) is not DshGateway
                or not approval.dsh_current(owner,session.host.dsh._natural_access)):
            raise ValueError("new actual direct source and exact original DSH approval required")
        self._session,self._source,self._approval,self._owner=session,source,approval,owner
        self._lock=Lock();self._stop=Event();self._done=Event();self._worker=None
        self._access=None;self._proof_bound=False;self._handed=False;self._failure=None
        self._started_at=None;self._times={name:None for name in _TIMING_MARKS}
        self._stage="not_started";self._failure_stage=None;self._failure_source=None
        self._exit_reason=None

    def start(self):
        with self._lock:
            if self._stop.is_set() or self._worker is not None:return False
            self._started_at=time.monotonic();self._stage="waiting_proof"
            if self._session._ordinary_observe_feedback_from(self._approval,self._owner,self._started_at) is not True:
                return False
            self._worker=Thread(target=self._run,name="kw-direct-ordinary-audio-owner",daemon=True)
            self._worker.start()
            return True

    def _mark(self,stage,timing=None):
        # Relative to this worker's actual explicit start, not an absolute
        # timestamp nor a guess at when the person began to speak. Write each
        # timing at most once even if source/receipt retirement races cleanup.
        now=time.monotonic()
        with self._lock:
            self._stage=stage
            if timing in self._times and self._times[timing] is None and self._started_at is not None:
                elapsed=int((now-self._started_at)*1000)
                if 0<=elapsed<=180000:self._times[timing]=elapsed

    def _fail(self,kind):
        # Snapshot the source's original failure facts BEFORE outer scope
        # revoke/Host withdrawal can change the visible status. No speech,
        # waveform, identifier, remote exception or actual absolute time.
        now=time.monotonic()
        self._approval.veto(self._owner)  # instant local block before diagnostic lock
        observation=_ordinary_source_diagnostic(self._source)
        with self._lock:
            if self._failure is None:
                self._failure=kind;self._failure_stage=self._stage
                self._failure_source=observation
                if self._started_at is not None:
                    elapsed=int((now-self._started_at)*1000)
                    if 0<=elapsed<=180000:self._times["failure"]=elapsed
        self._approval.revoke(self._owner)
        self._session.withdraw()

    def _run(self):
        a=self._approval;owner=self._owner
        proof=grant=access=None
        try:
            ready = self._source._ordinary_ready
            while not self._stop.is_set() and a.is_current(owner):
                # Clear before inspecting the retained slot. Publication between
                # the empty read and wait must wake us, even on the first frame.
                ready.clear()
                if self._stop.is_set():return
                if proof is None:
                    proof=self._source.take_ordinary_audio_proof(owner)
                    if proof is None:
                        ready.wait(.02);continue
                    self._mark("binding_source","proof_taken")
                    grant=a.bind_capture(owner,proof)
                    if grant is None:
                        self._fail("direct_source_unconfirmed");return
                    # Constructor itself does not connect. Only the exact
                    # new native consent, source grant, and actual snapshot
                    # can make the fixed ASR transport's sole POST attempt.
                    if a.official_desktop:
                        from desktop.assistant.official_desktop_speech import OfficialDesktopAsrAccess
                        access=OfficialDesktopAsrAccess(a,owner,grant)
                    else:access=OfficialAsrAccess(a,owner,grant)
                    with self._lock:self._access=access;self._proof_bound=True
                    self._mark("waiting_snapshot","proof_bound")
                if not a.current(owner,grant):
                    self._fail("audio_scope_retired");return
                snapshot=self._source.take_ordinary_audio_snapshot(owner,proof)
                if snapshot is None:
                    ready.wait(.02);continue
                self._mark("checking_final" if snapshot.complete else "checking_prefix",
                           "final_taken" if snapshot.complete else "prefix_taken")
                if not a.snapshot_current(owner,grant,snapshot):
                    # An optional provisional snapshot can legitimately be
                    # superseded before a request by the actual final. We
                    # never send that old data or infer a complete endpoint.
                    if snapshot.complete:
                        self._fail("complete_source_unconfirmed");return
                    self._mark("waiting_after_prefix");continue
                self._mark("sending_final" if snapshot.complete else "sending_prefix")
                interim=access.send_snapshot(owner,snapshot)
                self._mark("final_returned" if snapshot.complete else "prefix_returned",
                           "final_returned" if snapshot.complete else "prefix_returned")
                if access.report()["retired"]:
                    self._fail("asr_unconfirmed");return
                if interim is not None:
                    if type(interim) is not OrdinaryAudioTranscript or interim.final is not False:
                        self._fail("asr_unconfirmed");return
                    if access.caption_current(owner,interim):
                        # A final/source onset may supersede an interim
                        # between the checks. Rejection is not a task.
                        if self._session._on_ordinary_direct_partial(access,interim,grant) is True:
                            self._mark("prefix_caption","prefix_caption")
                if not snapshot.complete:
                    self._mark("waiting_after_prefix");continue
                receipt=access.take_final(owner)
                if (type(receipt) is not OrdinaryAudioTranscript or receipt.final is not True
                        or not access.candidate_current(owner,receipt)):
                    self._fail("complete_transcript_unconfirmed");return
                self._mark("host_handoff","host_handoff")
                if self._session._on_ordinary_direct_final(access,receipt,grant) is not True:
                    self._fail("host_acceptance_unconfirmed");return
                with self._lock:self._handed=True
                self._mark("host_accepted","host_accepted")
                # The original Host task has its own life. Do not revoke
                # its voice receipt merely because this one ASR worker has
                # finished. User close or true source/expiry still vetoes.
                return
            if not self._stop.is_set() and not a.is_current(owner):
                a.revoke(owner) # expiry must also release transport/key
        except Exception:
            self._fail("audio_worker_unconfirmed")
        finally:
            now=time.monotonic()
            with self._lock:
                self._exit_reason=("host_handed" if self._handed else "failure" if self._failure is not None
                                   else "owner_stopped" if self._stop.is_set() else "approval_not_current")
                if self._started_at is not None:
                    elapsed=int((now-self._started_at)*1000)
                    if 0<=elapsed<=180000:self._times["exit"]=elapsed
            self._done.set()

    def stop(self,timeout=3.):
        self._stop.set()
        self._source._ordinary_ready.set()
        self._approval.veto(self._owner)
        self._approval.revoke(self._owner)
        with self._lock:worker=self._worker;access=self._access
        if worker is not None:worker.join(timeout)
        return (worker is None or not worker.is_alive()) and (access is None or access.report()["drained"] is True)

    def report(self):
        with self._lock:
            access=self._access;bound=self._proof_bound;handed=self._handed
            failed=self._failure;worker=self._worker
            stage,failure_stage,exit_reason=self._stage,self._failure_stage,self._exit_reason
            failure_source=self._failure_source;times=dict(self._times)
        return {"profile":self._approval.profile,"max_segment_frames":self._approval.max_segment_frames,
                "silence_frames":self._approval.silence_frames,"capture_seconds":self._approval.capture_seconds,
                "max_rounded_audio_seconds":self._approval.max_rounded_seconds,
                "source_proof_bound":bound,"asr_created":access is not None,
                "complete_handed_to_original_host":handed,"audio_worker_failure":failed,
                "worker_stage":stage,"failure_stage":failure_stage,"worker_exit_reason":exit_reason,
                "worker_stage_elapsed_ms":times,"source_at_first_failure":failure_source,
                "audio_worker_exited":worker is None or self._done.is_set() and not worker.is_alive(),
                "asr":None if access is None else access.report()}


def _summary(access,session,source,worker,*,returned,joined,groups_reaped,worker_joined):
    state=session.view();audio=worker.report();report=audio["asr"]
    # Keep it content-free, never an inferred provider fee, user text,
    # request ID, credential, raw audio, or device/permission claim.
    return dict(native_returned=returned,source_opened=state["sourceOpened"],source_joined=joined,
        release_known=source.release_known,worker_groups_inactive=groups_reaped,
        audio_worker_joined=worker_joined,audio=audio,
        local_source_diagnostic=_ordinary_source_diagnostic(source),
        raw_audio_post_attempts=0 if report is None else report["postAttempts"],
        host_accepted_turns=state["naturalAcceptedTurns"],host_accepted_replies=state["naturalReplies"],
        host_feedback_elapsed_ms=(state.get("ordinaryTaskFeedbackElapsedMs")
            if type(state.get("ordinaryTaskFeedbackElapsedMs")) is int
            and 0<=state["ordinaryTaskFeedbackElapsedMs"]<=180000 else None),
        host_feedback_kind=(state.get("ordinaryTaskFeedbackKind") if state.get("ordinaryTaskFeedbackKind") in ("reply","failure") else None),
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


def _run_window(runner,server,deadline,Gtk,GLib):
    # The independently authorized source still retires after at most 30s.
    # Keep only the original readback UI available for the full 150s batch
    # or until the person closes it. No restarted mic/ASR/task or renewal.
    end=GLib.timeout_add(max(1,int((deadline-time.monotonic())*1000)),
                        lambda:(Gtk.main_quit(),False)[1])
    try:return runner(server)
    finally:
        if GLib.MainContext.default().find_source_by_id(end):GLib.source_remove(end)


def _run_preview(node_root,root,*,profile="short"):
    # Import real native controls only for the explicitly chosen new flag.
    import json,os
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from desktop.assistant import Assistant
    from desktop.assistant.dsh import DshGateway
    from desktop.assistant.ordinary_audio_consent import present_native_audio_approval
    from desktop.host import Host,make_server,serve_native,_prepare_native
    from desktop.qa.native_ordinary_direct_audio import prepare_direct_audio_session

    # The original native runner selects Linux GDK backend and pins Gtk3,
    # Gdk3/WebKit2 BEFORE GI loads Gtk. Importing first may load Gtk4 and
    # make the otherwise valid native entry fail before confirmation.
    runner=_prepare_native()
    from gi.repository import Gtk,GLib
    owner=object()
    approval=present_native_audio_approval(owner,profile=profile)
    if (type(approval) is not OrdinaryAudioApproval or approval.real is not True
            or approval.profile!=profile or not approval.is_current(owner)):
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
                        return _run_window(runner,server,approval.deadline,Gtk,GLib)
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
    selection.add_argument("--confirmed-ordinary-long-raw-audio-preview",action="store_true",
                           help="only after separate actual authorization of the longer direct audio scope")
    a=p.parse_args(argv)
    if sys.platform!="linux":return 2
    try:
        root=memory_root()
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        _check_runtime(a.node_root);_check_direct_gate()
        if a.check_assets:
            print(json.dumps(dict(locked_runtime=True,private_tmpfs=True,direct_source_gate=True,local_asr=0,local_kws=0,
                                  window=0,mic=0,api=0,screen=0,input=0)));return 0
        return _run_preview(a.node_root,root,profile="long" if a.confirmed_ordinary_long_raw_audio_preview else "short")
    except Exception:
        # No details from credentials, provider, local source or user data.
        print("本次普通云端语音测试未确认完成；没有自动重试。请核对本机状态与实际回执。",flush=True)
        return 2


if __name__=="__main__":raise SystemExit(main())
