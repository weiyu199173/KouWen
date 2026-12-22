"""Opt-in guarded hidden classic Notepad lifecycle. Not a Host integration.

Explicit calls only: launch, one read-only readiness check, a pristine
independent UIA read before one submission, independent hidden readback of
the same UIA runtime, and a separate user-requested non-activating reveal.
No old NativeNotepad.read/close, implicit reveal, window kill, save, queue of
effects, UIA mutation, focus operation or modeled native qualification.
"""
from __future__ import annotations

from dataclasses import dataclass
import sys
import threading
from typing import Callable

from .editor_draft import canonical_text
from .native_notepad import CAPTIONS,_Win32
from .workflow import EditorReading
from .workflow_guard import GateState,Loss,SourceCheckpoint,SourceHandoffGate,Stage
from .workflow_notepad import HiddenNotepadObserver,OwnedDraftAttestation


class _AttemptSlot:
    """No stacking hidden or ambiguously launched Notepad instances per process.

    A known original process death may release the slot through a distinct
    read-only observation. Unknown launches never auto-release this slot.
    """
    def __init__(self):
        self._lock=threading.Lock()
        self._owner=None

    def reserve(self,who):
        with self._lock:
            if self._owner is not None:return False
            self._owner=who
            return True

    def release(self,who):
        with self._lock:
            if self._owner is not who:return False
            self._owner=None
            return True

    def held(self,who):
        with self._lock:
            return self._owner is who


_WINDOWS_SLOT=_AttemptSlot()


@dataclass(frozen=True,slots=True)
class LifecycleState:
    phase: str
    gate: GateState
    submission_acknowledged: bool
    reveal_request_acknowledged: bool
    window_observation: str
    attempt_slot_held: bool
    cleaned: bool


