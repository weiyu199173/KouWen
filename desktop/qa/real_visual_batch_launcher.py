"""One privately approved real visual batch; user-operated original native pet.

This is an explicit single local QA launcher, never the default application.
A private Xvfb worker owns exactly one synthetic window, one original Host,
and the real credential. The user's existing desktop runs ONLY the original
native pet UI for that same Host. The target is not the user's desktop. The
user, not this launcher, starts speech, confirms its local draft, and grants
each scope/step through the original UI. No scripted DOM/step/input in this
module; no real service during import, readiness or masked entry alone.
"""
import argparse
from contextlib import nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import resource
import select
import shutil
import signal
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time
from types import SimpleNamespace

from desktop.dsh_visual.visual_batch import GOAL, CONFIRMATION, DISCLOSURE, VisualBatch

MAX_STATUS=8192


def no_core():
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if resource.getrlimit(resource.RLIMIT_CORE)!=(0,0):raise RuntimeError('core dump not disabled')


def private_root():
    root=Path('/dev/shm')
    if root.is_symlink() or not root.is_dir():
        raise RuntimeError('private memory filesystem required')
    r=subprocess.run(['/usr/bin/stat','-f','-c','%T',str(root)],capture_output=True,text=True,check=True)
    if r.stdout.strip()!='tmpfs':
        raise RuntimeError('private memory filesystem required')
    return root


PUBLIC_MANIFEST_SHA='69f7928100484562c7e747d3b3d52e514514ee97de2f9cfe21b3b75c586af3e5'


def verify_voice_assets(model,deps,libs):
    # The only assets this exact QA launcher is permitted to run with the
    # user's credential. Read only the independently prepared public cache.
    root=Path.home()/'.cache'/'kouwen-qa-voice'
    st=root.lstat()
    if root.is_symlink() or not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid() or stat.S_IMODE(st.st_mode)!=0o700:
        raise RuntimeError('verified dedicated public voice asset cache required')
    expected=(root/'model',root/'python',root/'native'/'usr'/'lib'/'x86_64-linux-gnu')
    if any(given is None or given.absolute()!=want or given.resolve(strict=True)!=want.resolve(strict=True)
           for given,want in zip((model,deps,libs),expected)):
        raise RuntimeError('only exact verified public voice asset directories allowed')
    manifest=root/'PUBLIC-ASSETS.json'
    if manifest.is_symlink() or not manifest.is_file():raise RuntimeError('public asset manifest required')
    raw=manifest.read_bytes()
    if sha256(raw).hexdigest()!=PUBLIC_MANIFEST_SHA:raise RuntimeError('voice asset manifest changed')
    files=json.loads(raw)['files'];actual=set()
    if len(files)!=997 or {p.name for p in root.iterdir()}!={'python','model','native','PUBLIC-ASSETS.json'}:
        raise RuntimeError('unexpected public asset cache contents')
    for sub in ('python','model','native'):
        for item in (root/sub).rglob('*'):
            if item.is_symlink() or item.is_file():actual.add(item.relative_to(root).as_posix())
    if actual!=set(files):raise RuntimeError('public asset set changed')
    for name,entry in files.items():
        v=root/name
        if not v.resolve(strict=True).is_relative_to(root):raise RuntimeError('public asset escapes cache')
        if 'symlink' in entry:
            if not v.is_symlink() or os.readlink(v)!=entry['symlink']:raise RuntimeError('public asset link changed')
        else:
            info=v.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_size!=entry['bytes']:raise RuntimeError('public asset size changed')
            with v.open('rb') as f:
                if sha256(f.read()).hexdigest()!=entry['sha256']:raise RuntimeError('public asset digest changed')


