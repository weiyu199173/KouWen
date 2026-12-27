"""Same original official DSH alpha.2 credential service, full desktop lane.

Only the original RootIntent/Proposal and actual native desktop Task bind this
private transport. The trusted NativeDesktopCapability has already masked the
actual frame and holds the permission. No Key, raw images on disk, Files or
new provider/session; one protected image per actual source ordinal.
"""
import base64
import hashlib
import json
import os
import re
import secrets
import socket
import stat
import struct
import threading
import time

from desktop.assistant import delegation
from desktop.assistant.official_root_model import OfficialRootModelLink,_identity,_remove,_take,_pairs
from desktop.assistant.official_desktop_link import _json,_mac
from desktop.assistant.root_intent import RootIntent,RootProposal
from .full_desktop import DesktopDecision
from .desktop_policy import CORRECTABLE_REVIEW_REASONS
from .registered_app import valid_app_choices,RegisteredDesktopApps,is_app_open
from .freefall_native import NativeUnavailable

DESKTOP_PROMPT='You are the visual computer-use capability of the same KouWen user task, not a separate assistant. Read the supplied protected desktop image and literal goal. Blacked-out regions are off-limits; never infer or recover secrets. Observe the original image pixel dimensions. For a low-risk user-authorized action, return one canonical Freefall line: move x y, click x y, double x y, rightclick x y, drag x1 y1 x2 y2, scroll x y dx dy, press ctrl+tab (or another real key chord), type "text". No shell commands, scripts, external tools or invented results. With a previous submitted action, independently assess the new image: previous is verified, not_applied, or unknown. If unknown, return needs_user; never blindly repeat. On the first observation previous is none. A reviewRefusal is a local, proven no-input refusal of a prior proposal, not an attempt or authority. Use the new image to choose a different permitted action or needs_user. Never repeat or bypass a protected target, infer blacked-out pixels, or type into an unproven keyboard focus. If no keyboard focus is available, use a visible unmasked application launcher or control. Only when availableApps is present for a current expressly authorized application task, use the native Freefall form open \"exact-registered-id.desktop\" selecting an exact id from that actual directory. No path, folder, argument, URL, arbitrary executable or unlisted app. A submitted open is an OS activation request; verify the requested application from a later actual image and the local afterAppFocus witness (matched/not_matched/unknown); without matched do not claim success or issue more input. If reviewRefusal is app_already_focused, inspect the image without reopening. observeOnly means no action whatsoever: return done or needs_user from the image. existingFocusOnly permits only the exact selected registered-app open form to focus an already existing window, never any keyboard, pointer, or new app launch. The history is a complete recent suffix of the original local task action ledger; earlierRetained counts earlier locally retained actions and earlierVerified/earlierNotApplied describe their actual readback state. Do not invent their details. If the task is satisfied return done with a concise factual summary in the user language. For sensitive, irreversible, financial, external communication, credentials or ambiguously authorized actions return needs_user with a concise explanation before input. Return only JSON with exactly kind (action, done, needs_user), previous, command (one line for action; otherwise empty), summary.'
_DOMAIN='kouwen-root-desktop-visual';_KIND='root-desktop-visual'

# Closed vocabulary only: never disclose a provider body, command, image,
# original task, path, error text, HTTP response, credentials or peer identity.
DESKTOP_PROVIDER_FAILURES=frozenset({
    'provider_scope_retired','provider_body_invalid','provider_observation_old',
    'provider_socket_unconfirmed','provider_peer_unconfirmed','provider_body_transfer',
    'provider_ready_unconfirmed','provider_owner_unconfirmed','provider_result_unconfirmed',
    'provider_claim_unconfirmed','provider_authorization_unconfirmed','provider_body_unconfirmed',
    'provider_tls_unconfirmed','provider_permit_unconfirmed','provider_response_unconfirmed',
    'provider_decision_invalid',
})


class DesktopProviderUnavailable(NativeUnavailable):
    def __init__(self,reason):
        self.reason=reason if reason in DESKTOP_PROVIDER_FAILURES else 'provider_result_unconfirmed'
        super().__init__(self.reason)


def provider_failure_reason(error):
    return error.reason if type(error) is DesktopProviderUnavailable and error.reason in DESKTOP_PROVIDER_FAILURES else None



def _digest(body):return hashlib.sha256(body if type(body) is bytes else body.encode()).hexdigest()


