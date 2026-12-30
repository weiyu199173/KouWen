"""Persistent interaction consent in the original, private Assistant profile.

Positive authority is only a native-reviewed canonical scope row. A live
activation is always an in-process object, never reconstructed from SQLite.
No audio/frame, key, session, task or transport identifiers are persisted.
"""
from dataclasses import dataclass,field
from contextlib import closing,contextmanager
import hashlib,json,os,re,secrets,sqlite3,stat,threading,time
from urllib.parse import urlsplit

from .session import Assistant
from . import delegation
from .native_c_trial import C_TRIAL_VOICE_KEYBOARD_SCROLL,C_TRIAL_VOICE_KEYBOARD_MULTIACTION,C_TRIAL_GOAL_CONTINUOUS,C3_ACTION_PROFILE,goal_budget_valid,valid_c_trial

_SCHEMA=1
_SPLIT_SCHEMA=2
_TARGET_SCHEMA=3
_KEYBOARD_SCHEMA=4
_TRIAL_SCHEMA=5
_VOICE_TRIAL_SCHEMA=6
_MULTIACTION_TRIAL_SCHEMA=7
_GOAL_TRIAL_SCHEMA=9
_C3_PRESENTATION_PROFILE="x11-annotation-v1"
_NATIVE_REVIEW_MINT=object()
_PURPOSE="ordinary-continuous-interaction"
_MATCH=re.compile(r"[a-z0-9][a-z0-9_.-]{0,63}")
_HASH=re.compile(r"[a-f0-9]{64}")
_MARKER=re.compile(r"[a-f0-9]{32}")
_RANGES=("none","selected-window","selected-display")


@dataclass(frozen=True,slots=True)
class InteractionReceiver:
    """Exact trusted provider/recipient, not a configuration or a credential."""
    provider:str
    endpoint:str
    configuration:str # non-secret account/route selection digest, never derived from a Key
    def __post_init__(self):
        if (type(self.provider) is not str or not _MATCH.fullmatch(self.provider)
                or type(self.configuration) is not str or not _HASH.fullmatch(self.configuration)
                or type(self.endpoint) is not str or not 1<=len(self.endpoint)<=512
                or not self.endpoint.isascii() or any(ord(c)<33 or ord(c)>126 for c in self.endpoint)
                or any(c in self.endpoint for c in "\\?#")):raise ValueError("exact recipient required")
        u=urlsplit(self.endpoint)
        if (u.scheme!="https" or not u.netloc or u.netloc!=u.netloc.lower()
                or not u.hostname or u.username is not None or u.password is not None
                or u.query or u.fragment or u.port is not None and not 1<=u.port<=65535
                or not u.path.startswith("/") or u.path.startswith("//") or u.geturl()!=self.endpoint):
            raise ValueError("exact HTTPS recipient required")
    def value(self):return dict(provider=self.provider,endpoint=self.endpoint,configuration=self.configuration)


@dataclass(frozen=True,slots=True)
class InteractionScope:
    audio_receiver:InteractionReceiver|None
    model_receiver:InteractionReceiver
    screen:str="none"
    input:str="none"
    dsh_receiver:InteractionReceiver|None=None
    # A nonsecret digest from the actual native X11 picker/owner. No raw
    # monitor topology or persistent display label. Wayland uses only its
    # independent real OS picker and has no fabricated signature.
    target_signature:str|None=None
    target_label:str|None=field(default=None,compare=False,repr=False)
    # C1 is a narrower durable purpose, not an unrestricted selected-
    # display input grant. Later full C must obtain a distinct review.
    c_trial:str|None=None
    c3_max_actions:int|None=None
    c3_max_seconds:int|None=None
    def __post_init__(self):
        if (self.audio_receiver is not None and type(self.audio_receiver) is not InteractionReceiver
                or self.audio_receiver is None and (self.input!="none" or self.dsh_receiver is not None)
                or type(self.model_receiver) is not InteractionReceiver
                or self.dsh_receiver is not None and type(self.dsh_receiver) is not InteractionReceiver
                or type(self.screen) is not str or self.screen not in _RANGES
                or type(self.input) is not str or self.input not in _RANGES
                or _RANGES.index(self.input)>_RANGES.index(self.screen)
                or not valid_c_trial(self.c_trial)
                or not goal_budget_valid(self.c_trial,self.c3_max_actions,self.c3_max_seconds)
                or self.c_trial is not None and (self.screen!="selected-display" or self.input!="selected-display"
                    or self.target_signature is None or self.audio_receiver is None or self.dsh_receiver is not None)
                or self.target_signature is not None and (self.screen!="selected-display"
                    or type(self.target_signature) is not str or not _HASH.fullmatch(self.target_signature))
                or self.target_label is not None and (self.target_signature is None or type(self.target_label) is not str
                    or not self.target_label.strip() or not self.target_label.isprintable()
                    or len(self.target_label.encode("utf-8"))>120)):
            raise ValueError("exact independently constrained interaction scope required")
    def canonical(self):
        value=dict(schema=_SCHEMA,purpose=_PURPOSE,microphone="complete-final-only",
            audio_receiver=None if self.audio_receiver is None else self.audio_receiver.value(),model_receiver=self.model_receiver.value(),
            screen=self.screen,input=self.input)
        if self.dsh_receiver is not None:
            # Preserve the exact old scope for legacy unchanged grants.
            # A distinct or newly explicit professional DSH recipient and
            # its goal-only media policy are a NEW scope requiring review.
            value.update(schema=_SPLIT_SCHEMA,dsh_receiver=self.dsh_receiver.value(),
                         dsh_media="approved-goal-text-only")
        if self.target_signature is not None:
            # Actual selected display identity is authority, unlike a
            # requested numeric ID or transient local user-visible label.
            # Old schema 1/2 remains byte-for-byte unchanged without it.
            value.update(schema=_TARGET_SCHEMA,target_signature=self.target_signature)
        if self.audio_receiver is None:value.update(schema=_KEYBOARD_SCHEMA,microphone="none")
        if self.c_trial is not None:
            # Preserve schema 5 byte-for-byte; voice can never inherit the
            # old keyboard-only physical input authorization.
            schema=(_GOAL_TRIAL_SCHEMA if self.c_trial==C_TRIAL_GOAL_CONTINUOUS
                    else _MULTIACTION_TRIAL_SCHEMA if self.c_trial==C_TRIAL_VOICE_KEYBOARD_MULTIACTION
                    else _VOICE_TRIAL_SCHEMA if self.c_trial==C_TRIAL_VOICE_KEYBOARD_SCROLL else _TRIAL_SCHEMA)
            value.update(schema=schema,c_trial=self.c_trial)
            if schema==_GOAL_TRIAL_SCHEMA:value.update(c3_max_actions=self.c3_max_actions,c3_max_seconds=self.c3_max_seconds,action_profile=C3_ACTION_PROFILE,presentation_profile=_C3_PRESENTATION_PROFILE)
        body=json.dumps(value,ensure_ascii=True,sort_keys=True,separators=(",",":"))
        if len(body)>2048:raise ValueError("oversize interaction scope")
        return body
    @classmethod
    def parse(cls,text):
        if type(text) is not str or len(text)>2048:raise ValueError("invalid saved scope")
        v=json.loads(text)
        common={"schema","purpose","microphone","audio_receiver","model_receiver","screen","input"}
        if type(v) is not dict or type(v.get("schema")) is not int:raise ValueError("scope policy changed")
        schema=v["schema"]
        if schema not in (_SCHEMA,_SPLIT_SCHEMA,_TARGET_SCHEMA,_KEYBOARD_SCHEMA,_TRIAL_SCHEMA,_VOICE_TRIAL_SCHEMA,_MULTIACTION_TRIAL_SCHEMA,_GOAL_TRIAL_SCHEMA):raise ValueError("scope policy changed")
        split=schema==_SPLIT_SCHEMA or schema==_TARGET_SCHEMA and "dsh_receiver" in v
        keyboard=schema==_KEYBOARD_SCHEMA
        trial=schema in (_TRIAL_SCHEMA,_VOICE_TRIAL_SCHEMA,_MULTIACTION_TRIAL_SCHEMA,_GOAL_TRIAL_SCHEMA)
        targeted=trial or schema==_TARGET_SCHEMA or keyboard and "target_signature" in v
        expected=(common|({"dsh_receiver","dsh_media"} if split else set())|({"target_signature"} if targeted else set())
                  |({"c_trial"} if trial else set())|({"c3_max_actions","c3_max_seconds","action_profile","presentation_profile"} if schema==_GOAL_TRIAL_SCHEMA else set()))
        if (set(v)!=expected or v["purpose"]!=_PURPOSE or v["microphone"]!=("none" if keyboard else "complete-final-only")
                or keyboard and v["audio_receiver"] is not None
                or split and v["dsh_media"]!="approved-goal-text-only"
                or targeted and (type(v["target_signature"]) is not str or not _HASH.fullmatch(v["target_signature"]))):
            raise ValueError("scope policy changed")
        def receiver(x):
            if type(x) is not dict or set(x)!={"provider","endpoint","configuration"}:raise ValueError("invalid saved recipient")
            return InteractionReceiver(x["provider"],x["endpoint"],x["configuration"])
        scope=cls(None if keyboard else receiver(v["audio_receiver"]),receiver(v["model_receiver"]),v["screen"],v["input"],
                  receiver(v["dsh_receiver"]) if split else None,
                  target_signature=v["target_signature"] if targeted else None,c_trial=v["c_trial"] if trial else None,
                  c3_max_actions=v.get("c3_max_actions"),c3_max_seconds=v.get("c3_max_seconds"))
        if scope.canonical()!=text:raise ValueError("noncanonical saved scope")
        return scope


