"""One explicit local continuous recognition preview in the original native pet.

No model, credential, real DSH, screen scope, system action, file output or
speech transcript persistence. Honest labels: local recognition only, not
AI conversation or computer control. The person starts the native mic once;
optional actual verified local KWS; without it, the explicit mic gesture
is direct attention for this QA-only local recognition.
"""
import argparse
import json
from pathlib import Path
import resource
import subprocess
import sys
import time
from tempfile import TemporaryDirectory

from desktop.assistant import Assistant
from desktop.assistant.continuous_voice import ContinuousFixtureSession
from desktop.host import Host,make_server,serve_native,_prepare_native
from desktop.voice.continuous import ContinuousSpeechSource,_REASONS
from desktop.voice.local_asr import LocalASR
from desktop.voice.local_kws import LocalKWS
from desktop.voice.mic import LOCAL_WAKE_PREVIEW_LIMIT, SESSION_LIMIT


def prepare_local_session(core,asr,kws=None,*,direct_local_listen=False):
    """One actual ASR/Capture source, starts ONLY via native voice_capture."""
    if type(asr) is not LocalASR or kws is not None and type(kws) is not LocalKWS:
        raise ValueError('verified local recognition resources required')
    asr.validate()
    if kws is not None:kws.validate()
    sources=[]
    wake_preview=kws is not None
    seconds=LOCAL_WAKE_PREVIEW_LIMIT if wake_preview else SESSION_LIMIT
    session=ContinuousFixtureSession(core,authorized=True,mode='chat',evidence='ordered_pcm',
        local_only=True,kws_ready=kws is not None,decide=None,allows=lambda *_:False,
        direct_local_listen=direct_local_listen,
        capture_seconds=seconds,idle_seconds=5. if wake_preview else None,local_acoustic_attention=wake_preview,
        idle_standby_source=(lambda token,guard:sources[0].standby_if(token,guard)) if wake_preview else None,
        diagnostic_view=lambda:sources[0].diagnostic_view() if sources else None,
        source_current=lambda token,u:sources[0].current(token,u) if sources else False,
        ordered_scope_current=lambda token,scope:sources[0].ordered_scope_current(token,scope) if sources else False,
        start_source=lambda until:sources[0].start(authorized=True,seconds=seconds,deadline=until) if sources else None,
        stop_source=lambda:sources[0].stop() if sources else False,
        join_source=lambda timeout:sources[0].join(timeout) if sources else True,
        release_known=lambda:sources[0].release_known if sources else None,
        standby_source=lambda token:sources[0].standby(token) if sources else False,
        attend_source=lambda token:sources[0].attend(token) if sources else False)
    src=ContinuousSpeechSource(decode=asr.decode_pcm16,read_mode='ordered_pcm',chat_only=True,diagnostics=True,
        local_wake_preview=wake_preview,
        detect_wake=None if kws is None else kws.find_pcm16,
        on_wake=None if kws is None else session.on_wake,on_open=session.on_open,on_onset=session.on_onset,
        on_final=session.on_final,on_incomplete=session.on_incomplete,on_retire=session.on_retire)
    sources.append(src)
    return session,src


def memory_root():
    root=Path('/dev/shm')
    if root.is_symlink() or not root.is_dir():raise RuntimeError('private memory profile required')
    result=subprocess.run(['/usr/bin/stat','-f','-c','%T',str(root)],capture_output=True,text=True,check=True)
    if result.stdout.strip()!='tmpfs':raise RuntimeError('private memory profile required')
    return root


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model-dir',type=Path,required=True)
    p.add_argument('--wake-model-dir',type=Path)
    p.add_argument('--check-assets',action='store_true',help='validate pinned local models; no window, mic, API')
    p.add_argument('--local-preview',action='store_true',help='original native pet, explicit local recognition only')
    a=p.parse_args()
    if sys.platform!='linux' or a.local_preview==a.check_assets:return 2
    try:
        root=memory_root()
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        asr=LocalASR(a.model_dir);asr.validate()
        kws=LocalKWS(a.wake_model_dir) if a.wake_model_dir else None
        if kws is not None:kws.validate()
        if a.check_assets:
            print(json.dumps(dict(asr_verified=True,kws_verified=kws is not None,private_memory_profile=True,
                                  window=0,mic=0,model=0,screen=0,input=0)));return 0
        runner=_prepare_native()
        from gi.repository import GLib,Gtk
        with TemporaryDirectory(prefix='kw-local-recognition-',dir=root) as folder:
            core=Host(Assistant(Path(folder)/'state.sqlite3'))
            session,src=prepare_local_session(core,asr,kws,direct_local_listen=kws is None)
            print('原生小黑球本地连续识别验证（没有AI答复、发图或操作）。请本人先点麦克风开启一次。'+
                  ('本次真实本地唤醒验证最多90秒，先安静约1秒待命，说「你好，叩问」后不接指令，等待约6秒回待命，再说同样唤醒词。无需再点击。声学命中而文本不一致只可唤醒注意力，不采纳同句指令。' if kws is not None
                   else '本次没有唤醒模型；明确开麦后直接进入本地识别测试，不用再次点球。等待提示可说话后开始，随后可连续说多句，无需领取或发送；本次实际监听最多30秒。'),flush=True)
            returned=False
            def run(server):
                end=GLib.timeout_add_seconds(275 if kws is not None else 215,lambda:(Gtk.main_quit(),False)[1])
                finished_at=[None]
                def close_after_result():
                    current=session.view()
                    if current['status'] in ('source_retired','expired','withdrawn','owner_changed','unconfirmed'):
                        if finished_at[0] is None:finished_at[0]=time.monotonic()
                        elif time.monotonic()-finished_at[0]>=8:
                            Gtk.main_quit();return False
                    return True
                health=GLib.timeout_add(200,close_after_result)
                try:return runner(server)
                finally:
                    for timer in (end,health):
                        if GLib.MainContext.default().find_source_by_id(timer):GLib.source_remove(timer)
            try:
                with make_server(core) as server:serve_native(server,run)
                returned=True
            finally:
                session.withdraw()
                joined=session.shutdown_confirmed(3)
                state=session.view()
                # Reconstruct only fixed stage/count booleans; no transcripts,
                # raw audio, user paths, URLs, credentials, error text.
                result=dict(native_returned=returned,kws_verified=kws is not None,
                    source_opened=state['sourceOpened'],local_complete_utterances=state['localFinals'],
                    acoustic_wakes=state['acousticWakes'],idle_returns=state['idleReturns'],
                    acoustic_followups=state['acousticFollowups'],target_kouwen_wakes=state['targetWakes'],
                    target_kouwen_idle_returns=state['targetIdleReturns'],
                    local_capture_joined=joined,release_known=src.release_known,
                    evidence="ordered_pcm",source_reason=src.reason if src.reason in _REASONS else None,
                    local_diagnostic=src.diagnostic_view(),live_model=0,screen=0,input=0,transcript_persistence=0)
                print(json.dumps(result,ensure_ascii=False,sort_keys=True),flush=True)
        verified=(result['target_kouwen_wakes']>=2 and result['target_kouwen_idle_returns']>=1
                  and result['local_diagnostic']['attentionAccepted']==0
                  if kws is not None else result['local_complete_utterances']>=2)
        return 0 if returned and joined and verified else 2
    except Exception:
        print('本地连续识别未完成。没有切换录音模式、模型或电脑操作。',flush=True);return 2


if __name__=='__main__':raise SystemExit(main())