def _body(goal,png,facts,history):
    if (type(goal) is not str or not goal.strip() or type(png) is not bytes or not 33<=len(png)<=8*1024*1024
            or png[:8]!=b'\x89PNG\r\n\x1a\n' or png[8:16]!=b'\x00\x00\x00\rIHDR' or type(facts) is not dict or type(history) is not tuple or
            not {'width','height','ordinal','after_action'}<=set(facts)<={'width','height','ordinal','after_action','review_refusal','available_apps','after_app_focus','observe_only','existing_focus_only'} or
            ('observe_only' in facts and (facts['observe_only'] is not True or facts['after_action'] or history or 'available_apps' in facts or 'existing_focus_only' in facts)) or
            ('existing_focus_only' in facts and (facts['existing_focus_only'] is not True or any(not is_app_open(h.get('command')) for h in history if type(h) is dict))) or
            ('after_app_focus' in facts and (facts['after_app_focus'] not in ('matched','not_matched','unknown') or not facts['after_action'] or not history or type(history[-1]) is not dict or not is_app_open(history[-1].get('command')))) or
            ('available_apps' in facts and not valid_app_choices(facts['available_apps'])) or
            ('review_refusal' in facts and (type(facts['review_refusal']) is not str or facts['review_refusal'] not in CORRECTABLE_REVIEW_REASONS)) or any(type(facts[k]) is not int or facts[k]<=0 or facts[k]>=2**53 for k in ('width','height','ordinal'))
            or facts['width']*facts['height']>16_000_000 or struct.unpack('>II',png[16:24])!=(facts['width'],facts['height']) or
            type(facts['after_action']) is not bool or type(history) is not tuple):raise NativeUnavailable('desktop visual body not admitted')
    for i,h in enumerate(history):
        if (type(h) is not dict or set(h)!={'state','command'} or h['state'] not in ('submitted','readback_verified','readback_not_applied')
                or h['state']=='submitted' and i!=len(history)-1 or type(h['command']) is not str or not h['command'].strip() or len(h['command'].encode())>16000):
            raise NativeUnavailable('desktop visual receipt history invalid')
    if facts['after_action']!=(bool(history) and history[-1]['state']=='submitted'):raise NativeUnavailable('desktop readback context invalid')
    # Keep the entire original command/receipt history in the trusted task
    # process (and actual state-only receipts in its SQLite journal). Select
    # a whole newest suffix by REAL wire bytes, not an arbitrary entry count;
    # never silently drop its last submitted action. Explicit counters say
    # exactly how many earlier actions are still retained locally.
    total=len(history);earlier_verified=sum(h['state']=='readback_verified' for h in history)
    earlier_not_applied=sum(h['state']=='readback_not_applied' for h in history)
    kept=[];encoded_png=base64.b64encode(png).decode('ascii')
    def prompt_for(rows,verified,not_applied):
        return _json(dict(goal=goal,width=facts['width'],height=facts['height'],afterAction=facts['after_action'],
            totalActions=total,earlierRetained=total-len(rows),earlierVerified=verified,earlierNotApplied=not_applied,history=rows,**({'reviewRefusal':facts['review_refusal']} if 'review_refusal' in facts else {}),
            **({'availableApps':facts['available_apps']} if 'available_apps' in facts else {}),
            **({'afterAppFocus':facts['after_app_focus']} if 'after_app_focus' in facts else {}),
            **({'observeOnly':True} if 'observe_only' in facts else {}),
            **({'existingFocusOnly':True} if 'existing_focus_only' in facts else {})))
    # Compute whole-row bytes in a single backward pass. Final serialization
    # below verifies exact text and overall body (including JSON escaping).
    empty=prompt_for([],earlier_verified,earlier_not_applied)
    if len(empty)>128*1024:raise NativeUnavailable('desktop goal exceeds visual context envelope')
    used=len(empty)
    for h in reversed(history):
        extra=len(_json(h))+(1 if kept else 0)
        if used+extra>128*1024:break
        used+=extra;kept.append(h)
        earlier_verified-=h['state']=='readback_verified';earlier_not_applied-=h['state']=='readback_not_applied'
    kept.reverse()
    while True:
        if total and not kept:raise NativeUnavailable('latest desktop receipt exceeds visual context envelope')
        prompt=prompt_for(kept,earlier_verified,earlier_not_applied)
        payload=_json(dict(model='deepseek-flash',response_format={'type':'json_object'},messages=[
            {'role':'system','content':DESKTOP_PROMPT},{'role':'user','content':[
                {'type':'text','text':prompt.decode()},{'type':'image_url','image_url':{'url':'data:image/png;base64,'+encoded_png,'detail':'original'}}]}],reasoning_effort='none'))
        if len(prompt)<=128*1024 and len(payload)<=12*1024*1024:break
        if not kept:raise NativeUnavailable('desktop provider image envelope exceeded')
        omitted=kept.pop(0);earlier_verified+=omitted['state']=='readback_verified';earlier_not_applied+=omitted['state']=='readback_not_applied'
    return payload


