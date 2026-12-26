"""KouWen's protected native client adapter for the original Freefall v1 Brain.

No new planner, model, desktop backend or permission. The actual pinned Freefall
Brain supplies its parsed line stream; the native worker remains the same
upstream-derived Portal/PipeWire/RemoteDesktop executor with the original Root
owner, policy and durable receipts. The v1 command result acknowledges actual
dispatch, not goal verification. Protected observations remain in memory.
"""
from collections import OrderedDict, deque
from dataclasses import dataclass
from io import BytesIO
import re
import threading
import time

from PIL import Image

from .desktop_policy import GnomeDesktopProtection, DesktopPolicySample, review_frame_reason, canonical_pointer_command, _same, _regions_reason
from .freefall_native import NativeEffect, NativeFrame, NativeUnavailable
from .original_portal_policy import OriginalPortalPolicy,PortalObservation,portal_regions
from .full_desktop import DesktopDecision
from .registered_app import is_app_open, valid_app_choices, RegisteredDesktopApps
from desktop.assistant.freefall_brain import FreefallProtocolFailure,FreefallRetired,_PROTOCOL_FAILURES

# Bound only the retained protected frame bytes, not the task or its actions.
# Original client retains a frame mapping ring; old unretained targets cannot
# be silently mapped to a newer unrelated screen.
_FRAME_BYTES = 32 * 1024 * 1024
_FRAME_COUNT = 16       # original client KEEP_FRAMES
_CAPTURE_INTERVAL = .65
_NOOP = frozenset({'say','done','note','task','inspect'})
_DESKTOP_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]*\.desktop\Z', re.ASCII)
_CMD_ID = re.compile(r'[A-Za-z0-9_-]{1,128}\Z', re.ASCII)
_BRAIN_ERROR_CODES=frozenset(('error','task','instant','stuck','unverified','max_turns','timeout',
    'agent_acting','acting_lock','dry_run_only','audio','provider'))
ORIGINAL_FAILURE_REASONS=frozenset((
    'original_observation_identity','original_frame_witness','original_frame_encode','original_display_changed',
    'original_session_start','original_recipient_check','original_frame_send','original_task_send',
    'original_result_ack','original_event_receive','original_event_invalid','original_command_invalid',
    'original_command_duplicate','original_command_future','original_command_review','original_confirm',
    'original_task_state','original_draw_result','original_owner_retired','original_brain_error',
    'original_session_closed','original_session_stopped','original_brain_closed',
    'original_session_scope_unconfirmed','original_session_descriptor_changed',
    'original_provider_unknown')) | frozenset('original_brain_'+k for k in _BRAIN_ERROR_CODES)
_PROVIDER_HTTP=frozenset((400,401,403,404,405,413,429,500,502,503,504))
_PROVIDER_MARKERS={
    'scope_retired':'provider_scope_retired',
    'recipient_denied':'provider_permit_unconfirmed',
    'route_denied':'provider_body_unconfirmed',
    'body_invalid':'provider_body_invalid',
    'body_limit':'original_provider_body_limit',
    'decision_body_invalid':'provider_decision_invalid',
    'official_authorization_unconfirmed':'provider_authorization_unconfirmed',
    'tls_unconfirmed':'provider_tls_unconfirmed',
    'upstream_transport_unconfirmed':'original_provider_transport_unconfirmed',
    'upstream_sse_unconfirmed':'original_provider_sse_unconfirmed',
    'upstream_http_unconfirmed':'provider_response_unconfirmed',
    'completion_unconfirmed':'provider_result_unconfirmed',
}
# Exact actual upstream a85 server.session.failure_message for our existing
# fixed numeric loopback stream; the Node bridge never exposes an upstream
# body or exception. Only the anchored constant marker and known numeric
# status may classify this error. Never retain/display the original message.
_PROVIDER_ERROR=re.compile(r'Model call failed \(deepseek:deepseek-flash\): HTTP ([0-9]{3}) from 127\.0\.0\.1: kouwen_freefall:([a-z0-9_]+)\Z',re.ASCII)
ORIGINAL_FAILURE_REASONS=ORIGINAL_FAILURE_REASONS | frozenset(_PROVIDER_MARKERS.values()) | frozenset(f'original_provider_http_{x}' for x in _PROVIDER_HTTP)