@dataclass(frozen=True,slots=True)
class _StoredScope:
    profile:str
    revision:int
    approved:bool
    canonical:str|None

@dataclass(frozen=True,slots=True)
class _Observation:
    row:_StoredScope|None
    markers:tuple


def _profile(app):
    if type(app) is not Assistant:raise ValueError("actual Assistant required")
    path,fid=delegation._scope(app)
    if path.resolve()!=path:raise ValueError("profile must be canonical")
    s=path.lstat();d=path.parent.lstat()
    if not stat.S_ISREG(s.st_mode) or not stat.S_ISDIR(d.st_mode):raise ValueError("profile type changed")
    if os.name=="posix" and (s.st_uid!=os.getuid() or s.st_mode&0o077 or d.st_uid!=os.getuid() or d.st_mode&0o077):
        raise ValueError("private profile required")
    # A copied/moved SQLite file (even with identical scope text) must not
    # become positive authority for a new profile. The same path/inode
    # survives ordinary process restarts. No plaintext path is stored.
    digest=hashlib.sha256(json.dumps([str(path),*fid],ensure_ascii=True,separators=(",",":")).encode()).hexdigest()
    return path,fid,digest


class InteractionScopeStore:
    def __init__(self,app):
        self.app=app
        self._bound=_profile(app)

    def _current(self):
        if _profile(self.app)!=self._bound:raise ValueError("profile moved or replaced")
        return self._bound

    @contextmanager
    def _db(self,*,write=False):
        path,fid,_=self._current()
        with closing(sqlite3.connect(path.as_uri()+("?mode=rw" if write else "?mode=ro"),uri=True,timeout=0)) as db:
            if write:
                db.execute("PRAGMA secure_delete=ON");db.execute("BEGIN IMMEDIATE")
                db.execute("""CREATE TABLE IF NOT EXISTS continuous_interaction_consent(
                    slot INTEGER PRIMARY KEY CHECK(slot=1), profile TEXT NOT NULL,
                    revision INTEGER NOT NULL, approved INTEGER NOT NULL CHECK(approved IN (0,1)),
                    canonical_scope TEXT)""")
            else:
                db.execute("PRAGMA query_only=ON");db.execute("BEGIN")
            try:
                self._current();yield db;self._current()
                if write:db.commit();self._current()
            except BaseException:db.rollback();raise

    @staticmethod
    def _row(db):
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='continuous_interaction_consent'").fetchone():return None
        r=db.execute("SELECT profile,revision,approved,canonical_scope FROM continuous_interaction_consent WHERE slot=1").fetchone()
        if r is None:return None
        profile,rev,approved,scope=r
        if (type(profile) is not str or not _HASH.fullmatch(profile) or type(rev) is not int
                or not 1<=rev<=delegation.MAX_REVISION or type(approved) is not int or approved not in (0,1)
                or approved==1 and scope is None or scope is not None and (type(scope) is not str or len(scope)>2048)):
            raise ValueError("invalid consent row")
        # Positive use compares the entire current canonical value. Unknown
        # old policy text is never interpreted as consent; only a fresh
        # native review can replace it.
        return _StoredScope(profile,rev,bool(approved),scope)

    def _marker_prefix(self):return ".interaction-consent-veto-"+self._bound[2]+"-"

    def _markers(self):
        path,_,_=self._current();prefix=self._marker_prefix()
        found=[]
        for marker in path.parent.glob(prefix+"*"):
            suffix=marker.name[len(prefix):]
            st=marker.lstat()
            if (not _MARKER.fullmatch(suffix) or not stat.S_ISREG(st.st_mode) or st.st_size!=0
                    or os.name=="posix" and (st.st_uid!=os.getuid() or st.st_mode&0o077)):
                raise ValueError("unknown consent veto state")
            found.append((marker.name,st.st_dev,st.st_ino))
        return tuple(sorted(found))

    def _latch_revoke(self):
        # Same fail-closed pattern as original delegation Stop. An empty
        # negative marker survives a failed SQLite commit/crash; positive
        # authority is never derived from a file. No key or scope in it.
        path,_,_=self._current();marker=path.parent/(self._marker_prefix()+secrets.token_hex(16))
        fd=os.open(marker,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
        try:
            os.fsync(fd);st=os.fstat(fd)
        finally:os.close(fd)
        if os.name=="posix":
            parentfd=os.open(path.parent,os.O_RDONLY|getattr(os,"O_DIRECTORY",0))
            try:os.fsync(parentfd)
            finally:os.close(parentfd)
        self._current()
        return (marker.name,st.st_dev,st.st_ino)

    def _remove_markers(self,known):
        path,_,_=self._current()
        for name,dev,ino in known:
            marker=path.parent/name
            try:
                st=marker.lstat()
                if stat.S_ISREG(st.st_mode) and (st.st_dev,st.st_ino)==(dev,ino):marker.unlink()
            except FileNotFoundError:pass
        self._current()

    def observe(self):
        with self._db() as db:
            row=self._row(db);markers=self._markers()
        return _Observation(row,markers)

    def matches(self,observation,scope):
        if type(observation) is not _Observation or type(scope) is not InteractionScope:return False
        row=observation.row
        return (not observation.markers and row is not None and row.profile==self._bound[2]
                and row.approved and row.canonical==scope.canonical())

    def _approve(self,mint,scope,expected):
        # Private native dialog completion only. Compare both DB revision
        # and any intervening revoke latch. Never silently approve a new scope.
        if mint is not _NATIVE_REVIEW_MINT or type(scope) is not InteractionScope or type(expected) is not _Observation:return None
        with self._db(write=True) as db:
            old=self._row(db);markers=self._markers()
            if _Observation(old,markers)!=expected:return None
            rev=1 if old is None else old.revision+1
            if rev>delegation.MAX_REVISION:return None
            db.execute("INSERT OR REPLACE INTO continuous_interaction_consent VALUES(1,?,?,1,?)",
                       (self._bound[2],rev,scope.canonical()))
        # Only remove negative evidence explicitly observed before a new
        # native review. Concurrent/new marker cannot be silently cleared.
        self._remove_markers(expected.markers)
        now=self.observe()
        return now.row if self.matches(now,scope) and now.row.revision==rev else None

    def revoke(self):
        marker=None
        try:marker=self._latch_revoke()
        except (ValueError,OSError):pass
        try:
            with self._db(write=True) as db:
                old=self._row(db)
                rev=1 if old is None else old.revision+1
                if rev>delegation.MAX_REVISION:return False
                body=None if old is None else old.canonical
                db.execute("INSERT OR REPLACE INTO continuous_interaction_consent VALUES(1,?,?,0,?)",
                            (self._bound[2],rev,body))
            if marker is not None:self._remove_markers((marker,))
            return True
        except (ValueError,OSError,sqlite3.Error):return False

    def _current_state(self,scope,revision):
        # Keep exactly the old full private scope check. Coarse classification
        # never becomes authority and adds no extra database read or retry.
        try:
            o=self.observe()
            return "current" if self.matches(o,scope) and o.row.revision==revision else "mismatch"
        except sqlite3.Error as exc:
            code=getattr(exc,"sqlite_errorcode",None)
            return "busy" if type(code) is int and code&0xff in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED) else "unavailable"
        except (ValueError,OSError):return "unavailable"

    def current(self,scope,revision):
        return self._current_state(scope,revision)=="current"


