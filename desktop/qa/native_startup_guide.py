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
import subprocess
import sys
import tempfile
import threading
from desktop.assistant import quick_appearance

REPO=Path(__file__).resolve().parents[2]
KEY_ENV="KOUWEN_FIRST_DEEPSEEK_API_KEY"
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

@dataclass(frozen=True)
class Installed:
    root:Path
    native_root:Path
    appimage:Path
    port:int=18765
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
                 "DISPLAY","XAUTHORITY","DBUS_SESSION_BUS_ADDRESS","GDK_BACKEND")
        env={k:os.environ[k] for k in allowed if k in os.environ}
        home=self.root/"cli-home"
        env.update(HOME=str(home),XDG_CONFIG_HOME=str(home/".config"),XDG_DATA_HOME=str(home/".local/share"),
                   XDG_CACHE_HOME=str(home/".cache"),XDG_STATE_HOME=str(home/".local/state"))
        if key is not None:
            if not valid_key(key):raise ValueError("key")
            env[KEY_ENV]=key
        return env
    def check(self):
        for p in (self.root,self.native_root,self.appimage,self.profile):
            if not p.is_absolute() or p.resolve()!=p:raise ValueError("installed path")
        if not all(os.access(p,os.X_OK) for p in (self.python,self.owner,self.appimage)):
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
        return display_choices(r.stdout)
    def command(self,selected,*,consent,timings):
        if consent is not True or type(selected) is not Display:raise ValueError("explicit scope required")
        return [str(self.python),"-B","-m","desktop.qa.native_direct_entry",
                "--confirmed-native-continuous-preview","--appimage",str(self.appimage),
                "--official-dsh-home",str(self.root/"official-home"),
                "--existing-official-app-normally-exited","--assistant-profile",str(self.profile),
                "--native-brain-python",str(self.python),"--native-brain-python-sha256",self.python_sha,
                "--native-owner-executable",str(self.owner),"--native-owner-executable-sha256",self.owner_sha,
                "--native-engine-home",str(self.root/"engine-home"),"--native-brain-port",str(self.port),
                "--native-x11-preview","--native-display",str(selected.id),
                "--native-display-signature",selected.signature,"--native-view-only","--native-disable-d",
                *(["--local-aggregate-timings"] if timings else [])]

