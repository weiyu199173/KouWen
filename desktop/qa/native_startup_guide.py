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
canvas{width:var(--orb-width,230px);max-width:100%;height:auto;margin:-8px 0}.tag{font-size:11px;letter-spacing:.24em;opacity:.8}.sample{background:#22252d;color:#f4f3f7;border:1px solid #55555e;box-shadow:0 6px 20px #0002;padding:10px 14px;border-radius:15px;max-width:92%;font-size:13px}body[data-panel=light] .sample{background:#f8f7f5;color:#29262b;border-color:#ded7d0}.input{width:85%;display:flex;justify-content:space-between}.send{color:#bd925b}.sub{font-size:11px;opacity:.7}</style>
<body data-panel="light"><div class="tag">HORIZON · 外观预览</div><canvas id="orb" width="176" height="141"></canvas><div id="name" class="sub">熔金视界</div><div class="sample">你好，我是虚空叩问。</div><div class="sample input"><span>想让我帮你做什么？</span><span class="send">↑</span></div><script>"""+model+"""</script><script>
const {Rig,render}=KWLight,rig=new Rig('idle'),canvas=document.getElementById('orb'),ctx=canvas.getContext('2d',{alpha:true}),frame=ctx.createImageData(176,141);
let mode='black',rate=1,last=0,active=true;const names={black:'熔金视界',white:'冰蓝脉冲',silver:'银蓝时痕',inferno:'永恒炼狱'};
window.previewChoice=(palette,panel,size,speed)=>{mode=Object.hasOwn(names,palette)?palette:'black';document.body.dataset.panel=panel==='dark'?'dark':'light';document.getElementById('name').textContent=names[mode];document.body.style.setProperty('--orb-width',(230*size/100)+'px');rate=speed/100};
window.previewActive=v=>{active=v;last=0};
function tick(){if(!active||document.hidden)return;const now=performance.now(),dt=last?Math.min(.2,(now-last)/1000):.08;last=now;render(176,141,rig.step(dt*rate),frame.data,mode);ctx.putImageData(frame,0,0)}
setInterval(tick,85);tick();</script></body>"""

def run_gui(installed):
    import gi
    for n,v in (("Gtk","3.0"),("Gdk","3.0"),("WebKit2","4.1")):gi.require_version(n,v)
    from gi.repository import Gtk,Gdk,GLib,WebKit2 as Web
    result=Gtk.init_check(None)
    if not (result[0] if isinstance(result,tuple) else result):raise RuntimeError("GTK")
    installed.check();displays=installed.metadata();current=quick_appearance.read(installed.cosmetics)
    if current is None:raise RuntimeError("profile")
    Secret=schema=None
    try:
        gi.require_version("Secret","1")
        from gi.repository import Secret
        schema=Secret.Schema.new("org.kouwen.FirstBrain",Secret.SchemaFlags.NONE,
                                 {"profile":Secret.SchemaAttributeType.STRING})
    except (ImportError,ValueError,AttributeError):pass
    attrs={"profile":hashlib.sha256(str(installed.profile).encode()).hexdigest()}
    win=Gtk.Window(title="虚空叩问 · 启动引导")
    win.set_default_size(900,650);win.set_position(Gtk.WindowPosition.CENTER);win.set_name("setup")
    css=Gtk.CssProvider()
    css.load_from_data(b"""
#setup{background:#15171d;color:#eeedf2} #setup label{color:#eeedf2}
#setup .secondary{color:#aeb1bd;font-size:12px} #setup .heading{font-size:27px;font-weight:bold}
#setup .section-title{color:#e0b67b;font-weight:bold;font-size:14px}
#setup .card{background:#20232b;border:1px solid #343743;border-radius:16px;padding:12px}
#setup entry,#setup combobox button{background:#2b2d37;color:#f5f3f6;border:1px solid #484b59;border-radius:8px;min-height:28px}
#setup button{background:#292c36;color:#f1eef4;border:1px solid #454953;border-radius:9px;padding:6px}
#setup button.suggested-action{background:#d4a56c;color:#201a15;border-color:#d4a56c;font-weight:bold;padding:10px 18px}
#setup button:disabled{opacity:.43} #setup .error{color:#f3a797} #setup separator{background:#3b3d48}
""")
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    def label(s,cls=None,wrap=False):
        w=Gtk.Label(label=s);w.set_xalign(0);w.set_line_wrap(wrap)
        if wrap:w.set_max_width_chars(48)
        if cls:w.get_style_context().add_class(cls)
        return w
    def box(orientation=Gtk.Orientation.VERTICAL,spacing=8):
        return Gtk.Box(orientation=orientation,spacing=spacing)
    def add(p,c,expand=False):p.pack_start(c,expand,expand,0)
    def combo(items,selected):
        w=Gtk.ComboBoxText()
        for k,t in items:w.append(k,t)
        w.set_active_id(selected);return w
    outer=box(spacing=13);outer.set_border_width(20);win.add(outer)
    add(outer,label("虚空叩问  /  初次设置","heading"))
    add(outer,label("连接你的独立认知能力，选择喜欢的视界。","secondary",True))
    body=box(Gtk.Orientation.HORIZONTAL,16);add(outer,body,True)
    left=box();left.set_size_request(305,-1);left.get_style_context().add_class("card");add(body,left)
    preview=Web.WebView.new_with_context(Web.WebContext.new_ephemeral())
    preview.set_size_request(288,370);preview.get_settings().set_enable_developer_extras(False)
    preview.load_html(preview_html(),None);add(left,preview,True)
    add(left,label("外观演示 · 不连接模型、屏幕、麦克风或任务。","secondary",True))
    scroll=Gtk.ScrolledWindow();scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC);add(body,scroll,True)
    right=box(spacing=10);right.set_border_width(3);scroll.add(right)
    add(right,label("01  ·  连接认知","section-title"))
    add(right,label("官方 DeepSeek 首脑 API Key（独立于 DSH 专业执行器）","secondary",True))
    entry=Gtk.Entry();entry.set_placeholder_text("请输入 API Key");entry.set_visibility(False);entry.set_input_purpose(Gtk.InputPurpose.PASSWORD);add(right,entry)
    row=box(Gtk.Orientation.HORIZONTAL,6);add(right,row)
    remember=Gtk.CheckButton(label="记住（系统密钥环）");remember.set_sensitive(schema is not None);add(row,remember)
    load=Gtk.Button(label="使用已保存密钥");load.set_sensitive(schema is not None);add(row,load)
    add(right,label("默认仅本次使用，不读取 DSH 凭据、不写明文文件。","secondary",True))
    add(right,Gtk.Separator());add(right,label("02  ·  个性化视界","section-title"))
    orb=combo(PALETTES,current["orb"]);panel=combo((("light","浅色气泡与输入"),("dark","深色气泡与输入")),current["panel"])
    grid=Gtk.Grid(column_spacing=10,row_spacing=6)
    grid.attach(label("主体配色"),0,0,1,1);grid.attach(orb,1,0,1,1)
    grid.attach(label("阅读界面"),0,1,1,1);grid.attach(panel,1,1,1,1)
    size=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,65,135,5);size.set_value(current["size"] or 100);size.set_digits(0);size.set_hexpand(True)
    rate=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,50,150,5);rate.set_value(current["rate"] or 100);rate.set_digits(0);rate.set_hexpand(True)
    follow=Gtk.CheckButton(label="大小与速度跟随 DSH 设置");follow.set_active(current["size"] is None and current["rate"] is None)
    grid.attach(label("主体大小 %"),0,2,1,1);grid.attach(size,1,2,1,1)
    grid.attach(label("动画速度 %"),0,3,1,1);grid.attach(rate,1,3,1,1);grid.attach(follow,0,4,2,1);add(right,grid)
    add(right,Gtk.Separator());add(right,label("03  ·  本轮真实联调","section-title"))
    selected=combo([(str(d.id),f"{d.label}  ·  {d.width} × {d.height}") for d in displays],str(displays[0].id));add(right,selected)
    add(right,label("键盘 P0：发送必要文字与所选屏幕画面给官方 DeepSeek；不开麦、不操作电脑、禁 DSH 派发。请关闭敏感画面和已打开的 DSH。","secondary",True))
    consent=Gtk.CheckButton(label="我确认本轮范围及所选显示器");add(right,consent)
    timings=Gtk.CheckButton(label="记录本机匿名分段耗时（无文字、图像、录音）");timings.set_active(True);add(right,timings)
    foot=box(Gtk.Orientation.HORIZONTAL,10);add(outer,foot)
    status=label("准备就绪 · 设置仅保存在本机","secondary",True);add(foot,status,True)
    start=Gtk.Button(label="启动叩问 →");start.get_style_context().add_class("suggested-action");add(foot,start)
    cancel=Gtk.Button(label="取消");add(foot,cancel)
    running=[False]
    def say(s,error=False):
        status.set_text(s);ctx=status.get_style_context()
        if error:ctx.add_class("error")
        else:ctx.remove_class("error")
    def gate(*_):
        start.set_sensitive(not running[0] and valid_key(entry.get_text().strip()) and consent.get_active())
    def update(*_):
        gate()
        size.set_sensitive(not follow.get_active());rate.set_sensitive(not follow.get_active())
        args=json.dumps([orb.get_active_id(),panel.get_active_id(),int(size.get_value()),int(rate.get_value())])
        preview.run_javascript("window.previewChoice?.(..."+args+")",None,None,None)
    for w,sig in ((orb,"changed"),(panel,"changed"),(size,"value-changed"),(rate,"value-changed"),(follow,"toggled")):
        w.connect(sig,update)
    entry.connect("changed",gate);consent.connect("toggled",gate)
    selected.connect("changed",lambda *_:consent.set_active(False))
    preview.connect("load-changed",lambda *_:update())
    def use_saved(*_):
        if schema is None:return
        try:
            v=Secret.password_lookup_sync(schema,attrs,None)
            if valid_key(v):entry.set_text(v);say("已从系统密钥环载入。")
            else:say("尚无已保存密钥。",True)
        except Exception:say("无法读取系统密钥环，请手动输入。",True)
    load.connect("clicked",use_saved)
    def finish(code):
        running[0]=False
        if code==0:Gtk.main_quit()
        else:win.show_all();preview.run_javascript("window.previewActive?.(true)",None,None,None);update();say(f"运行未成功启动（退出码 {code}），请核对设置后重试。",True)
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
    def launch(*_):
        key=entry.get_text().strip()
        if not valid_key(key) or not consent.get_active():return
        try:
            ready(installed.port)
            display=next(d for d in displays if str(d.id)==selected.get_active_id())
            if display not in installed.metadata():raise RuntimeError("显示器已改变，请重新打开引导。")
            prefs={"orb":orb.get_active_id(),"panel":panel.get_active_id(),
                   "size":None if follow.get_active() else int(size.get_value()),
                   "rate":None if follow.get_active() else int(rate.get_value())}
            if not quick_appearance.write(installed.cosmetics,prefs):raise RuntimeError("无法安全保存外观设置。")
            if remember.get_active():
                try:
                    saved=schema is not None and Secret.password_store_sync(schema,attrs,Secret.COLLECTION_DEFAULT,
                                                    "KouWen · DeepSeek 首脑",key,None)
                except Exception:saved=False
                if not saved:raise RuntimeError("密钥环保存失败，可取消记住密钥后启动。")
            cmd=installed.command(display,consent=True,timings=timings.get_active());env=installed.child_env(key)
            entry.set_text("");key=None;running[0]=True;preview.run_javascript("window.previewActive?.(false)",None,None,None);win.hide()
            while Gtk.events_pending():Gtk.main_iteration_do(False)
            try:
                proc=subprocess.Popen(cmd,cwd=REPO,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT,start_new_session=True,text=True,encoding="utf-8",errors="replace")
            finally:env.pop(KEY_ENV,None)
            threading.Thread(target=collect,args=(proc,),daemon=True).start()
        except (RuntimeError,ValueError,StopIteration,OSError,subprocess.SubprocessError) as e:
            running[0]=False;win.show_all();preview.run_javascript("window.previewActive?.(true)",None,None,None);update()
            say(str(e) if type(e) is RuntimeError else "启动前检查失败；未开始模型或屏幕采集。",True)
    start.connect("clicked",launch)
    def close(*_):
        if not running[0]:Gtk.main_quit()
        return True
    win.connect("delete-event",close);cancel.connect("clicked",close)
    win.show_all();update();Gtk.main()
    return 0

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runtime-root",type=Path,required=True);p.add_argument("--native-root",type=Path,required=True)
    p.add_argument("--appimage",type=Path,required=True);p.add_argument("--port",type=int,default=18765)
    a=p.parse_args()
    try:return run_gui(Installed(a.runtime_root,a.native_root,a.appimage,a.port))
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
        print("叩问启动引导本地环境准备失败；没有开始采集。",file=sys.stderr);return 2

if __name__=="__main__":raise SystemExit(main())