def original_brain_failure(event):
    code=event.get('code')
    fallback='original_brain_'+code if type(code) is str and code in _BRAIN_ERROR_CODES else 'original_brain_error'
    raw=event.get('message')
    if code!='error' or type(raw) is not str:return fallback
    match=_PROVIDER_ERROR.fullmatch(raw)
    if match is None:return fallback
    status=int(match[1]);marker=match[2]
    if status not in _PROVIDER_HTTP:return fallback
    if marker==f'upstream_http_{status}':return f'original_provider_http_{status}'
    return _PROVIDER_MARKERS.get(marker,fallback)


def _true(fn):
    try:
        return fn() is True
    except Exception:
        return False


@dataclass(frozen=True, repr=False)
class _Witness:
    serial: int
    ordinal: int
    pts_ns: int
    geometry: tuple
    width: int
    height: int
    png: bytes
    policy: DesktopPolicySample | PortalObservation

    def frame(self):
        with Image.open(BytesIO(self.png)) as image:
            if image.format != 'PNG' or image.size != (self.width,self.height):
                raise NativeUnavailable('protected frame malformed')
            rgb=image.convert('RGB').tobytes()
        return NativeFrame(self.serial,self.ordinal,self.pts_ns,self.geometry,self.width,self.height,rgb)

    def jpeg(self):
        out=BytesIO()
        with Image.open(BytesIO(self.png)) as image:
            if image.format != 'PNG' or image.size != (self.width,self.height):
                raise NativeUnavailable('protected frame malformed')
            # Only the already-masked frame, not the raw native witness.
            image.convert('RGB').save(out,format='JPEG',quality=85)
        return out.getvalue()


def _unique_app(name, choices):
    # Only the explicitly authorized current local registered catalogue.
    # No executable lookup, shell, URLs, folders, fuzzy guess or new launch.
    if type(name) is not str or not valid_app_choices(choices):
        return None
    folded=name.strip().casefold()
    exact=[r['id'] for r in choices if folded in (r['id'].casefold(),r['name'].casefold())]
    if len(exact)==1:return exact[0]
    if exact:return None
    # Original model commonly names a registered app by a unique word, e.g.
    # Edge rather than Microsoft Edge. Multiple candidate names fail closed.
    if not re.fullmatch(r'[\w-]+',folded):return None
    short=[r['id'] for r in choices if folded in re.findall(r'[\w-]+',r['name'].casefold())]
    return short[0] if len(short)==1 else None


def _native_line(parsed, choices):
    """Translate only recognized commands that the existing native gate admits.

    Caller uses original pinned freefall.commands parser, not heuristic LLM
    text extraction. The final Rust Freefall Line parser always parses again.
    """
    if type(parsed) is not dict or set(parsed)!={'verb','args','raw'} or type(parsed['args']) is not dict:
        return None
    verb,args=parsed['verb'],parsed['args']
    if verb in ('move','double','drag','scroll','click'):
        keys={'move':('x','y'),'double':('x','y'),'drag':('x1','y1','x2','y2'),
              'scroll':('x','y','dx','dy'),'click':('x','y')}[verb]
        if any(type(args.get(k)) is not int for k in keys):return None
        if verb=='click':
            button,count=args.get('button'),args.get('count')
            if type(count) is not int or not 1<=count<=3 or button not in ('left','right','middle'):return None
            return canonical_pointer_command(' '.join(('click',*(str(args[k]) for k in keys),button,'x'+str(count))))
        return canonical_pointer_command(' '.join((verb,*(str(args[k]) for k in keys))))
    if verb=='press':
        keys=args.get('keys')
        if not isinstance(keys,(tuple,list)) or not keys or any(type(k) is not str or not re.fullmatch(r'[A-Za-z0-9_\-]+',k) for k in keys):
            return None
        return 'press '+'+'.join(keys)
    if verb=='type':
        value=args.get('text')
        if type(value) is not str or not value:return None
        # Exact original Rust unquote escapes. Never interpret it as a shell.
        if any(ord(c)<32 and c not in '\n\t' for c in value):return None
        value=value.replace('\\','\\\\').replace('"','\\"').replace('\n','\\n').replace('\t','\\t')
        return 'type "'+value+'"'
    if verb=='open':
        app=_unique_app(args.get('text'),choices)
        if app and _DESKTOP_ID.fullmatch(app):return 'open "'+app+'"'
    # Unbalanced holds, copy/clipboard, AX and arbitrary OS extensions do
    # not pass the existing whole-desktop native permission/executor.
    return None