def present_native_interaction_scope(scope):
    """Trusted native review, never a renderer/HTTP/typed 'yes'."""
    from gi.repository import Gtk,Pango
    if type(scope) is not InteractionScope:return False
    dialog=Gtk.Dialog(title="叩问 · 持续交互授权",flags=Gtk.DialogFlags.MODAL)
    from desktop.native.vis_theme import skin_dialog
    skin_dialog(Gtk,dialog)
    dialog.add_button("取消",Gtk.ResponseType.CANCEL);dialog.add_button("同意所列范围",Gtk.ResponseType.OK)
    text=native_interaction_review_text(scope)
    label=Gtk.Label(label=text);label.set_line_wrap(True);label.set_max_width_chars(62);label.set_xalign(0)
    # Keep both consent controls reachable on a short display even
    # with long endpoints, large text or a long selected-display label.
    label.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    scroll=Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    scroll.add(label)
    dialog.set_default_size(560,440)
    box=dialog.get_content_area();box.set_border_width(14);box.pack_start(scroll,True,True,0)
    accept=Gtk.CheckButton(label="我同意上述接收方、用途、媒体与输入范围，直至我撤销。")
    accept.set_active(False);box.pack_start(accept,False,False,0)
    dialog.set_default_response(Gtk.ResponseType.CANCEL);dialog.show_all()
    try:return dialog.run()==Gtk.ResponseType.OK and accept.get_active() is True
    finally:dialog.destroy()


def _present_current_native_review(scope,current):
    # Only the real native GTK enable worker uses this. Keep the actual
    # review on GTK's event thread; do not move Gtk.Dialog into the worker.
    from gi.repository import GLib
    done=threading.Event();accepted=[False]
    def show():
        try:
            if current() is True:accepted[0]=present_native_interaction_scope(scope) is True
        except Exception:pass
        finally:done.set()
        return False
    GLib.idle_add(show)
    while not done.wait(.05):
        if current() is not True:return False
    return accepted[0] and current() is True