def ready(port):
    r=subprocess.run(["pgrep","-x","deepseek-harnes"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=3)
    if r.returncode!=1:raise RuntimeError("请先正常退出已打开的 DeepSeek Harness，再点击启动。")
    try:
        with socket.socket() as s:s.bind(("127.0.0.1",port))
    except OSError as e:raise RuntimeError("已有联调运行或本地端口不可用，请先退出旧叩问。") from e

def metrics_record(line):
    if len(line)>65536:return None
    try:v=json.loads(line)
    except (ValueError,UnicodeError):return None
    if type(v) is not dict:return None
    tags={"kouwenLocalTiming":{"first","voiceLatestActivation","startup"},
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
<style>*{box-sizing:border-box}body{margin:0;background:#171921;color:#ebebf1;font:14px system-ui,sans-serif;min-height:100vh;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:10px}body[data-panel=light]{background:#e9e7e4;color:#29262b}
canvas{width:var(--orb-width,230px);max-width:100%;height:auto;margin:-8px 0}.tag{font-size:11px;letter-spacing:.24em;opacity:.8}.sample{background:#22252d;color:#f4f3f7;border:1px solid #55555e;box-shadow:0 6px 20px #0002;padding:10px 14px;border-radius:15px;max-width:92%;font-size:13px}body[data-detail=off] .sample{display:none}body[data-panel=light] .sample{background:#f8f7f5;color:#29262b;border-color:#ded7d0}.input{width:85%;display:flex;justify-content:space-between}.send{color:#bd925b}.sub{font-size:11px;opacity:.7}</style>
<body data-panel="light"><div class="tag">HORIZON · 外观预览</div><canvas id="orb" width="176" height="141"></canvas><div id="name" class="sub">熔金视界</div><div class="sample">你好，我是虚空叩问。</div><div class="sample input"><span>想让我帮你做什么？</span><span class="send">↑</span></div><script>"""+model+"""</script><script>
const {Rig,render}=KWLight,rig=new Rig('idle'),canvas=document.getElementById('orb'),ctx=canvas.getContext('2d',{alpha:true}),frame=ctx.createImageData(176,141);
let mode='black',rate=1,last=0,active=true;const names={black:'熔金视界',white:'冰蓝脉冲',silver:'银蓝时痕',inferno:'永恒炼狱'};
window.previewChoice=(palette,panel,size,speed)=>{mode=Object.hasOwn(names,palette)?palette:'black';document.body.dataset.panel=panel==='dark'?'dark':'light';document.getElementById('name').textContent=names[mode];document.body.style.setProperty('--orb-width',(230*size/100)+'px');rate=speed/100};
window.previewActive=v=>{active=v;last=0};window.previewDetail=v=>{document.body.dataset.detail=v?"on":"off"};
function tick(){if(!active||document.hidden)return;const now=performance.now(),dt=last?Math.min(.2,(now-last)/1000):.08;last=now;render(176,141,rig.step(dt*rate),frame.data,mode);ctx.putImageData(frame,0,0)}
setInterval(tick,85);tick();</script></body>"""

STEPS=("认识叩问","环境检测","安装与版本","个性化","连接认知","系统授权")
PINNED_DSH_VERSION="0.4.0-rc.1"
OFFICIAL_FEED="https://download.deepseek.com/dsh-desk/feeds/linux-x64/stable-linux.yml"

def step_allowed(step, *, environment_ok=False, install_confirmed=False, key="", permission=False):
    if step in (0,3):return True
    if step==1:return environment_ok is True
    if step==2:return environment_ok is True and install_confirmed is True
    if step==4:return valid_key(key)
    if step==5:return (environment_ok is True and valid_key(key) and permission is True)
    return False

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
    try:image_ok=bool(_image(installed.appimage))
    except (OSError,ValueError,RuntimeError):image_ok=False
    rows.append(("官方 DSH",PINNED_DSH_VERSION+" · 已校验官包" if image_ok else "官包未通过当前兼容版本校验",image_ok))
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
    return rows,displays,runtime_ok and image_ok and bool(displays)

def run_gui(installed, *, initial_step=0):
    import gi
    for n,v in (("Gtk","3.0"),("Gdk","3.0"),("WebKit2","4.1")):gi.require_version(n,v)
    from gi.repository import Gtk,Gdk,GLib,WebKit2 as Web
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
    win=Gtk.Window(title="虚空叩问 · 启动向导")
    win.set_default_size(890,600);win.set_position(Gtk.WindowPosition.CENTER);win.set_name("setup")
    css=Gtk.CssProvider()
    css.load_from_data(b"""
#setup{background:#15171d;color:#eeedf2} #setup label{color:#eeedf2}
#setup .secondary{color:#aeb1bd;font-size:13px} #setup .heading{font-size:28px;font-weight:bold}
#setup .title{font-size:22px;font-weight:bold} #setup .section-title{color:#e0b67b;font-weight:bold;font-size:13px}
#setup .card{background:#20232b;border:1px solid #343743;border-radius:16px;padding:12px}
#setup .step{color:#80838e;font-size:11px;padding:5px 6px;border-bottom:2px solid #383a44}
#setup .step-active{color:#e6ba80;border-bottom:2px solid #d4a56c;font-weight:bold}
#setup .step-done{color:#bab0a5;border-bottom:2px solid #9b794e}
#setup .done{color:#afd0b3} #setup .error{color:#f3a797}
#setup entry,#setup combobox button{background:#2b2d37;color:#f5f3f6;border:1px solid #484b59;border-radius:8px;min-height:30px}
#setup button{background:#292c36;color:#f1eef4;border:1px solid #454953;border-radius:9px;padding:8px}
#setup button.suggested-action{background:#d4a56c;color:#201a15;border-color:#d4a56c;font-weight:bold;padding:10px 18px}
#setup button:disabled{opacity:.43} #setup separator{background:#3b3d48}
""")
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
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
    outer=box(spacing=14);outer.set_border_width(22);win.add(outer)
    top=box(Gtk.Orientation.HORIZONTAL,12);add(outer,top)
    add(top,label("虚空叩问","heading"),True);add(top,label("KOUWEN  ·  联调版","section-title"))
    progress=box(Gtk.Orientation.HORIZONTAL,5);add(outer,progress)
    step_labels=[]
    for i,name in enumerate(STEPS):
        w=label(f"{i+1:02d}  {name}","step");add(progress,w,True);step_labels.append(w)
    body=box(Gtk.Orientation.HORIZONTAL,18);add(outer,body,True)
    left=box(spacing=7);left.set_size_request(300,-1);left.get_style_context().add_class("card");add(body,left)
    preview=Web.WebView.new_with_context(Web.WebContext.new_ephemeral())
    preview.set_size_request(280,315);preview.get_settings().set_enable_developer_extras(False)
    preview.load_html(preview_html(),None);add(left,preview,True)
    add(left,label("视界 · 27 种动作 / 4 套配色","section-title"))
    add(left,label("仅外观预览，不开启模型或设备。","secondary",True))
    scroll=Gtk.ScrolledWindow();scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC);add(body,scroll,True)
    stack=Gtk.Stack();stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE);stack.set_transition_duration(120);scroll.add(stack)
    pages=[]
    for i,name in enumerate(STEPS):
        page=box(spacing=12);page.set_border_width(6);stack.add_named(page,str(i));pages.append(page)
    welcome,envpage,installpage,look,api,permission=pages
    add(welcome,label("你好，我是虚空叩问。","title"))
    add(welcome,label("一个与你的桌面一起工作的独立智能体。","secondary",True))
    text(welcome,"看见 · 听见","在你的明确许可下理解屏幕、声音与当前任务。")
    text(welcome,"理解 · 执行","叩问负责认知、任务与记忆；官方 DSH 专业执行，原生引擎操作电脑。")
    text(welcome,"陪伴 · 掌控","小小视界、清晰反馈。你始终控制麦克风、屏幕与停止。")
    add(welcome,label("联调期间每次启动会显示向导；正式版仅首次安装或重装时显示。","secondary",True))
    add(envpage,label("确认你的电脑环境","title"))
    add(envpage,label("检测仅使用系统及设备元数据，不录音、不抓屏、不调用模型。","secondary",True))
    checkrows=box(spacing=9);add(envpage,checkrows)
    checkstate=label("进入本步后自动检测…","secondary",True);add(envpage,checkstate)
    retry=Gtk.Button(label="重新检测");add(envpage,retry)
    add(installpage,label("确认安装与 DSH 版本","title"))
    add(installpage,label("当前为已安装的本机联调环境；保留现有资料与回退版本。","secondary",True))
    install_card=box(spacing=6);install_card.get_style_context().add_class("card");add(installpage,install_card)
    text(install_card,"叩问当前运行位置",str(installed.root))
    versionline=label("官方 DSH · 等待环境检测","section-title",True);add(install_card,versionline)
    updateinfo=label("如需更新，可检查官方稳定通道；未适配的版本不会自动替换。","secondary",True);add(installpage,updateinfo)
    updatebutton=Gtk.Button(label="检查官方 DSH 更新");add(installpage,updatebutton)
    installconfirm=Gtk.CheckButton(label="确认使用此安装环境及已校验 DSH 版本");add(installpage,installconfirm)
    add(look,label("选择你的视界","title"))
    add(look,label("这一步可直接跳过，稍后也能在外观设置修改。","secondary",True))
    orb=combo(PALETTES,current["orb"]);panel=combo((("light","浅色气泡与输入"),("dark","深色气泡与输入")),current["panel"])
    grid=Gtk.Grid(column_spacing=10,row_spacing=12);grid.set_hexpand(True)
    grid.attach(label("主体配色"),0,0,1,1);grid.attach(orb,1,0,2,1)
    grid.attach(label("阅读界面"),0,1,1,1);grid.attach(panel,1,1,2,1)
    size=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,65,135,5);size.set_value(current["size"] or 100);size.set_digits(0);size.set_hexpand(True)
    rate=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,50,150,5);rate.set_value(current["rate"] or 100);rate.set_digits(0);rate.set_hexpand(True)
    auto_size=Gtk.CheckButton(label="跟随 DSH");auto_size.set_active(current["size"] is None)
    auto_rate=Gtk.CheckButton(label="跟随 DSH");auto_rate.set_active(current["rate"] is None)
    grid.attach(label("主体大小 %"),0,2,1,1);grid.attach(size,1,2,1,1);grid.attach(auto_size,2,2,1,1)
    grid.attach(label("动画速度 %"),0,3,1,1);grid.attach(rate,1,3,1,1);grid.attach(auto_rate,2,3,1,1);add(look,grid)
    skip=Gtk.Button(label="跳过，保留当前外观");add(look,skip)
    add(api,label("连接叩问的首脑","title"))
    text(api,"DeepSeek API Key","叩问优先使用官方 DeepSeek 进行日常回答与视觉判断；专业任务仍由官方 DSH 执行。")
    entry=Gtk.Entry();entry.set_placeholder_text("请输入 DeepSeek API Key");entry.set_visibility(False);entry.set_input_purpose(Gtk.InputPurpose.PASSWORD);add(api,entry)
    row=box(Gtk.Orientation.HORIZONTAL,6);add(api,row)
    remember=Gtk.CheckButton(label="记住（系统密钥环）");remember.set_sensitive(schema is not None);add(row,remember)
    load=Gtk.Button(label="使用已保存密钥");load.set_sensitive(schema is not None);add(row,load)
    forget=Gtk.Button(label="清除已保存密钥");forget.set_sensitive(schema is not None);add(row,forget)
    add(api,label("默认仅本次内存使用；不读取 DSH 登录凭据、不保存明文。实际 API 调用可能收费，按 DeepSeek 账户规则计费。","secondary",True))
    add(api,Gtk.LinkButton.new_with_label("https://platform.deepseek.com/","前往 DeepSeek 官方开放平台"))
    add(permission,label("确认权限，准备启动","title"))
    text(permission,"选择用于联调的显示器","只向选定的官方 DeepSeek 接收方发送本轮必要文字、获准画面。正式权限仍以系统及叩问原生许可为准。")
    selected=combo([]);add(permission,selected)
    text(permission,"当前 P0：键盘问答","默认不开麦、不执行电脑输入、不派发 DSH。请清空敏感画面并退出已打开的 DSH。后续按测试阶段扩展权限。")
    consent=Gtk.CheckButton(label="确认使用已校验环境及本轮范围、所选显示器");add(permission,consent)
    timings=Gtk.CheckButton(label="记录本机匿名分段耗时（不含内容与原始音画）");timings.set_active(True);add(permission,timings)
    foot=box(Gtk.Orientation.HORIZONTAL,9);add(outer,foot)
    status=label("首次使用引导 · 联调版","secondary",True);add(foot,status,True)
    skipall=Gtk.Button(label="跳过引导 · 离线待命");add(foot,skipall)
    skipstep=Gtk.Button(label="跳过本步");add(foot,skipstep)
    cancel=Gtk.Button(label="取消");add(foot,cancel)
    back=Gtk.Button(label="← 上一步");add(foot,back)
    nextbtn=Gtk.Button(label="开始设置 →");nextbtn.get_style_context().add_class("suggested-action");add(foot,nextbtn)
    state={"step":0,"running":False,"detecting":False,"detected":False,"ok":False,"displays":[],"offline":False,"look_confirmed":False,"closed":False}
    def say(s,error=False):
        status.set_text(s);ctx=status.get_style_context()
        if error:ctx.add_class("error")
        else:ctx.remove_class("error")
    def gate(*_):
        i=state["step"];back.set_sensitive(i>0 and not state["running"])
        nextbtn.set_sensitive(not state["running"] and step_allowed(i,environment_ok=state["ok"],
            install_confirmed=installconfirm.get_active(),key=entry.get_text().strip(),permission=consent.get_active()))
        nextbtn.set_label("开始设置 →" if i==0 else "启动叩问 →" if i==5 else "下一步 →")
        skipstep.set_sensitive(not state["running"]);skipstep.set_label("进入离线待命" if i==5 else "跳过本步")
    def update(*_):
        gate();size.set_sensitive(not auto_size.get_active());rate.set_sensitive(not auto_rate.get_active())
        i=state["step"];args=json.dumps([orb.get_active_id(),"dark" if i==0 else panel.get_active_id(),
                             int(size.get_value()),int(rate.get_value())])
        preview.run_javascript("window.previewChoice?.(..."+args+");window.previewDetail?.("+("true" if i==3 else "false")+");window.previewActive?.("+("true" if i in (0,3) and not state["running"] else "false")+")",None,None,None)
    def detected(report):
        if state["closed"]:return False
        rows,displays,ok=report
        for old in checkrows.get_children():checkrows.remove(old)
        for title,value,flag in rows:
            item=box(Gtk.Orientation.HORIZONTAL,8);item.get_style_context().add_class("card")
            indicator=label("✓" if flag is True else "!" if flag is False else "·","done" if flag is True else "error" if flag is False else "secondary")
            add(item,indicator);col=box(spacing=3);add(col,label(title,"section-title"));add(col,label(value,"secondary",True));add(item,col,True);add(checkrows,item)
        checkrows.show_all();state.update(detecting=False,detected=True,ok=ok,displays=displays)
        checkstate.set_text("环境可用于本轮联调。麦克风未采集。" if ok else "存在未就绪项，修复后重新检测。")
        selected.remove_all()
        for d in displays:selected.append(str(d.id),f"{d.label}  ·  {d.width} × {d.height}")
        if displays:selected.set_active(0)
        versionline.set_text("官方 DSH · "+(PINNED_DSH_VERSION+" · 已验证" if ok else "未就绪"))
        installconfirm.set_active(False);consent.set_active(False);retry.set_sensitive(True);gate();return False
    def do_detection(*_):
        if state["detecting"]:return
        state.update(detecting=True,ok=False);retry.set_sensitive(False);checkstate.set_text("正在检测本机环境及已安装的官包完整性…");gate()
        def worker():
            try:r=detect_environment(installed)
            except Exception:r=([("环境检测","检测失败，请重新检测",False)],[],False)
            GLib.idle_add(detected,r)
        threading.Thread(target=worker,daemon=True).start()
    retry.connect("clicked",do_detection)
    def update_result(report):
        if state["closed"]:return False
        updatebutton.set_sensitive(True)
        if report is None:updateinfo.set_text("未能获取官方更新清单；没有改变现有安装。")
        else:
            version,percent=report
            channel=f"官方稳定通道：{version}"+(f"（{percent}% 灰度）" if percent<100 else "")
            if version==PINNED_DSH_VERSION:updateinfo.set_text(channel+"；与已验证版本一致。")
            else:updateinfo.set_text(channel+"；与当前兼容版本不同。本轮保留已验证版本，更新须先完成兼容验证。")
        return False
    def check_update(*_):
        updatebutton.set_sensitive(False);updateinfo.set_text("正在读取官方公开版本清单…")
        def worker():
            try:r=check_official_update()
            except Exception:r=None
            GLib.idle_add(update_result,r)
        threading.Thread(target=worker,daemon=True).start()
    updatebutton.connect("clicked",check_update)
    def show_step(i):
        if not 0<=i<len(STEPS):return
        if i!=5:consent.set_active(False)
        state["step"]=i;stack.set_visible_child_name(str(i))
        for j,w in enumerate(step_labels):
            ctx=w.get_style_context();ctx.remove_class("step-active");ctx.remove_class("step-done")
            if j==i:ctx.add_class("step-active")
            elif j<i:ctx.add_class("step-done")
        scroll.get_vadjustment().set_value(0);say(f"第 {i+1} / {len(STEPS)} 步 · {STEPS[i]}")
        update()
        if i in (1,5) and not state["detected"]:do_detection()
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
    def finish(code):
        state["running"]=False
        if code==0:state["closed"]=True;Gtk.main_quit()
        else:win.show_all();show_step(4);say(f"运行未成功启动（退出码 {code}），请核对设置后重试。",True)
        return False
    def collect(proc):
        records=[]
        try:
            for line in proc.stdout:
                report=metrics_record(line)
                if report is not None and len(records)<12:records.append(report)
            code=proc.wait()
            if records:save_metrics(installed.profile,records,code)
        except Exception:code=proc.wait()
        GLib.idle_add(finish,code)
    def launch():
        key=entry.get_text().strip()
        if not step_allowed(5,environment_ok=state["ok"],install_confirmed=installconfirm.get_active(),
                            key=key,permission=consent.get_active()) or state["step"]!=5:return
        try:
            ready(installed.port)
            display=next(d for d in state["displays"] if str(d.id)==selected.get_active_id())
            if display not in installed.metadata():raise RuntimeError("显示器已改变，请重新检测环境。")
            prefs={"orb":orb.get_active_id(),"panel":panel.get_active_id(),
                   "size":None if auto_size.get_active() else int(size.get_value()),
                   "rate":None if auto_rate.get_active() else int(rate.get_value())}
            if not quick_appearance.write(installed.cosmetics,prefs):raise RuntimeError("无法安全保存外观设置。")
            if remember.get_active():
                try:saved=schema is not None and Secret.password_store_sync(schema,attrs,Secret.COLLECTION_DEFAULT,"KouWen · DeepSeek 首脑",key,None)
                except Exception:saved=False
                if not saved:raise RuntimeError("密钥环保存失败，可取消记住密钥后启动。")
            cmd=installed.command(display,consent=True,timings=timings.get_active());env=installed.child_env(key)
            entry.set_text("");key=None;state["running"]=True;preview.run_javascript("window.previewActive?.(false)",None,None,None);win.hide()
            while Gtk.events_pending():Gtk.main_iteration_do(False)
            try:proc=subprocess.Popen(cmd,cwd=REPO,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True,text=True,encoding="utf-8",errors="replace")
            finally:env.pop(KEY_ENV,None)
            threading.Thread(target=collect,args=(proc,),daemon=True).start()
        except (RuntimeError,ValueError,StopIteration,OSError,subprocess.SubprocessError) as e:
            state["running"]=False;win.show_all();gate()
            say(str(e) if type(e) is RuntimeError else "启动前检查失败；未开始模型或设备采集。",True)
    def advance(*_):
        i=state["step"]
        if not step_allowed(i,environment_ok=state["ok"],install_confirmed=installconfirm.get_active(),
                            key=entry.get_text().strip(),permission=consent.get_active()):return
        if i==5:launch()
        else:
            if i==3:state["look_confirmed"]=True
            show_step(i+1)
    def reset_look(*_):
        orb.set_active_id(current["orb"]);panel.set_active_id(current["panel"])
        size.set_value(current["size"] or 100);rate.set_value(current["rate"] or 100)
        auto_size.set_active(current["size"] is None);auto_rate.set_active(current["rate"] is None);state["look_confirmed"]=False;show_step(4)
    def offline(*_):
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
        if i==5:offline()
        elif i==3:reset_look()
        else:show_step(i+1)
    skip.connect("clicked",reset_look);skipstep.connect("clicked",skip_current);skipall.connect("clicked",offline)
    for w,sig in ((orb,"changed"),(panel,"changed"),(size,"value-changed"),(rate,"value-changed"),(auto_size,"toggled"),(auto_rate,"toggled")):w.connect(sig,update)
    entry.connect("changed",gate);consent.connect("toggled",gate);installconfirm.connect("toggled",gate)
    selected.connect("changed",lambda *_:consent.set_active(False))
    preview.connect("load-changed",lambda *_:update())
    nextbtn.connect("clicked",advance);back.connect("clicked",lambda *_:show_step(state["step"]-1))
    def close(*_):
        if not state["running"]:entry.set_text("");state["closed"]=True;Gtk.main_quit()
        return True
    win.connect("delete-event",close);cancel.connect("clicked",close)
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
    p.add_argument("--appimage",type=Path,required=True);p.add_argument("--port",type=int,default=18765)
    a=p.parse_args()
    try:
        installed=Installed(a.runtime_root,a.native_root,a.appimage,a.port)
        page=0
        while True:
            result=run_gui(installed,initial_step=page)
            if result!=10:return result
            if not offline_standby(installed):return 0
            page=3
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
        print("叩问启动引导本地环境准备失败；没有开始采集。",file=sys.stderr);return 2

if __name__=="__main__":raise SystemExit(main())
