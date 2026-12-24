"""Exact original continuous Capture snapshot -> ordinary ASR -> original Host.

An optional isolated in-process software fixture, not a runtime launcher or a
real cloud admission. The source is already owned/awake and the existing
natural-Dsh gateway must itself be a private loopback fixture. Neither a wake
decision nor an ASR response is authority to send any actual user audio.
"""
from threading import Event,Lock
import time

from desktop.voice.continuous import ContinuousSpeechSource,OrderedSpeechMark
from desktop.voice.ordered_audio_fixture import UtteranceSnapshot
from .continuous_voice import ContinuousFixtureSession
from .dsh import DshGateway
from .ordinary_asr import BatchSnapshot,OrdinaryASRFixture,FRAME_BYTES,owned_asr_transport


class OrdinarySourceFixture:
    """Same source/epoch and Host; no default caller, no external endpoint.

    Caller explicitly opens after the actual strong wake/quiet gate. Worker
    polls the actual source lane and may run one mock request. Only an explicit
    deliver_final can call the original trusted complete-source gate.
    """
    def __init__(self,source,token,session,transport,*,fixture_only=False,deadline,preview=False):
        if (fixture_only is not True or type(source) is not ContinuousSpeechSource
                or type(session) is not ContinuousFixtureSession
                or not owned_asr_transport(transport) or source.read_mode!="ordered_pcm"
                or session.evidence!="ordered_pcm" or session.mode!="chat"
                or session.natural_dsh is not True or session.local_only is not False
                or type(preview) is not bool or source._clock is not time.monotonic
                or session._clock is not time.monotonic
                or source._open!=session.on_open or source._onset!=session.on_onset
                or source._wake!=session.on_wake or source._final!=session.on_final):
            raise ValueError("same original owned source and session fixture required")
        g=session.host.dsh
        if (type(g) is not DshGateway or g.is_loopback_fixture is not True
                or g._native_text_only is not True or g._natural_access is not session._natural_access
                or session._natural_access.real is not False or session.host._pet_preview._platform is not None):
            raise ValueError("no actual provider or desktop capability in this fixture")
        self._source,self._token,self._session=source,token,session
        self._owner=object();self._epoch_key=object();self._guard=Lock();self._final_veto=Event()
        self._activity=self._latest=self._batch=None
        if not self._session_current():raise ValueError("current awake original Host required")
        self._lane=source.open_fixture_utterances(token,self._owner,deadline,fixture_only=True)
        if self._lane is None:raise ValueError("actual source did not admit snapshot fixture")
        try:
            self._scope,self._epoch=self._lane._scope,self._lane._epoch
            self._deadline=min(deadline,self._lane._deadline)
            self._batch=OrdinaryASRFixture(transport,owner=self._owner,source=token,epoch=self._epoch_key,
                current=self._current,activity_current=self._activity_current,
                snapshot_current=self._snapshot_current,retire_ingress=self._retire_lane,
                deadline=self._deadline,preview=preview)
            if not self._batch.start(self._owner,confirmed=True,awake=True):
                raise ValueError("could not start current fixture")
        except Exception:
            self._lane.retire(self._owner)
            raise

    def _retire_lane(self):
        self._final_veto.set()
        return self._lane.retire(self._owner)

    def _session_current(self,ordinal=None):
        s=self._session
        with s._lock:
            turn=s._turn
            return (s._valid_locked(self._token) and s._awake and s.host._pet_preview._platform is None
                    and s.host.dsh._natural_access is s._natural_access and s._natural_access.real is False
                    and (ordinal is None or turn is not None and turn.ordinal==ordinal
                         and s._valid_locked(self._token,turn)))

    def _current(self,token,epoch):
        return (not self._final_veto.is_set() and token is self._token and epoch is self._epoch_key and self._lane.reason is None
                and self._source.ordered_scope_current(token,self._scope) and self._session_current())

    def _activity_current(self,activity):
        return (self._current(activity.source,activity.epoch)
                and self._source.current(self._token,activity.ordinal)
                and self._session_current(activity.ordinal))

    def _snapshot_current(self,envelope):
        r=envelope.receipt
        return (type(r) is UtteranceSnapshot and r.source is self._token and r.epoch==self._epoch
                and r.scope is self._scope and r.ordinal==envelope.activity.ordinal
                and r.complete is envelope.complete and r.first_sequence==envelope.first_sequence
                and r.last_sequence==envelope.last_sequence and r.pcm is envelope.pcm
                and len(r.pcm)==(r.last_sequence-r.first_sequence+1)*FRAME_BYTES
                and type(r.start) is OrderedSpeechMark and type(r.end) is OrderedSpeechMark
                and r.start.scope is r.end.scope is self._scope
                and r.start.sequence in (r.first_sequence-1,r.first_sequence)
                and r.end.sequence==r.last_sequence+1
                and self._lane.snapshot_current(self._owner,r) and self._activity_current(envelope.activity))

    def poll_snapshot(self):
        """Nonblocking lane read; no mock HTTP and no Host final here."""
        with self._guard:
            r=self._lane.take_snapshot(self._owner)
            if r is None:
                if self._lane.reason is not None:self._batch.revoke(self._owner,"source_retired")
                return False
            a=self._activity
            if a is None or a.ordinal!=r.ordinal:
                a=self._batch.begin(self._owner,r.ordinal,r.first_sequence)
                if a is None:return False
                self._activity=a;self._latest=None
            item=BatchSnapshot(a,r.complete,r.first_sequence,r.last_sequence,r.pcm,r)
            if not self._batch.submit(self._owner,item):return False
            self._latest=item;return True

    def run_one(self):
        c=self._batch.run_one(self._owner)
        return c if self.caption_current(c) else None

    def caption_current(self,caption):
        return self._batch.caption_current(self._owner,caption)

    def deliver_final(self):
        """One locally sealed candidate -> unchanged original Host final gate."""
        with self._guard:
            item=self._latest
            if item is None or item.complete is not True or not self._snapshot_current(item):return False
            candidate=self._batch.take_final(self._owner,item.activity)
            if candidate is None or not self._batch.candidate_current(self._owner,candidate):return False
            # Host repeats its own exact source/turn/selection/permit checks.
            # Any intervening onset or revoke makes the old receipt stale.
            r=item.receipt
            return self._session._on_ordinary_fixture_final(self._token,r.ordinal,r.start,r.end,candidate.text,
                             veto=self._final_veto,deadline=self._deadline) is True

    def revoke(self):
        # The fixture does not close the caller's Capture or stop unrelated
        # task scopes. Original source/Host withdrawal still applies.
        self._final_veto.set() # no Host/worker/transport lock before local veto
        result=self._batch.revoke(self._owner)
        with self._guard:self._latest=self._activity=None
        return result

    def report(self):
        return self._batch.report()