def process_environment(home,asr_deps=None,voice_native_libs=None):
    # No inherited private desktop, credential, proxy, provider override,
    # debugging/Node preload, real HOME or application profile.
    env={k:os.environ[k] for k in ('PATH','LANG','LC_ALL') if k in os.environ}
    if 'PATH' not in env:raise RuntimeError('verified local executable path required')
    env.update(HOME=str(home),USERPROFILE=str(home),TMPDIR=str(home),TMP=str(home),TEMP=str(home),
               XDG_CACHE_HOME=str(home/'cache'),XDG_CONFIG_HOME=str(home/'config'),
               XDG_DATA_HOME=str(home/'data'),XDG_STATE_HOME=str(home/'state'),
               XDG_RUNTIME_DIR=str(home/'run'))
    for key in ('XDG_CACHE_HOME','XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_STATE_HOME','XDG_RUNTIME_DIR'):
        Path(env[key]).mkdir(mode=0o700,exist_ok=True)
    if asr_deps is not None:env['PYTHONPATH']=str(asr_deps.resolve(strict=True))
    if voice_native_libs is not None:
        libs=voice_native_libs.resolve(strict=True)
        if not libs.is_dir() or not (libs/'libportaudio.so.2').resolve(strict=True).is_relative_to(libs):
            raise RuntimeError('verified local PortAudio library directory required')
        env['LD_LIBRARY_PATH']=str(libs)
    # A verified LOCAL user audio socket can remain eligible solely for the
    # actual explicitly user-started PortAudio capture. Never inherit a URL
    # or the broader user's graphical/DBus session. Missing audio fails closed.
    pulse=Path('/run/user')/str(os.getuid())/'pulse'/'native'
    try:
        st=pulse.lstat()
        if st.st_uid==os.getuid() and stat.S_ISSOCK(st.st_mode):
            env['PULSE_SERVER']='unix:'+str(pulse)
    except OSError:pass
    return env


def key_dialog(Gtk):
    dlg=Gtk.Dialog(title='一次真实视觉测试 · 本机私有确认')
    dlg.add_button('取消',Gtk.ResponseType.CANCEL)
    accept=dlg.add_button('同意并准备一次测试',Gtk.ResponseType.OK)
    content=dlg.get_content_area()
    label=Gtk.Label(label=DISCLOSURE+'\n\n本次固定目标（本人点原宠麦克风，逐字核对或亲自纠正草稿）：\n'+GOAL+
        '\n仅私有自有虚构窗口。原宠在桌面可见，目标在隔离测试显示中，画面由私页展示。'
        '\n确认密钥后尚未联网；先原宠听写、本人确认，再核对范围、单独同意一次点击、独立核实新图。')
    label.set_line_wrap(True);label.set_max_width_chars(56);label.set_xalign(0)
    content.pack_start(label,True,True,8)
    entry=Gtk.Entry();entry.set_visibility(False)
    entry.set_input_purpose(Gtk.InputPurpose.PASSWORD)
    entry.set_placeholder_text('仅本机输入 DeepSeek API Key')
    content.pack_start(entry,False,False,8)
    check=Gtk.CheckButton(label='我同意上述准确接收方、图片次数及可能费用/留存。')
    content.pack_start(check,False,False,8)
    def changed(*_):
        accept.set_sensitive(check.get_active() and bool(re.fullmatch(r'[!-~]{8,512}',entry.get_text() or '')))
    entry.connect('changed',changed);check.connect('toggled',changed);changed()
    dlg.show_all()
    try:
        if dlg.run()!=Gtk.ResponseType.OK or not check.get_active():return None
        key=entry.get_text()
        if not re.fullmatch(r'[!-~]{8,512}',key or '') or key=='offline-fixture':return None
        return key
    finally:
        entry.set_text('')
        dlg.destroy()


class ChildMessages:
    def __init__(self,fd):
        self.fd=fd;self.buffer=b''
    def receive(self,deadline,*,tick=lambda:None):
        while time.monotonic()<deadline:
            if b'\n' in self.buffer:
                line,self.buffer=self.buffer.split(b'\n',1)
                if len(line)>MAX_STATUS:raise ValueError('private status oversized')
                row=json.loads(line)
                if type(row) is not dict:raise ValueError('private status invalid')
                return row
            tick()
            if select.select([self.fd],[],[],.05)[0]:
                chunk=os.read(self.fd,4096)
                if not chunk:return None
                self.buffer+=chunk
                if len(self.buffer)>MAX_STATUS:raise ValueError('private status oversized')
        return None


def send_status(fd,row):
    body=json.dumps(row,separators=(',',':')).encode()+b'\n'
    if len(body)>MAX_STATUS:raise ValueError('private status oversized')
    while body:
        sent=os.write(fd,body)
        if sent<=0:raise RuntimeError('private status lost')
        body=body[sent:]