class GuardedHiddenNotepad:
    """Create on the same dedicated effect-owner thread as source checkpointing.

    The UI must supply an actually approved SourceHandoffGate and freshly
    sample an independently attested source. Its asynchronous genuine source
    losses must call latch_loss even while any synchronous native call blocks.
    No headless/browser DOM result alone is a foreground witness. A lifecycle
    isn't a claim that a user can see a hidden or queued native window.
    """

    def __init__(self, *, approved=False, gate:SourceHandoffGate,
                 fresh_source:Callable[[],SourceCheckpoint|None],
                 observer:HiddenNotepadObserver, draft:str):
        if sys.platform!="win32":
            raise RuntimeError("opt-in classic Windows Notepad only")
        if type(observer) is not HiddenNotepadObserver:
            raise TypeError("preloaded dedicated hidden Notepad observer required")
        self._setup(approved,gate,fresh_source,observer,draft,_NativeHidden(_Win32()),_WINDOWS_SLOT)

    def _setup(self, approved,gate,fresh_source,observer,draft,native,slot):
        body=canonical_text(draft) if approved is True else None
        if body is None or type(gate) is not SourceHandoffGate or not callable(fresh_source):
            raise ValueError("fresh trusted local approval and canonical draft required")
        if gate.state().allowed or gate.state().loss is not None:
            raise ValueError("unspent source gate required")
        self._gate=gate
        self._source=fresh_source
        self._observer=observer
        self._native=native
        self._slot=slot
        self._owner=threading.current_thread()
        self._key=object()
        self._body=body
        self._phase="approved"
        self._submitted=False
        self._prepared_token=None
        self._prewrite_refused=False
        self._reveal_ack=False
        self._visibility="not-started"
        self._cleaned=False

    def state(self):
        return LifecycleState(self._phase,self._gate.state(),self._submitted,self._reveal_ack,
                              self._visibility,self._slot.held(self._key),self._cleaned)

    def latch_loss(self, reason:Loss):
        """Signal only; callable even when the owner waits inside an OS call."""
        self._gate.latch_loss(reason)

    def request_stop(self):
        self.latch_loss(Loss.STOP_REQUESTED)

    def _assert_owner(self):
        if self._owner is not threading.current_thread():
            raise RuntimeError("use exact native effect-owner thread")

    def _lost(self):
        return self._cleaned or self._gate.state().loss is not None

    def _grant(self,stage,still_target):
        if self._lost():return False
        try:
            proof=self._source()
            if self._lost():return False
            current = (self._prove_pristine_target(proof,still_target) if stage is Stage.SUBMIT
                       else still_target())
            if current is not True:
                self.latch_loss(Loss.OBSERVATION_UNAVAILABLE)
                return False
            if stage is Stage.SUBMIT:
                # The provider may block long enough for an unobserved source
                # change. Take another independent checkpoint, not just the
                # still-unexpired proof that admitted the read.
                newer=self._source()
                if (type(newer) is not SourceCheckpoint or newer.serial<=proof.serial
                        or not self._gate.can_inspect_submission_target(newer)
                        or not still_target() or not self._observer.prepared(self._prepared_token)):
                    self.latch_loss(Loss.OBSERVATION_UNAVAILABLE)
                    return False
                proof=newer
        except Exception:
            self.latch_loss(Loss.OBSERVATION_UNAVAILABLE)
            return False
        # No queue here. Native backend immediately makes the named call if
        # approved. This orders only observed loss, not OS cross-process races.
        return self._gate.checkpoint(stage,proof)

    def _prove_pristine_target(self,proof,still_target):
        # A positive Win32 empty/hidden check alone cannot establish that
        # independent UIA supports reading this very owned Edit. This scoped
        # UIA read must run before the gate admits any submission.
        allowed=lambda:not self._lost() and self._gate.can_inspect_submission_target(proof)
        if not allowed() or not still_target() or not allowed():
            return False
        attestation=self._native.empty_attestation(self._body)
        if type(attestation) is not OwnedDraftAttestation or not allowed():
            return False
        self._prewrite_refused=True
        token=self._observer.prepare_empty(attestation,approved=True,cancelled=self._lost,
                                           prewrite_allowed=allowed)
        if (type(token) is not str or not token or not allowed()
                or not still_target() or not self._observer.prepared(token) or not allowed()):
            return False
        self._prepared_token=token
        self._prewrite_refused=False
        return True

    def launch(self):
        self._assert_owner()
        if self._phase!="approved" or self._lost():return False
        if not self._slot.reserve(self._key):
            self._phase="prior-attempt-unresolved"
            return False
        self._phase="launching"
        try:
            started=self._native.start(lambda check:self._grant(Stage.LAUNCH,check))
        except Exception:
            started=False
        if self._gate.state().launch_may_have_started:
            self._visibility="unknown"
            self._phase="waiting-for-explicit-readiness-check" if started is True and not self._lost() else "launch-unresolved"
            return self._phase=="waiting-for-explicit-readiness-check"
        self._slot.release(self._key)
        self._phase="launch-denied"
        return False

    def bind_ready(self):
        """Exactly one explicit read-only readiness check. No sleep/poll/retry."""
        self._assert_owner()
        if self._phase!="waiting-for-explicit-readiness-check" or self._lost():return False
        self._phase="checking-hidden"
        try: bound=self._native.bind_new_hidden()
        except Exception: bound=False
        if bound is True and not self._lost():
            self._visibility="hidden"
            self._phase="bound-hidden"
            return True
        self._phase="hidden-unverified"
        return False

    def submit(self):
        self._assert_owner()
        if self._phase!="bound-hidden" or self._lost():return False
        self._phase="submitting"
        try:
            self._submitted=self._native.submit_once(
                self._body,lambda check:self._grant(Stage.SUBMIT,check)) is True
        except Exception:
            self._submitted=False
        if self._submitted and not self._lost():
            self._phase="submitted-hidden"
            return True
        self._revoke_observer()
        if self._gate.state().submission_may_have_started:
            self._phase="submission-unverified"
        else:
            self._phase="prewrite-readback-unverified" if self._prewrite_refused else "submission-denied"
        return False

    def independent_readback(self):
        self._assert_owner()
        if self._phase!="submitted-hidden" or self._lost():return False
        self._phase="observing"
        proven=False
        try:
            token=self._prepared_token
            if (type(token) is str and token and self._observer.prepared(token)
                    and self._grant(Stage.READBACK,self._native.same_hidden) and not self._lost()):
                # Consume the original process/control/runtime lease. An
                # unavailable, recycled or expired observer cannot re-bind.
                a=self._observer.read_editor("Notepad",token)
                proven=(type(a) is EditorReading and a.app=="Notepad" and a.bound_editor==token
                        and a.new_unsaved is True and canonical_text(a.body)==self._body)
        except Exception:
            proven=False
        finally:
            self._revoke_observer()
        if not self._gate.state().allowed or self._gate.state().allowed[-1] is not Stage.READBACK:
            self._phase="readback-denied"
            return False
        if self._gate.confirm_readback(owned_exact=proven):
            self._phase="verified-hidden"
            return True
        self._phase="readback-unverified"
        return False

    def reveal(self,*,requested=False):
        """A distinct trusted request. True is acknowledgment of queuing only."""
        self._assert_owner()
        if requested is not True or self._phase!="verified-hidden" or self._lost():return False
        self._phase="requesting-reveal"
        try:
            self._reveal_ack=self._native.reveal_once(lambda check:self._grant(Stage.REVEAL,check)) is True
        except Exception:
            self._reveal_ack=False
        if self._gate.state().reveal_may_have_started:
            self._visibility="unknown"
            self._phase="reveal-requested" if self._reveal_ack else "reveal-unverified"
        else:
            self._phase="reveal-denied"
        return self._reveal_ack

    def inspect_owned(self):
        """No content read; explicitly inspect only this launch, even after cleanup."""
        self._assert_owner()
        if not self._gate.state().launch_may_have_started:return self._visibility
        try: seen=self._native.window_state()
        except Exception: seen="unknown"
        self._visibility=seen if seen in ("hidden","visible","exited") else "unknown"
        if self._visibility=="exited":self._slot.release(self._key)
        return self._visibility

    def _revoke_observer(self):
        self._prepared_token=None
        try:self._observer.revoke()
        except Exception:pass

    def cleanup(self):
        """Release observation and approved text, not the native window/process.

        Stopped/unknown children may remain hidden. If this process cannot
        prove that the old exact child exited, its attempt slot remains held.
        """
        self._assert_owner()
        if not self._cleaned:
            self._cleaned=True
            self._body=None
            self._revoke_observer()


