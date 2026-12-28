"""Display/audio provenance for native owner replies (not task routing).

The original Say packet has text only, no task/source identity. The latest
explicit input method chooses presentation: a real spoken submission enables
short replies; keyboard input switches to visual replies. This is not task
association and never waits on task history, state, or completion.
Only the adapter's genuine callback can change the acoustic state.
"""
from computer_engine.speech.pipeline import TtsState


class SystemVoiceProjection:
    def __init__(self):
        self.owner=None;self.epoch=0;self.serial=0;self.eligible=False
        self.playing=None;self.issued={};self.reserved=None;self.held=None

    def begin(self,owner):
        self.__init__();self.owner=owner

    def interrupt(self):
        self.epoch+=1;self.eligible=False;self.reserved=None;self.held=None
        # The previous sound may still be playing: preserve only its exact
        # actual END identity. Do not fake the callback from a stop request.
        self.issued={self.playing:None} if self.playing is not None else {}

    def close(self):
        self.interrupt();self.owner=None;self.playing=None;self.issued.clear()

    def typed(self):
        self.interrupt()

    def reserve(self):
        self.reserved=self.epoch;self.held=None

    def cancel_reservation(self,epoch):
        if self.reserved==epoch:self.reserved=None;self.held=None

    def hold(self,text):
        if self.reserved!=self.epoch:return False
        # One fast native reply may arrive during the actual transcript
        # write/drain. Keep only its first short say until send returns.
        if self.held is None and isinstance(text,str) and text.strip() and len(text)<=96:self.held=text
        return True

    def voice(self,epoch):
        if self.owner is None or epoch!=self.epoch:return None
        self.eligible=True;held=self.held;self.cancel_reservation(epoch)
        return held

    def issue(self,text):
        if not self.eligible or self.owner is None or not isinstance(text,str) or not text.strip() or len(text)>96:return None
        # This is a bounded receipt set, not another audio queue or task log.
        if len(self.issued)>=16:return None
        self.serial+=1;token=(self.owner,self.epoch,self.serial)
        self.issued[token]=None
        return token

    def rejected(self,token):
        if token!=self.playing:self.issued.pop(token,None)

    def state(self,token,event):
        if not isinstance(event,TtsState) or not isinstance(token,tuple) or len(token)!=3:return False
        if token[0]!=self.owner or token not in self.issued:return False
        if event.speaking:
            if token[1]!=self.epoch:return False
            self.playing=token;return True
        self.issued.pop(token,None)
        if token!=self.playing:return False
        self.playing=None;return True
