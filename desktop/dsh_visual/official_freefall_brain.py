"""Original Freefall Brain/client assembly on the current native Drive owner.

This is a local transport binding. Freefall's actual planner, instant,
decider, modes, grammar, risk confirmation and Stop remain upstream. The
first vertical uses the user's selected official DeepSeek stream and sealed
text/voice transcript; other original routes and audio/overlay features
remain independently selectable when their real platform adapters exist.
"""
import tempfile
import threading
from desktop.assistant import delegation
from desktop.assistant.freefall_provider_lease import OfficialFreefallProviderLink,FreefallProviderLease
from desktop.assistant.freefall_brain import FreefallRetired
from desktop.assistant.root_intent import RootIntent,RootProposal
from .freefall_brain_client import FreefallDesktopAsk


class _RetainedOriginalConnection:
    """One exact native grant's actual original Hub/Session across local tasks."""
    def __init__(self,scope,scope_current,data,config):
        from desktop.assistant.freefall_brain import FreefallOwnedBrain
        self.scope,self.scope_current,self.data=scope,scope_current,data
        self.active=None;self.ask=None;self.created=None;self.display_args=None;self.closed=False
        self.brain=FreefallOwnedBrain(config)
        self.session=self.brain.new_session(self.current,feature_current=self.feature_current)
    def current(self):
        a=self.active
        # The exact production native provider already verifies the original
        # lifetime. Do not reattach a competing zero-wait memory DB read.
        return (not self.closed and a is not None and self.scope_current() is True
                and a[0].current() is True and (type(a[0]) is FreefallProviderLease
                    and a[0].task.native_only is True or a[1]() is True))
    def feature_current(self,event,metadata):
        a=self.ask
        return (a is not None and self.current() and
                (event=="capability" and metadata=="say.stream" and callable(a._on_event)
                 or a.drawing_feature(event,metadata)))
    def attach(self,lease,current,config):
        if self.closed or self.active is not None or self.scope_current() is not True or not lease.current() or current() is not True:return False
        if self.created is not None:
            if not self.session.renew_after_native_unbind(config,lambda:self.scope_current() is True and lease.current() and current() is True):
                return False
        self.active=(lease,current);return True
    def start(self,*args,**kw):
        if not self.current():raise FreefallRetired("original desktop scope unavailable",reason="original_session_scope_unconfirmed")
        descriptor=(args,kw)
        if self.created is None:
            self.created=self.session.start(*args,**kw);self.display_args=descriptor
        elif descriptor!=self.display_args:
            # The original v1 session.create selected the real mode/display.
            # No reuse of stale geometry or a different actual permission.
            self.close()
            raise FreefallRetired("original session mode or geometry changed",reason="original_session_descriptor_changed")
        return self.created
    def detach(self,lease):
        if self.active is None or self.active[0] is not lease:return False
        self.ask=None;self.active=None;lease.close()
        return self.scope_current() is True and not self.closed
    def close(self):
        if self.closed:return
        self.closed=True;active=self.active;self.active=None;self.ask=None
        try:self.brain.close()
        finally:
            try:
                if active is not None:active[0].close()
            finally:self.data.cleanup()


