"""Explicit new ordinary-cloud direct-capture permission, never old text consent.

Native owner only; no HTTP command, saved credential, external connection, or
automatic microphone open. This receipt describes a special one-shot direct
QA from the person's own fresh mic gesture, NOT a Siri-like standby/wake grant
or a physical ADC proof. The original source must prove its own fresh
capture/quiet-gate/actual retained segment. All proofs are local identities.
"""
from dataclasses import dataclass,field
from threading import Event,Lock
import math
import time

from desktop.voice.controller import MAX_FRAMES
from desktop.voice.mic import SequenceScope,SESSION_LIMIT

_BATCH_SECONDS=150.
_CAPTURE_SECONDS=30.
_LONG_CAPTURE_SECONDS=60.
_LONG_SEGMENT_FRAMES=666 # 19.98s retained PCM, includes pre/tail/support
_LONG_SILENCE_FRAMES=50  # 1.5s actual quiet frames before complete
_LONG_PREFIX_FRAMES=34   # exactly 1.02s optional, rounds to 2 separately
_PROFILES=frozenset(("short","long"))
_FIXTURE_KEY="offline-fixture-direct-audio"
_NATIVE_MINT=object()
_FIXTURE_MINT=object()
_DESKTOP_MINT=object()
_DESKTOP_FIXTURE_MINT=object()

# Keep these actual words in the native risk dialog; this is a NEW service
# scope, not the older dialog which said no raw audio is uploaded.
RISK_TEXT=("本次是普通云端语音直开麦测试，不是持续待命唤醒。麦克风默认关闭。"
    "只有你本人明确点开本次新录音源、通过初始安静门后，才选择完整语段（含有限前后音）发给官方 DeepSeek ASR。"
    "设备驱动的初始缓冲可能含点击开麦以前采得的声音；这里只核本次新流的回调边界，不保证物理采样严格晚于点击。"
    "可选暂稿会重复上传一次累积 WAV，非原生流式；不选就只上传完整句。"
    "\n本批最多1个完整语段；若另选暂稿则最多2次 ASR 尝试、累计音频14.7秒/逐次进整秒最多16秒，"
    "否则最多1次、7.35秒/进整8秒。另原 DSH 至多1个完整自然委托，关闭公开搜索、"
    "每次模型输出请求上限1024、关闭推理。麦克风最多30秒，整批最多150秒，不自动续期或重试。"
    "\n原音及识别/模型文字由 DeepSeek 处理，按开放平台政策可能保留并去标识后用于训练/评估，"
    "可能计费；上述额度不是总费用保证。请在没有他人谈话的环境使用，勿口述密码、隐私或他人秘密。"
    "不读屏/文件，不操作电脑，不开其他工具。关麦撤本次语音权限，已送达数据不能保证撤销或删除。"
    "\n本次使用同一 DeepSeek API Key，仅在本机掩码输入并交两个有界 Python 接口，"
    "不交给 Node/SDK/网页，不保存、不上传密钥到项目。")


LONG_RISK_TEXT=("本次是独立普通云端长句直开麦测试，不是持续待命唤醒，不沿用此前短句或只传文字的许可。"
    "麦克风默认关闭，只有你本人点开本次新录音源、通过初始安静门后才自动聆听，不需手动发送。"
    "设备驱动初始缓冲可能含点击开麦前采得的声音；只核本次新流回调，不保证物理采样严格晚于点击。"
    "本句停顿不足1.5秒继续同一段，真实1.5秒安静后自动核对完整末稿。"
    "\n单条保留音频最多19.98秒（含前后支持和中途停顿，不保证20秒纯发声）；"
    "仅可选一次约1.02秒的累积暂稿（重复上传完整小WAV、不是原生流式），不选只发完整。"
    "本批最多2次ASR尝试、累计21秒原音/逐次进整最多22秒；不选暂稿最多1次、19.98秒/20计量秒。"
    "另交原DSH至多1个完整自然委托，关闭Search、输出请求上限1024、关推理。"
    "实际本机开麦最多60秒，整批最多150秒，不续期、不接后续新语句、不自动重试。完整语段封定后等待云端与原委托期间，麦克风仍可能在本机采音，后续声音不形成语段、不上传；关麦可撤回。"
    "\n原音和识别/模型文字由官方DeepSeek处理，按开放平台政策可能保留并去标识后用于训练/评估，可能计费，"
    "不是总费用保证。请在没有他人谈话的环境使用，勿口述密码、隐私或他人秘密。"
    "不读屏/文件，不操作电脑，不开其他工具。关麦撤本次语音许可，已送达数据不能保证撤销或删除。"
    "\n本次使用同一DeepSeek API Key，仅本机掩码并交两个有界Python接口，不交Node/SDK/网页、不保存、不上传项目。")