def _decision(body,after_action):
    try:
        obj=json.loads(body,object_pairs_hook=_pairs);choices=obj['choices']
        if type(choices) is not list or len(choices)!=1 or choices[0]['finish_reason']!='stop' or choices[0]['message']['role']!='assistant':raise ValueError
        d=json.loads(choices[0]['message']['content'],object_pairs_hook=_pairs)
        if (type(d) is not dict or set(d)!={'kind','previous','command','summary'} or d['kind'] not in ('action','done','needs_user')
                or d['previous'] not in ('none','verified','not_applied','unknown') or (d['previous']=='none')==after_action
                or type(d['command']) is not str or type(d['summary']) is not str or len(d['command'].encode())>16000 or len(d['summary'].encode())>4096
                or d['kind']=='action' and (not d['command'].strip() or '\n' in d['command'] or '\r' in d['command'] or d['previous']=='unknown')
                or d['kind']!='action' and d['command']!=''):raise ValueError
        return DesktopDecision(d['kind'],d['previous'],d['command'],d['summary'])
    except (ValueError,TypeError,KeyError,IndexError,AttributeError):raise NativeUnavailable('official desktop visual decision unknown') from None


def _mode_decision_allowed(decision,facts):
    return (decision.kind!='action' or facts.get('observe_only') is not True and
        (facts.get('existing_focus_only') is not True or is_app_open(decision.command)))


