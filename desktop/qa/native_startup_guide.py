"""Native graphical P0 setup for the existing verified installed launcher.
No alternate Host, model, screen or microphone. Password never enters preview/argv.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
from desktop.assistant import quick_appearance
from desktop.assistant.native_c_trial import C_TRIAL_KEYBOARD_SCROLL,C_TRIAL_VOICE_KEYBOARD_SCROLL,C_TRIAL_VOICE_KEYBOARD_MULTIACTION,C_TRIAL_GOAL_CONTINUOUS,C_TRIALS,valid_c_trial,direct_input_matches
from desktop.native.input_method_env import DESKTOP_IM_ENV_KEYS
from desktop.native.vis_theme import interface_theme,interface_geometry,gtk_priority,gtk_common,round_native_surface

REPO=Path(__file__).resolve().parents[2]
KEY_ENV="KOUWEN_FIRST_DEEPSEEK_API_KEY"
WHOLE_X11_DESKTOP_ID=2147483647 # genuine reserved root target, never a physical monitor ID
WHOLE_X11_DESKTOP_LABEL="Whole X11 desktop"
PALETTES=(("black","熔金视界"),("white","冰蓝脉冲"),("silver","银蓝时痕"),("inferno","永恒炼狱"))

@dataclass(frozen=True)
class Display:
    id:int
    label:str
    width:int
    height:int
    scale:float
    signature:str

def display_choices(raw):
    rows=json.loads(raw)
    if type(rows) is not list or not 1<=len(rows)<=32:raise ValueError("display")
    out=[]
    for d in rows:
        if (type(d) is not dict or type(d.get("id")) is not int or d["id"]<0
            or type(d.get("width_pt")) is not int or type(d.get("height_pt")) is not int
            or not 1<=d["width_pt"]<=65535 or not 1<=d["height_pt"]<=65535
            or type(d.get("scale")) not in (int,float) or not .25<=d["scale"]<=8
            or type(d.get("label")) is not str or not 1<=len(d["label"])<=100
            or any(ord(c)<32 for c in d["label"])
            or type(d.get("target_signature")) is not str
            or not re.fullmatch("[0-9a-f]{64}",d["target_signature"])):
            raise ValueError("display")
        out.append(Display(d["id"],d["label"],d["width_pt"],d["height_pt"],d["scale"],d["target_signature"]))
    if len({v.id for v in out})!=len(out):raise ValueError("duplicate display")
    return out

def valid_key(v):
    return isinstance(v,str) and 8<=len(v)<=2048 and all(33<=ord(c)<=126 for c in v)

# Read-only official credential availability, not a model/ASR smoke test.
# The GUI calls this ONLY on the explicit “验证连接” click. http.client
# never follows redirects or obtains credentials from its environment.
_BALANCE_HOST="api.deepseek.com"
_BALANCE_PATH="/user/balance"
_KEY_HTTP={401:"unauthorized",402:"insufficient_balance",429:"rate_limited",503:"service_busy"}
_KEY_BAD=frozenset(("unauthorized","insufficient_balance","unavailable"))
_KEY_MESSAGES={
    "unchecked":"可选验证 · 仅查询官方 API 可用状态，不调用模型。",
    "checking":"正在验证官方连接…",
    "verified":"连接验证通过 · 官方账户可用。",
    "unauthorized":"密钥未获官方认证（401），请更换或重新验证。",
    "insufficient_balance":"官方账户余额不足（402），请处理后重新验证。",
    "unavailable":"官方账户当前不可用于 API 调用，请处理后重新验证。",
    "rate_limited":"官方请求受限（429），稍后重试。",
    "service_busy":"官方服务繁忙（503），稍后重试。",
    "network_error":"未能连接官方服务，请检查网络后重试。",
    "unconfirmed":"官方返回未获确认，请重试。",
}
def check_key_connection(key):
    """Return a fixed outcome only; never emit body, key, balance or exception."""
    import http.client
    import ssl
    if not valid_key(key):return "unconfirmed"
    conn=None
    try:
        conn=http.client.HTTPSConnection(_BALANCE_HOST,443,timeout=8,context=ssl.create_default_context())
        conn.request("GET",_BALANCE_PATH,headers={"Authorization":"Bearer "+key,"Accept":"application/json"})
        response=conn.getresponse()
        if response.status!=200:return _KEY_HTTP.get(response.status,"unconfirmed")
        raw=response.read(16385)
        if len(raw)>16384:return "unconfirmed"
        def unique(pairs):
            value=dict(pairs)
            if len(value)!=len(pairs):raise ValueError("duplicate field")
            return value
        row=json.loads(raw,object_pairs_hook=unique)
        if type(row) is not dict or type(row.get("is_available")) is not bool:return "unconfirmed"
        return "verified" if row["is_available"] else "unavailable"
    except (OSError,http.client.HTTPException):return "network_error"
    except (ValueError,TypeError,RecursionError):return "unconfirmed"
    finally:
        if conn is not None:
            try:conn.close()
            except (OSError,http.client.HTTPException):pass

class KeyConnectionReview:
    """In-memory only: identify the exact edited key, no raw key retention.
    One outstanding worker, no stale callback may change current admission.
    A transient error cannot remove a previous definitive bad-key outcome."""
    def __init__(self):
        import secrets
        self._salt=secrets.token_bytes(32);self._identity=None
        self._revision=0;self._serial=0;self._pending=None
        self._bad={};self.status="unchecked"
    def edit(self,key):
        import hmac
        identity=hmac.digest(self._salt,key.encode("ascii"),"sha256") if valid_key(key) else None
        if identity==self._identity:return
        self._identity=identity;self._revision+=1
        self.status=self._bad.get(identity,"unchecked")
    @property
    def busy(self):return self._pending is not None
    @property
    def checking(self):return self.busy and self._pending[0]==self._revision
    @property
    def blocked(self):return self._identity in self._bad
    def begin(self,key):
        self.edit(key)
        if not valid_key(key) or self.busy:return None
        self._serial+=1;self._pending=(self._revision,self._serial);self.status="checking"
        return self._pending
    def complete(self,ticket,outcome):
        if ticket is None or ticket!=self._pending:return False
        self._pending=None
        if ticket[0]!=self._revision:return False
        self.status=outcome if type(outcome) is str and outcome in _KEY_MESSAGES and outcome not in ("checking","unchecked") else "unconfirmed"
        if self.status in _KEY_BAD:self._bad[self._identity]=self.status
        elif self.status=="verified":self._bad.pop(self._identity,None)
        return True
    def message(self):
        result=_KEY_MESSAGES[self.status]
        if self.blocked and self.status not in _KEY_BAD and self.status!="checking":
            result+=" 此密钥此前已确认不可用。"
        return result

@dataclass(frozen=True)
class Installed:
    root:Path
    native_root:Path
    appimage:Path|None
    port:int=18765
    # One normal entry: typed and spoken turns are available together.
    # The explicit CLI-only fallback is for diagnosing the keyboard path.
    audio_transport:str="direct"
    c_trial:str|None=None
    def __post_init__(self):
        if (self.audio_transport not in ("direct","keyboard-only")
                or self.audio_transport=="keyboard-only" and self.appimage is None
                or not valid_c_trial(self.c_trial) or self.c_trial is not None and self.audio_transport!="direct"):
            raise ValueError("unknown native guide audio transport or missing paired diagnostic app")
    @property
    def python(self):return self.native_root/"venv/bin/python"
    @property
    def owner(self):return self.native_root/"native-target/release/freefall-linux"
    @property
    def profile(self):return self.root/"profile/assistant.sqlite3"
    @property
    def cosmetics(self):return self.profile.with_name("quick-appearance.json")
    @property
    def owner_sha(self):
        v=(self.native_root/"native-x11-verified.sha256").read_text().strip()
        if not re.fullmatch("[0-9a-f]{64}",v):raise ValueError("verified digest")
        return v
    @property
    def python_sha(self):
        with self.python.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
    def child_env(self,key=None):
        allowed=("PATH","SHELL","LANG","LANGUAGE","LC_ALL","LC_CTYPE","USER","LOGNAME",
                 "XDG_RUNTIME_DIR","XDG_CURRENT_DESKTOP","XDG_SESSION_TYPE","WAYLAND_DISPLAY",
                 "DISPLAY","XAUTHORITY","DBUS_SESSION_BUS_ADDRESS","GDK_BACKEND",*DESKTOP_IM_ENV_KEYS)
        env={k:os.environ[k] for k in allowed if k in os.environ}
        home=self.root/"cli-home"
        env.update(HOME=str(home),XDG_CONFIG_HOME=str(home/".config"),XDG_DATA_HOME=str(home/".local/share"),
                   XDG_CACHE_HOME=str(home/".cache"),XDG_STATE_HOME=str(home/".local/state"))
        if key is not None:
            if not valid_key(key):raise ValueError("key")
            env[KEY_ENV]=key
        return env
    def check(self):
        paths=(self.root,self.native_root,self.profile)
        if self.audio_transport=="keyboard-only":paths+=(self.appimage,)
        for p in paths:
            if not p.is_absolute() or p.resolve()!=p:raise ValueError("installed path")
        executables=(self.python,self.owner) if self.audio_transport=="direct" else (self.python,self.owner,self.appimage)
        if not all(os.access(p,os.X_OK) for p in executables):
            raise ValueError("executables")
        if not self.profile.is_file() or quick_appearance.read(self.cosmetics) is None:
            raise ValueError("private profile")
        if os.environ.get("XDG_SESSION_TYPE","").lower()!="x11" or os.environ.get("WAYLAND_DISPLAY"):
            raise ValueError("X11 P0 only")
        if not 1024<=self.port<=65535:raise ValueError("port")
    def metadata(self):
        cmd=[str(self.python),"-B","-m","desktop.qa.native_direct_entry",
             "--native-list-owner-displays","--native-owner-executable",str(self.owner),
             "--native-owner-executable-sha256",self.owner_sha]
        r=subprocess.run(cmd,cwd=REPO,env=self.child_env(),capture_output=True,timeout=15,check=True)
        choices=display_choices(r.stdout)
        # Only the new continuous desktop trial offers the measured root
        # canvas. Historical trials keep their physical-display selection.
        if self.c_trial!=C_TRIAL_GOAL_CONTINUOUS:
            choices=[d for d in choices if d.id!=WHOLE_X11_DESKTOP_ID]
        return choices
    def command(self,selected,*,consent,timings):
        if consent is not True or type(selected) is not Display:raise ValueError("explicit scope required")
        return [str(self.python),"-B","-m","desktop.qa.native_direct_entry",
                "--confirmed-native-continuous-preview",
                *(["--appimage",str(self.appimage),"--official-dsh-home",str(self.root/"official-home"),
                   "--existing-official-app-normally-exited"] if self.audio_transport=="keyboard-only" else []),
                "--assistant-profile",str(self.profile),
                "--native-brain-python",str(self.python),"--native-brain-python-sha256",self.python_sha,
                "--native-owner-executable",str(self.owner),"--native-owner-executable-sha256",self.owner_sha,
                "--native-engine-home",str(self.root/"engine-home"),"--native-brain-port",str(self.port),
                "--native-x11-preview","--native-display",str(selected.id),
                "--native-display-signature",selected.signature,
                *(["--native-view-only"] if self.c_trial is None else ["--native-c-trial",self.c_trial]),"--native-disable-d",
                "--native-direct-asr" if self.audio_transport=="direct" else "--native-keyboard-only",
                *(["--local-aggregate-timings"] if timings else [])]

def guide_scope(transport,display,*,c_trial=None):
    """The same recipient/range object as the actual native Host."""
    from desktop.assistant.persistent_interaction_consent import InteractionScope
    if type(display) is not Display or not valid_c_trial(c_trial) or c_trial is not None and transport!="direct":
        raise ValueError("exact native display and trial required")
    if transport=="direct":
        from desktop.assistant.direct_native_launcher import direct_voice_scope
        scope=direct_voice_scope("selected-display",display.signature,display.label,c_trial=c_trial)
    elif transport=="keyboard-only":
        from desktop.assistant.direct_native_launcher import direct_keyboard_scope
        scope=direct_keyboard_scope("selected-display",display.signature,display.label)
    else:raise ValueError("unknown native guide audio transport")
    if (type(scope) is not InteractionScope or scope.screen!="selected-display"
            or not direct_input_matches(c_trial,scope.screen,scope.input,scope.target_signature,scope.target_label)
            or scope.dsh_receiver is not None or scope.c_trial!=c_trial
            or scope.target_signature!=display.signature or scope.target_label!=display.label
            or (scope.audio_receiver is not None)!=(transport=="direct")):
        raise ValueError("native P0 scope changed")
    return scope

def guide_scope_text(scope):
    lines=["首脑接收端： "+scope.model_receiver.provider+"\n"+scope.model_receiver.endpoint,
           "仅发送主动提交的文字、必要上下文与获准的最新画面。"]
    if scope.audio_receiver is not None:
        lines.extend(("ASR 接收端： "+scope.audio_receiver.provider+"\n"+scope.audio_receiver.endpoint,
                      "麦克风启动时关闭；仅在你主动开麦后，上传完整的有效语段用于转写。静音不影响键盘。",
                      "X11：Command/Super + Shift + M 可切换麦克风；若快捷键被占用，仍可点击麦克风按钮。"))
    else:
        lines.append("仅键盘诊断：禁用麦克风与 ASR。请先正常退出已打开的 DSH。")
    whole=scope.c_trial==C_TRIAL_GOAL_CONTINUOUS and scope.target_label==WHOLE_X11_DESKTOP_LABEL
    lines.append("屏幕范围：整个桌面（所有已连接显示器）" if whole else "显示器："+str(scope.target_label))
    if scope.c_trial==C_TRIAL_GOAL_CONTINUOUS and scope.input=="selected-display":
        lines.extend(("开麦至关麦为同一语音控制会话；云端首脑决定暂停、继续、改口或替换旧目标。键盘使用同一意图逻辑，不需逐动作授权。",
                      "当前原生范围：指针移动、单双击、有限拖动与滚轮、系统原生短文本及回车，不需要程序焦点确认或应用辅助功能接口；由首脑根据当前画面和你的明确指令决定输入内容。独立透明屏幕绘制：圈选、线条、箭头、自由笔触、高亮边框、中文及 Unicode 数学公式文字、区域擦除、撤销与清空（圈选10秒、其他绘制最多60秒，不抢占鼠标、不修改应用）。有限键盘导航：Esc、Tab/Shift+Tab、方向键、Home/End、PageUp/PageDown、Super、Alt+Tab、Ctrl+L；每步等待实际输入释放与新画面。目标未完成继续观察规划，未知动作不盲目重发。",
                      f"运行资源：{scope.c3_max_actions} 动作 / {scope.c3_max_seconds//60} 分钟；资源用尽暂停保留目标，绝不是任务完成。",
                      "系统许可、Stop、撤权始终有效。旧C2及旧C3范围不继承；本原生候选不启用DSH，不允许后台输入、密码、未列出的快捷键或任意命令。"))
    elif scope.c_trial==C_TRIAL_VOICE_KEYBOARD_MULTIACTION and scope.input=="selected-display":
        lines.extend(("C2 可逆网页连续操作是新授权，旧C1不继承。键盘或完整语音终稿可发起新任务，每项最多四个原生动作：普通左键、单刻度滚轮、最多128字符/512 UTF-8字节的短文本和回车。",
                      "真实同屏非安全输入焦点、每步实际效果须核实。不能输入密码或系统命令、任意快捷键、后台输入、旧任务改口或 DSH；位置/焦点变化或未知结果不重试。停止、静音与撤权有效。完整能力仍需另行验收。"))
    elif scope.c_trial==C_TRIAL_VOICE_KEYBOARD_SCROLL and scope.input=="selected-display":
        lines.extend(("C1 键盘与语音单步联调为新授权，旧键盘专用授权不继承。主动发送的键盘文字或完整语音终稿均可发起新任务；模型只可在所选显示器上执行一次滚动，随后核验真实效果。",
                      "不允许点击、键入、连续操作、旧任务改口执行或委托 DSH。未知结果不重试。完整电脑操作需重新确认；系统权限、停止和撤销始终有效。请清理敏感画面；服务可能计费。"))
    elif scope.c_trial==C_TRIAL_KEYBOARD_SCROLL and scope.input=="selected-display":
        lines.extend(("C1 专用授权，完整电脑操作需重新确认。本轮仅允许键盘发起新任务；模型可在所选显示器上执行一次滚动，随后核验真实效果。不允许点击、键入、连续操作或语音操作电脑。",
                      "不允许委托 DSH。未知结果不重试。系统权限、停止和撤销始终有效。请清理敏感画面；服务可能计费。"))
    elif scope.input=="none":
        lines.append("本轮不允许电脑输入或委托 DSH。系统权限、停止和撤销始终有效。请清理敏感画面；服务可能计费。")
    else:raise ValueError("unknown guide input range")
    return "\n".join(lines)

class _NativeGuideReview:
    """One exact trusted native checkbox review; never created by argv/renderer.
    The prior durable revision and revocation markers are captured at review,
    then rechecked before committing. It confers no live owner or OS permission.
    """
    def __init__(self,installed,display,*,transport=None):
        from desktop.assistant.session import Assistant
        from desktop.assistant.persistent_interaction_consent import InteractionScopeStore
        if type(display) is not Display or not installed.profile.is_file():raise ValueError("exact native review")
        self.display=display
        self.transport=installed.audio_transport if transport is None else transport
        self.c_trial=getattr(installed,"c_trial",None)
        self.scope=guide_scope(self.transport,display,c_trial=self.c_trial)
        self.store=InteractionScopeStore(Assistant(installed.profile))
        self.observed=self.store.observe();self.used=False
        # An unchanged durable review is the original user's authority.
        # Do not fabricate a new checkbox gesture or rewrite its revision.
        self.saved=self.store.matches(self.observed,self.scope)
    def same_offer(self,display):
        return (display==self.display
                and guide_scope(self.transport,display,c_trial=self.c_trial)==self.scope
                and self.store.observe()==self.observed)
    def commit(self,display,*,confirmed):
        from desktop.assistant.persistent_interaction_consent import _NATIVE_REVIEW_MINT
        if (self.used or type(confirmed) is not bool or display!=self.display
                or not self.saved and not confirmed):return False
        self.used=True
        if not self.same_offer(display):return False
        if self.saved:
            return self.store.current(self.scope,self.observed.row.revision)
        # Only a fresh actual checkbox on the displayed current offer may
        # create/replace a durable review; native OS grants still independent.
        if confirmed is not True:return False
        return self.store._approve(_NATIVE_REVIEW_MINT,self.scope,self.observed) is not None


def _saved_guide_display(installed,displays):
    """Prefer the same actual reviewed display, never a prior numeric ID."""
    from desktop.assistant.session import Assistant
    from desktop.assistant.persistent_interaction_consent import InteractionScopeStore
    if not installed.profile.is_file():return None
    store=InteractionScopeStore(Assistant(installed.profile));observed=store.observe()
    matches=[d for d in displays if store.matches(observed,guide_scope(installed.audio_transport,d,c_trial=installed.c_trial))]
    return matches[0] if len(matches)==1 else None


class _KeyboardGuideReview(_NativeGuideReview):
    """Compatibility for the explicit, older keyboard diagnostic."""
    def __init__(self,installed,display):
        super().__init__(installed,display,transport="keyboard-only")

def ready(port,*,direct_only=False):
    if not direct_only:
        r=subprocess.run(["pgrep","-x","deepseek-harnes"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=3)
        if r.returncode!=1:raise RuntimeError("请先正常退出已打开的 DeepSeek Harness，再点击启动。")
    try:
        with socket.socket() as s:s.bind(("127.0.0.1",port))
    except OSError as e:raise RuntimeError("已有联调运行或本地端口不可用，请先退出旧叩问。") from e

def user_exit_record(line):
    if len(line)>128:return False
    try:v=json.loads(line)
    except (ValueError,UnicodeError):return False
    return (type(v) is dict and type(v.get("kouwenLocalLifecycle")) is int
            and v=={"kouwenLocalLifecycle":1,"event":"user_exit"})

def reopen_after_child_exit(code,user_exit):
    # A genuine launch error may reopen setup, but an explicitly closed
    # pet must not reopen it merely because cleanup returned nonzero.
    return code!=0 and user_exit is not True

def metrics_record(line):
    if len(line)>65536:return None
    try:v=json.loads(line)
    except (ValueError,UnicodeError):return None
    if type(v) is not dict:return None
    tags={"kouwenLocalTiming":{"first","voiceLatestActivation","startup","briefing","micControls","voiceActivations"},
          "kouwenLocalResources":{"roots"},"kouwenLocalNativeTiming":{"owner"}}
    tag=[k for k in tags if v.get(k)==1]
    if len(tag)!=1:return None
    tag=tag[0]
    def clean(x,depth=0):
        import math
        if depth>12:return None
        if x is None or type(x) in (int,bool):return x
        if type(x) is float:return x if math.isfinite(x) else None
        if type(x) is str:return x if x in ("host.monotonic","local-host-observation","owner.monotonic",
                      "stableObserved","churnObserved","unknown","native.monotonic") else None
        if type(x) is list and len(x)<=128:return [clean(a,depth+1) for a in x]
        if type(x) is dict and len(x)<=150:
            return {k:clean(a,depth+1) for k,a in x.items() if re.fullmatch(r"[A-Za-z][A-Za-z0-9_.]{0,63}",k)}
        return None
    return {tag:1,**{k:clean(v[k]) for k in tags[tag] if k in v}}

def save_metrics(profile,records,code):
    if quick_appearance.read(profile.with_name("quick-appearance.json")) is None:return
    fd,_=tempfile.mkstemp(prefix="p0-guide-timing-",suffix=".json",dir=profile.parent)
    with os.fdopen(fd,"w",encoding="utf-8") as f:
        json.dump({"schema":1,"exit":code,"records":records},f,allow_nan=False,separators=(",",":"))

def preview_html():
    source=(REPO/"desktop/pet/web/horizon.js").read_text()
    model,marker,_=source.partition("// Only the existing receipt-based visual projection drives actual status.")
    if not marker or "</script" in model.lower():raise ValueError("canonical visual")
    return """<!doctype html><meta charset="UTF-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline';">
