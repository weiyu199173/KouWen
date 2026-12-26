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
from desktop.assistant.freefall_provider_lease import OfficialFreefallProviderLink
from desktop.assistant.root_intent import RootIntent,RootProposal
from .freefall_brain_client import FreefallDesktopAsk


class _OwnedTaskSession:
    # A first exact Task scope, not the permanent product session lifetime.
    # Full original sustained queue/session reuse follows upon positive
    # same-native scope renewal; never pretend stale prior input is current.
    def __init__(self,session,brain,lease,data,*,partial_text=None):
        self.session,self.brain,self.lease,self.data=session,brain,lease,data
        self.partial_text=partial_text;self._task_sent=False;self._final=None;self._sent_full=False
        self._closed=False;self._lock=threading.Lock()
    def __getattr__(self,name):return getattr(self.session,name)
    def task(self,text,spoken=False,**kw):
        with self._lock:
            partial=self.partial_text;final=self._final
            if partial is not None and self._task_sent:raise RuntimeError("original partial task already submitted")
        if partial is None:return self.session.task(text,spoken=spoken,**kw)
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
        self._lock=threading.RLock();self._bound=None;self._pending_final=None
    def available(self):return self.provider.available()
    def bind(self,app,task,origin):
        if (type(task) is not delegation.Delegation or type(origin) is not tuple or len(origin)!=2
                or type(origin[0]) is not RootIntent or type(origin[1]) is not RootProposal or origin[1].origin is not origin[0]
                or origin[1].kind!="visual" or origin[1].goal!=task.goal or not origin[0].visual
                or not delegation.current(app,task) or not self.available()):
            raise PermissionError("actual original Root desktop scope required")
        with self._lock:
            b=_BoundFreefall(self,app,task,origin)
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

    def correction_status(self,task):
        with self._lock:
            b=self._bound
            if b is None or b.task is not task:return 'unconfirmed'
            return b.owned.correction_status() if b.owned is not None else 'unconfirmed'

class _BoundFreefall:
    def __init__(self,link,app,task,origin):
        self.link,self.app,self.task,self.origin=link,app,task,origin
        self.final_text=None;self.owned=None
    def start(self,stop,current):
        from desktop.assistant.freefall_brain import FreefallOwnedBrain
        lease=self.link.provider.bind(self.app,self.task,self.origin,stop,current)
        data=brain=session=None
        try:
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
                bound=_OwnedTaskSession(session,brain,lease,data,partial_text=partial)
                self.owned=bound
                if self.final_text is not None and not bound.correct(self.final_text):raise PermissionError('retired original task correction')
            ask=FreefallDesktopAsk(bound,self.task,stop,current,
                recipient_current=lease.recipient_current,confirm=self.link.confirm,
                on_event=(lambda event:self.link.on_event(self.app,self.task,event,current)) if self.link.on_event is not None else None,
                observe_only=self.origin[1].observe_only,existing_focus_only=self.origin[1].existing_focus_only)
            return ask
        except BaseException:
            if session is not None:session.close()
            if brain is not None:brain.close()
            lease.close()
            if data is not None:data.cleanup()
            raise