def native_interaction_review_text(scope):
    if type(scope) is not InteractionScope:raise ValueError("actual interaction scope required")
    ranges={"none":"本次不授权","selected-window":"另行选择的窗口","selected-display":"另行选择的显示器"}
    dsh=("\n专业工作台接收端："+scope.dsh_receiver.provider+" / "+scope.dsh_receiver.endpoint+
         "\n仅在首脑作出专业委托提议、原任务授权通过后发送已确认委托文本；本次麦克风音频和当前屏幕图像不随D委托发送。工作台工具仍受其原权限约束。"
         if scope.dsh_receiver is not None else "")
    selected_target=("\n已明确选中的本机显示器："+(scope.target_label or "刚才由你选中的显示器")+
                     "（本机目标指纹 "+scope.target_signature[:12]+"…）"+
                     "\n如果切换显示器或实际目标标识改变，需要重新确认所列范围。"
                     if scope.target_signature is not None else "")
    if scope.c_trial==C_TRIAL_GOAL_CONTINUOUS and scope.target_label=="Whole X11 desktop":
        selected_target="\n已明确选中的本机范围：整个桌面（所有已连接显示器）；在此次授权的桌面内跨显示器操作不重复询问。"
        ranges["selected-display"]="整个桌面"
    if scope.audio_receiver is None:
        return ("本轮仅授权键盘主动发送的文字、必要上下文及获准的最新压缩画面；不启用麦克风、ASR、电脑输入或 DSH 委托。"+
                "\n首脑模型接收端："+scope.model_receiver.provider+" / "+scope.model_receiver.endpoint+
                "\n屏幕范围："+ranges[scope.screen]+selected_target+"\n系统许可、选取目标、停止和撤权仍有效；服务可能计费。")
    if scope.c_trial==C_TRIAL_GOAL_CONTINUOUS:
        return ("持续目标操作范围：开麦到关麦为一次语音控制会话；键盘主动发送独立。"
                "既有范围内明确指令由云端首脑决定暂停、接续、改口或替换旧目标，不逐动作重复确认。"
                "\n语音接收端："+scope.audio_receiver.provider+" / "+scope.audio_receiver.endpoint+
                "\n首脑模型接收端："+scope.model_receiver.provider+" / "+scope.model_receiver.endpoint+
                "\n首脑仅使用主动文字、完整有效语段、必要任务上下文及选定显示器最新压缩画面。"
                "当前原生输入范围：指针移动、单双击、有限拖动与滚轮、系统原生短文本及回车，不需要程序焦点确认或应用辅助功能接口，由云端首脑根据你的指令和画面决定。有限界面导航键：Esc、Tab/Shift+Tab、方向键、Home/End、PageUp/PageDown、Super、Alt+Tab、Ctrl+L。独立透明屏幕绘制：圈选、线条、箭头、自由笔触、高亮边框、中文及 Unicode 数学公式文字、区域擦除、撤销与清空，仅显示在选定屏幕、不移动鼠标或修改应用，圈选10秒、其他绘制最多60秒，停止或范围变化清理。"
                f"本次运行资源预算 {scope.c3_max_actions} 个动作、{scope.c3_max_seconds//60} 分钟；预算不足暂停并保留同一目标，不视为任务完成。"
                "不允许后台输入、密码字段、未列出的快捷键、系统命令或越权对外操作；本独立原生候选不启用 DSH。"
                "每步真实核验与目标完成分离；未知动作不重放。关麦结束语音控制，停止（Stop）、撤权与系统许可有效。"
                "\n屏幕范围："+ranges[scope.screen]+"\n输入范围："+ranges[scope.input]+selected_target+
                "\n已有旧范围不自动继承此目标范围；不会发送本机焦点字段内容或窗口身份，服务可能计费。")
    if scope.c_trial==C_TRIAL_VOICE_KEYBOARD_MULTIACTION:
        return ("C2 可逆网页连续操作专用新授权；此前问答或 C1 单步权限不继承。"
                "麦克风默认关闭，主动开启后仅上传完整有效语段。"
                "\n语音接收端："+scope.audio_receiver.provider+" / "+scope.audio_receiver.endpoint+
                "\n首脑模型接收端："+scope.model_receiver.provider+" / "+scope.model_receiver.endpoint+
                "\n主动文字或完整语音终稿、必要上下文与选定显示器最新压缩画面可送往首脑。"
                "每个新任务最多四个模型选择的原生动作，包括普通左键、单刻度竖直滚轮、最多128字符/512 UTF-8字节的短文本与回车；"
                "键入和回车只有真实同屏可见、非安全且适当的输入焦点获证后才可能执行。"
                "不允许密码或敏感字段、系统命令、任意快捷键、后台输入、旧任务改口执行或 DSH。"
                "每步实际独立效果核验，失败或未知不重试，停止（Stop）和撤权阻止后续动作；已发出的原生输入不能撤回。"
                "\n屏幕范围："+ranges[scope.screen]+"\n输入范围："+ranges[scope.input]+selected_target+
                "\n本机焦点核对不向模型上传字段文字或窗口身份。系统许可与选取目标始终有效；不等于完整电脑操作授权。服务可能计费。")
    if scope.c_trial==C_TRIAL_VOICE_KEYBOARD_SCROLL:
        return ("C1 键盘与语音单步联调专用新授权；此前问答或仅键盘滚动授权不能继承。"
                "麦克风默认关闭，主动开启后仅上传完整有效语段；键盘发送不会开麦。"
                "\n语音接收端："+scope.audio_receiver.provider+" / "+scope.audio_receiver.endpoint+
                "\n首脑模型接收端："+scope.model_receiver.provider+" / "+scope.model_receiver.endpoint+
                "\n主动发送的文字或语音终稿、必要上下文和所选显示器最新压缩画面可送往首脑。"
                "键盘或完整语音终稿均可发起新电脑任务，在所选显示器上执行一次模型选择的滚动，发送操作前后画面核验。"
                "不允许点击、键入、连续操作、旧任务改口执行或 DSH 委托；未知效果不重试。"
                "\n屏幕范围："+ranges[scope.screen]+"\n输入范围："+ranges[scope.input]+selected_target+
                "\n系统许可、停止、静音、撤销始终有效。完整电脑操作必须再授权；服务可能计费。")
    if scope.c_trial is not None:
        return ("C1 单步联调专用授权，与问答范围和未来完整电脑操作授权均不同。"
                "麦克风默认关闭，主动开启后仅上传完整有效语段；语音仅问答，键盘发送不会开麦。"
                "\n语音接收端："+scope.audio_receiver.provider+" / "+scope.audio_receiver.endpoint+
                "\n首脑模型接收端："+scope.model_receiver.provider+" / "+scope.model_receiver.endpoint+
                "\n主动发送的文字或语音终稿、必要上下文和所选显示器最新压缩画面可送往首脑。"
                "仅键盘发起的新电脑任务可在所选显示器上执行一次模型选择的滚动，发送操作前后画面核验。"
                "不允许点击、键入、连续操作、语音操作电脑或 DSH 委托；未知效果不重试。"
                "\n屏幕范围："+ranges[scope.screen]+"\n输入范围："+ranges[scope.input]+selected_target+
                "\n系统许可、停止、静音、撤销始终有效。完整电脑操作必须再授权；服务可能计费。")
    return ("麦克风默认关闭。你主动开启后，完整语段才送往已配置的语音服务；未封口不发。"
          "同范围的本次明确授权将保存，重开和应用重启后主动启麦无需重复确认，不会自动录音。"
          "\n语音接收端："+scope.audio_receiver.provider+" / "+scope.audio_receiver.endpoint+
          "\n首脑模型接收端："+scope.model_receiver.provider+" / "+scope.model_receiver.endpoint+
          "\n键盘发送不会开麦。首脑接收主动发送的文字或语音终稿、必要上下文及获准的最新压缩画面（无屏授权时不发图）。"
          "电脑任务可多次发送所选范围内的操作前后画面和局部细节，用于继续规划与核验。静音不会停止任务。"
          "\n获准的首脑接收方在人声起始时可能仅预热一次冷 HTTPS 连接，不发送凭据、语音、截图或正文，不请求模型或 ASR。"+dsh+
          "\n屏幕范围："+ranges[scope.screen]+"\n输入范围："+ranges[scope.input]+selected_target+
          "\n屏幕和输入仍需当前系统许可、真实选取目标和任务授权；停止操作、暂时关麦和彻底撤权互相独立。"
          "撤权前已送达的资料不能保证删除；服务可能计费。避免口述密码或他人私密信息。")



