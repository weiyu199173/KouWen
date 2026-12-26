"""Ordinary direct speech energy classification, not a wake detector.

Adaptive noise-floor and steady-noise escape adapted from Freefall's MIT
audio/vad.py (a85dec96). Only classify each already-owned original 30 ms
PCM frame; the original ordered Capture/Utterance owns pre-roll, ordinal,
final seal, PCM bytes, cancellation and receipt. No new audio source/model.
"""
from array import array
from math import log10,sqrt
import sys

# Small, fixed startup quarantine after the already-cleared callback floor.
STARTUP_FRAMES=4
# Not a speech-content decision: preserve natural pauses before final seal.
TAIL_FRAMES=35

def rms_dbfs(pcm):
    if type(pcm) is not bytes or len(pcm)!=960:raise ValueError("ordered PCM frame")
    samples=array("h");samples.frombytes(pcm)
    if sys.byteorder!="little":samples.byteswap()
    acc=sum(v*v for v in samples)/len(samples)
    return 20*log10(sqrt(acc)/32768.) if acc else -120.

class OrdinaryEnergy:
    def __init__(self):
        self.noise_db=-60.
        self._calibration=[]
        self._peak=-120.
        self._steady_count=0
        self._steady_lo=self._steady_hi=-120.

    def calibrate(self,pcm):
        # Learning the quietest actual post-arm sample avoids a permanently
        # open/closed energy gate on fan noise. The original callback floor
        # has already discarded backlog; the preceding grant explicitly
        # describes possible driver buffering. This never sends any PCM.
        self._calibration=(self._calibration+[rms_dbfs(pcm)])[-STARTUP_FRAMES:]
        self.noise_db=min(-28.,max(-95.,min(self._calibration)))

    def voiced(self,pcm,*,active):
        db=rms_dbfs(pcm)
        # Freefall's relative noise margin. Lower absolute floor for weak
        # laptop inputs; do not lower other original KWS/VAD modes.
        voiced=db>max(-54.,self.noise_db+12.)
        if not active:
            self._peak=-120.;self._steady_count=0
            if not voiced:
                self.noise_db=max(-95.,.95*self.noise_db+.05*db)
            if voiced:self._peak=db
            return voiced
        if not voiced:return False
        if db>self._peak:self._peak=db
        if db>self._peak-10.:
            self._steady_count=0
            return True
        lo,hi=min(self._steady_lo,db),max(self._steady_hi,db)
        if self._steady_count and hi-lo<=6.:
            self._steady_lo,self._steady_hi=lo,hi;self._steady_count+=1
        else:
            self._steady_lo=self._steady_hi=db;self._steady_count=1
        # A steady lower room sound does not hold an utterance open forever.
        # Never force a complete final at the limit; original quiet and
        # minimum-voice checks still own complete utterance admission.
        if self._steady_count>=25:
            self.noise_db=max(self.noise_db,self._steady_hi)
            return False
        return True