class _OwnedTaskSession:
    # A first exact Task scope, not the permanent product session lifetime.
    # Full original sustained queue/session reuse follows upon positive
    # same-native scope renewal; never pretend stale prior input is current.
    def __init__(self,session,brain,lease,data,*,partial_text=None,retained=None):
        self.session,self.brain,self.lease,self.data=session,brain,lease,data
        self.retained=retained
        self.partial_text=partial_text;self._task_sent=False;self._final=None;self._sent_full=False
        self._closed=False;self._lock=threading.Lock()
        self._user_inputs=[];self._input_task_ids=set();self._accept_input=True
    def __getattr__(self,name):return getattr(self.session,name)
    def enqueue_user_input(self,text,claim,current):
        # Private mailbox only. Original Session.start owns the actual queue.
        if type(text) is not str or not text.strip() or not callable(claim) or not callable(current):return False
        with self._lock:
            if self._closed or not self._accept_input or not self._task_sent or current() is not True:return False
            if claim() is not True:return False
            self._user_inputs.append(text);return True
    def drain_user_input(self):
        while True:
            with self._lock:
                if not self._user_inputs or not self._input_task_ids:return
                text=self._user_inputs.pop(0)
            self.session.accept_original_user_input(text)
    def note_original_task(self,ident):
        with self._lock:
            self._input_task_ids.add(ident)
    def terminal_input_settled(self):
        with self._lock:
            if self._user_inputs or not self.session.original_idle():return False
            self._accept_input=False;return True
    def start(self,*args,**kw):
        return self.retained.start(*args,**kw) if self.retained is not None else self.session.start(*args,**kw)
    def finish_native_task(self,native_known=False):
        # Native release was independently proved by the actual owning
        # worker. Preserve the original session only on this same grant.
        if self.retained is not None and native_known is True and self.retained.detach(self.lease):
            with self._lock:self._closed=True
            return
        self.close()
    def task(self,text,spoken=False,**kw):
        with self._lock:
            partial=self.partial_text;final=self._final
            if partial is not None and self._task_sent:raise RuntimeError("original partial task already submitted")
        if partial is None:
            result=self.session.task(text,spoken=spoken,**kw)
            with self._lock:self._task_sent=True
            return result
        # Same actual local Task and original pipeline: the user's literal
        # partial, or their already received full utterance before dispatch.
        # Do not hold the correction lock while writing the owner socket.
        result=self.session.task(final if final is not None else partial,spoken=True,partial_voice=final is None)
        with self._lock:
            self._task_sent=True;self._sent_full=final is not None
            if final is None and self._final is not None:
                self.session.complete_partial_voice(self._final)
        return result
    def correct(self,text):
        with self._lock:
            if self._closed or self.partial_text is None or self._final is not None:return False
            self._final=text
            if self._task_sent:return self.session.complete_partial_voice(text)
            return True
    def correction_status(self):
        with self._lock:
            if self._final is None:return 'not_received'
            if self.session._partial_final_delivered or self._sent_full and bool(self.session._tasks):
                return 'original_applied'
            return 'unconfirmed'
    def close(self):
        with self._lock:
            if self._closed:return
            self._closed=True
        if self.retained is not None:
            self.retained.close();return
        try:self.session.close()
        finally:
            try:self.brain.close()
            finally:self.lease.close();self.data.cleanup()


class OfficialFreefallVisionLink:
    def __init__(self,model,*,decider="local",confirm=None,on_event=None):
        if decider not in ("local","structured:deepseek:deepseek-flash"):
            raise ValueError("explicit original available Freefall decider required")
        if confirm is not None and not callable(confirm) or on_event is not None and not callable(on_event):
            raise ValueError("actual original app presentation callbacks required")
        self.provider=OfficialFreefallProviderLink(model);self.model=model
        self.decider,self.confirm,self.on_event=decider,confirm,on_event
        self._lock=threading.RLock();self._bound=None;self._pending_final=None;self._retained=None
    def available(self):return self.provider.available()
    def close(self):
        with self._lock:
            conn=self._retained;self._retained=None
        if conn is not None:conn.close()
    def bind(self,app,task,origin,*,scope=None,scope_current=None):
        if (type(task) is not delegation.Delegation or type(origin) is not tuple or len(origin)!=2
                or type(origin[0]) is not RootIntent or type(origin[1]) is not RootProposal or origin[1].origin is not origin[0]
                or origin[1].kind!="visual" or (origin[0].text if getattr(task,"native_only",False) else origin[1].goal)!=task.goal or not origin[0].visual
                or not delegation.current(app,task) or not self.available()):
            raise PermissionError("actual original Root desktop scope required")
        with self._lock:
            b=_BoundFreefall(self,app,task,origin,scope,scope_current)
            self._bound=b
            if self._pending_final is not None and self._pending_final[0] is task:
                b.final_text=self._pending_final[1]
            self._pending_final=None
            return b

    def correct_voice(self,app,task,text):
        if type(text) is not str or not text.strip() or not delegation.current(app,task):return False
        with self._lock:
            b=self._bound
            if b is None or b.task is not task:
                self._pending_final=(task,text);return True
            if b.app is not app or not b.origin[0].voice_partial or b.final_text is not None:return False
            b.final_text=text
            return b.owned.correct(text) if b.owned is not None else True

    def matches_original_instant(self,app,task,text):
        with self._lock:
            b=self._bound
            if b is None or b.app is not app or b.task is not task or b.owned is None:return False
            try:return b.owned.session.original_instant_matches(text) is True
            except Exception:return False

    def enqueue_voice(self,app,task,text,claim,current):
        with self._lock:
            b=self._bound
            if b is None or b.app is not app or b.task is not task or b.owned is None:return False
            return b.owned.enqueue_user_input(text,claim,current)

    def correction_status(self,task):
        with self._lock:
            b=self._bound
            if b is None or b.task is not task:return 'unconfirmed'
            return b.owned.correction_status() if b.owned is not None else 'unconfirmed'