class OfficialDesktopVisionLink:
    def __init__(self,root_model):
        if type(root_model) is not OfficialRootModelLink:raise ValueError('exact original official root carrier required')
        self.model=root_model;self.ordinary=root_model.ordinary;self._lock=threading.Lock()
    def available(self):
        if not self.model.available():return False
        root=self.ordinary.root
        try:
            fd=os.open(root/'root-desktop-visual-ready.json',os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            try:
                st=os.fstat(fd)
                if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_nlink!=1 or stat.S_IMODE(st.st_mode)!=0o600 or not 0<st.st_size<512:return False
                obj=json.loads(os.read(fd,513),object_pairs_hook=_pairs)
                return type(obj) is dict and obj.get('configured') is True and obj=={'kind':_KIND+'-ready','configured':True,'proof':_mac(self.ordinary.secret,[_DOMAIN+'-ready-v1',root.name,True])}
            finally:os.close(fd)
        except (OSError,ValueError,TypeError,AttributeError):return False
    def bind(self,app,task,origin):
        if (type(origin) is not tuple or len(origin)!=2 or type(task) is not delegation.Delegation or type(origin[0]) is not RootIntent
                or type(origin[1]) is not RootProposal or origin[1].origin is not origin[0] or not origin[0].visual or origin[1].kind!='visual'
                or origin[1].goal!=task.goal or not delegation.current(app,task) or not self.available()):raise PermissionError('exact root full desktop visual goal required')
        return OfficialDesktopVisualReceiver(self,app,task,origin[0],origin[1])


class OfficialDesktopVisualReceiver:
    def __init__(self,link,app,task,intent,proposal):
        self.link,self.app,self.task,self.intent,self.proposal=link,app,task,intent,proposal
    def start(self,stop,current):
        if not isinstance(stop,threading.Event) or not callable(current) or not current() or not delegation.current(self.app,self.task):raise PermissionError('root desktop task retired')
        return _DesktopAsk(self,stop,current)


class _DesktopAsk:
    def __init__(self,receiver,stop,current):
        self.r,self.stop,self.current=receiver,stop,current
        self.ordinal=0;self.frame_ordinal=0;self.retired=False;self._active=None
    def live(self):
        try:return not self.retired and not self.stop.is_set() and self.current() is True and self.r.link.available() and delegation.current(self.r.app,self.r.task)
        except Exception:return False
    def __call__(self,png,facts,history):
        if not self.live():raise DesktopProviderUnavailable('provider_scope_retired')
        if type(facts) is not dict:raise DesktopProviderUnavailable('provider_body_invalid')
        facts=dict(facts)
        if getattr(self.r.proposal,'observe_only',False) is True:facts['observe_only']=True
        if getattr(self.r.proposal,'existing_focus_only',False) is True:facts['existing_focus_only']=True
        try:payload=_body(self.r.task.goal,png,facts,history)
        except Exception:raise DesktopProviderUnavailable('provider_body_invalid') from None
        if facts['ordinal']<=self.frame_ordinal or (self.ordinal==0 and (facts['after_action'] or history or 'review_refusal' in facts)):
            raise DesktopProviderUnavailable('provider_observation_old')
        self.ordinal+=1;self.frame_ordinal=facts['ordinal']
        # One exact frame cannot be retried after an ambiguous remote result.
        conn=_DesktopConnection(self,payload,self.ordinal,self.frame_ordinal);self._active=conn
        try:
            try:response=conn.run()
            except Exception:raise DesktopProviderUnavailable(conn.failure_reason()) from None
            try:decision=_decision(response,facts['after_action'])
            except Exception:raise DesktopProviderUnavailable('provider_decision_invalid') from None
            if not _mode_decision_allowed(decision,facts):
                raise DesktopProviderUnavailable('provider_decision_invalid')
            if decision.kind!='action':self.retired=True
            return decision
        except DesktopProviderUnavailable:
            self.retired=True;raise
        finally:
            conn.close();self._active=None
    def reset(self):
        self.retired=True
        if self._active is not None:self._active.close()


class _DesktopConnection:
    def __init__(self,ask,payload,ordinal,frame_ordinal):
        self.ask,self.payload,self.ordinal,self.frame_ordinal=ask,payload,ordinal,frame_ordinal
        self.r=ask.r;self.link=self.r.link;self.root=self.link.ordinary.root;self.secret=self.link.ordinary.secret
        self.listener=self.peer=None;self.path=self.root/'root-desktop-visual.sock';self.grant=self.root/'root-desktop-visual-grant.json'
        self.root_id=self.socket_id=self.grant_id=None;self.locked=False
        self._stage='provider_socket_unconfirmed';self._diag_fields=None
    def _node_diagnostic(self):
        # Node diagnostics can distinguish an early claim/auth refusal before
        # the socket connects. Authenticate against THIS request's exact grant,
        # not the last file or a claimed explanation. They confer no input or
        # retry authority. A stale/tampered/partial file is ignored.
        if self._diag_fields is None:return None
        try:
            if self.root_id!=_identity(self.root):return None
            fd=os.open(self.root/'root-desktop-visual-diagnostic.json',os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            try:
                st=os.fstat(fd)
                if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_nlink!=1 or stat.S_IMODE(st.st_mode)!=0o600 or not 0<st.st_size<512:return None
                obj=json.loads(os.read(fd,513),object_pairs_hook=_pairs)
                if type(obj) is not dict:return None
                reason,state=obj.get('reason'),obj.get('state')
                if reason not in DESKTOP_PROVIDER_FAILURES or state not in ('started','failed'):return None
                expected=dict(kind=_KIND+'-diagnostic',reason=reason,state=state,
                     proof=_mac(self.secret,[_DOMAIN+'-diagnostic-v1',*self._diag_fields,reason,state]))
                if obj==expected and self.root_id==_identity(self.root):return reason,state
            finally:os.close(fd)
        except (OSError,ValueError,TypeError,AttributeError):pass
        return None
    def failure_reason(self):
        verified=self._node_diagnostic()
        return verified[0] if verified is not None else self._stage
    def _live(self):
        try:return self.ask.live() and (self.root_id is None or self.root_id==_identity(self.root))
        except Exception:return False
    def _peer(self):return self._live() and self.peer is not None and self.link.ordinary._same_peer(self.peer)
    def run(self):
        if not self.link._lock.acquire(blocking=False):raise NativeUnavailable('desktop provider carrier busy')
        self.locked=True
        self._stage='provider_scope_retired'
        if not self._live():raise NativeUnavailable('desktop provider scope retired')
        self._stage='provider_socket_unconfirmed'
        self.root_id=_identity(self.root);t=self.r.task
        g=dict(kind=_KIND,nonce=secrets.token_hex(32),requestId=secrets.token_hex(12),taskId=t.task_id,revision=t.revision,
            rootRequestId=self.r.intent.request_id,inputHash=_digest(self.r.intent.text),goalHash=_digest(t.goal),ordinal=self.ordinal,frameOrdinal=self.frame_ordinal,bodyHash=_digest(self.payload))
        fields=list(g.values());self._diag_fields=tuple(fields);g['mac']=_mac(self.secret,[_DOMAIN+'-grant-v1',*fields])
        self.listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);self.listener.bind(str(self.path));self.socket_id=_identity(self.path)
        self.path.chmod(0o600);self.listener.listen(1);self.listener.settimeout(.2)
        fd=os.open(self.grant,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb') as out:
            st=os.fstat(out.fileno());self.grant_id=(st.st_dev,st.st_ino);out.write(_json(g))
        self._stage='provider_peer_unconfirmed'
        until=time.monotonic()+45  # connection preparation only, not a task/model budget
        while self._live() and time.monotonic()<until:
            try:self.peer,_=self.listener.accept();break
            except socket.timeout:
                diag=self._node_diagnostic()
                if diag is not None and diag[1]=='failed':raise DesktopProviderUnavailable(diag[0])
        if not self._peer():raise NativeUnavailable('configured official desktop peer unavailable')
        self.peer.settimeout(.2)
        hello=dict(kind=_KIND+'-local-ready',nonce=g['nonce'],requestId=g['requestId'],proof=_mac(self.secret,[_DOMAIN+'-local-ready-v1',*fields]))
        if _take(self.peer,self._peer,until)!=hello:raise NativeUnavailable('foreign desktop provider peer')
        # Entire already-protected body stages privately before the short
        # sending permit. No credentials or native pixels/frames are written.
        self._stage='provider_body_transfer'
        before=time.monotonic_ns();self.peer.settimeout(10)
        self.peer.sendall(_json(dict(kind=_KIND+'-body',nonce=g['nonce'],requestId=g['requestId'],payloadJson=self.payload.decode()))+b'\n')
        self.payload=b'';self.peer.settimeout(.2)
        self._stage='provider_ready_unconfirmed'
        ready=_take(self.peer,self._peer,until);after=time.monotonic_ns();ns=ready.get('clockNs')
        if (type(ns) is not str or not re.fullmatch(r'\d{1,24}',ns) or not before<=int(ns)<=after or ready!=dict(kind=_KIND+'-task-ready',nonce=g['nonce'],requestId=g['requestId'],clockNs=ns,proof=_mac(self.secret,[_DOMAIN+'-task-ready-v1',*fields,ns]))):
            raise NativeUnavailable('original official shared clock/connection unverified')
        # Use actual root owner response BEFORE the non-waiting 50ms local
        # transmit aperture. No repeated SQLite proof or model wait inside it.
        self._stage='provider_owner_unconfirmed'
        if not delegation.responsive(self.r.app,t) or not self._peer():raise NativeUnavailable('root desktop send retired')
        deadline=str(time.monotonic_ns()+50_000_000)
        if self.ask.stop.is_set() or self.ask.retired or self.root_id!=_identity(self.root):raise NativeUnavailable("desktop local send retired")
        self._stage='provider_permit_unconfirmed'
        self.peer.sendall(_json(dict(kind=_KIND+'-send',nonce=g['nonce'],requestId=g['requestId'],deadlineNs=deadline,
            proof=_mac(self.secret,[_DOMAIN+'-send-v1',g['nonce'],g['requestId'],g['bodyHash'],deadline])))+b'\n')
        self._stage='provider_result_unconfirmed'
        reply=_take(self.peer,self._peer);body=reply.get('bodyJson')
        if (type(body) is not str or not 0<len(body.encode())<=65536 or reply!=dict(kind=_KIND+'-result',nonce=g['nonce'],requestId=g['requestId'],bodyJson=body,
                proof=_mac(self.secret,[_DOMAIN+'-result-v1',g['nonce'],g['requestId'],_digest(body)])) or not self._peer()):raise NativeUnavailable('desktop visual result unverified')
        return body
    def close(self):
        if self.peer is not None:
            try:self.peer.shutdown(socket.SHUT_RDWR)
            except OSError:pass
            self.peer.close();self.peer=None
        if self.listener is not None:self.listener.close();self.listener=None
        try:
            if self.root_id is not None and _identity(self.root)==self.root_id:_remove(self.grant,self.grant_id);_remove(self.path,self.socket_id)
        except OSError:pass
        self.payload=b''
        if self.locked:self.locked=False;self.link._lock.release()


def _confirm_full_desktop_on_main(app,task,current):
    """Only original native UI thread; one consent per actual desktop grant.

    Neither provider credential nor permission originates from renderer/model.
    Explicitly explain current full screen and seat, recipient, scope and Stop.
    No separate workbench, per-window or per-action chooser.
    """
    from gi.repository import Gtk,GLib
    answer=threading.Event();yes=[];until=time.monotonic()+120
    def alive():
        try:return current() is True and not answer.is_set() and time.monotonic()<until
        except Exception:return False
    def display():
        if not alive():answer.set();return False
        dlg=Gtk.Dialog(title='叩问 · 电脑操作',flags=Gtk.DialogFlags.MODAL)
        dlg.add_button('暂不开启',Gtk.ResponseType.CANCEL);dlg.add_button('开启电脑操作',Gtk.ResponseType.OK)
        box=dlg.get_content_area();box.set_border_width(14)
        label=Gtk.Label(label=('开启后，叩问可以在本次系统授权的整个当前桌面中查看画面、切换应用、点击、拖拽、滚动和输入文字。'
            '普通任务无需每次选择窗口或确认点击；大风险操作另行确认。\n\n'
            '已遮挡的本机敏感窗口与叩问自身界面之外，受任务所需的桌面图片会交给已配置的官方 DeepSeek 视觉模型处理。'
            '原图不在本机长期保存，不使用 Files。请不要在授权桌面上显示未受遮挡的私人或密码内容。\n\n'
            '本次权限可持续使用，随时通过叩问停止或系统撤回。请随后确认桌面保护提示和系统的屏幕、键鼠授权。'))
        label.set_line_wrap(True);label.set_max_width_chars(66);label.set_xalign(0);box.pack_start(label,True,True,0)
        # Only the exact new locally selected goal is displayed. The old
        # result remains unknown; a single native confirmation is enough
        # for this fresh scope, never a grant to replay that old command.
        from desktop.assistant import task_history
        recovery=task_history.recovered_visual_successor(app,task)
        goal=Gtk.Label(label="本次目标："+task.goal+("\n前次操作结果仍未知；本次只授权新的目标，不会自动重放旧操作。" if recovery else ""))
        goal.set_line_wrap(True);goal.set_max_width_chars(66);goal.set_xalign(0);goal.set_selectable(True)
        scroll=Gtk.ScrolledWindow();scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(64);scroll.set_max_content_height(170);scroll.set_propagate_natural_height(True)
        scroll.add(goal);box.pack_start(scroll,True,True,4)
        checkbox=Gtk.CheckButton(label='我明确同意这个桌面范围、视觉收件方与本机键鼠操作');box.pack_start(checkbox,False,False,0)
        dlg.set_default_response(Gtk.ResponseType.CANCEL);dlg.set_keep_above(True)
        def update():
            if alive():return True
            dlg.response(Gtk.ResponseType.CANCEL);return False
        src=GLib.timeout_add(100,update)
        try:
            dlg.show_all();dlg.present()
            if dlg.run()==Gtk.ResponseType.OK and checkbox.get_active() and alive():yes.append(True)
        finally:
            if GLib.MainContext.default().find_source_by_id(src) is not None:GLib.source_remove(src)
            dlg.destroy();answer.set()
        return False
    GLib.idle_add(display)
    while alive() and not answer.wait(.05):pass
    return answer.is_set() and yes==[True] and current() is True


class OfficialNativeDesktopCapability:
    """One thin original-root provenance binder for the real native capability.

    The shared original RootOwner passes its exact actual `(RootIntent,
    RootProposal)` with `run`. No global current/latest task selection or
    capability invented by renderer data. Origin lives only for this Task.
    """
    def __init__(self,app,link,*,executable,sha256,review_action,owner_current,confirm_once=_confirm_full_desktop_on_main,excluded=(),authorize_app_launch=None,remember_desktop=False,original_portal_only=False):
        from .full_desktop import build_native_full_desktop
        from .product_desktop_consent import ProductDesktopConsent
        from .official_freefall_brain import OfficialFreefallVisionLink
        if type(link) not in (OfficialDesktopVisionLink,OfficialFreefallVisionLink) or not callable(review_action) or not callable(confirm_once) or not callable(owner_current):raise ValueError('trusted desktop root setup required')
        self.app,self.link=app,link;self._active=None;self._guard=threading.Lock();self._factory_lock=threading.Lock();self._owner_current=owner_current
        if authorize_app_launch is not None and not callable(authorize_app_launch):raise ValueError('trusted root app launch authorization required')
        if type(original_portal_only) is not bool or original_portal_only and type(link) is not OfficialFreefallVisionLink:
            raise ValueError('explicit original Freefall Portal-only mode required')
        self._portal_original=original_portal_only
        self._app_launch_configured=callable(authorize_app_launch) and (not original_portal_only or callable(getattr(RegisteredDesktopApps,'submit_original_portal',None)))
        def app_catalog(expected_app,task,current):
            bound=self._active
            if bound is None or expected_app is not self.app or bound[0] is not task:return None
            intent,proposal=bound[1]
            def allowed():
                return (self._active is bound and current() is True and authorize_app_launch is not None
                    and authorize_app_launch(expected_app,task,intent,proposal) is True)
            if not allowed() or getattr(proposal,'observe_only',False) is True:return None
            if original_portal_only:
                if getattr(proposal,'existing_focus_only',False) is True:return None
                return RegisteredDesktopApps.from_gio(current=allowed,original_portal=True)
            return RegisteredDesktopApps.from_gio(current=allowed,excluded=excluded,existing_only=getattr(proposal,'existing_focus_only',False) is True)
        def ask_factory(expected_app,task,stop,current):
            bound=self._active
            if bound is None or expected_app is not self.app or bound[0] is not task:raise PermissionError('foreign desktop Task')
            if type(link) is OfficialFreefallVisionLink:
                native=self.native;worker=native._worker;identity=native._release_identity
                scope=(native,worker,identity,bound[1][1].observe_only)
                def scope_current():
                    return (self.native is native and native._worker is worker and worker is not None
                            and native._release_identity is identity and identity is not None
                            and native.permission_active() is True and native._release_guard.current(identity)
                            and self._owner_current() is True)
                return self.link.bind(expected_app,task,bound[1],scope=scope,scope_current=scope_current).start(stop,current)
            return self.link.bind(expected_app,task,bound[1]).start(stop,current)
        def show_code(code,modal=False):
            bound=self._active
            return (bound is not None and type(modal) is bool and type(code) is str and re.fullmatch(r'[0-9A-F]{6}',code) is not None
                    and bound[2]('desktop_policy_modal' if modal else 'desktop_policy',code) is True)
        configured=lambda:link.available() and self._owner_current() is True
        self._product_consent=None if original_portal_only else ProductDesktopConsent(configured)
        from .portal_restore_profile import PortalRestoreProfile
        if type(remember_desktop) is not bool:raise ValueError('exact desktop persistence selection required')
        self._restore_profile=PortalRestoreProfile.create() if remember_desktop else None
        self._make_native=lambda:build_native_full_desktop(app,executable=executable,sha256=sha256,ask_factory=ask_factory,
            review_action=review_action,confirm_once=confirm_once,show_policy_code=show_code,configured=configured,excluded=excluded,track_lease=not original_portal_only,app_catalog_factory=app_catalog if self._app_launch_configured else None,product_consent=self._product_consent,restore_profile=self._restore_profile,original_portal_only=original_portal_only)
        self.native=self._make_native()
        self._app_helper_ready=self._probe_app_helper() if self._app_launch_configured and not original_portal_only else False
    @staticmethod
    def _probe_app_helper():
        # Read-only actual pinned helper version probe on construction; never
        # request a policy, native permission, screen or application.
        from .root_visual import _native_environment
        from .desktop_policy import GnomeDesktopProtection
        probe=None
        try:
            env=_native_environment()
            if env is None:return False
            probe=GnomeDesktopProtection(env[0],lambda *_:False)
            return probe.app_launch_supported() is True
        except Exception:return False
        finally:
            if probe is not None:probe.close()
    def available(self):return self.native is not None and (self.native.available() or self.native.reopen_available())
    def app_launch_available(self):
        # Existence of the original trusted local mechanism, not an app
        # catalogue read, physical permission, or authority to launch.
        if not self._app_launch_configured or not self.available():return False
        policy=getattr(self.native,'_policy',None)
        ready=(policy.app_launch_supported() is True if callable(getattr(policy,'app_launch_supported',None)) else self._app_helper_ready is True)
        if not (ready or self._portal_original):return False
        try:
            from desktop.native.linux_window_portal_contract import _gi
            Gio,_=_gi()
            return callable(Gio.DesktopAppInfo.new) and callable(Gio.AppInfo.get_all)
        except Exception:return False
    def supports_observation_only(self):return True  # exact paired protocol and decision veto above
    def supports_existing_focus_only(self):return self.app_launch_available() is True
    def recovery_available(self,recovery=None):
        if not self._guard.acquire(blocking=False):return False
        try:
            if self._active is not None or self.native is None:return False
            binding=getattr(recovery,'lease',None)
            return (self.native.recovery_available(recovery) or
                (binding is None or binding.state=='released') and self.native.reopen_available())
        finally:self._guard.release()
    def uses_official(self):return True
    def uses_original_freefall(self):
        from .official_freefall_brain import OfficialFreefallVisionLink
        return type(self.link) is OfficialFreefallVisionLink
    def uses_original_portal_only(self):return self._portal_original and self.uses_original_freefall()
    def permission_state(self):return self.native.permission_state() if self.native is not None else {'permission_active':False,'operation_active':False,'stop_pending':False}
    def setup_diagnostic(self):return self.native.setup_diagnostic() if self.native is not None else {'stage':'idle','reason':'helper_unavailable','protocol':0}
    def result_diagnostic(self):
        return self.native.result_diagnostic() if self.native is not None else {}
    def interrupt_task(self,app,task):
        # Preserve the original owning Task until the native result proves
        # balanced unbind (or reports uncertain teardown). Never close the
        # product/Shell/Portal permission from this task-only request.
        bound=self._active
        if app is not self.app or bound is None or bound[0] is not task:return False
        with self._factory_lock:
            native=self.native
            return (self._active is bound and native is not None and native.interrupt_task(app,task) is True)
    def correct_original_voice(self,app,task,text,origin):
        bound=self._active
        # Exact actual visual task and local Root origin. If its native
        # permission/first session start is still pending, retain one full
        # utterance on this very same Task, not a second model/native task.
        return (app is self.app and self.uses_original_freefall() and type(origin) is tuple and len(origin)==2
                and type(origin[0]) is RootIntent and type(origin[1]) is RootProposal and origin[1].origin is origin[0]
                and origin[0].voice_partial and origin[1].kind=='visual' and (origin[0].text if getattr(task,'native_only',False) else origin[1].goal)==task.goal
                and (bound is None or bound[0] is task and bound[1]==origin)
                and delegation.current(app,task) and self.link.correct_voice(app,task,text) is True)
    def matches_original_instant(self,app,task,text):
        bound=self._active
        return (app is self.app and self.uses_original_freefall() and bound is not None and bound[0] is task
                and delegation.current(app,task) and self.link.matches_original_instant(app,task,text) is True)

    def enqueue_original_voice(self,app,task,text,origin,*,claim,current):
        bound=self._active
        if (app is not self.app or not self.uses_original_freefall() or bound is None or bound[0] is not task
                or type(origin) is not tuple or len(origin)!=2 or origin[0] is not bound[1][0] or origin[1] is not bound[1][1]
                or not delegation.current(app,task)):return False
        return self.link.enqueue_voice(app,task,text,claim,current) is True

    def original_voice_correction_status(self,task):
        return self.link.correction_status(task) if self.uses_original_freefall() else 'unconfirmed'
    def product_consent_active(self):return self._product_consent is not None and self._product_consent.remembered()
    def revoke_desktop_permission(self):
        # Explicit user withdrawal only; normal Root shutdown or task Stop
        # is distinct. The worker close also re-clears after a racing Start.
        if self._restore_profile is not None:self._restore_profile.forget()
        self.close()
    def close(self):
        if self._product_consent is not None:self._product_consent.revoke()
        with self._factory_lock:native=self.native
        if native is not None:native.close()
        if self.uses_original_freefall():self.link.close()
    def join(self,timeout=17):return self.native is None or self.native.join(timeout)
    def run(self,app,task,stop,*,progress,origin=None):
        from .full_desktop import DesktopVisualResult
        if type(task) is not delegation.Delegation:raise PermissionError('actual original Task required')
        if (self._portal_original and not delegation.is_original_portal_owner(app,task)
                or getattr(task,'native_only',False) and not self.uses_original_freefall()
                or app is not self.app or not self.available() or type(origin) is not tuple or len(origin)!=2
                or type(origin[0]) is not RootIntent or type(origin[1]) is not RootProposal or origin[1].origin is not origin[0]
                or not origin[0].visual or origin[1].kind!='visual' or (origin[0].text if getattr(task,'native_only',False) else origin[1].goal)!=task.goal or not callable(progress)
                or not delegation.current(app,task)):
            return DesktopVisualResult(task.task_id,task.revision,'awaiting_permissions',True,False,False,())
        if not self._guard.acquire(blocking=False):return DesktopVisualResult(task.task_id,task.revision,'awaiting_permissions',False,False,False,())
        self._active=(task,origin,progress)
        try:
            with self._factory_lock:
                if self.native is not None and not self.native.available() and self.native.reopen_available() and not stop.is_set():
                    # Actual previous lease was released; only this explicit
                    # new Task can create a new ungranted native carrier.
                    self.native=self._make_native()
                native=self.native
            if native is None:return DesktopVisualResult(task.task_id,task.revision,'awaiting_permissions',True,False,False,())
            return native.run(app,task,stop,progress=progress)
        finally:self._active=None;self._guard.release()


def present_official_full_desktop(app,root_model,*,executable,sha256,review_action,owner_current=None,excluded=(),authorize_app_launch=None):
    """Actual shared-launcher opt-in factory. Does not open a desktop or GUI.

    The existing main native UI and RootOwner select this only on explicit
    whole-desktop configuration. Provider readiness is just signed presence.
    """
    link=OfficialDesktopVisionLink(root_model)
    if not link.available() or not callable(owner_current):return None
    control=OfficialNativeDesktopCapability(app,link,executable=executable,sha256=sha256,review_action=review_action,owner_current=owner_current,excluded=excluded,authorize_app_launch=authorize_app_launch)
    # RootOwner may be bound immediately *after* this trusted construction.
    # Actual availability and every later permission check require its exact
    # current owner callback. No device or model opens during construction.
    return control if control.native is not None else None


def present_original_freefall_desktop(app,root_model,*,executable,sha256,review_action,owner_current,authorize_app_launch,
                                        decider="local",confirm=None,on_event=None,excluded=(),remember_desktop=False,original_portal_only=False):
    from .official_freefall_brain import OfficialFreefallVisionLink
    if original_portal_only:
        from .original_rust_portal import OriginalRustPortalCapability
        control=OriginalRustPortalCapability(app,root_model,executable=executable,sha256=sha256,owner_current=owner_current,
            decider=decider,confirm=confirm,on_event=on_event,remember_desktop=remember_desktop)
        return control if control.available() else None
    link=OfficialFreefallVisionLink(root_model,decider=decider,confirm=confirm,on_event=on_event)
    if not link.available() or not callable(owner_current):return None
    control=OfficialNativeDesktopCapability(app,link,executable=executable,sha256=sha256,review_action=review_action,
        owner_current=owner_current,excluded=excluded,authorize_app_launch=authorize_app_launch,remember_desktop=remember_desktop,original_portal_only=original_portal_only)
    return control if control.native is not None else None
