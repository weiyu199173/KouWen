"""Inert, native-owner-only parent risk *confirmation facts*.

No production caller, renderer bridge, capture/Scope/DSH grant or worker. The
future real native adapter must supply the actual native owner/workarea and
call confirm_from_native_gesture ONLY from the genuine, visible local risk
dialog's user-confirm callback. Python objects, test callbacks, an HTTP token,
a JS isTrusted field, a qualified model and an existing Scope grant do not
independently prove that gesture. Nothing here authorizes a device or send.
"""
from dataclasses import dataclass
import math
from threading import Event, current_thread
from time import monotonic
import unicodedata
import weakref

from desktop.assistant import Assistant,delegation
from desktop.assistant.pet_preview import PetPreview
from desktop.dsh_visual.pet_scope import Platform
from desktop.dsh_visual.scope_relay import DeepSeekReceiver, LoopbackReceiver


class _MemoryOnly:
    __slots__=()

    def __reduce_ex__(self, protocol):
        raise TypeError("native consent facts are not transferable")


def _opaque(value):
    return value is not None and not isinstance(value,(str,bytes,int,float,tuple,list,dict,set,frozenset))


def _label(value):
    return (type(value) is str and 0<len(value)<=256 and bool(value.strip()) and
            not any(unicodedata.category(c) in {"Cc","Cf","Cs","Zl","Zp"} for c in value))


def _finite(value):
    try:return type(value) in (int,float) and math.isfinite(value)
    except OverflowError:return False


@dataclass(frozen=True,slots=True,eq=False,repr=False)
class NativeRiskOwner(_MemoryOnly):
    """Trusted adapter's exact live generation, not a caller-provided page id.

    The workarea and label need actual native validation by that adapter;
    no screen identity is invented or queried here.
    """
    window:object
    generation:object
    workarea:object
    label:str

    def __post_init__(self):
        if not all(_opaque(v) for v in (self.window,self.generation,self.workarea)) or not _label(self.label):
            raise ValueError("invalid native risk presentation owner")


@dataclass(frozen=True,slots=True,eq=False,repr=False)
class RiskOffer(_MemoryOnly):
    owner:NativeRiskOwner
    project:str|None
    recipient_label:str
    recipient_paths:tuple
    confirm_until:float
    cap_until:float
    # Fixed purpose; not a choice of action, grant, tool, or URL.
    purpose:str="voice_computer_control"
    disclosure:tuple=(
        "仅本次所示工作区、项目和明确委托；普通语音待命不是电脑操控权限。",
        "设备及每次实际看屏、发送和输入仍需原独立权限；必要画面可能交给所示接收方。",
        "服务可能计费和留存数据；敏感读取与高风险动作不由本次确认自动放行。",
        "可停止当前任务；彻底关闭语音操控会要求停止采音并撤回本次权限，未知效果仍须核实。",
    )


@dataclass(frozen=True,slots=True,eq=False,repr=False)
class ConfirmedRiskFact(_MemoryOnly):
    """Exact consumed offer, never an authority or a release/result receipt."""
    offer:RiskOffer


@dataclass(frozen=True,slots=True,eq=False,repr=False)
class _HostScope:
    # Do not retain a retired platform/receiver profile or its credentials.
    refs:tuple
    profile_identity:tuple
    selection:object
    project:str|None
    modes:frozenset
    label:str
    paths:tuple

    def same(self,other):
        return (type(other) is _HostScope and
                all(a() is not None and a() is b() for a,b in zip(self.refs,other.refs)) and
                self.profile_identity==other.profile_identity and
                self.selection is other.selection and self.project==other.project and
                self.modes==other.modes and self.label==other.label and self.paths==other.paths)


def _host_scope(host):
    """Under the original Host lock; configuration ceiling, not consent."""
    lane=host._pet_preview
    platform=lane._platform if type(lane) is PetPreview else None
    if (host._closing or host._dsh_text_only or host._continuous_voice is not None or
            host._dictation_panel is not None or not isinstance(host.assistant,Assistant) or
            host.dsh is None or type(lane) is not PetPreview or lane.enabled is not True or
            type(platform) is not Platform or type(lane.modes) is not frozenset or
            'input' not in lane.modes):
        return None
    receiver=platform.destination
    if type(receiver) not in (LoopbackReceiver,DeepSeekReceiver):return None
    profile_identity=delegation._scope(host.assistant)  # original path/file incarnation and symlink veto
    return _HostScope(tuple(weakref.ref(v) for v in (host.assistant,host.dsh,lane,platform,receiver)),
                      profile_identity,host._visual_selection,host.dsh_project,lane.modes,receiver.label,receiver.paths)