class _NativeHidden:
    """Closed Win32 seam; never calls legacy read(), close(), or reveal loops."""

    def __init__(self,api):
        self._api=api
        self._path=self._child=self._root=self._edit=self._initial=None
        self._attempt=self._binding_attempt=self._submitted=self._shown=self._verified_process=False

    def start(self, permit):
        if self._attempt or not self._api.classic_supported():return False
        self._path=self._api.path()
        if self._api.notepad_pids():return False
        if not permit(lambda:not self._api.notepad_pids()):return False
        self._attempt=True
        self._child=self._api.launch(self._path)
        return self._child is not None

    def _process_owned(self):
        owned=(self._child is not None and self._api.own_process(self._child,self._path)
               and self._api.notepad_pids()=={self._child.pid})
        if owned:self._verified_process=True
        return owned

    def bind_new_hidden(self):
        if self._binding_attempt:return False
        self._binding_attempt=True
        if not self._process_owned():return False
        roots=self._api.roots(self._child.pid)
        if len(roots)!=1 or self._api.visible(roots[0]):return False
        edits=self._api.edits(roots[0],self._child.pid)
        if len(edits)!=1:return False
        p=self._api.caption(roots[0])
        if p not in CAPTIONS:return False
        self._root,self._edit,self._initial=roots[0],edits[0],p
        return self.same_hidden() and self._api.empty_clean(self._edit)

    def _identity(self):
        if (self._root is None or self._edit is None or not self._process_owned()
                or self._api.roots(self._child.pid)!=[self._root]
                or self._api.edits(self._root,self._child.pid)!=[self._edit]):
            return False
        now=self._api.caption(self._root)
        return now==self._initial or (self._submitted and now=="*"+self._initial)

    def same_hidden(self):
        return (self._identity() and not self._api.visible(self._root)
                and not self._api.visible(self._edit) and self._api.hidden_usable_edit(self._edit))

    def submit_once(self,body,permit):
        if self._submitted or self._shown or canonical_text(body)!=body:return False
        def empty_target():
            return self.same_hidden() and self._api.empty_clean(self._edit) and self.same_hidden()
        if not permit(empty_target):return False
        self._submitted=True
        return self._api.set_text(self._edit,body.replace("\n","\r\n")) is True

    def empty_attestation(self,body):
        if self._submitted or self._shown or not self.same_hidden():return None
        return OwnedDraftAttestation(self._child,self._root,self._edit,self._initial,body)

    def reveal_once(self,permit):
        if not self._submitted or self._shown:return False
        if not permit(self.same_hidden):return False
        self._shown=True
        # Existing closed Win32 helper uses ShowWindowAsync(h, SW_SHOWNOACTIVATE).
        # No foreground request and no wait for, or inference of, visibility.
        return self._api.reveal(self._root) is True

    def window_state(self):
        if self._child is not None and self._child.poll() is not None:
            # Exit of an unverified launcher/stub isn't proof that no hidden
            # child appeared. Keep the slot until this exact generation is known.
            return "exited" if self._verified_process and not self._api.notepad_pids() else "unknown"
        if not self._identity():return "unknown"
        if self._api.visible(self._root) and self._api.visible(self._edit):return "visible"
        return "hidden" if self.same_hidden() else "unknown"