@dataclass(eq=False,slots=True,repr=False)
class InteractionActivation:
    controller:object=field(repr=False)
    scope:InteractionScope
    revision:int
    generation:int
    veto:object=field(default_factory=threading.Event,repr=False)
    retire_requested:bool=False
    preparing:bool=False
    startup_trace:object=field(default=None,repr=False)
    # A cold keyboard gesture prepares the same native owner, but does
    # not request a microphone generation. Native mic state must not
    # infer capture intent solely from a preparing/live activation.
    text_only:bool=False
    def __post_init__(self):
        if type(self.text_only) is not bool:raise ValueError("exact activation purpose required")
        # Constructed only after the exact durable scope checks in enable.
        # The optional numeric trace never owns the activation or authorizes it.
        m=getattr(self.controller,"_native_startup_metrics",None)
        if m is not None:self.startup_trace=m.activation()
    def local_current(self):return not self.veto.is_set()
    def starting_current(self):
        # Only the one native user activation may prepare the original
        # OS-gated owner, after review but before media/admission readiness.
        # This is not a microphone, model request or input grant.
        return self.controller.starting_current(self)
    def owner_scope_current(self):
        # Original accepted execution owner, independent of the active
        # microphone generation and mute. Actual native OS/target/task
        # authority remains an additional witness, never inferred here.
        return self.controller.owner_scope_current(self)
    def owner_lost(self,*,physical_loss=False):
        # Trusted actual owner monitor detected OS/peer loss. This exact
        # witness can retire only its own original execution generation.
        return self.controller.owner_lost(self,physical_loss=physical_loss)
    def dialogue_current(self):
        # The direct C3 text/audio decision lane may remain available
        # while its physical owner is retiring. Never an input grant.
        return self.controller.dialogue_current(self)
    def authority_current(self):
        # Not for PortAudio callbacks. Recheck the private persisted version
        # and current provider/OS scope before any media/execution admission.
        return self.controller.current(self)


@dataclass(eq=False,slots=True,repr=False)
class PhysicalPreparation:
    """One private new physical owner, not a microphone activation.

    Only a previously retired physical owner with positive release and an
    unchanged live reviewed dialogue can mint this exact in-process witness.
    """
    controller:object=field(repr=False)
    activation:InteractionActivation=field(repr=False)
    previous_owner:object=field(repr=False)
    serial:int
    preparing:bool=True

    @property
    def scope(self):return self.activation.scope
    @property
    def revision(self):return self.activation.revision
    def starting_current(self):return self.controller.physical_starting_current(self)
    def owner_scope_current(self):return self.controller.owner_scope_current(self)
    def owner_lost(self,*,physical_loss=False):return self.controller.owner_lost(self,physical_loss=physical_loss)


