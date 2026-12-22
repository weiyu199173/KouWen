"""Private, opt-in Win10 hidden-Notepad TextPattern qualification.

Not the product or a CLI. In a disposable, explicitly authorized ordinary
Win10 local desktop, a trusted Qt QA host may instantiate this on the
dedicated effect-owner worker from the existing exact fixture-window/DOM
approval gate. Preload the vetted Qt/UIA dependencies before creating the
Qt app, as for the existing guarded lifecycle. The host must not pass a
model, browser JS, REST request, or serialized diagnostic as authority.

The authorized operator first allows one new hidden, no-argument launch.
The host must disclose that a test process may remain hidden and must give
the operator separate control of the disposable QA session. After the
launch returns and the editor starts, the operator explicitly requests one
read-only qualification observation. This module neither types nor makes
the editor visible or closes it, even on an uncertain outcome. A retained
attempt slot after observation is expected. The operator may end/reset the
isolated QA session themselves; do not use this module for cleanup.

"pristine-empty-observed" means that exact local child and hidden Edit
returned raw "" via its independent TextPattern, not that writing,
revealing, other Windows installations or any release are qualified.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import sys
import threading
import time
from types import SimpleNamespace

from ..native.qa_platform import windows_client_identity, windows_matrix_cell
from ..native.qa_preflight import _local_win32
from .native_notepad import _Win32
from .workflow_guard import Loss, SourceCheckpoint, SourceHandoffGate, Stage
from .workflow_notepad import HiddenNotepadObserver, OwnedDraftAttestation
from .workflow_notepad_lifecycle import _NativeHidden, _WINDOWS_SLOT

_LAUNCH_MAX_S = 1.5
_READY_WINDOW_S = 15.0
_READ_MAX_S = 2.5
# The observer binds a digest, even for qualification. No write or output
# takes this fixed synthetic label as data; no user text enters this path.
_PROBE_TAG = "虚空叩问只读空控件资格核查 01"

_LAUNCH_AND_OBSERVATION_METHODS = (
    "classic_supported", "path", "notepad_pids", "launch", "own_process",
    "roots", "edits", "visible", "caption", "hidden_usable_edit", "empty_clean",
)


@dataclass(frozen=True,slots=True)
class EmptyProbeReport:
    outcome: str
    launch_may_have_started: bool
    attempt_slot_held: bool
    write_authority: bool = False


def _project_native(api):
    """Internal exact launcher/identity subset: no write/reveal/close method."""
    return _NativeHidden(SimpleNamespace(**{
        name:getattr(api,name) for name in _LAUNCH_AND_OBSERVATION_METHODS
    }))


def _local_qualifier():
    facts=windows_client_identity()
    cell=windows_matrix_cell(facts["architecture"],facts["version"],facts["product"])
    if facts["os"]!="Windows" or cell is None or not cell.startswith("windows10-"):
        raise RuntimeError("native Win10 x64 Home/Pro QA desktop required")
    local=_local_win32()
    return lambda:(local.ordinary_primary_token() is True and local.active_console_input() is True)


class PristineNotepadProbe:
    """One launch/observation using the existing trusted source gate.

    No methods submit, reveal, save, terminate, find user windows or return
    body/provider text. Constructor resolves no editor and does not launch.
    Stop can be signalled from the GUI while the worker is blocked.
    """
    def __init__(self, *, gate:SourceHandoffGate, fresh_source,
                 comtypes_module, uia_type_library):
        if sys.platform!="win32":
            raise RuntimeError("native Win10 QA only")
        if threading.current_thread() is threading.main_thread():
            raise RuntimeError("dedicated QA effect-owner worker required")
        eligible=_local_qualifier()
        if eligible() is not True:
            raise RuntimeError("ordinary own active local console input required")
        observer=HiddenNotepadObserver(comtypes_module=comtypes_module,uia_type_library=uia_type_library)
        self._setup(gate,fresh_source,eligible,observer,_project_native(_Win32()),_WINDOWS_SLOT)

    def _setup(self,gate,fresh_source,eligible,observer,native,slot,*,clock=time.monotonic):
        if (type(gate) is not SourceHandoffGate or gate.state().allowed or gate.state().loss is not None
                or not callable(fresh_source) or not callable(eligible) or not callable(clock)):
            raise ValueError("fresh trusted one-run local source gate required")
        self._owner=threading.current_thread()
        self._gate,self._fresh,self._eligible,self._clock=gate,fresh_source,eligible,clock
        self._observer,self._native,self._slot=observer,native,slot
        self._key=object()
        self._stop=threading.Event()
        self._outcome="not-requested"
        self._attempted=False
        self._finished_launch=None

    def report(self):
        return EmptyProbeReport(self._outcome,self._attempted,self._slot.held(self._key))

    def stop(self):
        self._stop.set()
        self._gate.latch_loss(Loss.STOP_REQUESTED)

    def _owner_required(self):
        if threading.current_thread() is not self._owner:
            raise RuntimeError("use the original QA owner worker")

    def _now(self):
        n=self._clock()
        if type(n) not in (int,float) or not math.isfinite(n) or n<=0:
            raise ValueError("invalid local monotonic clock")
        return n

    def _lost(self):
        return self._stop.is_set() or self._gate.state().loss is not None

    def _available(self,deadline):
        try:
            return (not self._lost() and self._now()<deadline and self._eligible() is True
                    and not self._lost() and self._now()<deadline)
        except Exception:
            return False

    def _latch_end(self):
        # This read-only qualification cannot be promoted into a native write
        # turn. No consumed or aborted proof survives the separate observation.
        self._gate.latch_loss(Loss.OBSERVATION_UNAVAILABLE)

    def begin(self,*,confirmed=False):
        self._owner_required()
        if confirmed is not True or self._outcome!="not-requested" or self._lost():
            return False
        self._outcome="launch-not-confirmed"
        if not self._slot.reserve(self._key):
            self._outcome="prior-attempt-unresolved"
            self._latch_end()
            return False
        try:
            deadline=self._now()+_LAUNCH_MAX_S
            def permit(still_no_editor):
                if not self._available(deadline):return False
                p=self._fresh()
                if (type(p) is not SourceCheckpoint or not self._available(deadline)
                        or still_no_editor() is not True or not self._available(deadline)
                        or not self._gate.checkpoint(Stage.LAUNCH,p)):
                    return False
                self._attempted=True  # crossing this boundary does not confirm a launch
                return True
            if self._native.start(permit) is True and self._attempted and self._available(deadline):
                self._finished_launch=self._now()
                self._outcome="awaiting-explicit-observation"
                return True
        except Exception:
            pass
        if not self._attempted:
            self._slot.release(self._key)
            self._outcome="launch-denied"
        self._latch_end()
        return False

    def observe_once(self,*,requested=False):
        self._owner_required()
        if requested is not True or self._outcome!="awaiting-explicit-observation":
            return self.report()
        self._outcome="pristine-empty-unconfirmed"
        try:
            deadline=min(self._now()+_READ_MAX_S,self._finished_launch+_READY_WINDOW_S)
            if not self._available(deadline):return self.report()
            before=self._fresh()
            def allowed():
                return (self._available(deadline)
                        and self._gate.can_inspect_submission_target(before))
            if not allowed() or self._native.bind_new_hidden() is not True or not allowed():
                return self.report()
            att=self._native.empty_attestation(_PROBE_TAG)
            if type(att) is not OwnedDraftAttestation or not allowed():
                return self.report()
            token=self._observer.prepare_empty(att,approved=True,cancelled=self._lost,
                                                prewrite_allowed=allowed)
            if not (type(token) is str and token and allowed()
                    and self._observer.prepared(token) is True):
                return self.report()
            # The second independent source sample must be new and match
            # the very same previously approved fixture document and epoch.
            after=self._fresh()
            if (type(after) is SourceCheckpoint and after.serial>before.serial
                    and self._available(deadline) and self._native.same_hidden() is True
                    and self._observer.prepared(token) is True and self._available(deadline)
                    and self._gate.can_inspect_submission_target(after)):
                self._outcome="pristine-empty-observed"
        except Exception:
            pass
        finally:
            try:self._observer.revoke()
            except Exception:
                self._outcome="pristine-empty-unconfirmed"
            self._latch_end()
        return self.report()

    def reconcile_owned_exit(self):
        """Only observe exact prior exit; never close/kill/reveal anything."""
        self._owner_required()
        if not self._attempted or not self._slot.held(self._key):
            return False
        if self._outcome=="awaiting-explicit-observation":
            return False
        try:
            if self._eligible() is True and self._native.window_state()=="exited":
                return self._slot.release(self._key)
        except Exception:
            pass
        return False
