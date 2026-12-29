"""Explicit natural speech -> original DSH task (read-only optional tools).

Factory only: no device is opened until the real local mic command. The
private model/search relay is separately configured by a trusted owner.
Ordinary complete goals are not routed through a hardcoded intent classifier.
"""
from desktop.assistant.continuous_voice import ContinuousFixtureSession
from desktop.assistant.dsh import DshGateway
from desktop.voice.continuous import ContinuousSpeechSource,_REASONS
from desktop.voice.local_asr import LocalASR
from desktop.voice.local_kws import LocalKWS
from desktop.voice.mic import LOCAL_WAKE_PREVIEW_LIMIT,CAPTURE_FAILURE_KINDS


def prepare_natural_session(core,asr,kws,*,idle_seconds=5.):
    if (type(core.dsh) is not DshGateway or not core.dsh.is_natural_dsh or
            type(asr) is not LocalASR or type(kws) is not LocalKWS):
        raise ValueError('exact bounded natural DSH relay and local voice models required')
    asr.validate();kws.validate()
    sources=[]
    session=ContinuousFixtureSession(core,authorized=True,mode='chat',evidence='ordered_pcm',
        natural_dsh=True,kws_ready=True,local_acoustic_attention=True,decide=None,
        allows=lambda mode,kind,text,task:mode=='chat' and kind=='chat',
        capture_seconds=LOCAL_WAKE_PREVIEW_LIMIT,idle_seconds=idle_seconds,
        diagnostic_view=lambda:sources[0].diagnostic_view() if sources else None,
        source_current=lambda token,u:sources[0].current(token,u) if sources else False,
        ordered_scope_current=lambda token,scope:sources[0].ordered_scope_current(token,scope) if sources else False,
        start_source=lambda until:sources[0].start(authorized=True,seconds=LOCAL_WAKE_PREVIEW_LIMIT,deadline=until) if sources else None,
        stop_source=lambda:sources[0].stop() if sources else False,
        join_source=lambda timeout:sources[0].join(timeout) if sources else True,
        release_known=lambda:sources[0].release_known if sources else None,
        standby_source=lambda token:sources[0].standby(token) if sources else False,
        idle_standby_source=lambda token,guard:sources[0].standby_if(token,guard) if sources else False,
        attend_source=lambda token:sources[0].attend(token) if sources else False)
    src=ContinuousSpeechSource(decode=asr.decode_pcm16,read_mode='ordered_pcm',chat_only=True,
        local_wake_preview=True,diagnostics=True,detect_wake=kws.find_pcm16,
        on_wake=session.on_wake,on_open=session.on_open,on_onset=session.on_onset,
        on_final=session.on_final,on_incomplete=session.on_incomplete,on_retire=session.on_retire)
    sources.append(src)
    return session,src


def _key_dialog(Gtk,*,multi_roots=False):
    """A person supplies this session's credential in a masked native dialog."""
    dialog=Gtk.Dialog(title='叩问 · 本次真实语音委托',flags=Gtk.DialogFlags.MODAL)
    from desktop.native.vis_theme import skin_dialog
    skin_dialog(Gtk,dialog)
    dialog.add_button('取消',Gtk.ResponseType.CANCEL)
    dialog.add_button('同意本次范围并开始',Gtk.ResponseType.OK)
    scope=('本批可跨新的委托：整个批次最多3个已接受的完整用户轮（包括新委托、改口及已接受后撤回）；不按新委托重新计数。'
           if multi_roots else '本批仅同一委托最多3个完整用户轮（包括改口）。')
    stop=('停止当前任务后返回本地待命，只有再次真实唤醒且有剩余额度才接纳新委托。'
          if multi_roots else '停止任务后本批不再接纳新委托。')
    label=Gtk.Label(label='本次仅将本人明确唤醒后完整语音转写交给 DeepSeek；模型可自主回答、规划或选择已获准的一次公开网页搜索。\n'
        +scope+' 6次 Messages 尝试、3次 Search 尝试，每次模型输出请求上限1024、关闭推理。可能计费，并非金额保证。\n'
        '口述转写、模型生成的搜索词及查询来源可由官方 DeepSeek 处理、保留，按平台政策可能去标识后用于训练或评估。不要口述密码、个人隐私或他人秘密；本机筛选不保证识别所有敏感内容。\n'
        '不上传原音、不读屏或文件、不操作电脑、不访问任意URL、不自动重试。'+stop+'关麦立即撤销本次语音和相关任务。\n'
        +('本次总批最多150秒，实际本机麦最多90秒，不跨重启；旧已送达的请求无法保证撤销。\n' if multi_roots else '')+
        '仅在你已明确同意这次真实API测试时，输入本机密钥。密钥只在本次本机中继内存使用。')
    label.set_line_wrap(True);label.set_max_width_chars(64);label.set_xalign(0)
    area=dialog.get_content_area();area.set_spacing(12);area.set_border_width(14);area.pack_start(label,True,True,0)
    selected=None
    if multi_roots:
        selected=Gtk.CheckButton(label='本人另行同意：同一有限批次可跨新委托，所有额度共享。')
        selected.set_active(False);area.pack_start(selected,False,False,0)
    entry=Gtk.Entry();entry.set_visibility(False);entry.set_input_purpose(Gtk.InputPurpose.PASSWORD)
    entry.set_placeholder_text('DeepSeek API Key（仅本机）');area.pack_start(entry,False,False,0)
    dialog.set_default_response(Gtk.ResponseType.CANCEL)
    dialog.show_all();entry.grab_focus()
    value=None
    try:
        if dialog.run()==Gtk.ResponseType.OK and (selected is None or selected.get_active() is True):
            value=entry.get_text().strip()
            # Do not expose a credential in an exception, validation message
            # or stdout. Actual validity is never probed before a real turn.
            if not value or len(value)>512 or not value.isascii() or any(not 33<=ord(c)<=126 for c in value):
                value=None
        return value
    finally:
        entry.set_text('');entry.hide();dialog.destroy()