class _BoundFreefall:
    def __init__(self,link,app,task,origin,scope,scope_current):
        self.link,self.app,self.task,self.origin=link,app,task,origin
        self.scope,self.scope_current=scope,scope_current
        self.final_text=None;self.owned=None
    def start(self,stop,current):
        from desktop.assistant.freefall_brain import FreefallOwnedBrain
        lease=self.link.provider.bind(self.app,self.task,self.origin,stop,current)
        data=brain=session=conn=None
        try:
            # Same real native worker/Portal grant. Keep the original
            # configuration's data directory and its original session.
            retained=self.scope is not None and callable(self.scope_current) and self.scope_current() is True
            if retained:
                with self.link._lock:
                    conn=self.link._retained
                    if conn is not None and (conn.closed or conn.scope!=self.scope or conn.scope_current() is not True):
                        self.link._retained=None;conn.close();conn=None
                if conn is not None:
                    data=conn.data
                    config=lease.original_config(data_dir=data.name,decider=self.link.decider)
                    if not conn.attach(lease,current,config):
                        raise PermissionError("original prior session did not settle")
                else:
                    data=tempfile.TemporaryDirectory(prefix="ff-brain-",dir=lease.root)
                    config=lease.original_config(data_dir=data.name,decider=self.link.decider)
                    conn=_RetainedOriginalConnection(self.scope,self.scope_current,data,config)
                    if not conn.attach(lease,current,config):raise PermissionError("original desktop scope unavailable")
                    with self.link._lock:self.link._retained=conn
                brain,session=conn.brain,conn.session
            else:
                data=tempfile.TemporaryDirectory(prefix="ff-brain-",dir=lease.root)
                config=lease.original_config(data_dir=data.name,decider=self.link.decider)
                brain=FreefallOwnedBrain(config)
                ask=None
                session=brain.new_session(lambda:lease.current() and current() is True,
                    feature_current=lambda event,metadata:ask is not None and (
                        event=="capability" and metadata=="say.stream" and callable(self.link.on_event)
                        or ask.drawing_feature(event,metadata)))
            from freefall.audio.utterance import clean_transcript
            partial=clean_transcript(self.origin[0].text) if self.origin[0].voice_partial else None
            with self.link._lock:
                bound=_OwnedTaskSession(session,brain,lease,data,partial_text=partial,retained=conn)
                self.owned=bound
                if self.final_text is not None and not bound.correct(self.final_text):raise PermissionError('retired original task correction')
            transport_current=(lease.current if type(lease) is FreefallProviderLease and self.task.native_only is True else None)
            ask=FreefallDesktopAsk(bound,self.task,stop,current,transport_current=transport_current,
                recipient_current=lease.recipient_current,confirm=self.link.confirm,
                on_event=(lambda event:self.link.on_event(self.app,self.task,event,current)) if self.link.on_event is not None else None,
                observe_only=self.origin[1].observe_only,existing_focus_only=self.origin[1].existing_focus_only)
            if conn is not None:conn.ask=ask
            return ask
        except BaseException:
            if conn is not None:
                with self.link._lock:
                    if self.link._retained is conn:self.link._retained=None
                conn.close()
            else:
                if session is not None:session.close()
                if brain is not None:brain.close()
                if data is not None:data.cleanup()
            lease.close()
            raise