class ParentRiskConfirmation:
    """One in-memory confirmation slot at the trusted native owner boundary.

    Native thread owns preparation/confirmation/inspection. Cross-thread
    withdraw() only latches a one-way local veto, without waiting for Host,
    a native dialog, a provider, or a resource to close. Reopening requires a
    new owner transaction. Later real execution owners MUST bind this veto,
    independently prove permissions and perform actual scoped cancellation;
    this record by itself does none of those things.
    """
    __slots__=("_host","_owner","_read_owner","_read_displayed","_thread","_veto","_binding","_offer","_fact")

    def __init__(self,host,owner,*,read_owner,read_displayed):
        from desktop.host import Host
        if (type(host) is not Host or type(owner) is not NativeRiskOwner or
                not callable(read_owner) or not callable(read_displayed)):
            raise TypeError("trusted native parent risk boundary required")
        self._host=weakref.ref(host)
        self._owner=owner
        self._read_owner,self._read_displayed=read_owner,read_displayed
        self._thread=current_thread()
        self._veto=Event()
        self._binding=self._offer=self._fact=None

    @property
    def withdrawn(self):
        return self._veto.is_set()

    def withdraw(self):
        # A veto request only, NOT a task-stop or physical-release receipt.
        self._veto.set()

    def _native_thread(self,owner):
        return owner is self._owner and current_thread() is self._thread and not self.withdrawn

    def _current_owner(self):
        try:ok=self._read_owner() is self._owner
        except Exception:ok=False
        if not ok:self.withdraw()
        return ok and not self.withdrawn

    def _snapshot(self):
        host=self._host()
        if host is None:return None
        try:
            with host.lock:return _host_scope(host)
        except Exception:return None

    def prepare(self,owner,*,cap_until,confirm_until):
        """Explicit visible finite choice only; no default duration or renewal."""
        if (not self._native_thread(owner) or self._offer is not None or self._fact is not None or
                not _finite(cap_until) or not _finite(confirm_until) or
                not monotonic()<confirm_until<=cap_until or not self._current_owner()):
            return None
        binding=self._snapshot()
        if binding is None or not self._current_owner() or not monotonic()<confirm_until:return None
        self._binding=binding
        self._offer=RiskOffer(owner,binding.project,binding.label,binding.paths,confirm_until,cap_until)
        if not monotonic()<confirm_until:self.withdraw()
        return None if self.withdrawn else self._offer

    def _binding_current(self,until):
        if (not self._current_owner() or not monotonic()<until or self._binding is None or
                not self._binding.same(self._snapshot()) or not self._current_owner() or
                not monotonic()<until):
            self.withdraw()
            return False
        return not self.withdrawn

    def confirm_from_native_gesture(self,owner,offer):
        # Do not accept a Boolean 'trusted', nonce from a page, or an equal copy.
        # The adapter must call this only from its actual native user action.
        if (not self._native_thread(owner) or type(offer) is not RiskOffer or
                offer is not self._offer or self._fact is not None):return None
        if not self._binding_current(offer.confirm_until):return None
        try:displayed=self._read_displayed() is offer
        except Exception:displayed=False
        if not displayed:
            self.withdraw()
            return None
        if not self._binding_current(offer.confirm_until):return None
        self._offer=None
        self._fact=ConfirmedRiskFact(offer)
        if not monotonic()<offer.confirm_until:self.withdraw()
        return None if self.withdrawn else self._fact

    def decline(self,owner,offer):
        if not self._native_thread(owner) or type(offer) is not RiskOffer or offer is not self._offer:
            return False
        self.withdraw()
        return True

    def read_current(self,owner,fact):
        """Same native owner's read-only confirmed fact; NOT an admission test."""
        if (not self._native_thread(owner) or type(fact) is not ConfirmedRiskFact or fact is not self._fact or
                not self._binding_current(fact.offer.cap_until)):return None
        return None if self.withdrawn else fact