def safe_result(row):
    if type(row) is not dict or row.get('kind')!='result':return None
    c=row.get('counts')
    fields={'model_decisions','files_attempted','messages_attempted','files_replies','messages_replies'}
    if type(c) is not dict or any(type(c.get(k)) is not int or not 0<=c[k]<=2 for k in fields):return None
    if any(type(c.get(k)) is not bool for k in ('input_attempted','input_submitted','retired')):return None
    if row.get('terminal') not in (None,'user_verified','unverified','unknown'):return None
    native_fields=('owned_posts','owned_presses','owned_releases','owned_clicks')
    if any(type(row.get(k)) is not int or not 0<=row[k]<=1 for k in native_fields):return None
    if type(row.get('voice_confirmed')) is not bool or type(row.get('voice_release_known')) is not bool:return None
    # Rebuild a fixed data-free result; do not echo arbitrary child fields.
    return dict(kind='result',counts={k:c[k] for k in sorted(fields|{'input_attempted','input_submitted','retired'})},
                terminal=row['terminal'],voice_confirmed=row['voice_confirmed'],voice_release_known=row['voice_release_known'],
                **{k:row[k] for k in native_fields})


class NativeMutePipe:
    """Only revocation; original renderer keeps its native lifecycle hooks."""
    voice=object()

    def __init__(self,fd):
        self.fd=fd
        os.set_blocking(fd,False)

    def mute_voice(self):
        if self.fd is None:return
        try:
            if os.write(self.fd,b'M')!=1:self.close()
        except OSError:self.close()

    def close(self):
        if self.fd is not None:
            os.close(self.fd);self.fd=None


def reap(proc):
    # Own independently spawned session only. A still-live wrapper is checked
    # before any group signal; never search or kill arbitrary local PIDs.
    try:return proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        if proc.poll() is None:
            os.killpg(proc.pid,signal.SIGTERM)
            try:return proc.wait(timeout=3)
            except subprocess.TimeoutExpired:pass
        if proc.poll() is None:os.killpg(proc.pid,signal.SIGKILL)
        return proc.wait(timeout=3)