class NativeInteractionConsent:
    """Private native owner, one transient device generation at a time.

    Actual selected adapter supplies start/discard/release and OS checks.
    These seams provide no production ASR, screenshot, task or OS permission.
    """
    def __init__(self,app,owner,*,selected,ready,os_permission,start,retire,released,
                 preflight=None,prepare=None,revoke_owner=None,owner_released=None,
                 current_ready_scope=None,current_preflight_scope=None,dialogue_scope_current=None):
        if (type(owner) is not object or not all(callable(x) for x in (selected,ready,os_permission,start,retire,released))
                or (preflight is None)!=(prepare is None)
                or preflight is not None and not all(callable(x) for x in (preflight,prepare))
                or (current_ready_scope is not None or current_preflight_scope is not None) and (
                    prepare is None or not callable(current_ready_scope) or not callable(current_preflight_scope))
                or dialogue_scope_current is not None and (prepare is None or revoke_owner is None
                                                            or not callable(dialogue_scope_current))
                or (revoke_owner is None)!=(owner_released is None)
                or revoke_owner is not None and not all(callable(x) for x in (revoke_owner,owner_released))):
            raise ValueError("exact trusted native owner required")
        self.store=InteractionScopeStore(app);self._owner=owner
        self._selected,self._ready,self._os=selected,ready,os_permission
        self._start,self._retire,self._released=start,retire,released
        self._preflight=ready if preflight is None else preflight
        self._prepare=prepare
        # Exact installed owner only: these combine the previously repeated
        # selected+ready+OS (or selected+preflight) checks in one fresh sample.
        # No persisted approval, timeout or positive cache comes from them.
        self._current_ready_scope=current_ready_scope
        self._current_preflight_scope=current_preflight_scope
        # Only a trusted actual installed Host can supply an independent
        # text-intent ingress. With no such ingress keep old lifecycle.
        self._dialogue_scope_current=dialogue_scope_current
        self._revoke_owner,self._owner_released=revoke_owner,owner_released
        self._owner_authority=None;self._owner_retirement=None;self._owner_release_unknown=None
        self._physical_preparation=None
        self._lock=threading.RLock();self._active=None;self._busy=None;self._generation=0
        self._serial=0;self._closed=False;self._durable_unknown=False

    def _scope(self):
        try:
            s=self._selected()
            return s if type(s) is InteractionScope else None
        except Exception:return None

    @staticmethod
    def _yes(callback,*args):
        try:return callback(*args) is True
        except Exception:return False

    def _preflight_matches(self,scope):
        if self._current_preflight_scope is not None:
            return self._yes(self._current_preflight_scope,scope)
        return self._scope()==scope and self._yes(self._preflight,scope)

    def _ready_matches(self,scope):
        if self._current_ready_scope is not None:
            return self._yes(self._current_ready_scope,scope)
        return self._scope()==scope and self._yes(self._ready,scope) and self._yes(self._os,scope)

    @staticmethod
    def _startup_fault(a,kind):
        trace=getattr(a,"startup_trace",None)
        if trace is not None:trace.activation_failure(kind)

    def _starting_local_fault(self,a):
        # Call under the original local lock; exactly the same gate.
        if self._prepare is None or self._busy is None:return "ownerActivationNoPreparation"
        if self._closed:return "ownerActivationClosed"
        if self._durable_unknown:return "ownerActivationDurableUnknown"
        if a is not self._active:return "ownerActivationChanged"
        if not a.preparing:return "ownerActivationNotPreparing"
        if not a.local_current():return "ownerActivationVetoed"
        return None

    def starting_current(self,a):
        with self._lock:
            problem=self._starting_local_fault(a)
            if problem is not None:self._startup_fault(a,problem);return False
            # Only the first unpromoted preparation may briefly wait for
            # transient SQLite contention. No admitted owner or capture is
            # running under this activation. Never wait on a real mismatch.
            initial=self._owner_authority is None
        stored=self.store._current_state(a.scope,a.revision)
        if stored=="busy" and initial:
            self._startup_fault(a,"ownerActivationStoreBusy")
            deadline=time.monotonic()+.060
            while stored=="busy":
                left=deadline-time.monotonic()
                if left<=0:break
                time.sleep(min(.010,left))
                with self._lock:
                    problem=self._starting_local_fault(a)
                    if problem is not None:self._startup_fault(a,problem);return False
                    if self._owner_authority is not None:return False
                stored=self.store._current_state(a.scope,a.revision)
        if stored!="current":
            self._startup_fault(a,{"busy":"ownerActivationStoreBusy","unavailable":"ownerActivationStoreUnavailable",
                                   "mismatch":"ownerActivationStoreMismatch"}[stored]);return False
        if not self._preflight_matches(a.scope):
            self._startup_fault(a,"ownerActivationScopeRejected");return False
        with self._lock:
            problem=self._starting_local_fault(a)
            if problem is not None:self._startup_fault(a,problem);return False
            return True

    def _fresh_scope_state(self,a,still_live):
        # C3 already has an exact durable review. SQLite's transient BUSY
        # isn't evidence of revocation. Retry only an actual fresh read,
        # with a short bounded wait and immediate local veto checks. No
        # stale positive authorization, no retry on actual mismatch.
        stored=self.store._current_state(a.scope,a.revision)
        if stored!="busy" or a.scope.c_trial!=C_TRIAL_GOAL_CONTINUOUS:return stored
        deadline=time.monotonic()+.060
        while stored=="busy":
            left=deadline-time.monotonic()
            if left<=0 or not still_live():break
            time.sleep(min(.010,left))
            if not still_live():break
            stored=self.store._current_state(a.scope,a.revision)
        return stored

    def begin_physical_recovery(self,owner,old):
        # This is the actual private owner release callback, not an
        # elapsed-time assumption or a new microphone activation.
        with self._lock:
            a=self._active
            if (owner is not self._owner or a is None or old is not self._owner_authority
                    or old is not self._owner_retirement or self._owner_release_unknown is not None
                    or self._physical_preparation is not None or a.scope!=old.scope or a.revision!=old.revision
                    or self._closed or self._durable_unknown or a.preparing or a.text_only
                    or not a.local_current() or a.scope.c_trial!=C_TRIAL_GOAL_CONTINUOUS):return None
            serial=self._serial
        if not self.dialogue_current(a):return None
        try:released=self._owner_released(old,preserve_dialogue=True) is True
        except Exception:released=False
        if not released:return None
        with self._lock:
            if (a is not self._active or old is not self._owner_authority or old is not self._owner_retirement
                    or self._serial!=serial or not a.local_current() or self._closed or self._durable_unknown
                    or self._owner_release_unknown is not None or self._physical_preparation is not None):return None
            w=PhysicalPreparation(self,a,old,serial)
            self._owner_authority=w;self._owner_retirement=None;self._physical_preparation=w
            return w

    def physical_starting_current(self,w):
        def live():
            with self._lock:
                return (type(w) is PhysicalPreparation and w.controller is self and self._physical_preparation is w
                        and self._owner_authority is w and self._owner_retirement is None and w.preparing
                        and self._active is w.activation and self._serial==w.serial
                        and not self._closed and not self._durable_unknown and w.activation.local_current())
        return live() and self._fresh_scope_state(w,live)=="current" and self._preflight_matches(w.scope) and live()

    def promote_physical_recovery(self,w):
        if not self.physical_starting_current(w) or not self._ready_matches(w.scope):return False
        with self._lock:
            if (self._physical_preparation is not w or self._owner_authority is not w
                    or self._owner_retirement is not None or self._serial!=w.serial or self._closed
                    or self._durable_unknown or self._active is not w.activation or not w.activation.local_current()):return False
            w.preparing=False;self._physical_preparation=None
            return True

    def retire_failed_physical_recovery(self,w):
        # No microphone veto merely because preparation failed; exact
        # physical cleanup still gates any later owner allocation.
        with self._lock:
            if self._owner_authority is not w:return False
            w.preparing=False
            if self._physical_preparation is w:self._physical_preparation=None
            self._owner_retirement=w
            return True

    def owner_scope_current(self,a):
        # One original native owner may outlive many transient microphone
        # generations. Never consult a.local_current() for accepted work.
        with self._lock:
            if (self._revoke_owner is None or a is not self._owner_authority
                    or getattr(a,"preparing",False) or self._owner_retirement is not None or self._closed or self._durable_unknown):return False
        def still_live():
            with self._lock:
                return (a is self._owner_authority and self._owner_retirement is None
                        and not self._closed and not self._durable_unknown)
        stored=self._fresh_scope_state(a,still_live)
        valid=stored=="current" and self._preflight_matches(a.scope)
        with self._lock:
            if (a is not self._owner_authority or self._owner_retirement is not None
                    or self._closed or self._durable_unknown):return False
        if not valid:
            reason="scope_unconfirmed" if a.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS and stored in ("busy","unavailable") else "scope_changed"
            self._request_owner_retirement(reason,expected=a)
        return valid

    def dialogue_lane_available(self,scope):
        # Independent first-intent ingress, not a screen/input grant.
        return (scope.c_trial==C_TRIAL_GOAL_CONTINUOUS and self._dialogue_scope_current is not None
                and self._yes(self._dialogue_scope_current,scope))

    def dialogue_current(self,a):
        # Legacy paths and unbound C3 retain their original full checks.
        if not self.dialogue_lane_available(a.scope):return self.current(a)
        def still_live():
            with self._lock:
                return (a is self._active and not self._closed and not self._durable_unknown
                        and not a.preparing and not a.text_only and a.local_current())
        if not still_live():return False
        stored=self._fresh_scope_state(a,still_live)
        # Fresh exact durable scope/receiver review, not a cached positive
        # or a synthetic owner. Actual Capture owns the microphone itself.
        valid=stored=="current" and self._preflight_matches(a.scope) and self.dialogue_lane_available(a.scope)
        if not still_live():return False
        if valid:return True
        with self._lock:
            if a is not self._active or not a.local_current():return False
            retire=self._retire_locked(a)
        self._request_owner_retirement("authority_unconfirmed" if stored in ("busy","unavailable") else "authority_lost")
        if retire is not None:self._yes(self._retire,retire)
        return False

    def owner_lost(self,a,*,physical_loss=False):
        with self._lock:
            if a is not self._owner_authority:return False
            active=self._active
        # Only a diagnosed physical transport loss (not a changed/unknown
        # review), exact current same-scope mic and real independent ingress.
        # Otherwise original complete retirement remains.
        if (physical_loss is True and active is not None and active.scope==a.scope
                and active.revision==a.revision and self.dialogue_lane_available(active.scope)
                and self.dialogue_current(active)):
            return self._request_owner_retirement("native_owner_lost_keep_dialogue",expected=a,preserve_dialogue=active)
        return self._request_owner_retirement("native_owner_lost",expected=a)

    def _request_owner_retirement(self,reason,*,retry=False,expected=None,preserve_dialogue=None):
        # Set the local authority veto before asking the exact process
        # owner to Stop. Callbacks must be bounded/nonblocking and idempotent.
        with self._lock:
            a=self._owner_authority
            if expected is not None and a is not expected:return False
            if a is None:return True
            if self._owner_retirement is not None:
                if not retry:return True
                a=self._owner_retirement;retire=None
            else:
                active=self._active
                keep=(reason=="native_owner_lost_keep_dialogue" and preserve_dialogue is not None
                      and active is preserve_dialogue and active.scope==a.scope and active.revision==a.revision
                      and not self._closed and not self._durable_unknown and not active.preparing
                      and not active.text_only and active.local_current())
                self._owner_retirement=a
                if keep:
                    # Veto the entire old physical owner before cleanup;
                    # do not touch the independently authorized mic epoch.
                    retire=None
                else:
                    self._serial+=1
                    retire=self._retire_locked(active) if active is not None and active.scope==a.scope and active.revision==a.revision else None
                    if reason=="native_owner_lost_keep_dialogue":reason="native_owner_lost"
        notified=self._yes(self._revoke_owner,a,reason)
        if not notified and reason=="native_owner_lost_keep_dialogue":
            with self._lock:
                if self._active is preserve_dialogue:
                    self._serial+=1
                    retire=self._retire_locked(preserve_dialogue)
        if retire is not None:self._yes(self._retire,retire)
        return notified

    def note_owner_release_unknown(self,a):
        # Actual process reaped does not prove input release. A live
        # controller blocks a new owner and displays this distinct state.
        # This is NOT a user revocation or a new persistent consent marker.
        with self._lock:
            if a is not self._owner_retirement and a is not self._physical_preparation and not (a is self._active and a.preparing):return False
            self._owner_release_unknown=a
            return True

    def _owner_release_confirmed(self):
        with self._lock:a=self._owner_retirement
        if a is None:return True
        if not self._yes(self._owner_released,a):return False
        with self._lock:
            if self._owner_retirement is not a:return self._owner_retirement is None
            if self._owner_authority is not a:return False
            self._owner_authority=self._owner_retirement=None
            if self._physical_preparation is a:self._physical_preparation=None
            if self._owner_release_unknown is a:self._owner_release_unknown=None
            return True

    def current(self,a):
        with self._lock:
            # No raw media or actual model/input permission during startup.
            if self._closed or self._durable_unknown or a is not self._active or a.preparing or not a.local_current():return False
        def still_live():
            with self._lock:
                return (a is self._active and not self._closed and not self._durable_unknown
                        and not a.preparing and a.local_current())
        stored=self._fresh_scope_state(a,still_live)
        valid=stored=="current" and self._ready_matches(a.scope)
        with self._lock:
            if a is not self._active or self._closed or not a.local_current() or self._durable_unknown:return False
            retire=None if valid else self._retire_locked(a)
        if not valid:
            reason="authority_unconfirmed" if a.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS and stored in ("busy","unavailable") else "authority_lost"
            self._request_owner_retirement(reason)
        if retire is not None:self._yes(self._retire,retire)
        return valid

    def _await_activation_release(self,old,busy,serial,wait):
        # A new native click is already explicit. Brief ordinary teardown
        # latency is not a reason to require another click. Wait only on
        # the asynchronous C3 startup worker, never with the owner lock
        # held; local mute/revoke/close wins immediately. No release proof
        # is inferred from elapsed time or a stale status.
        end=time.monotonic()+(1.5 if wait else 0.)
        while True:
            with self._lock:
                if (self._busy is not busy or self._serial!=serial or self._closed
                        or self._durable_unknown):return False
            if self._owner_release_confirmed() and (old is None or self._yes(self._released,old)):
                return True
            if time.monotonic()>=end:return False
            time.sleep(.02)

    def enable(self,owner,*,expected_serial=None,text_only=False):
        with self._lock:
            if (owner is not self._owner or self._closed or self._busy is not None
                    or type(text_only) is not bool or text_only and (self._prepare is None or self._revoke_owner is None)
                    or expected_serial is not None and expected_serial!=self._serial
                    or self._durable_unknown or self._active is not None and self._active.local_current()):return False
            old=self._active;serial=self._serial;busy=self._busy=object()
        a=None;success=False;promoted_owner=False;started=False
        try:
            with self._lock:previous_owner=self._owner_authority
            if previous_owner is not None:self.owner_scope_current(previous_owner)
            c3_reopen=(expected_serial is not None and not text_only
                       and any(a is not None and a.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS
                               for a in (old,previous_owner)))
            if not self._await_activation_release(old,busy,serial,c3_reopen):return False
            with self._lock:
                if self._owner_release_unknown is old:self._owner_release_unknown=None
                if self._owner_release_unknown is not None:return False
            scope=self._scope()
            if scope is None or (scope.audio_receiver is None and not text_only) or not self._preflight_matches(scope):return False
            expected=self.store.observe()
            if self.store.matches(expected,scope):row=expected.row
            else:
                def current_review():
                    with self._lock:
                        return self._busy is busy and self._serial==serial and not self._closed and not self._durable_unknown
                if not current_review():return False
                reviewed=(self._yes(present_native_interaction_scope,scope) if expected_serial is None
                          else self._yes(_present_current_native_review,scope,current_review))
                if not reviewed or self._scope()!=scope:return False
                # Serialize the final native approval commit against this
                # owner's immediate local revoke. SQLite does not wait.
                with self._lock:
                    if self._busy is not busy or self._serial!=serial or self._closed:return False
                    row=self.store._approve(_NATIVE_REVIEW_MINT,scope,expected)
                if row is None:return False
            # The durable app consent may survive a denied OS permission.
            # For the actual lazy owner, reviewed exact scope authorizes
            # *preparation* only. Then actual OS/runtime readiness must
            # be verified before Capture/start. Legacy ready-first stays.
            if not self._preflight_matches(scope) or not self.store.current(scope,row.revision):return False
            if self._prepare is None and not self._ready_matches(scope):return False
            with self._lock:
                if self._busy is not busy or self._serial!=serial or self._closed or self._durable_unknown:return False
                self._generation+=1
                a=InteractionActivation(self,scope,row.revision,self._generation,
                    preparing=self._prepare is not None,text_only=text_only);self._active=a
            if self._prepare is not None:
                if not a.starting_current() or not self._yes(self._prepare,a):return False
                if not a.starting_current() or not self._ready_matches(scope):return False
                # Serial, exact persisted revision and local cancellation
                # are checked again by authority_current after promotion.
                with self._lock:
                    if (self._busy is not busy or self._serial!=serial or self._closed
                            or self._durable_unknown or a is not self._active or not a.local_current()):return False
                    # The original native execution owner is independent of
                    # microphone reopen. Keep the old exact witness only if
                    # its *durable* scope and revision are still unchanged.
                    if self._revoke_owner is not None:
                        if self._owner_retirement is not None:return False
                        if self._owner_authority is None:
                            self._owner_authority=a;promoted_owner=True
                        elif (self._owner_authority.scope!=a.scope or self._owner_authority.revision!=a.revision):return False
                    a.preparing=False
            if not a.authority_current():return False
            if text_only:
                # Trusted native keyboard preparation uses the same reviewed
                # owner/OS scope, but MUST NOT open any microphone. The old
                # durable owner survives this deliberate local microphone
                # veto just as it does during an ordinary later mute.
                started=True
                success=self.mute(owner)
                return success
            started=self._yes(self._start,a)
            if not started:return False
            success=a.local_current()
            return success
        except (ValueError,OSError,sqlite3.Error):return False
        finally:
            # A failed/withdrawn preparation owns cleanup until the
            # real release callback confirms it. Never leave an active
            # generation behind on a rejected OS/ready check or exception.
            if a is not None and not success:
                # No actual Capture start on the first new owner: stop its
                # newly opened screen/inputs, but retain durable consent.
                # A mic reopen on an already accepted C/D owner is different.
                # A successful Capture followed by mute is also just mute.
                if promoted_owner and not started:self._request_owner_retirement("activation_failed",expected=a)
                self.mute(owner)
            with self._lock:
                if self._busy is busy:self._busy=None

    @staticmethod
    def _retire_locked(a):
        if a is None:return None
        a.veto.set()
        if a.retire_requested:return None
        a.retire_requested=True;return a

    def _veto(self,owner,*,closing=False):
        with self._lock:
            if owner is not self._owner:return None,False
            self._serial+=1
            if closing:self._closed=True
            if self._active is not None and self._active.preparing:
                self._startup_fault(self._active,"ownerActivationShutdown" if closing else "ownerActivationLocalMute")
            a=self._retire_locked(self._active)
        return a,True

    def mute(self,owner):
        a,ok=self._veto(owner)
        if not ok:return False
        if a is not None:self._yes(self._retire,a)
        return True

    def shutdown(self):
        a,ok=self._veto(self._owner,closing=True)
        self._request_owner_retirement("shutdown")
        if a is not None:self._yes(self._retire,a)
        return ok

    def shutdown_confirmed(self,timeout=3.):
        self.shutdown()
        with self._lock:a=self._active
        end=time.monotonic()+max(0.,timeout)
        while True:
            if self._owner_release_confirmed() and (a is None or self._yes(self._released,a)):return True
            if time.monotonic()>=end:return False
            time.sleep(.02)

    def revoke(self,owner):
        # Local generation veto first; durable write is a distinct outcome.
        with self._lock:
            if owner is not self._owner:return False
            self._durable_unknown=True
            a,ok=self._veto(owner)
        self._request_owner_retirement("revoked",retry=True)
        if a is not None:self._yes(self._retire,a)
        saved=self.store.revoke()
        with self._lock:self._durable_unknown=not saved
        return bool(ok and saved)

    def status(self):
        scope=self._scope()
        observed_fault="ownerActivationStatusMismatch"
        try:
            observation=self.store.observe();authorized=scope is not None and self.store.matches(observation,scope)
        except (ValueError,OSError,sqlite3.Error) as exc:
            observation=None;authorized=False
            code=getattr(exc,"sqlite_errorcode",None)
            observed_fault=("ownerActivationStatusBusy" if type(code) is int and code&0xff in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED)
                            else "ownerActivationStatusUnavailable")
        with self._lock:
            a=self._active
            owner=self._owner_authority
            # A display-only read is never permission. A C3 lock-contention
            # sample additionally cannot *retire* an unchanged scope: actual
            # owner/reader checks independently demand fresh positive reads.
            # A true mismatch or durable revoke retains immediate veto.
            c3_busy=(observed_fault=="ownerActivationStatusBusy" and scope is not None
                     and scope.c_trial==C_TRIAL_GOAL_CONTINUOUS and not self._closed and not self._durable_unknown)
            busy_owner=c3_busy and owner is not None and owner.scope==scope
            busy_active=c3_busy and a is not None and a.scope==scope and a.local_current()
            lost_owner=(owner is not None and not busy_owner
                        and (not authorized or owner.scope!=scope or observation.row.revision!=owner.revision))
            # Preserve the legacy first-start display-only BUSY behavior.
            pending_busy=(observed_fault=="ownerActivationStatusBusy" and owner is None
                          and a is not None and a.preparing and a.local_current()
                          and self._busy is not None and not self._closed and not self._durable_unknown
                          and scope is not None and a.scope==scope)
            retire=self._retire_locked(a) if a is not None and not pending_busy and not busy_active and (not authorized or a.scope!=scope or observation.row.revision!=a.revision) else None
            if pending_busy or retire is not None and a.preparing:self._startup_fault(a,observed_fault)
            status=dict(authorized=bool(authorized and not self._durable_unknown),
                        activationLive=bool(a is not None and a.local_current() and not self._closed),
                        generation=0 if a is None else a.generation,
                        persistenceUnknown=bool(self._durable_unknown or pending_busy or busy_owner or busy_active),
                        ownerReleaseUnknown=self._owner_release_unknown is not None)
        if lost_owner:self._request_owner_retirement("scope_changed")
        if retire is not None:self._yes(self._retire,retire)
        return status
