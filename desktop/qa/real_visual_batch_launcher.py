"""Local-only, one-shot diagnostic of the original native voice UI.

The frozen earlier real visual batch was NOT successful on the user's
computer. This separate diagnostic candidate cannot take credentials, call
a cloud model, capture a target, grant a visual scope or dispatch input.
The user must personally start a single local dictation; this is NOT the
planned continuous voice-assistant product interaction.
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

from desktop.dsh_visual.visual_batch import GOAL
from desktop.voice.dictation_diagnostics import _PHASES as QUALITY_PHASES, _RESULTS as QUALITY_RESULTS
from desktop.voice.mic import ARM_FIELDS

MAX_STATUS=8192
PREP_SECONDS=180.
STAGES=frozenset(('waiting_mic','mic_starting','listening','closing_mic','recognizing','voice_failed',
    'draft_ready','draft_taken','goal_confirmed','scope_review','model_wait','step_review',
    'final_review','verification_unknown','verified'))
REASONS=frozenset(('local_timeout','visual_timeout','native_closed','native_revoked','voice_failed',
    'scope_retired','rehearsal_complete','verified'))
VOICE_STAGES=frozenset(('off','error','expired','dictation_starting','dictation','dictation_finishing',
    'dictation_decoding','dictation_release_unknown','releasing','release_unknown'))
REJECTIONS=frozenset(('mic_refused','take_refused','confirm_refused','birth_refused'))
DIAG_BOOLS=('mic_requested','mic_started','capture_opened','timed_armed','draft_generated','draft_taken','root_confirmed')
STAGE_TEXT={
    'waiting_mic':'尚未开启麦克风', 'mic_starting':'麦克风打开中', 'listening':'正在本机听一句话',
    'closing_mic':'等待确认麦克风关闭', 'recognizing':'正在本机识别', 'voice_failed':'未生成可确认的听写',
    'draft_ready':'听写已生成，尚未领取', 'draft_taken':'已领取听写，尚未确认任务',
    'goal_confirmed':'目标已在本机建立', 'scope_review':'待独立核对发送范围',
    'model_wait':'等待视觉回执', 'step_review':'等待本人核准操作',
    'final_review':'等待本人核实新画面', 'verification_unknown':'结果未核实',
    'verified':'本人已核实目标达成'}
REASON_TEXT={'local_timeout':'本机准备时间已到，未继续。','visual_timeout':'真实批次120秒已到，未继续。',
    'native_closed':'原生窗口关闭，后续操作已停止。','native_revoked':'收到本机停止或关麦信号，未继续。',
    'voice_failed':'本机听写未完成，未发送模型请求。','scope_retired':'本次范围已退役，后续请求已停止。',
    'rehearsal_complete':'无Key本机预演已完成，没有启用视觉权限。','verified':'本次结果已由本人另行核实。'}


def stage_of(d,*,attempt=None):
    """Derive one observational stage; never authorizes any operation."""
    if d['root_confirmed']:
        if attempt is None:return 'goal_confirmed'
        terminal=getattr(attempt,'visual_terminal',None)
        if terminal=='user_verified':return 'verified'
        if terminal in ('unknown','unverified'):return 'verification_unknown'
        scope=getattr(attempt,'scope',None)
        phase=getattr(scope,'phase',None)
        if phase=='step':
            action=getattr(scope,'action',None)
            return 'final_review' if type(action) is dict and action.get('action')=='done' else 'step_review'
        if phase=='accepted':return 'model_wait'
        if phase in ('finished','unavailable','expired','disconnected','cancelled'):return 'verification_unknown'
        return 'scope_review'
    if d['draft_taken']:return 'draft_taken'
    if d['draft_generated']:return 'draft_ready'
    stage=d['voice_stage']
    if stage in ('dictation_release_unknown','release_unknown','error'):return 'voice_failed'
    if stage=='dictation_starting':return 'mic_starting'
    if stage=='dictation':return 'listening'
    if stage in ('dictation_finishing','releasing'):return 'closing_mic'
    if stage=='dictation_decoding':return 'recognizing'
    return 'voice_failed' if d['mic_requested'] else 'waiting_mic'


QUALITY_TEXT={'driver_unavailable':'录音组件不可用','device_open_failed':'打开录音失败',
    'timed_arm_rejected':'未取得可核验采样时钟','timed_frame_rejected':'录音时间或帧不满足核验',
    'seal_rejected':'录音封存未获核验','release_unknown':'麦克风释放未知','no_onset':'起声窗口内未达到原语音判定',
    'utterance_limit':'整句超过原听写限制','timed_window_expired':'录音采样已超期','deadline':'原听写截止前未完成',
    'asr_failed':'本机识别失败','asr_empty':'本机识别无有效文字','draft_refused':'草稿交接拒绝',
    'draft_publish_failed':'草稿交接未核实','draft_ready':'已生成实际本机草稿','withdrawn':'听写已撤回',
    'unexpected_failure':'本机听写未定位异常'}
ARM_REASON_TEXT={"reader_busy":"已有录音读取者","closed":"采集已撤回", "expired":"采集已过期",
    "capture_fault":"开始后录音源已报告故障","already_armed":"录音已绑定其他时间范围",
    "rate_read_error":"设备实际采样率读取失败","converter_shape":"本机转换格式未在已审范围",
    "rate_invalid":"设备报告采样率无效","rate_mismatch":"设备报告率与配置率不一致",
    "point_rate":"指定采集格式尚未获指认验收",
    "clock_read_error":"设备流时钟读取失败","clock_invalid":"设备流时钟无效",
    "clock_precision":"设备流时钟精度不足","unexpected":"采集设界时发生未定位异常"}
CLOCK_TEXT={"read_error":"读取异常","invalid_type":"类型无效","nonfinite":"非有限值",
    "zero":"返回零","negative":"返回负值","coarse":"精度不足"}
SIGNALS=frozenset(('no_valid_pcm','below_voice_gate','brief_above_gate','above_gate_without_pause','mixed_levels'))


def safe_quality(q):
    if type(q) is not dict or q.get('schema')!=1:return None
    if q.get('phase') not in QUALITY_PHASES|{'idle','unavailable','done'}:return None
    if q.get('result') is not None and q['result'] not in QUALITY_RESULTS:return None
    if q.get('signal') not in SIGNALS:return None
    result={'schema':1,'phase':q['phase'],'result':q.get('result'),'signal':q['signal']}
    # Only small bounded aggregate statistics; never PCM, timestamps, text,
    # device identifiers, paths, errors or per-frame traces.
    fields={'valid_frames':400,'empty_polls':1000,'voiced_frames':400,'quiet_frames':400,
            'max_consecutive_quiet':400,'final_consecutive_quiet':400,'max_consecutive_voiced':400,
            'rms_min':32768,'rms_max':32768,'rms':32768,'peak':32768,'clipped_samples':192000,
            'clipping_ppm':1000000,'mean_abs_block_dc':32768,'configured_rate':96000,'timed_rate':48000,
            'voice_level':32768,'min_voiced':400,'tail_frames':400}
    for k,maxval in fields.items():
        v=q.get(k)
        if v is not None and (type(v) is not int or not 0<=v<=maxval):return None
        result[k]=v
    for k,allowed in ARM_FIELDS.items():
        v=q.get(k)
        if v is not None and (type(v) is not str or v not in allowed):return None
        result[k]=v
    for k in ('release_known','low_variation','truncated'):
        v=q.get(k)
        if v is not None and type(v) is not bool:return None
        result[k]=v
    return result


def safe_diagnosis(d):
    if type(d) is not dict or any(type(d.get(k)) is not bool for k in DIAG_BOOLS):return None
    rate=d.get('source_rate')
    if rate is not None and (type(rate) is not int or not 16000<=rate<=96000):return None
    if d.get('voice_stage') not in VOICE_STAGES or d.get('rejection') is not None and d['rejection'] not in REJECTIONS:return None
    quality=safe_quality(d.get('quality'))
    if quality is None:return None
    return {**{k:d[k] for k in DIAG_BOOLS},'source_rate':rate,'voice_stage':d['voice_stage'],'rejection':d.get('rejection'),'quality':quality}


def result_text(result):
    if result is None:
        return '未取得完整本机诊断回执；无法确认停在哪一步。此入口没有真实服务，先核对麦克风释放，不要自动重试。'
    text=REASON_TEXT[result['reason']]+' 最后已知阶段：'+STAGE_TEXT[result['stage']]+'。'
    d=result['diagnosis']
    if not d['mic_requested']:text+='未收到有效的本次开麦请求。'
    elif not d['capture_opened']:text+='未确认实际打开录音。'
    elif not d['timed_armed']:
        text+='录音已启动，但未取得可核验的采样时钟。'
        if d['source_rate'] is not None:text+=f"本次请求采样率 {d['source_rate']} Hz（不是实际时钟证明）。"
    elif not d['draft_generated']:text+='已取得录音时钟但没有生成可核对的草稿；可能是没有完整句尾、识别未及时完成或其他本机拒绝，未定位原因。'
    elif not d['draft_taken']:text+='草稿未由本人领取。'
    elif not d['root_confirmed']:text+='草稿已领取，任务尚未确认。'
    q=d['quality']
    if q['result'] in QUALITY_TEXT:text+=' 本机听写状态：'+QUALITY_TEXT[q['result']]+'。'
    if q.get('arm_reason') in ARM_REASON_TEXT:
        text+=' 定时准入实际拒绝：'+ARM_REASON_TEXT[q['arm_reason']]+'。'
        if q.get('clock_state') in CLOCK_TEXT:text+=' 流时钟分类：'+CLOCK_TEXT[q['clock_state']]+'。'
    if q['signal']=='above_gate_without_pause':
        text+=' 录音能量持续高于原判定，未积累足够尾部静音；不等于已查明噪声或设备原因。'
    elif q['signal']=='below_voice_gate' and q['valid_frames']:
        text+=' 有效采样未达到原起声判定。'
    if not result['voice_release_known']:text+='麦克风释放尚未核实，请先确认设备状态。'
    c=result['counts']
    text+=f"\n本机记账：图片发送尝试 {c['files_attempted']}；模型判断请求尝试 {c['messages_attempted']}；点击提交 {'有' if c['input_submitted'] else '未确认'}。"
    if c['messages_attempted'] or c['files_attempted']:text+=' 回执与本机无网络诊断边界矛盾，不能认定成功。'
    return text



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


def rehearsal_dialog(Gtk):
    dlg=Gtk.MessageDialog(message_type=Gtk.MessageType.INFO,buttons=Gtk.ButtonsType.OK_CANCEL,
        text='无 Key 本机听写预演（不发图、不调用模型、不执行）')
    dlg.format_secondary_text('请本人点原宠上的麦克风，短说「点击按钮」，等听写草稿出现，领取后亲自核对固定目标并发送到本机。前置最长180秒；没有实际服务或输入权限。')
    try:return dlg.run()==Gtk.ResponseType.OK
    finally:dlg.destroy()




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
    diagnosis=safe_diagnosis(row.get('diagnosis'))
    if (diagnosis is None or row.get('stage') not in STAGES or row.get('reason') not in REASONS
            or row.get('mode')!='rehearsal'):return None
    # Rebuild a fixed data-free result; do not echo arbitrary child fields.
    return dict(kind='result',stage=row['stage'],reason=row['reason'],mode=row['mode'],diagnosis=diagnosis,counts={k:c[k] for k in sorted(fields|{'input_attempted','input_submitted','retired'})},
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


def show_result(Gtk,GLib,result):
    # Bounded and explicitly dismissible. The short-lived child has
    # already been retired; no live scope remains behind this dialog.
    dlg=Gtk.MessageDialog(message_type=Gtk.MessageType.INFO,buttons=Gtk.ButtonsType.CLOSE,
                          text='本次测试结果')
    dlg.format_secondary_text(result_text(result))
    timer=GLib.timeout_add_seconds(25,lambda:(dlg.response(Gtk.ResponseType.CLOSE),False)[1])
    try:dlg.run()
    finally:
        if GLib.MainContext.default().find_source_by_id(timer):GLib.source_remove(timer)
        dlg.destroy()


def parent(model,asr_deps,voice_native_libs=None,*,rehearsal=False):
    # Before importing GTK, enforce the original
    # Linux native renderer's current XWayland display and disable core dumps.
    if rehearsal is not True:return 2
    no_core();root=private_root()
    verify_voice_assets(model,asr_deps,voice_native_libs)
    from desktop.native.linux_overlay import prepare_startup, local_origin, KEY
    runner=prepare_startup()
    from gi.repository import GLib,Gtk
    if not rehearsal_dialog(Gtk):return 2
    status=Gtk.Window(title='虚空叩问 · 正在准备本次测试')
    status.add(Gtk.Label(label='正在准备无Key本机预演。'))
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
              '--voice-model',str(model.resolve(strict=True)),'--control-fd',str(ww),'--stop-fd',str(sr),'--local-rehearsal'],
              env=env,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
              pass_fds=(ww,sr),start_new_session=True,cwd=str(Path(__file__).resolve().parents[2]))
            os.close(ww);ww=-1;os.close(sr);sr=-1
            # Explicit local-only startup handshake; no credential field.
            assert proc.stdin is not None
            try:
                handoff=b'{"rehearsal":true}\n'
                proc.stdin.write(handoff);proc.stdin.flush()
                handoff=None
            finally:proc.stdin.close()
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
            timer=GLib.timeout_add_seconds(int(PREP_SECONDS+10),lambda:(Gtk.main_quit(),False)[1])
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
    try:show_result(Gtk,GLib,result)
    except Exception:pass
    if result is None:
        print('未取得完整本机诊断回执；先核对释放与阶段，不重试。',flush=True);return 2
    counts=result['counts']
    result['batch_verified']=False  # this diagnostic has no real batch
    local_ok=(rehearsal and result['mode']=='rehearsal' and result['reason']=='rehearsal_complete'
        and result['diagnosis']['root_confirmed'] and result['voice_release_known'] and result['child_exit']==0
        and all(counts[k]==0 for k in ('model_decisions','files_attempted','messages_attempted','files_replies','messages_replies'))
        and not counts['input_attempted'] and not counts['input_submitted'] and counts['retired']
        and all(result[k]==0 for k in ('owned_posts','owned_presses','owned_releases','owned_clicks')))
    result['local_rehearsal_verified']=bool(local_ok)
    print(json.dumps(result,ensure_ascii=False,sort_keys=True),flush=True)
    return 0 if local_ok else 2


class LocalOnlyGateway:
    """Never executes a model call. Only compatibility for old Host reset."""
    is_team_mode=False
    def ask(self,*_args,**_kwargs):raise PermissionError('local voice goal only')
    def reset(self):pass
    def reset_task(self,*_args):pass


def worker(model,fd,stop_fd,*,rehearsal=False):
    # No real mode exists in this diagnostic candidate, even by invoking
    # the worker directly. Reject before startup/credential read.
    if rehearsal is not True:raise PermissionError('local rehearsal only')
    no_core()
    from .private_fixture_x11 import require_private_xvfb
    require_private_xvfb()
    home=Path.home()
    root=private_root()
    if home.parent!=root or stat.S_IMODE(home.stat().st_mode)!=0o700 or sys.stdin.isatty():
        raise RuntimeError('private short-lived process required')
    raw=sys.stdin.buffer.readline(2048)
    if not raw.endswith(b'\n') or len(raw)>=2048:
        raise RuntimeError('local-only handshake required')
    intake=json.loads(raw);raw=None
    if intake!={'rehearsal':True}:raise RuntimeError('local rehearsal cannot accept credentials')
    intake=None
    from desktop.assistant import Assistant
    from desktop.dsh_visual.pet_scope import Platform,ScopeAccess
    from desktop.dsh_visual.scope_relay import LoopbackReceiver
    from desktop.host import Host,make_server
    from desktop.voice.local_asr import LocalASR
    from .owned_xvfb_window import Window
    from .owned_window_readback import OwnedBoundary
    from .local_voice_goal import LocalVoiceRootGate
    with Window() as native:
        OwnedBoundary(native)  # identity only; no frame/click method is exposed
        gate_ref=[];birth_ref=[False]
        asr=LocalASR(model);asr.validate()
        p=Platform();p.focus_delay=0;p.owned_window_only=True
        def forbidden():raise PermissionError('local rehearsal has no screen or input permission')
        p.open=forbidden;p.screen_lease=nullcontext
        # Required only by the original scope constructor for the narrow
        # voice gate. PetPreview is disabled before HTTP starts; even if a
        # new route attempted to open the target, it cannot get a screen.
        p.destination=LoopbackReceiver(1)
        local_until=time.monotonic()+PREP_SECONDS
        def remaining():return max(0.,local_until-time.monotonic())
        def report():
            return dict(model_decisions=0,files_attempted=0,messages_attempted=0,
                files_replies=0,messages_replies=0,input_attempted=False,input_submitted=False,retired=True)
        app=Assistant(home/'state.sqlite3')
        class VoiceBatchHost(Host):
            def snapshot(self,*,native=False):
                state=super().snapshot(native=native)
                state['localVoiceRoot']=True;state['localVoiceGoal']=GOAL
                state['localVoiceStarted']=bool(gate_ref and gate_ref[0]._started)
                if gate_ref:
                    d=gate_ref[0].diagnosis()
                    state['localVoiceGuide']=dict(stage=stage_of(d,attempt=self._pet_preview.attempt),
                        remainingSeconds=int(remaining()+.999),rehearsal=rehearsal,
                        rejection=d['rejection'],sourceRate=d['source_rate'],timedArmed=d['timed_armed'],captureOpened=d['capture_opened'],quality=safe_quality(d['quality']))
                return state

            def command(self,payload):
                if gate_ref:
                    result=gate_ref[0].command(payload)
                    if result is not None:
                        if rehearsal and result is True and payload.get('kind')=='text':
                            with self.lock:self.detail='无Key本机听写与任务确认已完成；没有视觉权限、发送模型或操作输入。'
                        return result
                return super().command(payload)
        host=VoiceBatchHost(app,dsh=LocalOnlyGateway(),dsh_project_name='本次私有虚构视觉',
                            scope_access=ScopeAccess(p,frozenset({'input'})))
        def remember_birth(owner,task):
            if not gate_ref or not gate_ref[0].bound(owner,task):return False
            if remaining()<=0:return False
            birth_ref[0]=True;return True
        gate=LocalVoiceRootGate(host,asr,goal=GOAL,bind=remember_birth)
        gate_ref.append(gate)
        # HTTP dispatch for private preview goes directly to PetPreview,
        # not Host.command. Disable that owner BEFORE first page in rehearsal.
        # The forbidden backend is a second independent no-screen veto.
        host._pet_preview.enabled=False
        with make_server(host) as server:
            serve=Thread(target=server.serve_forever,daemon=True);serve.start()
            try:
                send_status(fd,dict(kind='ready',origin=server.origin,token=server.token))
                reason='local_timeout'
                while remaining()>0:
                    d=gate.diagnosis()
                    a=host._pet_preview.attempt
                    if d['root_confirmed']:
                        reason='rehearsal_complete';time.sleep(1.5);break
                    t=gate.voice._thread
                    if gate._started and not d['draft_generated'] and t is not None and not t.is_alive():
                        reason='voice_failed';break
                    reason='local_timeout'
                    if select.select([stop_fd],[],[],.05)[0]:
                        signal_bytes=os.read(stop_fd,64)
                        if not signal_bytes:reason='native_closed';break
                        if set(signal_bytes)!={ord('M')}:reason='native_revoked';break
                        # Initial document load mute is before any capture.
                        # All later native lifecycle/mute signals revoke.
                        if gate._started:
                            reason='native_revoked';gate.cancel();host.stop_current();break
            finally:
                a=host._pet_preview.attempt
                terminal=a.visual_terminal if a else None
                voice_confirmed=birth_ref[0]
                diagnosis=gate.diagnosis()
                final_stage=stage_of(diagnosis,attempt=a)
                gate.cancel()
                host.begin_shutdown(wait_for_voice=True)
                server.shutdown();serve.join(2)
            stage=gate.voice.view()['stage']
            released=(not gate._started or gate._released_capture()) and stage in ('off','error','expired')
            send_status(fd,dict(kind='result',counts=report(),terminal=terminal,
                                mode='rehearsal',stage=final_stage,reason=reason,diagnosis=diagnosis,
                                voice_confirmed=voice_confirmed,voice_release_known=bool(released),
                                owned_posts=native.posts,owned_presses=native.presses,
                                owned_releases=native.releases,owned_clicks=native.clicks))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--voice-model',type=Path,required=True)
    p.add_argument('--asr-deps',type=Path,help='already verified isolated dependency directory')
    p.add_argument('--voice-native-libs',type=Path,help='already verified explicit PortAudio library directory (optional)')
    p.add_argument('--local-rehearsal',action='store_true',help='local user-started dictation and task confirmation only, no Key, screen, model or input')
    p.add_argument('--check-assets',action='store_true',help='verify the fixed public cache and executable presence only; no window, mic, key or API')
    p.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    p.add_argument('--control-fd',type=int,help=argparse.SUPPRESS)
    p.add_argument('--stop-fd',type=int,help=argparse.SUPPRESS)
    args=p.parse_args()
    try:
        if not args.local_rehearsal and not args.check_assets:
            print('此候选仅允许 --local-rehearsal 或 --check-assets；不启用真实服务。');return 2
        if args.check_assets:
            if args.worker:return 2
            verify_voice_assets(args.voice_model,args.asr_deps,args.voice_native_libs)
            private_root()
            if not all(shutil.which(name) for name in ('Xvfb','xvfb-run','node')):return 2
            print(json.dumps(dict(public_assets_verified=True,private_tmpfs=True,executables_present=True,window=0,mic=0,api=0)))
            return 0
        if args.worker:
            if args.control_fd is None or args.stop_fd is None:return 2
            worker(args.voice_model,args.control_fd,args.stop_fd,rehearsal=args.local_rehearsal)
            return 0
        # Local-only diagnostic, never automatic or a regular Host CLI.
        return parent(args.voice_model,args.asr_deps,args.voice_native_libs,rehearsal=args.local_rehearsal)
    except Exception:
        # Never disclose actual error/credential, endpoint secret or user path.
        if not args.worker:print('本机启动未完成，请核对状态，不要自动重试。',flush=True)
        return 2

if __name__=='__main__':raise SystemExit(main())
