"""Dedicated one-batch QA root from a user's original local dictation draft.

No provider, model call, network, picture, or action. A trusted launcher with
an exact owned-window input-only platform routes the ORIGINAL native mic,
take and text buttons here. Ordinary Host CLI never installs this gate.
"""
from dataclasses import dataclass,field
import secrets
from threading import Event,RLock
import time

from desktop.assistant import Assistant,delegation,dsh_project
from desktop.host import Host,_TextSubmission
from desktop.voice.controller import VoiceController,DICTATION_SECONDS
from desktop.voice.dictation_diagnostics import DictationDiagnostics
from desktop.voice.local_asr import LocalASR
from desktop.voice.mic import Capture


@dataclass(frozen=True,eq=False,slots=True)
class _Birth:
    app: object = field(repr=False)
    task: object = field(repr=False)
    selection: object = field(repr=False)
    group: str | None
    task_id: str
    revision: int


class LocalVoiceRootGate:
    """One explicit mic press, one actual release, one taken/confirmed draft.

    The user may correct the draft locally to the ONLY pre-authorized fictional
    goal. The original ASR text is never rewritten to fake recognition and
    never enters the remote request. Neither listening nor taking the draft is
    permission to start a delegation or initiate a visual transfer.
    """
    REVIEW_SECONDS=90.

    def __init__(self,host,asr,*,goal,bind):
        lane=host._pet_preview if isinstance(host,Host) else None
        if (lane is None or lane._platform is None or lane.modes!=frozenset(('input',))
                or lane._platform.owned_window_only is not True
                or lane._platform.point_then_input is not False
                or host.voice is not None or host._dsh_text_only or host.dsh is None
                or type(asr) is not LocalASR or asr._decoder is None
                or type(goal) is not str or not goal.strip() or goal!=goal.strip()
                or not 0<len(goal)<=320 or not callable(bind)):
            raise ValueError("dedicated input-only QA, prewarmed local ASR and fixed goal required")
        self.host,self.asr,self.goal,self._bind=host,asr,goal,bind
        self._app,self._project,self._selection=host.assistant,host.dsh_project,host._visual_selection
        self._guard=RLock()
        self._cancelled=Event()
        self._started=False
        self._capture=None
        self._rec_deadline=self._review_deadline=None
        self._offered=self._taken=self._birth=None
        # Historical, data-free milestones survive cancellation/cleanup.
        self._mic_requested=False
        self._draft_generated=False
        self._draft_taken=False
        self._root_confirmed=False
        self._rejection=None

        def forbidden(_):
            # There is NO ambient listening or alternate microphone path here.
            raise PermissionError("only explicitly opened one-shot dictation")

        self.quality=DictationDiagnostics()
        self.voice=VoiceController(forbidden,asr.decode_pcm16,None,None,
            start_dictation_capture=self._open,deliver_dictation=self._offer,dictation_diagnostics=self.quality)
        with host.lock:
            if not self._idle() or host.voice is not None:raise ValueError("initial Host changed")
            host.voice=self.voice

    def diagnosis(self):
        """Fixed local milestones only: no identifiers, utterance or errors."""
        with self._guard:
            v=self.voice.view()
            capture=self._capture
            rate=getattr(getattr(capture,'_conversion',None),'rate',None)
            return dict(mic_requested=self._mic_requested,mic_started=self._started,capture_opened=capture is not None,
                source_rate=rate if type(rate) is int and 16000<=rate<=96000 else None,
                timed_armed=getattr(capture,'_timed_scope',None) is not None,
                draft_generated=self._draft_generated,draft_taken=self._draft_taken,
                root_confirmed=self._root_confirmed,voice_stage=v['stage'],
                rejection=self._rejection,quality=self.quality.snapshot())

    def _same_host(self):
        h=self.host
        return (not self._cancelled.is_set() and not h._closing and h.assistant is self._app
                and h.dsh_project==self._project and h._visual_selection is self._selection
                and isinstance(self._app,Assistant) and self._app._profile_file_current(self._app.path))

    def _idle(self):
        h=self.host
        return (self._same_host() and h.task is None and h._local_reply is None
                and h._dsh_task is None and not h._external_active
                and h.phase in ('idle','done','error'))

    def _open(self,event):
        # Runs only from original controller's explicit start_dictation worker.
        # Reject a wrong event/controller, stale original Host or late open.
        with self._guard:
            with self.host.lock:
                if (not self._started or self._capture is not None or not self._idle()
                        or self.host.voice is not self.voice or self.voice._signal is not event
                        or event.is_set() or self._rec_deadline is None
                        or time.monotonic()>=self._rec_deadline):
                    raise PermissionError("explicit local dictation no longer current")
                deadline=self._rec_deadline
            # Do not hold h.lock through system permission/open. Controller
            # independently closes any late result. Exactly one Capture slot.
        capture=Capture.start(authorized=True,cancelled=event,seconds=DICTATION_SECONDS,
                              request_deadline=deadline)
        with self._guard:
            self._capture=capture
            if self._cancelled.is_set() or event.is_set():
                capture.close()
                raise PermissionError("local dictation withdrawn")
            return capture

    def _released_capture(self):
        c=self._capture
        return (type(c) is Capture and c._stream is None and c._owns_slot is False
                and not c._release_unknown and c._fault is None and not c._timed_fault
                and c._ended())

    def _released(self):
        # No new device query. A dead thread alone is not a release receipt.
        with self.voice._lock:
            t=self.voice._thread
            return (self._released_capture() and self.voice._capture is None
                    and t is not None and not t.is_alive() and self.voice._stage=='off')

    def _offer(self,text,permit):
        # Original controller publishes only AFTER exact Capture.seal + close
        # and the entire local decoder returns, with one synchronous permit.
        with self._guard,self.host.lock:
            if (not self._started or not self._idle() or self.host.voice is not self.voice
                    or self._offered is not None or self._taken is not None
                    or self._birth is not None or self.host._voice_draft is not None
                    or not self._released_capture() or type(text) is not str or not text.strip()
                    or len(text)>320 or permit() is not True):return False
            draft={'id':secrets.token_hex(12),'text':text}
            self.host._voice_draft=draft
            self.host._draft_dsh_witness=self.host._dsh_taken=self.host._voice_draft_publication=None
            self._offered=draft
            self._draft_generated=True
            self._rejection=None
            self._review_deadline=time.monotonic()+self.REVIEW_SECONDS
            return True

    def _review_current(self):
        return (self._idle() and self.host.voice is self.voice and self._released()
                and self._review_deadline is not None and time.monotonic()<self._review_deadline)

    def bound(self,app,task):
        """Exact in-process nonblocking root evidence. Not visual admission."""
        b=self._birth;h=self.host
        return (b is not None and not self._cancelled.is_set() and not h._closing
                and b.app is app and b.task is task and h.assistant is app
                and h._dsh_task is task and h._dsh_profile is app and not h._dsh_paused
                and h.dsh_project==b.group and h._visual_selection is b.selection
                and task.task_id==b.task_id and task.revision==b.revision)

    def _confirm(self,payload):
        h=self.host
        with self._guard,h.lock:
            # This dedicated route consumes every text request: only the
            # user's exact taken draft, edited/confirmed to the fixed goal,
            # may open ONE local delegation. It cannot fall through to DSH.
            if (set(payload)!={'kind','text','voiceDraftId'} or type(payload.get('text')) is not str
                    or payload['text'].strip() not in (self.goal,'DSH '+self.goal)
                    or self._taken is None or self._offered is not self._taken
                    or type(payload['voiceDraftId']) is not str or payload['voiceDraftId']!=self._taken['id']
                    or h._voice_draft is not None or self._birth is not None
                    or not self._review_current()):
                self._rejection='confirm_refused'
                return False
            # Before the DB write, consume the local draft. Never retry an
            # unknown start or a failed bind. No ASR text is retained here.
            self._offered=self._taken=None
            task=None
            try:
                stamp=dsh_project.revision(self._app.path,self._project)
                task=delegation.start(self._app,self._project,self.goal,source='voice',
                    expected_stamp=stamp,can_tick=h._dsh_liveness_probe())
                h._dsh_task,h._dsh_profile,h._dsh_paused=task,self._app,False
                h._dsh_detach_locked()
                h._dsh_speech=h._dsh_taken=h._dsh_completed=None
                h._receipt_current=False
                self._birth=_Birth(self._app,task,self._selection,self._project,task.task_id,task.revision)
                if not self.bound(self._app,task) or self._bind(self._app,task) is not True:
                    raise PermissionError("local root not accepted by dedicated batch")
                if type(payload) is _TextSubmission:
                    payload.dsh_display=dict(taskId=task.task_id,revision=task.revision)
                self._root_confirmed=True
                self._rejection=None
                h.phase,h.detail="done","本机听写已由你核对，虚构任务已建立。尚未调用模型、发送图像或操作；请另行核对本次范围。"
                return True
            except Exception:
                self._birth=None
                self._rejection='birth_refused'
                self._cancelled.set()
                if task is not None:
                    # A local failed bind must never leave an authorized root.
                    h._dsh_paused=True
                    try:delegation.revoke(self._app,task)
                    except Exception:pass
                h.phase,h.detail="error","本机任务未确认，已停止本次测试。没有调用模型，不要重复开启。"
                return False

    def command(self,payload):
        """Trusted original native button route. None -> other Host commands.

        Launcher must NOT fall back on False. Other text/revision ingress
        must be rejected; ordinary Stop/withdrawal remains the original Host.
        """
        kind=payload.get('kind')
        if kind=='text':return self._confirm(payload)
        if kind=='dsh_revise':return False
        if kind=='take_voice_draft':
            with self._guard,self.host.lock:
                draft=self._offered
                if (set(payload)!={'kind','draftId'} or draft is None or self._taken is not None
                        or self.host._voice_draft is not draft or payload['draftId']!=draft['id']
                        or not self._review_current()):
                    self._rejection='take_refused'
                    return False
                if self.host.take_voice_draft(draft['id']) is not True:
                    self._rejection='take_refused'
                    return False
                self._taken=draft
                self._draft_taken=True
                self._rejection=None
                return True
        if kind=='voice_capture':
            if (set(payload)!={'kind','enabled','captureRevision'}
                    or type(payload['enabled']) is not bool or type(payload['captureRevision']) is not int):
                return False
            if not payload['enabled']:
                with self._guard:
                    if (self.host.voice is not self.voice
                            or self.voice.view()['captureRevision']!=payload['captureRevision']):return False
                    self.cancel()
                return True
            with self._guard,self.host.lock:
                self._mic_requested=True
                if (self._started or not self._idle() or self.host.voice is not self.voice
                        or self.voice.view()['captureRevision']!=payload['captureRevision']):
                    self._rejection='mic_refused'
                    return False
                self._started=True
                self._rec_deadline=time.monotonic()+DICTATION_SECONDS
                if self.voice.start_dictation() is not True:
                    self._rejection='mic_refused'
                    self._cancelled.set();return False
                self._rejection=None
                return True
        return None

    def cancel(self):
        # Real revocation first, no restart or retroactive permission. Driver
        # close remains the actual original worker's responsibility.
        self._cancelled.set()
        if self._capture is not None:self._capture.request_stop()
        self.voice.mute()
        with self._guard,self.host.lock:
            if self.host._voice_draft is self._offered:self.host._voice_draft=None
            self._offered=self._taken=None
        return self.voice._thread