def _check_runtime(node_root):
    import json, shutil
    from pathlib import Path
    from desktop.assistant.dsh import _selected_node,_AGENT_PACKAGE
    if node_root is not None:_selected_node(node_root)
    elif shutil.which('node') is None:raise ValueError('Node runtime missing')
    lock=json.loads((_AGENT_PACKAGE/'package-lock.json').read_text())
    for name in ('@deepseek-ai/dsh','@deepseek-ai/dsh-sdk-client','@deepseek-ai/dsh-web',
                 '@deepseek-ai/dsh-tool-web','@deepseek-ai/dsh-web-deepseek-api'):
        expected=lock['packages']['node_modules/'+name]['version']
        pkg=(_AGENT_PACKAGE/'node_modules'/name/'package.json')
        actual=json.loads(pkg.read_text())
        if actual.get('name')!=name or actual.get('version')!=expected:
            raise ValueError('locked DSH packages missing')


_SOURCE_COUNTS=("validFrames","voicedFrames","quietFrames","maxConsecutiveQuiet",
                "quietGatePasses","onsets","segments","decodeStarted","decodeAccepted","incompleteCount")
# Actual _Utterance.feed / _no_final reasons, separate from source retirement.
_INCOMPLETE_REASONS=frozenset(("short","too_long","no_wake","invalid_text","empty","decode_failed"))


def _observed_count(value):
    return value if type(value) is int and 0<=value<2**31 else None


def _observed_reason(value,allowed):
    return value if type(value) is str and value in allowed else None


def _local_source_diagnostic(src):
    # Read the already maintained aggregate once; no additional capture,
    # decoder, event observer or raw source data. Default to unknown, never
    # infer zero or relay unexpected fields / exception text.
    try:raw=src.diagnostic_view()
    except Exception:raw=None
    if type(raw) is not dict:raw={}
    result={name:_observed_count(raw.get(name)) for name in _SOURCE_COUNTS}
    result["incompleteReason"]=_observed_reason(raw.get("incompleteReason"),_INCOMPLETE_REASONS)
    result["retireReason"]=_observed_reason(raw.get("retireReason"),_REASONS)
    result["captureFailureKind"]=(_observed_reason(raw.get("captureFailureKind"),CAPTURE_FAILURE_KINDS)
                                  if result["retireReason"]=="capture_failed" else None)
    return result


def _termination_summary(access,session,src,*,returned,joined,groups_reaped):
    # The existing end-of-QA aggregate, with a bounded content-free
    # diagnostic projection. Not a renderer/HTTP or persistent log route.
    state=session.view()
    return dict(native_returned=returned,source_opened=state['sourceOpened'],source_joined=joined,
        release_known=src.release_known,worker_groups_inactive=groups_reaped,complete_local_utterances=state['localFinals'],
        acoustic_wakes=state['acousticWakes'],idle_returns=state['idleReturns'],
        acoustic_followups=_observed_count(state.get('acousticFollowups')),
        target_kouwen_wakes=_observed_count(state.get('targetWakes')),
        target_kouwen_idle_returns=_observed_count(state.get('targetIdleReturns')),
        local_diagnostic=_local_source_diagnostic(src),
        host_accepted_replies=state['naturalReplies'],host_failed_replies=state['naturalFailures'],
        real_model_search_wire=access.report(),raw_audio_sent=0,screen=0,input=0,
        host_accepted_turns=state['naturalAcceptedTurns'],
        termination_diagnostics=access.termination_diagnostics())