class FreefallDesktopAsk:
    """Trusted ask_factory result; one original Brain session per Root task.

    The original native runner supplies actual window-protection metadata
    locally. Brain receives only protected JPEG, display geometry, original
    user intent, and actual protocol receipts. Original command IDs never enter
    the renderer. No extra model call is made to convert Freefall's output.
    """
    def __init__(self,session, task, stop, current, *, recipient_current, confirm=None, on_event=None,
                 observe_only=False, existing_focus_only=False,transport_current=None):
        if not isinstance(stop,threading.Event) or not callable(current) or not callable(recipient_current) or not all(
            callable(getattr(session,n,None)) for n in
            ('start','observe','task','next_event','command_result','confirm','stop','close','parse_line')):
            raise ValueError('actual original Freefall protocol client required')
        if (type(observe_only) is not bool or type(existing_focus_only) is not bool or (confirm is not None and not callable(confirm))
                or (on_event is not None and not callable(on_event))):
            raise ValueError('trusted native mode required')
        origin=getattr(session,'clock_origin_ns',None)
        if type(origin) is not int or not 0<origin<=time.monotonic_ns():
            raise ValueError('actual original client clock required')
        if transport_current is not None and not callable(transport_current):raise ValueError('actual transport lifetime required')
        self.session,self.task,self.stop,self.current=session,task,stop,current
        self._transport_current=current if transport_current is None else transport_current
        self.origin_ns=origin;self._confirm=confirm;self._recipient_current=recipient_current;self._on_event=on_event
        self.observe_only=observe_only;self.existing_focus_only=existing_focus_only
        self.mode='guide' if observe_only else 'drive'
        self._new=None;self._frames=OrderedDict();self._frame_bytes=0;self._last_ordinal=0
        self._seq=None;self._geometry=None;self._started=False;self._closed=False
        self._pending=None;self._effect=None;self._commands=deque();self._seen=set()
        self._tasks={};self._say='';self._terminal=False;self._resting=False
        self._processed=0;self._drawing=None;self._failure='original_provider_unknown'
        self._review_policy=None;self._pending_review=None;self._portal_draw_checked=False;self._registered_apps=None

    def _live(self):
        return not self._closed and not self.stop.is_set() and _true(self._transport_current)

    def _physical_live(self):
        # Native review still uses the exact strict safety/journal scope.
        return self._live() and _true(self.current)

    def failure_reason(self,error):
        # Caller can surface only fixed safe local classifications. Never
        # include exception text, original command, wire payload or picture.
        if type(error) is FreefallRetired:return error.reason if error.reason in ORIGINAL_FAILURE_REASONS else 'original_owner_retired'
        if type(error) is FreefallProtocolFailure and error.reason in _PROTOCOL_FAILURES:return error.reason
        return self._failure if self._failure in ORIGINAL_FAILURE_REASONS else 'original_provider_unknown'

    def _ts(self,ns):
        if type(ns) is not int or not self.origin_ns<=ns<=time.monotonic_ns():
            raise NativeUnavailable('original client clock unavailable')
        return (ns-self.origin_ns)/1e9

    def attach_native_review(self,policy):
        # Exact existing trusted native Shell owner only. Other fixture/
        # backend types keep the original two-stage behavior unchanged.
        if type(policy) in (GnomeDesktopProtection,OriginalPortalPolicy):self._review_policy=policy

    def attach_registered_apps(self,apps):
        # Only the actual app catalogue of this authorized Portal run. The
        # original free-form open name is resolved locally, not a shell line.
        if (type(self._review_policy) is OriginalPortalPolicy and type(apps) is RegisteredDesktopApps
                and getattr(apps,'original_portal',False) is True
                and callable(getattr(apps,'resolve_original',None))):self._registered_apps=apps

    def native_review(self,old,new,command,post,policy):
        if self._review_policy is None:return None
        if policy is not self._review_policy or type(policy) not in (GnomeDesktopProtection,OriginalPortalPolicy):return False
        policy._review_reason='review_frame_unavailable'
        if not self._physical_live() or policy.withdrawn():
            policy._review_reason='owner_changed';return False
        if (type(old) is not NativeFrame or type(new) is not NativeFrame or self._pending is None
                or self._pending_review is None or (command,old.ordinal)!=self._pending[1:]):
            return False
        origin,middle=self._pending_review
        if (middle.policy is not post or
                (old.serial,old.ordinal,old.pts_ns,old.geometry,old.width,old.height)!=
                (middle.serial,middle.ordinal,middle.pts_ns,middle.geometry,middle.width,middle.height)
                or new.pts_ns<old.pts_ns or new.ordinal<old.ordinal):
            return False
        try:return policy.admit_original(origin.frame(),new,command,origin.policy,post)
        except Exception:return False

    def attach_drawing(self,policy):
        # Only the actual original native owner's same active GNOME peer may
        # supply a renderer. Missing v7 support never advertises draw.
        from .freefall_draw_adapter import GnomeFreefallDrawing
        if type(policy) is GnomeDesktopProtection and self._drawing is None and self._live():self._drawing=GnomeFreefallDrawing.open(policy,self._live)
    def drawing_feature(self,event,metadata):
        return self._drawing is not None and self._drawing.feature_current(event,metadata) is True
    def request_stop(self,scope='user-input'):
        # Original v1 NACK is a Stop request, not physical-release evidence.
        # The original protocol client owns its thread-safe sticky one-shot
        # send; the actual native worker and durable journal settle separately.
        if self._closed:return False
        try:return self.session.request_stop(scope=scope)
        except Exception:return False
        finally:
            if self._drawing is not None:self._drawing.close(keep=False)

    def native_observation(self,frame,post):
        self._failure='original_observation_identity'
        # Called only inside the actual owning NativeDesktopCapability thread.
        portal=(type(post) is PortalObservation and type(self._review_policy) is OriginalPortalPolicy
                and post._policy is self._review_policy and post.current()
                and (post.serial,post.ordinal,post.pts_ns,post.width,post.height)==
                    (frame.serial,frame.ordinal,frame.pts_ns,frame.width,frame.height)) if type(frame) is NativeFrame else False
        if type(frame) is not NativeFrame or not (type(post) is DesktopPolicySample or portal) or not self._live():
            if not self._live():self.request_stop()
            raise NativeUnavailable('native observation owner retired')
        if tuple(frame.geometry)!=post.monitor or frame.pts_ns>post.sampled_ns or frame.ordinal<=self._last_ordinal:
            raise NativeUnavailable('native observation identity changed')
        # Try the optional presentation capability only once, using the first
        # exact actual Portal witness. Its absence never blocks ordinary input.
        if portal and not self._portal_draw_checked and not self._started:
            self._portal_draw_checked=True
            from .freefall_draw_adapter import PortalFreefallDrawing
            self._drawing=PortalFreefallDrawing.open(self._review_policy,post,self._physical_live)
        # Never retain the unredacted frame in this carrier.
        self._new=(frame.serial,frame.ordinal,frame.pts_ns,frame.geometry,frame.width,frame.height,post)
        self._failure='original_provider_unknown'

    def _send_frame(self,png,facts):
        self._failure='original_frame_witness'
        if not self._live() or self._new is None:raise NativeUnavailable('native observation unavailable')
        serial,ordinal,pts,geo,w,h,policy=self._new;self._new=None
        if (type(png) is not bytes or type(facts) is not dict or
            (facts.get('ordinal'),facts.get('width'),facts.get('height'))!=(ordinal,w,h)):
            raise NativeUnavailable('protected frame witness mismatch')
        self._last_ordinal=ordinal
        # Existing stream may yield a frame earlier than the transport's
        # epoch. Discard it locally and request a fresh native producer frame.
        if pts<self.origin_ns:return None
        witness=_Witness(serial,ordinal,pts,geo,w,h,png,policy)
        if self._geometry is None:
            self._geometry=(geo,w,h,serial)
        elif self._geometry!=(geo,w,h,serial):
            self._failure='original_display_changed'
            raise NativeUnavailable('native display geometry changed')
        if not self._started:
            self._failure='original_session_start'
            if not self._live():raise NativeUnavailable('desktop scope withdrawn')
            created=self.session.start([dict(id=1,width_pt=geo[2],height_pt=geo[3],scale=w/geo[2],origin=[geo[0],geo[1]])],
                mode=self.mode,drive_consent=self.mode=='drive',
                capabilities=(('draw',) if self._drawing is not None and self._drawing.available() else ())
                    + (('say.stream',) if callable(self._on_event) and callable(getattr(self.session,'feature_current',None)) else ()))
            # Explicit locally approved actual hosted recipients; never
            # silently inherit the old DSH visual provider's disclosure.
            self._failure='original_recipient_check'
            if not self._live() or not _true(lambda:self._recipient_current(created,self._live)):
                raise NativeUnavailable('original Brain recipient not authorized')
            self._started=True
        if not self._live():raise NativeUnavailable('desktop scope withdrawn')
        self._failure='original_frame_encode';jpeg=witness.jpeg()
        self._failure='original_frame_send'
        seq=self.session.observe(jpeg,w,h,ordinal,captured=self._ts(pts),display=1,scale=w/geo[2],region=None)
        if type(seq) is not int or seq<=0 or (self._seq is not None and seq<=self._seq):
            raise NativeUnavailable('original frame sequence unavailable')
        self._seq=seq;self._frames[seq]=witness;self._frame_bytes+=len(png)
        while len(self._frames)>1 and (len(self._frames)>_FRAME_COUNT or self._frame_bytes>_FRAME_BYTES):
            _,old=self._frames.popitem(last=False);self._frame_bytes-=len(old.png)
        if not self._processed:
            self._failure='original_task_send'
            self.session.task(self.task.goal,spoken=getattr(self.task,"source",None)=="voice")
            self._processed=1
        return witness

    def native_effect(self,frame,command,effect):
        # This is an actual immutable result from original native worker/app
        # adapter AFTER the existing local durable effect gate.
        if type(effect) is not NativeEffect or type(frame) is not NativeFrame or self._pending is None or self._effect is not None:
            raise NativeUnavailable('original command receipt mismatch')
        cmd_id,line,ordinal=self._pending
        if command!=line or frame.ordinal!=ordinal or effect.state not in ('not_sent','submitted','unknown'):
            raise NativeUnavailable('original command receipt mismatch')
        self._effect=effect
        if effect.state=='unknown' or not self._live():
            # Original planner stops immediately; never imply an unknown
            # submission failed or that physically held input was released.
            self.request_stop()

    def _ack_effect(self,fresh):
        self._failure='original_result_ack'
        if self._effect is None:return 'none'
        if self._pending is None:raise NativeUnavailable('original command missing')
        cmd_id,_,_=self._pending;effect=self._effect
        self._pending=self._effect=self._pending_review=None
        if not self._live():raise NativeUnavailable('desktop scope withdrawn')
        if effect.state=='unknown':
            # Never emit an ok:false receipt for a possibly executed effect.
            self.session.command_result(cmd_id,'unknown')
            raise NativeUnavailable('native outcome uncertain')
        if effect.state=='not_sent':
            self.session.command_result(cmd_id,'not_sent',at=self._ts(fresh.pts_ns),error='stale_target')
            return 'none'
        if fresh.pts_ns<=effect.after_pts_ns:
            raise NativeUnavailable('post-dispatch source frame missing')
        # Original FrameMeta permits frame-before-ACK when actual captured
        # clock is later than actual post clock. Never equate ACK with verify.
        self.session.command_result(cmd_id,'submitted',at=self._ts(effect.after_pts_ns))
        return 'observed'

    def _reject(self,cmd_id,reason,witness):
        self._failure='original_result_ack'
        if not self._live():raise NativeUnavailable('desktop scope withdrawn')
        self.session.command_result(cmd_id,'not_sent',at=self._ts(witness.pts_ns),error=reason)

    def _next_command(self,witness,previous,choices):
        self._failure='original_command_invalid'
        row=self._commands.popleft()
        if type(row) is not dict or type(row.get('cmd_id')) is not str or not _CMD_ID.fullmatch(row['cmd_id']) or row['cmd_id'] in self._seen:
            raise NativeUnavailable('foreign or repeated original command')
        cmd_id=row['cmd_id'];self._seen.add(cmd_id)
        if row.get('mode')!=self.mode or 'element' in row or 'image' in row:
            self._reject(cmd_id,'bad_command',witness);return None
        seq=row.get('frame_seq',row.get('seq'))
        old=self._frames.get(seq) if type(seq) is int else None
        line=row.get('line')
        if old is None:
            # The transport proved this was a once-issued sequence, not a
            # new target. An expired protected mapping is a known no-input
            # refusal in original Freefall's wire vocabulary. The Brain
            # alone decides whether to use a new frame; no local replay.
            self._reject(cmd_id,'no_frame_mapping',witness);return None
        if type(line) is not str:
            self._reject(cmd_id,'bad_command',witness);return None
        parsed=self.session.parse_line(line,old.width,old.height)
        from freefall.commands import Command
        if type(parsed) is not Command:
            self._reject(cmd_id,'bad_command',witness);return None
        parsed=dict(verb=parsed.verb,args=parsed.args,raw=parsed.raw)
        if type(parsed['args']) is not dict:
            self._reject(cmd_id,'bad_command',witness);return None
        verb=parsed['verb']
        from freefall.draw import DRAW_VERBS
        if verb in DRAW_VERBS|{'point_at'}:
            self._failure='original_draw_result'
            if self._drawing is None or 'draw' not in self.session.capabilities:
                self._reject(cmd_id,'draw_unavailable',witness);return None
            # Use the exact original Command and current protected frame. The
            # actual same peer must paint before original via=overlay ACK.
            original=self.session.parse_line(line,old.width,old.height)
            if self._drawing.command(cmd_id,original,old,witness):
                try:self.session.command_result(cmd_id,'drawn',at=self._ts(time.monotonic_ns()))
                finally:self._drawing.drawn_sent()
            else:self._reject(cmd_id,'draw_unavailable',witness)
            return None
        if verb in _NOOP:
            self.session.command_result(cmd_id,'noop',at=self._ts(time.monotonic_ns()))
            return None
        if verb=='wait':
            ms=parsed['args'].get('ms')
            if type(ms) is not int or not 0<=ms<=10000:
                self._reject(cmd_id,'bad_command',witness);return None
            end=time.monotonic()+ms/1000
            while self._live() and time.monotonic()<end:self.stop.wait(min(.05,max(0,end-time.monotonic())))
            if not self._live():raise NativeUnavailable('desktop scope withdrawn')
            self.session.command_result(cmd_id,'noop',at=self._ts(time.monotonic_ns()))
            return None
        if verb=='open' and self._registered_apps is not None:
            identity=self._registered_apps.resolve_original(parsed['args'].get('text'))
            action='open "'+identity+'"' if type(identity) is str and _DESKTOP_ID.fullmatch(identity) else None
        else:action=_native_line(parsed,choices)
        if not action or self.observe_only or self.existing_focus_only and not is_app_open(action):
            self._reject(cmd_id,'bad_command',witness);return None
        self._failure='original_command_review'
        self._pending_review=None
        if is_app_open(action):
            if type(self._review_policy) is OriginalPortalPolicy:
                safe=(type(old.policy) is PortalObservation and type(witness.policy) is PortalObservation
                      and old.policy._policy is witness.policy._policy is self._review_policy
                      and old.policy.current() and witness.policy.current()
                      and (old.serial,old.geometry,old.width,old.height)==
                          (witness.serial,witness.geometry,witness.width,witness.height))
            else:safe=_same(old.policy,witness.policy)
        elif self._review_policy is not None:
            # Still refuse targets which were never admitted by the original
            # protected observation; defer pixel comparison to the actual
            # write-review candidate, keeping this exact original witness.
            if type(self._review_policy) is OriginalPortalPolicy:
                safe=(type(old.policy) is PortalObservation and type(witness.policy) is PortalObservation
                      and old.policy._policy is self._review_policy and witness.policy.current()
                      and portal_regions(action,old)[0] is not None)
            else:safe=_regions_reason(action,old,old.policy)[0] is not None
            if safe:self._pending_review=(old,witness)
        else:
            safe=review_frame_reason(old.frame(),witness.frame(),action,old.policy,witness.policy)=='none'
        if not safe:
            self._reject(cmd_id,'stale_target',witness);return None
        if not self._live():raise NativeUnavailable('desktop scope withdrawn')
        self._pending=(cmd_id,action,witness.ordinal)
        return DesktopDecision('action',previous,action,'')

    def _done(self,previous):
        self._failure='original_task_state'
        states=tuple(self._tasks.values())
        if not (self._resting and states and all(s in ('done','stopped') for s in states)):
            return None
        # Actual wire 'done' also means the Brain asked the user a question.
        # Only a trusted same-session local outcome can distinguish this.
        outcomes=[self.session.task_outcome(tid) for tid in self._tasks]
        settled=getattr(self.session,'terminal_input_settled',None)
        if callable(settled) and not settled():return None
        self._terminal=True
        if (all(s=='done' for s in states) and all(type(row) is dict and row.get('state')=='done'
                and row.get('task_id')==tid and row.get('outcome')=='completed'
                for (tid,row) in zip(self._tasks,outcomes))
                and any(row.get('origin')=='user' for row in outcomes)):
            return DesktopDecision('done',previous,'',self._say)
        return DesktopDecision('needs_user',previous,'',self._say or 'Freefall 本次任务已结束，结果待核实。')

    def __call__(self,png,facts,history):
        try:
            result=self._call(png,facts,history)
            self._failure='original_provider_unknown'
            return result
        except Exception:
            if not self._live():self.request_stop()
            raise

    def _call(self,png,facts,history):
        self._failure='original_session_closed' if self._closed else 'original_session_scope_unconfirmed'
        if self._closed or not self._live():raise NativeUnavailable('desktop scope withdrawn')
        fresh=self._send_frame(png,facts)
        if fresh is None:
            return DesktopDecision('observe','none')
        previous=self._ack_effect(fresh)
        # Preserve exact local app-focus proof if this was an app action; no
        # second launch if its submitted result did not reach the selected app.
        if previous=='observed' and facts.get('after_app_focus') in ('not_matched','unknown'):
            return DesktopDecision('needs_user',previous,'','应用切换结果尚未核实。')
        choices=facts.get('available_apps',())
        until=time.monotonic()+_CAPTURE_INTERVAL
        while self._live():
            drain=getattr(self.session,'drain_user_input',None)
            if callable(drain):drain()
            if self._drawing is not None and 'draw' in self.session.capabilities:
                self._failure='original_draw_result'
                event=self._drawing.event()
                if event is not None:
                    try:self.session.send_native_feature('draw.event',event)
                    finally:self._drawing.event_sent()
            while self._commands:
                d=self._next_command(fresh,previous,choices)
                if d is not None:return d
            d=self._done(previous)
            if d is not None:return d
            left=until-time.monotonic()
            if left<=0:return DesktopDecision('observe',previous)
            self._failure='original_event_receive'
            event=self.session.next_event(timeout=min(.15,left))
            if event is None:continue
            self._failure='original_event_invalid'
            if type(event) is not dict or type(event.get('data')) is not dict:
                raise NativeUnavailable('invalid original Brain event')
            kind,p=event.get('type'),event['data']
            if kind=='computer.commands':
                self._failure='original_command_invalid'
                rows=p.get('cmds')
                if type(rows) is not list:raise NativeUnavailable('invalid original commands')
                self._commands.extend(rows)
            elif kind=='confirm.request':
                self._failure='original_confirm'
                ident=p.get('confirm_id');summary=p.get('summary')
                if type(ident) is not str or type(summary) is not str:raise NativeUnavailable('invalid original approval')
                approved=callable(self._confirm) and _true(lambda:self._confirm(ident,summary,self._live)) and self._live()
                if not self._live():raise NativeUnavailable('desktop scope withdrawn')
                self.session.confirm(ident,approved)
            elif kind=='task.updated':
                self._failure='original_task_state'
                tid,state=p.get('task_id'),p.get('state')
                if type(tid) not in (int,str) or state not in ('queued','active','done','stopped'):raise NativeUnavailable('invalid original task state')
                self._tasks[tid]=state
                noted=getattr(self.session,'note_original_task',None)
                if callable(noted):noted(tid)
                if state in ('queued','active'):self._resting=False
            elif kind=='computer.label.updated':
                self._resting=p.get('label') in ('Listening','Paused','Idle')
            elif kind in ('ink.draw','say','say.partial'):
                if kind=='ink.draw' and self._drawing is not None:self._drawing.ink(p,fresh)
                if kind=='say' and type(p.get('text')) is str:self._say=p['text']
                # Only existing local presentation sink receives the ORIGINAL
                # event shape; no invented drawing grammar or input authority.
                if callable(self._on_event) and self._live():
                    try:self._on_event(event)
                    except Exception:pass
            elif kind=='error':
                self._failure=original_brain_failure(p)
                raise NativeUnavailable('original Brain reported failure')
            # Original partial speech, overlay and other events do not create
            # a keyboard or mouse action. No internal chain is shown as done.
        self._failure='original_session_scope_unconfirmed'
        raise NativeUnavailable('desktop scope withdrawn')

    def reset(self,*,native_known=False):
        if self._closed:return
        try:
            if self._started and not self._terminal and native_known is True:
                # Only known actual native unbind permits the wire NACK.
                # Unknown or concurrently revoking physical cleanup closes
                # the Brain session, never describes unknown input as safe.
                if self._pending is not None and self._effect is not None and self._effect.state=='not_sent' and self._live():
                    self.session.command_result(self._pending[0],'not_sent',at=self._ts(time.monotonic_ns()),error='stale_target')
                self.session.stop(scope='user-input')
        finally:
            if self._drawing is not None:
                self._drawing.close(keep=native_known is True and self._terminal and not self.stop.is_set())
            self._closed=True
            self._frames.clear(); self._frame_bytes=0;self._pending_review=None;self._review_policy=None;self._registered_apps=None
            self._commands.clear(); self._pending=self._effect=self._new=None
            detach=getattr(self.session,'finish_native_task',None)
            if callable(detach):detach(native_known=native_known)
            else:self.session.close()