<style>*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 50% 46%,var(--surface,#f5f1ed) 0,var(--window,#fcfbf9) 83%);color:var(--ink,#282421);font:14px "Noto Sans CJK SC",system-ui,sans-serif;min-height:100vh;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:12px;position:relative;overflow:hidden}body[data-panel=light]{color:var(--ink,#282421)}
.field{position:relative;display:grid;place-items:center;width:100%;max-width:340px;min-height:170px;isolation:isolate}.field::before{content:'';position:absolute;z-index:-1;width:77%;height:66%;border:1px solid var(--line,#e5dfd8);border-radius:50%;transform:rotate(-16deg);opacity:.65}.field::after{content:'';position:absolute;z-index:-1;height:1px;width:90%;background:linear-gradient(90deg,transparent,var(--line,#e5dfd8),transparent);transform:rotate(-16deg)}canvas{width:var(--orb-width,248px);max-width:100%;height:auto;margin:0;position:relative}.stage-index{font-family:"DejaVu Sans Mono",monospace;position:absolute;top:17px;left:18px;right:18px;font-size:10px;letter-spacing:.13em;opacity:.62;display:flex;align-items:center;gap:7px}.stage-index::before{content:'';display:block;width:5px;height:5px;border-radius:50%;background:var(--accent,#865736)}.stage-footer{font-family:"DejaVu Sans Mono","Noto Sans CJK SC",monospace;position:absolute;bottom:17px;left:18px;right:18px;border-top:1px solid var(--line,#e5dfd8);padding-top:8px;font-size:10px;letter-spacing:.1em;opacity:.62}body[data-detail=on] .stage-footer{display:none}.sample{background:#22252d;color:#f4f3f7;border:1px solid #55555e;box-shadow:0 6px 20px #0002;padding:10px 14px;border-radius:15px;max-width:92%;font-size:13px}body[data-detail=off] .sample,body[data-detail=off] #name{display:none}body[data-panel=light] .sample{background:#f8f7f5;color:#29262b;border-color:#ded7d0}.input{width:85%;display:flex;justify-content:space-between}.send{color:var(--accent,#865736)}.sub{font-family:"Noto Serif CJK SC",serif;font-size:19px;font-weight:700;opacity:1}</style>
<body data-panel="light"><div class="stage-index">THE EVENT HORIZON</div><div class="field"><canvas id="orb" width="200" height="160"></canvas></div><div class="stage-footer">虚空  /  视界</div><div id="name" class="sub">熔金视界</div><div class="sample">你好，我是虚空叩问。</div><div class="sample input"><span>想让我帮你做什么？</span><span class="send">↑</span></div><script>"""+model+"""</script><script>
const {Rig,render}=KWLight,rig=new Rig('idle'),canvas=document.getElementById('orb'),ctx=canvas.getContext('2d',{alpha:true}),frame=ctx.createImageData(200,160);
let mode='black',rate=1,last=0,active=true;const names={black:'熔金视界',white:'冰蓝脉冲',silver:'银蓝时痕',inferno:'永恒炼狱'};
window.previewChoice=(palette,panel,size,speed,surface,ink,accent,base,line)=>{mode=Object.hasOwn(names,palette)?palette:'black';document.body.dataset.panel=panel==='dark'?'dark':'light';document.getElementById('name').textContent=names[mode];document.body.style.setProperty('--orb-width',(248*size/100)+'px');document.body.style.setProperty('--surface',surface);document.body.style.setProperty('--ink',ink);document.body.style.setProperty('--accent',accent);document.body.style.setProperty('--window',base);document.body.style.setProperty('--line',line);rate=speed/100};
window.previewActive=v=>{active=v;last=0};window.previewDetail=v=>{document.body.dataset.detail=v?"on":"off"};
function tick(){if(!active||document.hidden)return;const now=performance.now(),dt=last?Math.min(.2,(now-last)/1000):.08;last=now;render(200,160,rig.step(dt*rate),frame.data,mode);ctx.putImageData(frame,0,0)}
setInterval(tick,85);tick();</script></body>"""

STEPS=("认识叩问","个性化","环境检测","安装与版本","连接认知","系统授权")
STEP_LABELS=("欢迎","外观","环境","安装","API","授权")
from desktop.qa.native_official_companion_text import APPIMAGE_VERSION as PINNED_DSH_VERSION
OFFICIAL_FEED="https://download.deepseek.com/dsh-desk/feeds/linux-x64/stable-linux.yml"

def step_allowed(step, *, environment_ok=False, install_confirmed=False, key="", permission=False,
                 key_blocked=False,key_checking=False):
    if step in (0,1):return True
    if step==2:return environment_ok is True
    if step==3:return environment_ok is True and install_confirmed is True
    key_ok=valid_key(key) and not key_blocked and not key_checking
    if step==4:return key_ok
    if step==5:return (environment_ok is True and key_ok and permission is True)
    return False

def navigation_gates(step, *, environment_ok=False, detected=False, detecting=False,
                     checking_update=False, running=False, design_preview=False,
                     install_confirmed=False,key="",permission=False,key_blocked=False,key_checking=False):
    """Shared button sensitivity and event dispatch. The environment page
    cannot be skipped, including in visual-only review. Offline exit is
    separate and cannot interrupt an in-progress check."""
    busy=bool(running or detecting or checking_update)
    if step==2:
        forward=not busy and detected is True and environment_ok is True
        skip=False
    else:
        forward=not busy and (design_preview or step_allowed(step,environment_ok=environment_ok,
                     install_confirmed=install_confirmed,key=key,permission=permission,
                     key_blocked=key_blocked,key_checking=key_checking))
        # Optional verification can be skipped, but a confirmed bad key
        # cannot advance via the secondary API-step Skip control.
        skip=not busy and (step!=4 or design_preview or not (key_blocked or key_checking))
    return {"next":bool(forward),"back":step>0 and not busy,"skip":bool(skip),
            "skip_all":not busy and (step!=2 or detected is True)}

class RadioTiles:
    """Native exclusive selection; no hidden dropdown or duplicate state."""
    def __init__(self,Gtk,items,selected,*,swatches,columns=2):
        self.widget=Gtk.Grid(column_spacing=8,row_spacing=8,column_homogeneous=True)
        self.widget.set_hexpand(True);self.buttons={};self.indicators={};self.callbacks=[]
        first=None
        for n,(key,title) in enumerate(items):
            button=Gtk.RadioButton.new_from_widget(first) if first is not None else Gtk.RadioButton.new(None)
            if first is None:first=button
            button.set_mode(False);button.set_hexpand(True);button.get_style_context().add_class("choice-tile")
            button.get_style_context().add_class("palette-choice" if len(items)==4 else "tone-choice")
            button.get_accessible().set_name(title)
            content=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=8)
            dot=Gtk.Label(label=" ");dot.get_style_context().add_class("choice-swatch")
            dot.get_style_context().add_class(swatches[key]);content.pack_start(dot,False,False,0)
            text=Gtk.Label(label=title);text.set_xalign(0);text.get_style_context().add_class("palette-name" if len(items)==4 else "tone-name");content.pack_start(text,True,True,0)
            check=Gtk.Label(label="✓");check.get_style_context().add_class("choice-check")
            content.pack_end(check,False,False,0);button.add(content)
            self.buttons[key]=button;self.indicators[key]=check
            self.widget.attach(button,n%columns,n//columns,1,1)
        if selected not in self.buttons:raise ValueError("invalid appearance option")
        self.buttons[selected].set_active(True)
        for button in self.buttons.values():button.connect("toggled",self._toggled)
        self._refresh()
    def _refresh(self):
        for key,b in self.buttons.items():
            ctx=b.get_style_context();active=b.get_active()
            if active:ctx.add_class("choice-selected")
            else:ctx.remove_class("choice-selected")
            self.indicators[key].set_opacity(1 if active else 0)
    def _toggled(self,button):
        self._refresh()
        if button.get_active():
            for callback in tuple(self.callbacks):callback(self)
    def get_active_id(self):
        return next(k for k,b in self.buttons.items() if b.get_active())
    def set_active_id(self,key):
        if key not in self.buttons:raise ValueError("invalid appearance option")
        self.buttons[key].set_active(True)
    def connect(self,name,callback):
        if name!="changed":raise ValueError("unsupported choice signal")
        self.callbacks.append(callback)

def parse_update_feed(raw):
    if isinstance(raw,bytes):raw=raw.decode("utf-8")
    if not isinstance(raw,str) or len(raw)>32768:raise ValueError("feed")
    versions=re.findall(r"(?m)^version:\s*[\x27\x22]?([0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9.-]+)?)[\x27\x22]?\s*$",raw)
    stages=re.findall(r"(?m)^stagingPercentage:\s*(\d+)\s*$",raw)
    if len(versions)!=1 or len(stages)>1:raise ValueError("feed")
    percent=int(stages[0]) if stages else 100
    if not 0<=percent<=100:raise ValueError("feed")
    return versions[0],percent

def check_official_update():
    # Public manifest only, on a deliberate user click. No model credentials,
    # profile data, remote install, dynamic code or third-party redirects.
    import urllib.request
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    opener=urllib.request.build_opener(NoRedirect())
    with opener.open(urllib.request.Request(OFFICIAL_FEED,headers={"Accept":"application/yaml,text/plain"}),timeout=9) as r:
        raw=r.read(32769)
    return parse_update_feed(raw)

def detect_environment(installed):
    import platform
    from desktop.qa.native_official_companion_text import _image
    try:system=platform.freedesktop_os_release().get("PRETTY_NAME",platform.system())
    except OSError:system=platform.system()
    rows=[("系统",system+" · "+platform.machine()+" · "+os.environ.get("XDG_SESSION_TYPE","未知").upper(),True)]
    try:installed.check();runtime_ok=True
    except (OSError,ValueError,RuntimeError):runtime_ok=False
    rows.append(("叩问原生运行环境","Python、已构建原生引擎、私有档案就绪" if runtime_ok else "运行环境或档案需补齐",runtime_ok))
    try:image_ok=installed.appimage is not None and bool(_image(installed.appimage))
    except (OSError,ValueError,RuntimeError):image_ok=False
    direct_only=installed.audio_transport=="direct"
    rows.append(("官方 DSH",PINNED_DSH_VERSION+" · 已校验官包" if image_ok else
                 "官包待验证 · 不影响本轮问答" if direct_only else "官包未通过当前兼容版本校验",
                 True if image_ok else None if direct_only else False))
    displays=[]
    if runtime_ok:
        try:displays=installed.metadata()
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):pass
    rows.append(("显示器"," / ".join(f"{d.label} {d.width}×{d.height}" for d in displays) if displays else "尚未取得可信显示器元数据",bool(displays)))
    mic="未确认 · 后续真人开麦验证"
    try:
        r=subprocess.run(["arecord","-l"],capture_output=True,text=True,timeout=4,check=False)
        if r.returncode==0 and re.search(r"(?m)^card \d+",r.stdout):mic="检测到录音设备 · 未打开麦克风"
    except (OSError,subprocess.SubprocessError):pass
    rows.append(("麦克风",mic,None))
    return rows,displays,runtime_ok and (direct_only or image_ok) and bool(displays)

# Shared UI material is sourced from docs/echo/tokens.json by vis_theme.
def vis_brand_asset(panel):
    """Monochrome K marks are the exact approved visual handbook assets."""
    return REPO/"docs/echo"/("ice.svg" if panel=="dark" else "ink.svg")

def vis_geometry():
    tokens=json.loads((REPO/"docs/echo/tokens.json").read_text())
    if tokens.get("spacingUnit")!=4 or tokens.get("radius")!=[8,14,24]:
        raise ValueError("VIS geometry")
    return tokens["spacingUnit"],tuple(tokens["radius"])

def wizard_theme(orb,panel):
    t=interface_theme(orb,panel)
    return (t["window"],t["stage"],t["ink"],t["muted"],t["border"],t["accent"],t["primary"],t["primaryInk"])

def wizard_css(orb,panel):
    t=interface_theme(orb,panel);g=interface_geometry();r=g["radius"];f=g["font"]
    # Strongly scoped override, at higher priority than user GTK cosmetics.
    # Apply actual background-color and reset background-image for every
    # state; transparent WebKit optics are only inside the stage, not UI.
    return (gtk_common(orb,panel,"#setup")+f"""
window#setup.background.csd,#kw-wizard-content,#setup viewport,#setup stack{{background-color:{t['window']};background-image:none;color:{t['ink']};opacity:1;}}
#kw-wizard-content{{border-radius:0 0 {r['window']}px {r['window']}px;}}
#kw-wizard-header,#kw-wizard-header:backdrop{{background-image:none;background-color:{t['window']};color:{t['ink']};border:0;border-bottom:1px solid {t['border']};border-radius:{r['window']}px {r['window']}px 0 0;box-shadow:none;text-shadow:none;transition:none;padding:0 12px;opacity:1;}}
#kw-wizard-header label,#kw-wizard-header:backdrop label{{color:{t['ink']};text-shadow:none;opacity:1;}}
#kw-wizard-header .brandword{{font-size:21px;font-weight:500}}
#kw-wizard-header .brandcn{{font-size:12px;color:{t['muted']};font-weight:normal}}
#kw-wizard-header button,#kw-wizard-header button:not(.titlebutton),#kw-wizard-header button.titlebutton{{background-image:none;background-color:{t['window']};border:1px solid transparent;border-radius:{r['control']}px;box-shadow:none;text-shadow:none;color:{t['ink']};opacity:1;}}
#kw-wizard-header button:hover,#kw-wizard-header button.titlebutton:hover{{background-image:none;background-color:{t['hover']};color:{t['ink']};border-color:{t['border']};}}
#kw-wizard-header button.titlebutton.close:hover{{color:{t['danger']};background-color:{t['dangerFill']};}}
#kw-wizard-header button:disabled,#kw-wizard-header button:disabled label{{background-image:none;background-color:{t['disabledFill']};color:{t['disabledInk']};opacity:1;}}
#setup .secondary{{color:{t['muted']};font-size:{f['secondary']}px}}
#setup .heading{{font-size:22px;font-weight:bold}}
#setup .title{{font-family:"{f['displayFamily']}",serif;font-size:{f['title']}px;font-weight:{f['displayWeight']}}} #setup .hero-title{{font-family:"{f['displayFamily']}",serif;font-size:{f['hero']}px;font-weight:{f['displayWeight']}}}
#setup .section-title{{color:{t['accent']};font-weight:500;font-size:{f['secondary']}px}}
#setup .mono{{font-family:"{f['monoFamily']}",monospace;font-size:12px;}}
#setup .card{{background-image:none;background-color:{t['surface']};border:1px solid {t['border']};border-radius:{r['card']}px;padding:12px;}}
#setup .art-stage{{background-image:none;background-color:{t['stage']};border:1px solid {t['border']};border-radius:{r['window']}px;padding:1px;}}
#setup .list-row{{border-bottom:1px solid {t['border']};padding:5px 2px;}}
#setup .step{{color:{t['muted']};font-size:12px;padding:7px 4px;border-bottom:2px solid {t['border']};}}
#setup .step-active,#setup .step-done{{color:{t['accent']};border-bottom:2px solid {t['accent']};}}
#setup .step-active{{font-weight:bold;}}
#setup .done{{color:{t['success']};}} #setup .error{{color:{t['danger']};}}
#setup button,#setup button:not(.titlebutton){{padding:9px 12px;}}
#setup button.suggested-action{{padding:11px 20px;font-weight:500;border-radius:{r['action']}px;}}
#setup button.suggested-action.nav-action:not(:disabled){{background-image:none;background-color:{t['selected']};color:{t['accent']};border:1px solid {t['accent']};box-shadow:none;}}
#setup button.suggested-action.nav-action:not(:disabled) label{{color:{t['accent']};font-weight:500;}}
#setup button.suggested-action.nav-action:not(:disabled):hover{{background-color:{t['hover']};}}
#setup button.quiet{{background-image:none;background-color:{t['window']};border-color:transparent;}}
#setup button.quiet:hover{{background-image:none;background-color:{t['hover']};border-color:{t['border']};}}
#setup button.quiet:disabled{{background-color:{t['disabledFill']};color:{t['disabledInk']};}}
#setup button.choice-tile{{min-height:32px;padding:8px 10px;border-radius:{r['control']}px;border:1px solid {t['border']};background-image:none;background-color:{t['control']};color:{t['ink']};box-shadow:none;}}
#setup button.choice-tile:hover{{background-color:{t['hover']};border-color:{t['accent']};}}
#setup button.choice-selected,#setup button.choice-selected:checked{{background-image:none;background-color:{t['selected']};border:1px solid {t['accent']};color:{t['ink']};box-shadow:none;}}
#setup button.choice-tile label,#setup button.choice-selected label{{color:{t['ink']};font-weight:400;}}
#setup button.palette-choice{{border-radius:{r['card']}px;}}
#setup button.palette-choice .palette-name{{font-family:"{f['displayFamily']}",serif;font-size:16px;font-weight:{f['displayWeight']};}}
#setup button.tone-choice{{border-radius:{r['action']}px;}}
#setup .choice-check,#setup button .choice-check{{color:{t['accent']};font-weight:bold;}}
#setup .choice-swatch{{min-width:11px;min-height:11px;border-radius:8px;border:1px solid {t['border']};padding:1px;}}
#setup .swatch-black{{background-color:{interface_theme("black",panel)["accent"]};}} #setup .swatch-white{{background-color:{interface_theme("white",panel)["accent"]};}}
#setup .swatch-silver{{background-color:{interface_theme("silver",panel)["accent"]};}} #setup .swatch-inferno{{background-color:{interface_theme("inferno",panel)["accent"]};}}
#setup .tone-light{{background-color:#f8f7f5;border-color:#928e87;border-radius:4px;}}
#setup .tone-dark{{background-color:#22252d;border-color:#777b87;border-radius:4px;}}
#setup separator{{background-color:{t['border']};}}
#setup link,#setup .link{{color:{t['accent']};}}
""").encode("utf-8")

def run_gui(installed, *, initial_step=0, design_preview=False):
    import gi
    for n,v in (("Gtk","3.0"),("Gdk","3.0"),("GdkPixbuf","2.0"),("WebKit2","4.1")):gi.require_version(n,v)
    from gi.repository import Gtk,Gdk,GdkPixbuf,GLib,WebKit2 as Web
    result=Gtk.init_check(None)
    if not (result[0] if isinstance(result,tuple) else result):raise RuntimeError("GTK")
    current=quick_appearance.read(installed.cosmetics) or dict(quick_appearance.DEFAULT)
    Secret=schema=None
    try:
        gi.require_version("Secret","1")
        from gi.repository import Secret
        schema=Secret.Schema.new("org.kouwen.FirstBrain",Secret.SchemaFlags.NONE,
                                 {"profile":Secret.SchemaAttributeType.STRING})
    except (ImportError,ValueError,AttributeError):pass
    attrs={"profile":hashlib.sha256(str(installed.profile).encode()).hexdigest()}
    win=Gtk.Window(title="虚空叩问 · 向导预览" if design_preview else "虚空叩问 · 启动向导")
    win.set_default_size(860,580);win.set_position(Gtk.WindowPosition.CENTER);win.set_name("setup");win.set_opacity(1.0)
    round_native_surface(win,"window")
    css=Gtk.CssProvider();css.load_from_data(wizard_css(current["orb"],"light"))
    theme_current=[(current["orb"],"light")]
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,gtk_priority(Gtk))
    def label(s,cls=None,wrap=False):
        w=Gtk.Label(label=s);w.set_xalign(0);w.set_line_wrap(wrap)
        if wrap:w.set_max_width_chars(45)
        if cls:w.get_style_context().add_class(cls)
        return w
    def box(orientation=Gtk.Orientation.VERTICAL,spacing=10):
        return Gtk.Box(orientation=orientation,spacing=spacing)
    def add(p,c,expand=False):p.pack_start(c,expand,expand,0)
    def combo(items,selected=None):
        w=Gtk.ComboBoxText()
        for k,t in items:w.append(k,t)
        if selected is not None:w.set_active_id(selected)
        return w
    def text(p,title,desc):
        add(p,label(title,"section-title"));add(p,label(desc,"secondary",True))
    # VIS wordmark, system window controls, and no duplicate masthead.
    header=Gtk.HeaderBar();header.set_name("kw-wizard-header");header.set_show_close_button(True)
    header.set_has_subtitle(False);header.set_custom_title(Gtk.Label(label=""))
    brand=box(Gtk.Orientation.HORIZONTAL,8)
    logo=Gtk.Image();logo.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(vis_brand_asset("light")),28,28,True));add(brand,logo)
    add(brand,label("KouWen.","brandword"));add(brand,label("虚空叩问","brandcn"))
    header.pack_start(brand)
    skipall=Gtk.Button(label="跳过向导");skipall.get_style_context().add_class("quiet");header.pack_end(skipall)
    win.set_titlebar(header)
    outer=box(spacing=16);outer.set_name("kw-wizard-content");outer.set_border_width(24);win.add(outer)
    progress=box(Gtk.Orientation.HORIZONTAL,5);add(outer,progress)
    step_labels=[]
    for i,name in enumerate(STEP_LABELS):
        w=label(name,"step");add(progress,w,True);step_labels.append(w)
    body=box(Gtk.Orientation.HORIZONTAL,24);add(outer,body,True)
    left=box(spacing=4);left.set_size_request(300,-1);left.get_style_context().add_class("art-stage");add(body,left)
    preview=Web.WebView.new_with_context(Web.WebContext.new_ephemeral())
    preview.set_size_request(288,320);preview.get_settings().set_enable_developer_extras(False)
    preview.load_html(preview_html(),None);add(left,preview,True)
    scroll=Gtk.ScrolledWindow();scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC);scroll.set_shadow_type(Gtk.ShadowType.NONE);add(body,scroll,True)
    stack=Gtk.Stack();stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE);stack.set_transition_duration(120);scroll.add(stack)
    pages=[]
    for i,name in enumerate(STEPS):
        page=box(spacing=15);page.set_border_width(10);stack.add_named(page,str(i));pages.append(page)
    welcome,look,envpage,installpage,api,permission=pages
    welcome.set_valign(Gtk.Align.CENTER)
    add(welcome,label("独立桌面智能体","section-title"))
    add(welcome,label("对话，\n向桌面延伸。","hero-title"))
    add(welcome,label("听懂你，看懂所指，接过工作。","secondary",True))
    add(welcome,Gtk.Separator())
    add(welcome,label("一个身份 · 一个桌面 · 一段连续对话","secondary",True))
    add(welcome,label("授权始终由你掌控。","secondary",True))
    add(envpage,label("检查环境","title"))
    add(envpage,label("只检查设备和软件，不采集内容。","secondary",True))
    checkrows=box(spacing=1);add(envpage,checkrows)
    detecting_row=box(Gtk.Orientation.HORIZONTAL,8);add(envpage,detecting_row)
    check_spinner=Gtk.Spinner();check_spinner.set_no_show_all(True);add(detecting_row,check_spinner)
    checkstate=label("正在准备…","secondary",True);add(detecting_row,checkstate,True)
    retry=Gtk.Button(label="重新检测");add(envpage,retry)
    add(installpage,label("安装与版本","title"))
    add(installpage,label("使用已有安装，保留资料。","secondary",True))
    install_card=box(spacing=6);install_card.get_style_context().add_class("card");add(installpage,install_card)
    add(install_card,label("安装位置","section-title"))
    pathlabel=label(str(installed.root),"secondary",False)
    from gi.repository import Pango
    pathlabel.set_ellipsize(Pango.EllipsizeMode.MIDDLE);pathlabel.set_max_width_chars(36)
    pathlabel.set_tooltip_text(str(installed.root));add(install_card,pathlabel)
    versionline=label("官方 DSH · 等待环境检测","section-title",True);add(install_card,versionline)
    updateinfo=label("可以检查官方更新。未适配版本不自动替换。","secondary",True);add(installpage,updateinfo)
    update_row=box(Gtk.Orientation.HORIZONTAL,8);add(installpage,update_row)
    updatebutton=Gtk.Button(label="检查官方 DSH 更新");add(update_row,updatebutton)
    update_spinner=Gtk.Spinner();update_spinner.set_no_show_all(True);add(update_row,update_spinner)
    installconfirm=Gtk.CheckButton(label="使用当前已验证安装");add(installpage,installconfirm)
    add(look,label("选择你的视界","title"))
    add(look,label("选一个喜欢的配色，界面会随之改变。","secondary",True))
    orb=RadioTiles(Gtk,PALETTES,current["orb"],swatches={k:"swatch-"+k for k,_ in PALETTES})
    panel=RadioTiles(Gtk,(("light","浅色"),("dark","深色")),current["panel"],swatches={"light":"tone-light","dark":"tone-dark"})
    add(look,label("主体配色","section-title"));add(look,orb.widget)
    add(look,label("阅读界面","section-title"));add(look,panel.widget)
    grid=Gtk.Grid(column_spacing=10,row_spacing=8);grid.set_hexpand(True)
    size=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,65,135,5);size.set_value(current["size"] or 100);size.set_digits(0);size.set_hexpand(True)
    rate=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,50,150,5);rate.set_value(current["rate"] or 100);rate.set_digits(0);rate.set_hexpand(True)
    auto_size=Gtk.CheckButton(label="跟随 DSH");auto_size.set_active(current["size"] is None)
    auto_rate=Gtk.CheckButton(label="跟随 DSH");auto_rate.set_active(current["rate"] is None)
    grid.attach(label("主体大小 %"),0,0,1,1);grid.attach(size,1,0,1,1);grid.attach(auto_size,2,0,1,1)
    grid.attach(label("动画速度 %"),0,1,1,1);grid.attach(rate,1,1,1,1);grid.attach(auto_rate,2,1,1,1);add(look,grid)
    add(api,label("连接认知","title"))
    text(api,"DeepSeek API Key","叩问直接连接官方 DeepSeek，认知和语音使用此密钥。DSH 自己的模型配置独立保留，仅用于专业任务。" if installed.audio_transport=="direct" else "叩问直接连接官方 DeepSeek。本次仅键盘诊断。")
    entry=Gtk.Entry();entry.set_placeholder_text("请输入 DeepSeek API Key");entry.set_visibility(False);entry.set_input_purpose(Gtk.InputPurpose.PASSWORD);add(api,entry)
    row=box(Gtk.Orientation.HORIZONTAL,6);add(api,row)
    remember=Gtk.CheckButton(label="记住密钥");remember.set_sensitive(schema is not None);add(row,remember)
    load=Gtk.Button(label="使用已存密钥");load.set_sensitive(schema is not None);add(row,load)
    forget=Gtk.Button(label="清除");forget.set_sensitive(schema is not None);add(row,forget)
    review_row=box(Gtk.Orientation.HORIZONTAL,8);add(api,review_row)
    verifybutton=Gtk.Button(label="验证连接");add(review_row,verifybutton)
    review_info=label(_KEY_MESSAGES["unchecked"],"secondary",True);add(review_row,review_info,True)
    add(api,label("密钥默认仅本次使用，不保存明文。模型调用可能计费。","secondary",True))
    platform_link=Gtk.LinkButton.new_with_label("https://platform.deepseek.com/","获取 API Key");add(api,platform_link)
    add(permission,label("准备启动","title"))
    text(permission,"选择显示器","键盘与语音并行可用，不需要切换模式。" if installed.audio_transport=="direct" else "键盘诊断入口。")
    selected=combo([]);add(permission,selected)
    trial_title=("持续目标 · 声音与键盘统一入口" if installed.c_trial==C_TRIAL_GOAL_CONTINUOUS
                 else "本轮 · 问答与声键连续网页操作联调" if installed.c_trial==C_TRIAL_VOICE_KEYBOARD_MULTIACTION
                 else "本轮 · 问答与键盘、语音单步滚动联调" if installed.c_trial==C_TRIAL_VOICE_KEYBOARD_SCROLL
                 else "本轮 · 问答与键盘单步滚动联调" if installed.c_trial==C_TRIAL_KEYBOARD_SCROLL else "本轮 · 问答")
    add(permission,label(trial_title,"section-title"))
    scope_lines=label("先完成环境检测并选择显示器。","secondary",True)
    scope_lines.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR);add(permission,scope_lines)
    consent=Gtk.CheckButton(label="同意上述接收方、用途及屏幕范围，直至我撤销");add(permission,consent)
    saved_scope_info=label("已授权此范围 · 可直接启动；开麦仍由你决定。" if installed.audio_transport=="direct"
                           else "已授权此范围 · 可直接启动（仅键盘）。","done",True)
    saved_scope_info.set_no_show_all(True);add(permission,saved_scope_info)
    review_retry=Gtk.Button(label="重试状态核对");review_retry.set_no_show_all(True);add(permission,review_retry)
    timings=Gtk.CheckButton(label="记录匿名耗时（不含内容）");timings.set_active(True);add(permission,timings)
    foot=box(Gtk.Orientation.HORIZONTAL,9);add(outer,foot)
    status=label("01 / 06","secondary",True);status.get_style_context().add_class("mono");add(foot,status,True)
    back=Gtk.Button(label="上一步");back.get_style_context().add_class("quiet");add(foot,back)
    skipstep=Gtk.Button(label="跳过");skipstep.get_style_context().add_class("quiet");add(foot,skipstep)
    nextbtn=Gtk.Button(label="开始 →");nextbtn.get_style_context().add_class("suggested-action");add(foot,nextbtn)
    state={"step":0,"running":False,"detecting":False,"checking_update":False,"detected":False,"ok":False,"displays":[],"offline":False,"look_confirmed":False,"closed":False,"theme_active":False,"native_review":None}
    key_review=KeyConnectionReview()
    def selected_display():
        return next(d for d in state["displays"] if str(d.id)==selected.get_active_id())
    def permission_ready():
        review=state["native_review"]
        # This controls a visible button only. Launch always rechecks the
        # original scope, row, local revoke markers and display signature.
        return bool(review is not None and not review.used
                    and str(review.display.id)==selected.get_active_id()
                    and (review.saved or consent.get_active()))
    def show_saved_scope(saved):
        # Existing consent is a status, never a checked new consent box.
        consent.set_no_show_all(saved);consent.set_sensitive(not saved and not design_preview)
        review_retry.hide()
        if saved:
            consent.hide();saved_scope_info.show()
        else:
            saved_scope_info.hide()
            consent.show()
    def say(s,error=False):
        status.set_text(s);ctx=status.get_style_context()
        if error:ctx.add_class("error")
        else:ctx.remove_class("error")
    def gates():
        key=entry.get_text().strip();key_review.edit(key)
        return navigation_gates(state["step"],environment_ok=state["ok"],detected=state["detected"],
            detecting=state["detecting"],checking_update=state["checking_update"],running=state["running"],
            design_preview=design_preview,install_confirmed=installconfirm.get_active(),
            key=key,permission=permission_ready(),key_blocked=key_review.blocked,key_checking=key_review.checking)
    def paint_key_review():
        verifybutton.set_sensitive(not design_preview and state["step"]==4 and not state["running"]
                                   and not key_review.busy and valid_key(entry.get_text().strip()))
        verifybutton.set_label("验证中…" if key_review.busy else "验证连接")
        review_info.set_text(key_review.message())
        ctx=review_info.get_style_context();ctx.remove_class("error");ctx.remove_class("done")
        if key_review.blocked:ctx.add_class("error")
        elif key_review.status=="verified":ctx.add_class("done")
    def gate(*_):
        i=state["step"];g=gates();paint_key_review()
        back.set_sensitive(g["back"]);nextbtn.set_sensitive(g["next"])
        skipstep.set_sensitive(g["skip"]);skipall.set_sensitive(g["skip_all"])
        ctx=nextbtn.get_style_context()
        if i==5 and not design_preview:ctx.remove_class("nav-action")
        else:ctx.add_class("nav-action")
        nextbtn.set_label("检查中…" if state["detecting"] or state["checking_update"] else
                          "开始 →" if i==0 else ("结束预览" if design_preview else "启动叩问 →") if i==5 else "继续 →")
        skipstep.set_label("必须检查" if i==2 else ("关闭预览" if design_preview else "离线待命") if i==5 else "跳过")
    def update(*_):
        gate();size.set_sensitive(not auto_size.get_active());rate.set_sensitive(not auto_rate.get_active())
        i=state["step"];mode=orb.get_active_id()
        tone=panel.get_active_id() if state["theme_active"] else "light"
        if theme_current[0]!=(mode,tone):
            css.load_from_data(wizard_css(mode,tone));theme_current[0]=(mode,tone)
            logo.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(vis_brand_asset(tone)),28,28,True))
        colors=wizard_theme(mode,tone)
        args=json.dumps([mode,tone,int(size.get_value()),int(rate.get_value()),colors[1],colors[2],colors[5],colors[0],colors[4]])
        preview.run_javascript("window.previewChoice?.(..."+args+");window.previewDetail?.("+("true" if i==1 else "false")+");window.previewActive?.("+("true" if i in (0,1) and not state["running"] else "false")+")",None,None,None)
    def detected(report):
        if state["closed"]:return False
        check_spinner.stop();check_spinner.hide()
        rows,displays,ok=report
        for old in checkrows.get_children():checkrows.remove(old)
        for title,value,flag in rows:
            item=box(Gtk.Orientation.HORIZONTAL,8);item.get_style_context().add_class("list-row")
            indicator=label("✓" if flag is True else "!" if flag is False else "·","done" if flag is True else "error" if flag is False else "secondary")
            add(item,indicator);col=box(spacing=3);add(col,label(title,"section-title"));add(col,label(value,"secondary",True));add(item,col,True);add(checkrows,item)
        checkrows.show_all();state.update(detecting=False,detected=True,ok=ok,displays=displays)
        checkstate.set_text("环境就绪 · 未采集音画" if ok else "检查未通过，请重试或退出至离线待命。")
        selected.remove_all()
        for d in displays:
            name="整个桌面（所有已连接显示器）" if d.id==WHOLE_X11_DESKTOP_ID and d.label==WHOLE_X11_DESKTOP_LABEL else d.label
            selected.append(str(d.id),f"{name}  ·  {d.width} × {d.height}")
        if displays:
            whole=next((d for d in displays if d.id==WHOLE_X11_DESKTOP_ID and d.label==WHOLE_X11_DESKTOP_LABEL),None)
            if installed.c_trial==C_TRIAL_GOAL_CONTINUOUS and whole is not None:
                # Default to measured whole desktop. Previous physical-screen
                # grant cannot match this new genuine target or expand silently.
                selected.set_active_id(str(whole.id))
            else:
                try:prior=_saved_guide_display(installed,displays) if not design_preview else None
                except (ValueError,OSError,sqlite3.Error):prior=None
                if prior is not None:selected.set_active_id(str(prior.id))
                else:selected.set_active(0)
        dsh_status=next((value for title,value,_ in rows if title=="官方 DSH"),"未就绪")
        versionline.set_text("官方 DSH · "+dsh_status)
        installconfirm.set_active(False);display_changed();retry.set_sensitive(True);gate();return False
    def do_detection(*_):
        if state["detecting"]:return
        state.update(detecting=True,detected=False,ok=False,native_review=None);consent.set_active(False);show_saved_scope(False)
        retry.set_sensitive(False);check_spinner.show();check_spinner.start();checkstate.set_text("正在检查本机环境与官包…");gate()
        def worker():
            try:r=detect_environment(installed)
            except Exception:r=([("环境检测","检测失败，请重新检测",False)],[],False)
            GLib.idle_add(detected,r)
        threading.Thread(target=worker,daemon=True).start()
    retry.connect("clicked",do_detection)
    def update_result(report):
        if state["closed"]:return False
        state["checking_update"]=False;update_spinner.stop();update_spinner.hide();updatebutton.set_sensitive(True);gate()
        if report is None:updateinfo.set_text("未能获取官方更新清单；没有改变现有安装。")
        else:
            version,percent=report
            channel=f"官方稳定通道：{version}"+(f"（{percent}% 灰度）" if percent<100 else "")
            if version==PINNED_DSH_VERSION:updateinfo.set_text(channel+"；与已验证版本一致。")
            else:updateinfo.set_text(channel+"；与当前兼容版本不同。本轮保留已验证版本，更新须先完成兼容验证。")
        return False
    def check_update(*_):
        if design_preview or state["checking_update"]:return
        state["checking_update"]=True;updatebutton.set_sensitive(False);update_spinner.show();update_spinner.start();updateinfo.set_text("正在读取官方公开版本清单…");gate()
        def worker():
            try:r=check_official_update()
            except Exception:r=None
            GLib.idle_add(update_result,r)
        threading.Thread(target=worker,daemon=True).start()
    updatebutton.connect("clicked",check_update)
    def show_step(i):
        if not 0<=i<len(STEPS):return
        if (state["detecting"] or state["checking_update"]) and i!=state["step"]:return
        if i!=5:
            state["native_review"]=None;consent.set_active(False);show_saved_scope(False)
        state["step"]=i
        if i==1:state["theme_active"]=True
        stack.set_visible_child_name(str(i))
        for j,w in enumerate(step_labels):
            ctx=w.get_style_context();ctx.remove_class("step-active");ctx.remove_class("step-done")
            if j==i:ctx.add_class("step-active")
            elif j<i:ctx.add_class("step-done")
        scroll.get_vadjustment().set_value(0);say(f"{i+1:02d} / {len(STEPS):02d}")
        if i==5:display_changed()
        update()
        if i in (2,5) and not state["detected"]:do_detection()
    def use_saved(*_):
        if schema is None:return
        try:
            v=Secret.password_lookup_sync(schema,attrs,None)
            if valid_key(v):entry.set_text(v);say("已从系统密钥环载入。")
            else:say("尚无已保存密钥。",True)
        except Exception:say("无法读取系统密钥环，请手动输入。",True)
    def clear_saved(*_):
        if schema is None:return
        try:
            Secret.password_clear_sync(schema,attrs,None);entry.set_text("");remember.set_active(False);say("已清除本安装档案保存的密钥。")
        except Exception:say("无法清除系统密钥环记录。",True)
    load.connect("clicked",use_saved);forget.connect("clicked",clear_saved)
    def connection_result(ticket,outcome):
        if state["closed"]:return False
        # The worker never reads GTK, private profile or the current entry.
        # Only the matching in-memory edit generation can update admission.
        key_review.complete(ticket,outcome);gate()
        return False
    def verify_connection(*_):
        if design_preview or state["step"]!=4 or state["running"] or state["closed"]:return
        key=entry.get_text().strip();ticket=key_review.begin(key)
        if ticket is None:return
        gate()
        def worker():
            try:outcome=check_key_connection(key)
            except Exception:outcome="unconfirmed"
            GLib.idle_add(connection_result,ticket,outcome)
        try:threading.Thread(target=worker,daemon=True).start()
        except RuntimeError:connection_result(ticket,"unconfirmed")
    verifybutton.connect("clicked",verify_connection)
    def finish(code,user_exit=False):
        state["running"]=False
        if not reopen_after_child_exit(code,user_exit):state["closed"]=True;Gtk.main_quit()
        else:win.show_all();show_step(4);say(f"运行未成功启动（退出码 {code}），请核对设置后重试。",True)
        return False
    def collect(proc):
        records=[];user_exit=False
        try:
            for line in proc.stdout:
                if user_exit_record(line):user_exit=True;continue
                report=metrics_record(line)
                if report is not None and len(records)<12:records.append(report)
            code=proc.wait()
            # Preserve actual child exit code even when the user's exit
            # intent suppresses reopening; do not equate intent with clean
            # release. This fixed, content-free event is not model/OS proof.
            if user_exit:records.append({"kouwenLocalLifecycle":1,"event":"user_exit"})
            if records:save_metrics(installed.profile,records,code)
        except Exception:code=proc.wait()
        GLib.idle_add(finish,code,user_exit)
    def launch():
        if design_preview:state["closed"]=True;Gtk.main_quit();return
        key=entry.get_text().strip();key_review.edit(key)
        if not step_allowed(5,environment_ok=state["ok"],install_confirmed=installconfirm.get_active(),
                            key=key,permission=permission_ready(),key_blocked=key_review.blocked,
                            key_checking=key_review.checking) or state["step"]!=5:return
        try:
            ready(installed.port,direct_only=installed.audio_transport=="direct")
            display=selected_display()
            if display not in installed.metadata():raise RuntimeError("显示器已改变，请重新检测环境。")
            prefs={"orb":orb.get_active_id(),"panel":panel.get_active_id(),
                   "size":None if auto_size.get_active() else int(size.get_value()),
                   "rate":None if auto_rate.get_active() else int(rate.get_value())}
            if not quick_appearance.write(installed.cosmetics,prefs):raise RuntimeError("无法安全保存外观设置。")
            if remember.get_active():
                try:saved=schema is not None and Secret.password_store_sync(schema,attrs,Secret.COLLECTION_DEFAULT,"KouWen · DeepSeek 首脑",key,None)
                except Exception:saved=False
                if not saved:raise RuntimeError("密钥环保存失败，可取消记住密钥后启动。")
            review=state["native_review"]
            if review is None or not review.commit(display,confirmed=consent.get_active()):
                state["native_review"]=None
                raise RuntimeError("当前授权记录或显示范围未通过启动校验；请核对本页状态后重试。")
            cmd=installed.command(display,consent=True,timings=timings.get_active());env=installed.child_env(key)
            entry.set_text("");key=None;state["running"]=True;preview.run_javascript("window.previewActive?.(false)",None,None,None);win.hide()
            while Gtk.events_pending():Gtk.main_iteration_do(False)
            try:proc=subprocess.Popen(cmd,cwd=REPO,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True,text=True,encoding="utf-8",errors="replace")
            finally:env.pop(KEY_ENV,None)
            threading.Thread(target=collect,args=(proc,),daemon=True).start()
        except (RuntimeError,ValueError,StopIteration,OSError,sqlite3.Error,subprocess.SubprocessError) as e:
            state["running"]=False;win.show_all()
            # A keyring/port/runtime error is not a user revocation. Keep
            # an untouched explicit offer; if a review was already committed,
            # rediscover the saved scope instead of asking for another click.
            review=state["native_review"]
            try:unchanged=review is not None and not review.used and review.same_offer(selected_display())
            except (ValueError,OSError,sqlite3.Error,StopIteration):unchanged=False
            if not unchanged:display_changed()
            else:show_saved_scope(review.saved)
            gate()
            say(str(e) if type(e) is RuntimeError else "启动前检查失败；未开始模型或设备采集。",True)
    def advance(*_):
        i=state["step"]
        if not gates()["next"]:return
        if i==5:launch()
        else:
            if i==1:state["look_confirmed"]=True
            show_step(i+1)
    def reset_look(*_):
        orb.set_active_id(current["orb"]);panel.set_active_id(current["panel"])
        size.set_value(current["size"] or 100);rate.set_value(current["rate"] or 100)
        auto_size.set_active(current["size"] is None);auto_rate.set_active(current["rate"] is None);state["look_confirmed"]=False;show_step(2)
    def offline(*_):
        if not gates()["skip_all"]:return
        if design_preview:state["closed"]=True;Gtk.main_quit();return
        if state["running"]:return
        # Skipping never grants authority, stores a credential or changes a package.
        # A previously explicitly accepted cosmetic selection may be retained.
        if state["look_confirmed"]:
            prefs={"orb":orb.get_active_id(),"panel":panel.get_active_id(),
                   "size":None if auto_size.get_active() else int(size.get_value()),
                   "rate":None if auto_rate.get_active() else int(rate.get_value())}
            quick_appearance.write(installed.cosmetics,prefs)
        entry.set_text("");state.update(offline=True,closed=True);Gtk.main_quit()
    def skip_current(*_):
        i=state["step"]
        if not gates()["skip"]:return
        if i==5:offline()
        elif i==1:reset_look()
        else:show_step(i+1)
    skipstep.connect("clicked",skip_current);skipall.connect("clicked",offline)
    for w,sig in ((orb,"changed"),(panel,"changed"),(size,"value-changed"),(rate,"value-changed"),(auto_size,"toggled"),(auto_rate,"toggled")):w.connect(sig,update)
    def reviewed(*_):
        if consent.get_active() and not design_preview and state["step"]==5 and state["ok"]:
            try:
                # Capture the current exact durable revision at the actual
                # confirmation gesture, never by auto-toggling the box.
                review=_NativeGuideReview(installed,selected_display())
                if guide_scope_text(review.scope)!=scope_lines.get_text():
                    scope_lines.set_text(guide_scope_text(review.scope));state["native_review"]=None
                    consent.set_active(False);say("接收方或范围已变化，请重新阅读并确认。",True)
                else:
                    state["native_review"]=review
                    if review.saved:
                        consent.set_active(False);show_saved_scope(True)
            except (ValueError,OSError,sqlite3.Error,StopIteration):
                state["native_review"]=None;consent.set_active(False);consent.set_sensitive(False)
                review_retry.show();say("本机授权档案暂无法核对，请重试状态核对。",True)
        gate()
    entry.connect("changed",gate);consent.connect("toggled",reviewed);installconfirm.connect("toggled",gate)
    def display_changed(*_):
        state["native_review"]=None;consent.set_active(False);show_saved_scope(False)
        try:
            display=selected_display()
            scope_lines.set_text(guide_scope_text(guide_scope(installed.audio_transport,display,c_trial=installed.c_trial)))
        except (ValueError,StopIteration):
            scope_lines.set_text("先完成环境检测并选择显示器。");gate();return
        if not design_preview and state["step"]==5 and state["ok"]:
            try:
                review=_NativeGuideReview(installed,display);state["native_review"]=review
                scope_lines.set_text(guide_scope_text(review.scope))
                show_saved_scope(review.saved)
            except (ValueError,OSError,sqlite3.Error):
                # A database busy/read failure is not proof of revocation.
                # Do not show a second consent prompt merely to retry I/O.
                consent.set_sensitive(False);review_retry.show()
                say("本机授权档案暂无法核对，请重试状态核对。",True)
        gate()
    selected.connect("changed",display_changed)
    review_retry.connect("clicked",display_changed)
    preview.connect("load-changed",lambda *_:update())
    nextbtn.connect("clicked",advance);back.connect("clicked",lambda *_:show_step(state["step"]-1) if gates()["back"] else None)
    def close(*_):
        if not state["running"]:entry.set_text("");state["closed"]=True;Gtk.main_quit()
        return True
    win.connect("delete-event",close)
    if design_preview:
        entry.set_sensitive(False);remember.set_sensitive(False);load.set_sensitive(False);forget.set_sensitive(False)
        verifybutton.set_sensitive(False)
        platform_link.set_sensitive(False);updatebutton.set_sensitive(False)
        entry.set_placeholder_text("仅外观预览，不填写密钥")
        consent.set_sensitive(False);timings.set_sensitive(False)
    win.show_all();show_step(initial_step);Gtk.main()
    win.destroy()
    return 10 if state["offline"] else 0

def offline_standby(installed):
    # The original Host and native pet, with no provider or execution binding.
    # A fresh profile is intentional: offline/unconfigured standby cannot
    # accidentally execute old model, calculator or persisted task commands.
    from desktop.assistant import Assistant
    from desktop.host import Host,Handler,make_server,serve_native,_prepare_native,_check_web_assets
    class OfflineHandler(Handler):
        def do_POST(self):
            return self.reply(409,{"ok":False,"error":"offline_setup_required"})
    class OfflineHost(Host):
        def snapshot(self,*,native=False):
            row=super().snapshot(native=native)
            row["detail"]="离线待命 · 右键启动设置，完成配置后启用认知能力。"
            return row
        def command(self,payload):
            return {"ok":False,"error":"offline_setup_required"}
    reopened=[False]
    def reopen():reopened[0]=True
    _check_web_assets(timeline=False);runner=_prepare_native()
    with tempfile.TemporaryDirectory(prefix="kouwen-offline-standby-") as d:
        with make_server(OfflineHost(Assistant(Path(d)/"standby.sqlite3"))) as server:
            server.RequestHandlerClass=OfflineHandler
            server._quick_appearance_path=installed.cosmetics
            server._native_startup_settings=reopen
            serve_native(server,runner)
    return reopened[0]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runtime-root",type=Path,required=True);p.add_argument("--native-root",type=Path,required=True)
    p.add_argument("--appimage",type=Path,help="可选 DSH 安装检测；仅旧键盘诊断入口必须提供");p.add_argument("--port",type=int,default=18765)
    p.add_argument("--design-preview",action="store_true",help="只查看同一向导的设计，不启动或修改设置")
    p.add_argument("--native-keyboard-only",action="store_true",help="仅供键盘故障诊断，不开麦；正常默认入口同时支持键盘和语音")
    p.add_argument("--native-c-trial",choices=C_TRIALS,help="明确的独立目标/旧试验范围；须审核选定的单屏输入范围")
    a=p.parse_args()
    try:
        installed=Installed(a.runtime_root,a.native_root,a.appimage,a.port,
                            audio_transport="keyboard-only" if a.native_keyboard_only else "direct",c_trial=a.native_c_trial)
        page=0
        while True:
            result=run_gui(installed,initial_step=page,design_preview=a.design_preview)
            if result!=10:return result
            if not offline_standby(installed):return 0
            page=1
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
        print("叩问启动引导本地环境准备失败；没有开始采集。",file=sys.stderr);return 2

if __name__=="__main__":raise SystemExit(main())