def main():
    # No startup path ever opens actual recording or sends a model request.
    # Only a fresh explicit operator-approved invocation and native confirmation
    # can provision the real model/search relay; this is not a default product mode.
    import argparse,json,os,resource,sys,time
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from desktop.assistant import Assistant
    from desktop.assistant.natural_dsh import NaturalDshAccess
    from desktop.host import Host,make_server,serve_native,_prepare_native
    from desktop.qa.native_continuous_local_recognition import memory_root
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model-dir',type=Path,required=True)
    p.add_argument('--wake-model-dir',type=Path,required=True)
    p.add_argument('--node-root',type=Path)
    selection=p.add_mutually_exclusive_group(required=True)
    selection.add_argument('--check-assets',action='store_true',help='no window, key, microphone or API')
    selection.add_argument('--confirmed-live-preview',action='store_true',help='only after explicit approval for this single-root bounded real batch')
    selection.add_argument('--confirmed-live-multi-root-preview',action='store_true',
                           help='separate new approval required; all roots share the existing batch limits')
    a=p.parse_args()
    if sys.platform!='linux':return 2
    key=None
    try:
        root=memory_root()
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        asr,kws=LocalASR(a.model_dir),LocalKWS(a.wake_model_dir)
        asr.validate();kws.validate();_check_runtime(a.node_root)
        if a.check_assets:
            print(json.dumps(dict(asr_verified=True,kws_verified=True,locked_runtime=True,private_tmpfs=True,
                                  window=0,mic=0,api=0,screen=0,input=0)));return 0
        runner=_prepare_native()
        from gi.repository import Gtk,GLib
        # User alone supplies the actual secret after the explicit scope.
        key=_key_dialog(Gtk,multi_roots=a.confirmed_live_multi_root_preview) if a.confirmed_live_multi_root_preview else _key_dialog(Gtk)
        if key is None:
            print('未确认本次批次或没有有效本机密钥。未启麦、未调用 API。',flush=True)
            return 2
        print('本次文字与公开搜索范围已确认，正在准备原生小黑球；麦克风仍由本人开启。',flush=True)
        with TemporaryDirectory(prefix='kw-natural-dsh-',dir=root) as folder:
            old_temp={k:os.environ.get(k) for k in ('TMPDIR','TEMP','TMP')}
            for k in old_temp:os.environ[k]=folder
            try:
                with NaturalDshAccess(key,deadline=time.monotonic()+150,confirmed=True,
                                      search_allowed=True,max_turns=3,allow_new_roots=a.confirmed_live_multi_root_preview,
                                      confirmed_new_roots=a.confirmed_live_multi_root_preview) as access:
                    key=None  # Only the bounded private Python relay retains the key.
                    gateway=DshGateway('offline-fixture',fixture_port=access.port,
                        runtime_root=a.node_root,native_text_only=True,natural_access=access)
                    core=Host(Assistant(Path(folder)/'state.sqlite3'),dsh=gateway,dsh_text_only=True)
                    session,src=prepare_natural_session(core,asr,kws)
                    with core.lock:
                        core.detail='已准备此次真实 DSH 文字与公开搜索；麦克风默认关闭。本人开启后可本地喊名，再自然委托。没有电脑操作授权。'
                    returned=False
                    def run(server):
                        end=GLib.timeout_add_seconds(150,lambda:(Gtk.main_quit(),False)[1])
                        finished=[None]
                        def health():
                            s=session.view()
                            if s['status'] in ('source_retired','expired','withdrawn','owner_changed','unconfirmed'):
                                if finished[0] is None:finished[0]=time.monotonic()
                                elif time.monotonic()-finished[0]>=8:Gtk.main_quit();return False
                            return True
                        timer=GLib.timeout_add(200,health)
                        try:return runner(server)
                        finally:
                            for item in (end,timer):
                                if GLib.MainContext.default().find_source_by_id(item):GLib.source_remove(item)
                    try:
                        with make_server(core) as server:serve_native(server,run)
                        returned=True
                    finally:
                        session.withdraw()
                        core.begin_shutdown(wait_for_voice=True)
                        joined=session.shutdown_confirmed(3)
                        groups_reaped=gateway.natural_shutdown_confirmed(3)
                        summary=_termination_summary(access,session,src,returned=returned,
                                                      joined=joined,groups_reaped=groups_reaped)
                        print(json.dumps(summary,ensure_ascii=False,sort_keys=True),flush=True)
                return 0 if returned and joined and groups_reaped and summary["host_accepted_replies"]>=1 else 2
            finally:
                for k,v in old_temp.items():
                    if v is None:os.environ.pop(k,None)
                    else:os.environ[k]=v
    except Exception:
        # A true attempted request may be unknown. Never retry or expose
        # the raw exception, provider text, credential or private path.
        print('本次语音委托未完整核实。可能已发送的请求不会自动重试。',flush=True)
        return 2
    finally:
        key=None


if __name__=='__main__':raise SystemExit(main())
