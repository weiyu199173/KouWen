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
    def __init__(self,session,brain,lease,data):
        self.session,self.brain,self.lease,self.data=session,brain,lease,data
        self._closed=False;self._lock=threading.Lock()
    def __getattr__(self,name):return getattr(self.session,name)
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
    def available(self):return self.provider.available()
    def bind(self,app,task,origin):
        if (type(task) is not delegation.Delegation or type(origin) is not tuple or len(origin)!=2
                or type(origin[0]) is not RootIntent or type(origin[1]) is not RootProposal or origin[1].origin is not origin[0]
                or origin[1].kind!="visual" or origin[1].goal!=task.goal or not origin[0].visual
                or not delegation.current(app,task) or not self.available()):
            raise PermissionError("actual original Root desktop scope required")
        return _BoundFreefall(self,app,task,origin)

class _BoundFreefall:
    def __init__(self,link,app,task,origin):
        self.link,self.app,self.task,self.origin=link,app,task,origin
    def start(self,stop,current):
        from desktop.assistant.freefall_brain import FreefallOwnedBrain
        lease=self.link.provider.bind(self.app,self.task,self.origin,stop,current)
        data=brain=session=None
        try:
            data=tempfile.TemporaryDirectory(prefix="ff-brain-",dir=lease.root)
            config=lease.original_config(data_dir=data.name,decider=self.link.decider)
            brain=FreefallOwnedBrain(config)
            session=brain.new_session(lambda:lease.current() and current() is True)
            bound=_OwnedTaskSession(session,brain,lease,data)
            return FreefallDesktopAsk(bound,self.task,stop,current,
                recipient_current=lease.recipient_current,confirm=self.link.confirm,on_event=self.link.on_event,
                observe_only=self.origin[1].observe_only,existing_focus_only=self.origin[1].existing_focus_only)
        except BaseException:
            if session is not None:session.close()
            if brain is not None:brain.close()
            lease.close()
            if data is not None:data.cleanup()
            raise