def parent(model,asr_deps,voice_native_libs=None):
    # Before importing GTK/accepting credentials, enforce the original
    # Linux native renderer's current XWayland display and disable core dumps.
    no_core();root=private_root()
    verify_voice_assets(model,asr_deps,voice_native_libs)
    from desktop.native.linux_overlay import prepare_startup, local_origin, KEY
    runner=prepare_startup()
    from gi.repository import GLib,Gtk
    key=key_dialog(Gtk)
    if key is None:return 2
    status=Gtk.Window(title='虚空叩问 · 正在准备本次测试')
    status.add(Gtk.Label(label='凭据已确认，正在启动。尚未联网，请稍候。'))
    status.show_all()
    cancelled=[False]
    status.connect('delete-event',lambda *_:(cancelled.__setitem__(0,True),False)[1])
    def gtk_tick():
        ctx=GLib.MainContext.default()
        while ctx.pending():ctx.iteration(False)
    proc=None;messages=None;result=None;mute_pipe=None
    with TemporaryDirectory(prefix='kw-private-visual-',dir=root) as tmp:
        folder=Path(tmp)
        env=process_environment(folder,asr_deps,voice_native_libs)
        rr,ww=os.pipe();sr,sw=os.pipe()
        mute_pipe=NativeMutePipe(sw)
        try:
            xvfb=shutil.which('xvfb-run',path=env['PATH'])
            if not xvfb:raise RuntimeError('verified private Xvfb runner not installed')
            proc=subprocess.Popen([xvfb,'-a','-s','-screen 0 1024x768x24 -nolisten tcp',
              sys.executable,'-B','-m','desktop.qa.real_visual_batch_launcher','--worker',
              '--voice-model',str(model.resolve(strict=True)),'--control-fd',str(ww),'--stop-fd',str(sr)],
              env=env,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
              pass_fds=(ww,sr),start_new_session=True,cwd=str(Path(__file__).resolve().parents[2]))
            os.close(ww);ww=-1;os.close(sr);sr=-1
            # Anonymous pipe only; never command line, configuration, browser,
            # clipboard reads, or the SDK child environment.
            assert proc.stdin is not None
            try:
                handoff=json.dumps({'confirmation':CONFIRMATION,'key':key}).encode()+b'\n'
                proc.stdin.write(handoff);proc.stdin.flush()
                handoff=None
            finally:proc.stdin.close();key=None
            messages=ChildMessages(rr)
            def tick():
                gtk_tick()
                if cancelled[0] or proc.poll() is not None:raise RuntimeError('private startup stopped')
            ready=messages.receive(time.monotonic()+20,tick=tick)
            if (ready is None or ready.get('kind')!='ready' or not local_origin(ready.get('origin'))
                    or not isinstance(ready.get('token'),str) or not KEY.fullmatch(ready['token'])):
                raise RuntimeError('original private Host did not start')
            status.destroy();gtk_tick()
            # This is the SAME original native pet, not a separate Host, or an
            # ordinary web browser. Only its local authenticated URL is passed.
            timer=GLib.timeout_add_seconds(125,lambda:(Gtk.main_quit(),False)[1])
            def child_alive():
                if proc.poll() is not None:Gtk.main_quit();return False
                return True
            health=GLib.timeout_add(200,child_alive)
            try:runner(SimpleNamespace(origin=ready['origin'],token=ready['token'],core=mute_pipe))
            finally:
                for source in (timer,health):
                    if GLib.MainContext.default().find_source_by_id(source):GLib.source_remove(source)
                ready=None
        except Exception:
            # No exception object, URI, provider response, key, or path logged.
            print('本机测试启动或窗口未完成；不要自动重试。',flush=True)
        finally:
            key=None
            if ww>=0:os.close(ww)
            if sr>=0:os.close(sr)
            mute_pipe.close()  # explicit close/EOF immediately vetoes all next work
            if proc is not None:
                try:
                    if messages is not None:result=safe_result(messages.receive(time.monotonic()+4))
                except Exception:result=None
                code=reap(proc)
                if result is not None:result['child_exit']=code
            os.close(rr)
            try:status.destroy()
            except Exception:pass
    if result is None:
        print('本机未取得完整批次回执，若已有请求可能产生费用；先核实，不重试。',flush=True);return 2
    counts=result['counts']
    ok=(result['terminal']=='user_verified' and result['voice_confirmed'] and result['voice_release_known']
        and result['child_exit']==0 and all(counts[k]==2 for k in
            ('model_decisions','files_attempted','messages_attempted','files_replies','messages_replies'))
        and counts['input_attempted'] and counts['input_submitted'] and counts['retired']
        and all(result[k]==1 for k in ('owned_posts','owned_presses','owned_releases','owned_clicks')))
    result['batch_verified']=bool(ok)
    print(json.dumps(result,ensure_ascii=False,sort_keys=True),flush=True)
    return 0 if ok else 2


class LocalOnlyGateway:
    """Never executes a model call. Only compatibility for old Host reset."""
    is_team_mode=False
    def ask(self,*_args,**_kwargs):raise PermissionError('local voice goal only')
    def reset(self):pass
    def reset_task(self,*_args):pass