@dataclass(frozen=True,eq=False,slots=True)
class DirectAudioSourceProof:
    """Created and retained ONLY by original fresh direct source at quiet gate."""
    approval:object=field(repr=False)
    owner:object=field(repr=False)
    source:object=field(repr=False)
    token:object=field(repr=False)
    scope:SequenceScope=field(repr=False)
    epoch:int
    quiet_floor:int
    deadline:float


@dataclass(frozen=True,eq=False,slots=True)
class DirectAudioSnapshot:
    """Exact actual source-selected PCM (not old awake-frame concatenation)."""
    proof:DirectAudioSourceProof=field(repr=False)
    ordinal:int
    start:object=field(repr=False)
    end:object=field(repr=False)
    pcm:bytes=field(repr=False)
    complete:bool
    first_sequence:int
    last_sequence:int


@dataclass(frozen=True,eq=False,slots=True)
class OrdinaryCaptureGrant:
    proof:DirectAudioSourceProof=field(repr=False)
    deadline:float


def _key_ok(key):
    return (type(key) is str and 1<=len(key)<=512 and key.isascii()
            and all(33<=ord(c)<=126 for c in key))


def _yes(callback,*args):
    try:return callback(*args) is True
    except Exception:return False


class OrdinaryAudioApproval:
    """One native-confirmed scope; new source, one complete user turn.

    A simulated approval is marked real=False and cannot make an official
    ASR transport or reuse old text-only authorization. No authority follows
    from a bare bool, token, provider event, or ordinary renderer command.
    """
    def __init__(self,mint,owner,key,*,prefix_allowed,profile="short",desktop_link=None):
        desktop=mint is _DESKTOP_MINT or mint is _DESKTOP_FIXTURE_MINT
        if desktop:
            from .official_desktop_link import OfficialDesktopLink
            if (type(desktop_link) is not OfficialDesktopLink or desktop_link.voice_preview is not True
                    or desktop_link.is_loopback_fixture is (mint is _DESKTOP_MINT)
                    or key is not None or prefix_allowed is not False or profile!="long"):
                raise ValueError("explicit keyless official desktop audio offer required")
        elif (desktop_link is not None or mint is not _NATIVE_MINT and mint is not _FIXTURE_MINT
                or not _key_ok(key) or mint is _FIXTURE_MINT and key!=_FIXTURE_KEY):
            raise ValueError("new explicit local audio offer required")
        if (type(owner) is not object or type(prefix_allowed) is not bool
                or type(profile) is not str or profile not in _PROFILES):
            raise ValueError("new explicit local audio offer required")
        self._mint=mint;self._desktop_link=desktop_link
        self._owner=owner;self._key=key;self._prefix_allowed=prefix_allowed;self._profile=profile
        self._deadline=time.monotonic()+_BATCH_SECONDS
        self._lock=Lock();self._veto=Event();self._claimed=set()
        self._source=self._grant=None;self._asr_retire=None;self._dsh_access=None
        if desktop and not desktop_link.bind_voice_approval(self,owner):
            raise ValueError("official desktop voice scope is already bound")

    @property
    def real(self):return self._mint is _NATIVE_MINT or self._mint is _DESKTOP_MINT
    @property
    def official_desktop(self):return self._mint is _DESKTOP_MINT or self._mint is _DESKTOP_FIXTURE_MINT
    def desktop_current(self,owner,link):
        with self._lock:
            return (self.official_desktop and self._current_locked(owner)
                    and link is self._desktop_link and link.voice_approval_current(self,owner))
    @property
    def prefix_allowed(self):return self._prefix_allowed
    @property
    def profile(self):return self._profile
    @property
    def capture_seconds(self):return _LONG_CAPTURE_SECONDS if self._profile=="long" else _CAPTURE_SECONDS
    @property
    def max_segment_frames(self):return _LONG_SEGMENT_FRAMES if self._profile=="long" else MAX_FRAMES
    @property
    def silence_frames(self):return _LONG_SILENCE_FRAMES if self._profile=="long" else 30
    @property
    def max_prefix_frames(self):return _LONG_PREFIX_FRAMES if self._profile=="long" else MAX_FRAMES
    @property
    def max_attempts(self):return 2 if self._prefix_allowed else 1
    @property
    def max_upload_frames(self):return self.max_segment_frames+(self.max_prefix_frames if self._prefix_allowed else 0)
    @property
    def max_rounded_seconds(self):
        return ((self.max_segment_frames*30+999)//1000
                + ((self.max_prefix_frames*30+999)//1000 if self._prefix_allowed else 0))
    @property
    def deadline(self):return self._deadline

    def _current_locked(self,owner):
        if owner is not self._owner or self._veto.is_set():return False
        if time.monotonic()>=self._deadline:
            self._veto.set();self._key=None;return False
        return True

    def capture_cancelled(self,owner):
        # PortAudio callback/driver pre-open gate: lock-free local receipt
        # observation only, no Host or source callback and no I/O.
        return owner is not self._owner or self._veto.is_set() or time.monotonic()>=self._deadline

    def is_current(self,owner):
        # Batch-only observation, no inference of a current source or grant.
        with self._lock:return self._current_locked(owner)

    def native_current(self,owner):
        return self._mint is _NATIVE_MINT and self.is_current(owner)

    def make_dsh_access(self,owner):
        """Construct/bind the ORIGINAL single-turn, no-search real relay.

        The same new native masked input is claimed here instead of reading
        an existing relay's private Key or accepting a caller-selected cap.
        No actual model call or audio capture is made by construction.
        """
        from .natural_dsh import NaturalDshAccess
        if not self.native_current(owner):return None
        key=self.take_key(owner,"dsh")
        if key is None:return None
        try:
            access=NaturalDshAccess(key,deadline=self._deadline,confirmed=True,
                                    search_allowed=False,max_turns=1,allow_new_roots=False)
        except Exception:return None
        finally:key=None
        with self._lock:
            if self._current_locked(owner) and self._dsh_access is None:
                self._dsh_access=access;return access
        access.retire_batch();return None

    def dsh_current(self,owner,access):
        from .natural_dsh import NaturalDshAccess
        with self._lock:
            return (self._mint is _NATIVE_MINT and self._current_locked(owner)
                    and type(access) is NaturalDshAccess and access is self._dsh_access
                    and access.real is True and access.search_allowed is False
                    and access.max_turns==1 and access.allow_new_roots is False
                    and access.confirmed_new_roots is False and access._deadline==self._deadline
                    and not access._closed)

    def bind_dsh_access(self,owner,access):
        # make_dsh_access already atomically bound the exact new cap.
        # Explicit caller check cannot bind any preexisting/different relay.
        return self.dsh_current(owner,access)

    def take_key(self,owner,purpose):
        # Each bounded trusted Python adapter gets the same masked input
        # exactly once, not a credential extracted from an existing relay.
        with self._lock:
            if (not self._current_locked(owner) or type(purpose) is not str
                    or purpose not in ("asr","dsh") or purpose in self._claimed or self._key is None):return None
            key=self._key;self._claimed.add(purpose)
            if len(self._claimed)==2:self._key=None
            return key

    def register_asr_retire(self,owner,callback):
        """One local credential/socket retirement callback; no user/UI API."""
        if not callable(callback):return False
        with self._lock:
            if (not self._current_locked(owner) or "asr" not in self._claimed
                    or self._asr_retire is not None):return False
            self._asr_retire=callback;return True

    def reserve_source(self,owner,source):
        """One fresh original source object, before its first device start."""
        from desktop.voice.continuous import ContinuousSpeechSource
        if (type(source) is not ContinuousSpeechSource or source.read_mode!="ordered_pcm"
                or source._token is not None):return False
        with self._lock:
            if not self._current_locked(owner) or self._source is not None:return False
            self._source=source;return True

    def bind_capture(self,owner,proof):
        """Only the ORIGINAL source's exact quiet-gated fresh proof can bind.

        The callback-order floor is explicitly not a physical ADC boundary.
        No UI/model may construct an outbound grant from a claimed ordinal.
        """
        if (type(proof) is not DirectAudioSourceProof or proof.approval is not self
                or proof.owner is not owner or proof.token is None or type(proof.scope) is not SequenceScope
                or type(proof.scope.floor) is not int or not 0<=proof.scope.floor<2**53
                or type(proof.epoch) is not int or not 0<=proof.epoch<2**53
                or type(proof.quiet_floor) is not int or not proof.scope.floor<=proof.quiet_floor<2**53
                or type(proof.deadline) not in (float,int) or not math.isfinite(proof.deadline)
                or not time.monotonic()<proof.deadline<=min(self._deadline,time.monotonic()+self.capture_seconds)):
            return None
        with self._lock:
            if not self._current_locked(owner) or proof.source is not self._source or self._grant is not None:return None
        fn=getattr(proof.source,"ordinary_audio_proof_current",None)
        if not _yes(fn,proof):return None
        with self._lock:
            if (not self._current_locked(owner) or proof.source is not self._source or self._grant is not None
                    or time.monotonic()>=proof.deadline):return None
            self._grant=OrdinaryCaptureGrant(proof,proof.deadline)
            return self._grant

    def capture_is_bound(self,owner,proof):
        """Local fact only, for the source's own guard; no source callback."""
        with self._lock:return (self._current_locked(owner) and self._grant is not None
                                and self._grant.proof is proof and time.monotonic()<self._grant.deadline)

    def current(self,owner,grant):
        with self._lock:
            if (not self._current_locked(owner) or type(grant) is not OrdinaryCaptureGrant
                    or grant is not self._grant or time.monotonic()>=grant.deadline):return False
            proof=grant.proof
        if not _yes(getattr(proof.source,"ordinary_audio_proof_current",None),proof):return False
        with self._lock:return (self._current_locked(owner) and self._grant is grant
                                and time.monotonic()<grant.deadline)

    def snapshot_current(self,owner,grant,snapshot):
        from desktop.voice.continuous import OrderedSpeechMark
        if not self.current(owner,grant):return False
        if (type(snapshot) is not DirectAudioSnapshot or snapshot.proof is not grant.proof
                or type(snapshot.ordinal) is not int or not 0<snapshot.ordinal<2**53
                or type(snapshot.complete) is not bool
                or type(snapshot.first_sequence) is not int or type(snapshot.last_sequence) is not int
                or not grant.proof.quiet_floor<snapshot.first_sequence<=snapshot.last_sequence<2**53
                or type(snapshot.pcm) is not bytes or not 0<len(snapshot.pcm)<=self.max_segment_frames*960
                or len(snapshot.pcm)!=(snapshot.last_sequence-snapshot.first_sequence+1)*960
                or type(snapshot.start) is not OrderedSpeechMark or type(snapshot.end) is not OrderedSpeechMark
                or snapshot.start.scope is not grant.proof.scope or snapshot.end.scope is not grant.proof.scope
                or not grant.proof.scope.floor<snapshot.start.sequence
                or not grant.proof.quiet_floor<=snapshot.start.sequence
                or snapshot.start.sequence not in (snapshot.first_sequence-1,snapshot.first_sequence)
                or snapshot.end.sequence!=snapshot.last_sequence+1
                or not snapshot.complete and (not self._prefix_allowed or len(snapshot.pcm)<34*960
                    or len(snapshot.pcm)>self.max_prefix_frames*960
                    or self._profile=="long" and len(snapshot.pcm)!=_LONG_PREFIX_FRAMES*960)):
            return False
        if not _yes(getattr(grant.proof.source,"ordinary_audio_snapshot_current",None),grant.proof,snapshot):
            return False
        return self.current(owner,grant)

    def veto(self,owner):
        """Instant local latch/clear only; suitable under original Host lock.

        Full revoke outside Host/source lock still drains the registered
        ASR transport callback, even if this already set the Event.
        """
        with self._lock:
            if owner is not self._owner:return False
            changed=not self._veto.is_set()
            self._veto.set();self._key=None;return changed

    def revoke(self,owner):
        # Synchronous local veto, no device/TLS/Host wait. Clearing references
        # is not a guarantee of Python string zeroization or remote deletion.
        with self._lock:
            if owner is not self._owner:return False
            changed=not self._veto.is_set()
            self._veto.set();self._key=None
            retire=self._asr_retire;self._asr_retire=None;dsh=self._dsh_access
        # The only trusted callback is local credential/socket retirement;
        # never hold the approval lock across it or wait for a provider.
        if retire is not None:_yes(retire)
        if dsh is not None:dsh.retire_batch()
        if self._desktop_link is not None:self._desktop_link.reset()
        return changed


def fixture_approval(owner,*,prefix_allowed=False,profile="short"):
    """Explicit software-only receipt; never valid for a real receiver."""
    return OrdinaryAudioApproval(_FIXTURE_MINT,owner,_FIXTURE_KEY,prefix_allowed=prefix_allowed,profile=profile)


def desktop_fixture_approval(owner,link):
    """Keyless official pairing receipt for owned software fixtures only."""
    return OrdinaryAudioApproval(_DESKTOP_FIXTURE_MINT,owner,None,prefix_allowed=False,
                                 profile="long",desktop_link=link)


def present_native_desktop_audio_approval(owner,link):
    """One explicit new raw-audio scope. Uses only already configured official credentials.

    Preparing/accepting this dialog does not open a microphone, select a new
    account, read a Key, send audio or invoke a task.
    """
    from gi.repository import Gtk
    from .official_desktop_link import OfficialDesktopLink
    if (type(owner) is not object or type(link) is not OfficialDesktopLink
            or link.is_loopback_fixture or link.voice_preview is not True):return None
    dialog=Gtk.Dialog(title="叩问 · 官 DSH 本次语音",flags=Gtk.DialogFlags.MODAL)
    from desktop.native.vis_theme import skin_dialog
    skin_dialog(Gtk,dialog)
    dialog.add_button("取消",Gtk.ResponseType.CANCEL)
    dialog.add_button("同意本次语音",Gtk.ResponseType.OK)
    text=("麦克风默认关闭；本人点开后自然说一句，1.5秒安静自动结句，无需手动发送。"
          "本次新录音源的初始驱动缓冲可能含点击前的声音；仅上传本次完整语段，最多19.98秒（逐次进整20秒），不上传暂稿。"
          "使用已登录官DSH的官方DeepSeek API Key配置，最多1次ASR及1个文字任务（1024输出token，非费用保证）。"
          "本机开麦最多60秒，整批150秒；不会自动续期、重试、读屏、文件或电脑操作。"
          "原音和文字会由官方服务处理，可能计费及保留；勿口述密码或他人隐私。关闭或撤回不能保证删除已送达内容。")
    label=Gtk.Label(label=text);label.set_line_wrap(True);label.set_max_width_chars(62);label.set_xalign(0)
    area=dialog.get_content_area();area.set_border_width(14);area.pack_start(label,True,True,0)
    accept=Gtk.CheckButton(label="本人同意本次声音与初始缓冲的上述范围");area.pack_start(accept,False,False,0)
    accept.set_active(False);dialog.set_default_response(Gtk.ResponseType.CANCEL);dialog.show_all()
    try:
        if dialog.run()!=Gtk.ResponseType.OK or accept.get_active() is not True:return None
        return OrdinaryAudioApproval(_DESKTOP_MINT,owner,None,prefix_allowed=False,
                                     profile="long",desktop_link=link)
    finally:dialog.destroy()


def _present(Gtk,owner,mint,*,profile="short"):
    """Reuse the original native masked-dialog pattern, independent new scope."""
    if (type(owner) is not object or mint is not _NATIVE_MINT and mint is not _FIXTURE_MINT
            or type(profile) is not str or profile not in _PROFILES):return None
    dialog=Gtk.Dialog(title="叩问 · 本次普通云语音长句测试" if profile=="long" else "叩问 · 本次普通云语音直开测试",flags=Gtk.DialogFlags.MODAL)
    from desktop.native.vis_theme import skin_dialog
    skin_dialog(Gtk,dialog)
    dialog.add_button("取消",Gtk.ResponseType.CANCEL)
    dialog.add_button("同意本次新声音范围",Gtk.ResponseType.OK)
    label=Gtk.Label(label=LONG_RISK_TEXT if profile=="long" else RISK_TEXT);label.set_line_wrap(True);label.set_max_width_chars(65);label.set_xalign(0)
    area=dialog.get_content_area();area.set_spacing(12);area.set_border_width(14);area.pack_start(label,True,True,0)
    accept=Gtk.CheckButton(label=("本人另行同意本次长句19.98秒/1.5秒端点/最多60秒开麦/新声音范围（含初始缓冲）"
                                  if profile=="long" else "本人另行同意本次新开麦后的音频发送范围（含设备初始缓冲说明）"))
    accept.set_active(False);area.pack_start(accept,False,False,0)
    prefix=Gtk.CheckButton(label="可选：同意另发送一次累积前缀暂稿（额外请求与音频时长）")
    prefix.set_active(False);area.pack_start(prefix,False,False,0)
    entry=Gtk.Entry();entry.set_visibility(False);entry.set_input_purpose(Gtk.InputPurpose.PASSWORD)
    entry.set_placeholder_text("DeepSeek API Key（仅本机）");area.pack_start(entry,False,False,0)
    dialog.set_default_response(Gtk.ResponseType.CANCEL)
    dialog.show_all();entry.grab_focus()
    try:
        if dialog.run()!=Gtk.ResponseType.OK or accept.get_active() is not True:return None
        value=entry.get_text().strip()
        if not _key_ok(value):return None
        if mint is _FIXTURE_MINT and value!=_FIXTURE_KEY:return None
        return OrdinaryAudioApproval(mint,owner,value,prefix_allowed=prefix.get_active() is True,profile=profile)
    finally:
        entry.set_text("");entry.hide();dialog.destroy()


def present_native_audio_approval(owner,*,profile="short"):
    """Trusted explicit native launcher calls this, before any new source.

    No default listener/launcher calls this function yet. It neither opens a
    device nor probes/sends a credential.
    """
    from gi.repository import Gtk
    return _present(Gtk,owner,_NATIVE_MINT,profile=profile)


# Independent fixture mint, never a promotion of OrdinaryAudioApproval.
# Production must add a native consent with explicit receiver/range/expiry
# and a repeatable verified transport. The existing one-shot grant is intact.
_LISTENING_FIXTURE=object()
_LISTENING_ACTIVATED_FIXTURE=object()
_LISTENING_NATIVE_ACTIVATION=object()
_LISTENING_DIRECT_ACTIVATION=object()
LISTENING_SEGMENT_MAX_FRAMES=_LONG_SEGMENT_FRAMES


class ListeningFixtureApproval:
    def __init__(self,mint,owner,*,seconds,activation=None,native_link=None,c_trial=None,dsh_goal_digest=None):
        from .persistent_interaction_consent import InteractionActivation
        from .native_c_trial import valid_c_trial,direct_input_matches
        if type(owner) is not object:raise ValueError("exact listening owner required")
        direct=mint is _LISTENING_DIRECT_ACTIVATION
        real=mint is _LISTENING_NATIVE_ACTIVATION or direct
        from .native_c_trial import C_TRIAL_GOAL_CONTINUOUS
        if (not valid_c_trial(c_trial) or c_trial is not None and not direct
                or dsh_goal_digest is not None and (not direct or c_trial!=C_TRIAL_GOAL_CONTINUOUS)):
            raise ValueError("exact independent C1 listening selection")
        if mint is _LISTENING_ACTIVATED_FIXTURE or real:
            if (seconds is not None or type(activation) is not InteractionActivation
                    or activation.text_only or activation.controller._owner is not owner
                    or not activation.authority_current()):raise ValueError("exact native activation required")
            if direct:
                from .direct_listening_asr import direct_recipient
                scope=activation.scope
                if (native_link is not None or scope.audio_receiver!=direct_recipient()
                        or scope.dsh_goal_digest!=dsh_goal_digest or (scope.dsh_receiver is None)!=(dsh_goal_digest is None)
                        or scope.c_trial!=c_trial or not direct_input_matches(c_trial,scope.screen,scope.input,scope.target_signature,scope.target_label)):
                    raise ValueError("exact reviewed independent speech scope required")
            elif real:
                from .official_desktop_link import OfficialDesktopLink
                from .official_desktop_speech import OfficialListeningAsrAccess
                if (type(native_link) is not OfficialDesktopLink or native_link.is_loopback_fixture
                        or not native_link.listening_native or native_link.voice_preview or activation.scope.audio_receiver is None
                        or OfficialListeningAsrAccess.native_recipient(native_link)!=activation.scope.audio_receiver):
                    raise ValueError("exact real listening pairing and recipient required")
            elif native_link is not None:raise ValueError("fixture cannot use native listening pairing")
            deadline=float("inf");generation=activation.generation-1
        elif (mint is _LISTENING_FIXTURE and activation is None and native_link is None
                and type(seconds) in (int,float) and math.isfinite(seconds) and 0<seconds<=SESSION_LIMIT):
            deadline=time.monotonic()+seconds;generation=0
        else:raise ValueError("bounded or explicitly activated listening fixture required")
        self._owner=owner;self.deadline=deadline;self.activation=activation
        self.real,self.native_link,self.direct_asr=real,native_link,direct
        self._lock=Lock();self._veto=Event();self._generation=generation
        self._lease=None

    def current(self,owner):
        # PortAudio callback: only local Events and monotonic deadline.
        a=self.activation
        return (owner is self._owner and not self._veto.is_set() and time.monotonic()<self.deadline
                and (a is None or a.local_current()))

    def authority_current(self,owner):
        # Reader/transport/Host boundary only, never PortAudio callback.
        return self.current(owner) and (self.activation is None or self.activation.authority_current())

    def next_source(self,owner):
        # The previous *actual* source must have retired and released both
        # reader and worker. No source callback while holding approval lock.
        with self._lock:
            if not self.current(owner):return None
            old=self._lease
            if self.activation is not None and old is not None:return None
        if old is not None:
            src=old._source
            if (not old._retired.is_set() or src is None
                    or src.release_known is not True or not src.join(0)):return None
        with self._lock:
            if self._lease is not old or not self.current(owner):return None
            self._generation+=1
            self._lease=_ListeningGeneration(self,owner,self._generation)
            return self._lease

    def revoke(self,owner):
        with self._lock:
            if owner is not self._owner:return False
            changed=not self._veto.is_set()
            self._veto.set()
            if self._lease is not None:self._lease._retired.set()
            return changed


def fixture_listening_approval(owner,*,seconds=SESSION_LIMIT):
    return ListeningFixtureApproval(_LISTENING_FIXTURE,owner,seconds=seconds)


def activated_listening_fixture(owner,activation):
    # Durable approval is not an input argument; only a live private
    # native activation selected by NativeInteractionConsent qualifies.
    return ListeningFixtureApproval(_LISTENING_ACTIVATED_FIXTURE,owner,seconds=None,activation=activation)


def activated_listening_native(owner,activation,link):
    return ListeningFixtureApproval(_LISTENING_NATIVE_ACTIVATION,owner,
        seconds=None,activation=activation,native_link=link)


def activated_listening_direct(owner,activation,*,c_trial=None,dsh_goal_digest=None):
    return ListeningFixtureApproval(_LISTENING_DIRECT_ACTIVATION,owner,seconds=None,activation=activation,
                                    c_trial=c_trial,dsh_goal_digest=dsh_goal_digest)


class _ListeningGeneration:
    def __init__(self,approval,owner,generation):
        self.approval,self._owner,self.generation=approval,owner,generation
        self.deadline=approval.deadline
        self._retired=Event();self._source=None;self._transport=None;self._device_claimed=False

    def current(self,owner):
        return (owner is self._owner and self.approval._lease is self
                and not self._retired.is_set() and self.approval.current(owner))

    def bind(self,owner,source):
        from desktop.voice.continuous import ContinuousSpeechSource
        with self.approval._lock:
            if (not self.current(owner) or self._source is not None
                    or type(source) is not ContinuousSpeechSource
                    or source._listening is not self or source._listening_owner is not owner
                    or source._token is not None):return False
            self._source=source;return True

    def register_transport(self,owner,source,attempt,cancel):
        # Binding is local, nonblocking, and specific to the actual source.
        with self.approval._lock:
            if (not self.current(owner) or self._source is not source
                    or self._transport is not None or not callable(cancel)):return False
            self._transport=(attempt,cancel);return True

    def clear_transport(self,owner,source,attempt):
        with self.approval._lock:
            if (owner is self._owner and source is self._source and self._transport is not None
                    and self._transport[0] is attempt):self._transport=None

    def cancel_transport(self,owner,source):
        with self.approval._lock:
            if (owner is not self._owner or source is not self._source
                    or not self._retired.is_set()):return
            transport=self._transport;self._transport=None
        if transport is not None:
            try:transport[1]()
            except Exception:pass

    def retire_unstarted(self,owner,source):
        # The controller retains the unstarted exact source so it can
        # prove the failed/withdrawn start before any new generation.
        with self.approval._lock:
            if owner is not self._owner or self.approval._lease is not self:return False
            if self._source is None:self._source=source
            if self._source is not source:return False
            self._retired.set();return True


class _ListeningCaptureCancel:
    # PortAudio callback is Event/monotonic-only. No provider/Host locks.
    def __init__(self,event,lease,owner,*,source=None,token=None):
        self._event,self._lease,self._owner=event,lease,owner
        self._source,self._token=source,token

    def claim_unbounded(self):
        # Only this original reserved reader, from a current private
        # explicit activation, may open a stream without the old QA timer.
        from desktop.voice.continuous import ContinuousSpeechSource
        import threading
        s,lease=self._source,self._lease
        if type(s) is not ContinuousSpeechSource or lease.approval.activation is None:return False
        with s._cond,lease.approval._lock:
            if (s._reader is not threading.current_thread() or s._token is not self._token
                    or s._token is None or s._cancel is not self._event or s._capture is not None
                    or s._listening is not lease or s._listening_owner is not self._owner
                    or lease._source is not s or lease._device_claimed
                    or s._deadline!=float("inf") or not lease.current(self._owner) or self.is_set()):return False
            lease._device_claimed=True;return True

    def is_set(self):
        return self._event.is_set() or not self._lease.current(self._owner)


@dataclass(frozen=True,eq=False,slots=True,repr=False)
class ListeningSegment:
    source:object
    token:object
    generation:int
    epoch:int
    ordinal:int
    start:object
    end:object
    pcm:bytes=field(repr=False)


@dataclass(frozen=True,eq=False,slots=True,repr=False)
class ListeningFinal:
    # A fixture transcript, NOT a real signed ASR or execution receipt.
    # No PCM reference survives this record.
    source:object
    token:object
    generation:int
    epoch:int
    ordinal:int
    text:str=field(repr=False)

    def claim(self,owner):
        return self.source.claim_listening_final(owner,self)
