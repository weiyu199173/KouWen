"""The pinned original EnergyVAD owns ordinary segmentation on native frames.

The transport metadata is the existing clock-attested native sequence. This
adapter does not capture, estimate a second VAD, create a task or send audio.
"""
from collections import deque
from freefall.audio.vad import EnergyVAD,rms_dbfs
from .ordinary_live import ORDINARY_CLOUD_MAX_FRAMES

class OriginalOrdinarySegment:
    def __init__(self):
        self.vad=EnergyVAD(rate=16000,max_utterance_s=ORDINARY_CLOUD_MAX_FRAMES*.03)
        self.pre=deque(maxlen=10);self.frames=[];self.ordinal=None
        self.candidate_first=None;self.discard=False;self.started=False;self.quiet=0
        self.voiced=0

    def level(self,frame):
        return rms_dbfs(frame.pcm)>max(self.vad.min_db,self.vad.noise_db+self.vad.margin_db)

    def clear(self):
        floor=self.vad.noise_db
        self.__init__();self.vad.noise_db=floor

    def finish(self):
        self.frames=[];self.ordinal=None;self.candidate_first=None;self.started=False;self.voiced=0
        if not self.discard:self.quiet=0

    def feed(self,frame,loud):
        self.started=False
        if self.discard:
            # Original provider cap is not proof of a sentence boundary.
            # Wait actual original threshold/hangover before a new onset.
            self.quiet=0 if loud else self.quiet+1
            if self.quiet*30>=self.vad.hangover_ms:self.clear()
            return None
        active=bool(self.frames)
        if active:self.frames.append(frame)
        else:
            self.pre.append(frame)
            if loud:
                if self.candidate_first is None:self.candidate_first=frame
            else:self.candidate_first=None
        self.quiet=0 if loud else self.quiet+1
        self.voiced+=int(loud)
        for ev in self.vad.feed(frame.pcm,emit_speech=False):
            if ev.kind=='start':
                self.frames=list(self.pre);self.pre.clear();self.started=True
                if b''.join(f.pcm for f in self.frames)!=self.vad.utterance():
                    raise RuntimeError('original VAD start metadata mismatch')
            elif ev.kind=='end':
                frames=self.frames
                if not frames or b''.join(f.pcm for f in frames)!=ev.pcm:
                    raise RuntimeError('original VAD final metadata mismatch')
                if len(frames)>=ORDINARY_CLOUD_MAX_FRAMES:
                    # Even if a tail coincides with the cap, never submit a
                    # potentially truncated command or its remaining suffix.
                    self.discard=True;self.quiet=0
                    return 'too_long',None
                return 'final',frames
        return None