def worker(model,fd,stop_fd):
    # An actual real request is impossible at readiness. The sole public
    # startup code sees no key until private display and tmpfs guards pass.
    no_core()
    from .private_fixture_x11 import require_private_xvfb
    require_private_xvfb()
    home=Path.home()
    root=private_root()
    if home.parent!=root or stat.S_IMODE(home.stat().st_mode)!=0o700 or sys.stdin.isatty():
        raise RuntimeError('private short-lived process required')
    raw=sys.stdin.buffer.readline(2048)
    if not raw.endswith(b'\n') or len(raw)>=2048:
        raise RuntimeError('masked local key required')
    intake=json.loads(raw);raw=None
    if (type(intake) is not dict or set(intake)!={'confirmation','key'}
            or intake['confirmation']!=CONFIRMATION or type(intake['key']) is not str
            or not re.fullmatch(r'[!-~]{8,512}',intake['key']) or intake['key']=='offline-fixture'):
        raise RuntimeError('explicit private local batch confirmation required')
    key=intake['key'];intake=None
    from desktop.assistant import Assistant
    from desktop.dsh_visual.pet_scope import Platform,ScopeAccess
    from desktop.dsh_visual.scope_relay import DeepSeekReceiver
    from desktop.host import Host,make_server
    from desktop.voice.local_asr import LocalASR
    from .owned_xvfb_window import Window
    from .owned_window_readback import OwnedBoundary
    from .local_voice_goal import LocalVoiceRootGate
    with Window() as native:
        boundary=OwnedBoundary(native)
        gate_ref=[];birth_ref=[False]
        batch=VisualBatch(GOAL,CONFIRMATION,expected_surface=boundary.initial.surface,
                          voice_check=lambda app,task:len(gate_ref)==1 and gate_ref[0].bound(app,task))
        p=Platform();p.focus_delay=0;p.owned_window_only=True;p.real_batch_only=True
        p.open=boundary.open;p.screen_lease=nullcontext
        p.destination=DeepSeekReceiver(key,batch=batch);key=None
        app=Assistant(home/'state.sqlite3')
        class VoiceBatchHost(Host):
            def snapshot(self,*,native=False):
                state=super().snapshot(native=native)
                state['localVoiceRoot']=True;state['localVoiceGoal']=GOAL
                state['localVoiceStarted']=bool(gate_ref and gate_ref[0]._started)
                return state

            def command(self,payload):
                if gate_ref:
                    result=gate_ref[0].command(payload)
                    if result is not None:return result
                return super().command(payload)
        host=VoiceBatchHost(app,dsh=LocalOnlyGateway(),dsh_project_name='本次私有虚构视觉',
                            scope_access=ScopeAccess(p,frozenset({'input'})))
        asr=LocalASR(model);asr.validate()
        def remember_birth(owner,task):
            if not gate_ref or not gate_ref[0].bound(owner,task):return False
            birth_ref[0]=True;return True
        gate=LocalVoiceRootGate(host,asr,goal=GOAL,bind=remember_birth)
        gate_ref.append(gate)
        with make_server(host) as server:
            serve=Thread(target=server.serve_forever,daemon=True);serve.start()
            try:
                send_status(fd,dict(kind='ready',origin=server.origin,token=server.token))
                end=time.monotonic()+120
                while time.monotonic()<end:
                    if select.select([stop_fd],[],[],.05)[0]:
                        signal_bytes=os.read(stop_fd,64)
                        if not signal_bytes:break
                        if set(signal_bytes)!={ord('M')}:break
                        # Initial document load mute is before any capture.
                        # All later native lifecycle/mute signals revoke.
                        if gate._started:
                            batch.revoke();gate.cancel();host.stop_current()
            finally:
                a=host._pet_preview.attempt
                terminal=a.visual_terminal if a else None
                voice_confirmed=birth_ref[0]
                batch.revoke()
                gate.cancel()
                host.begin_shutdown(wait_for_voice=True)
                server.shutdown();serve.join(2)
            stage=gate.voice.view()['stage']
            released=(not gate._started or gate._released_capture()) and stage in ('off','error','expired')
            send_status(fd,dict(kind='result',counts=batch.report(),terminal=terminal,
                                voice_confirmed=voice_confirmed,voice_release_known=bool(released),
                                owned_posts=native.posts,owned_presses=native.presses,
                                owned_releases=native.releases,owned_clicks=native.clicks))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--voice-model',type=Path,required=True)
    p.add_argument('--asr-deps',type=Path,help='already verified isolated dependency directory')
    p.add_argument('--voice-native-libs',type=Path,help='already verified explicit PortAudio library directory (optional)')
    p.add_argument('--check-assets',action='store_true',help='verify the fixed public cache and executable presence only; no window, mic, key or API')
    p.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    p.add_argument('--control-fd',type=int,help=argparse.SUPPRESS)
    p.add_argument('--stop-fd',type=int,help=argparse.SUPPRESS)
    args=p.parse_args()
    try:
        if args.check_assets:
            if args.worker:return 2
            verify_voice_assets(args.voice_model,args.asr_deps,args.voice_native_libs)
            private_root()
            if not all(shutil.which(name) for name in ('Xvfb','xvfb-run','node')):return 2
            print(json.dumps(dict(public_assets_verified=True,private_tmpfs=True,executables_present=True,window=0,mic=0,api=0)))
            return 0
        if args.worker:
            if args.control_fd is None or args.stop_fd is None:return 2
            worker(args.voice_model,args.control_fd,args.stop_fd)
            return 0
        # Explicit user-local terminal/desktop startup only. No automated
        # env key, no call from regular Host CLI.
        return parent(args.voice_model,args.asr_deps,args.voice_native_libs)
    except Exception:
        # Never disclose actual error/credential, endpoint secret or user path.
        if not args.worker:print('本机启动未完成，请核对状态，不要自动重试。',flush=True)
        return 2

if __name__=='__main__':raise SystemExit(main())
