"""Opt-in, content-free counters for ONE already authorized timed dictation.

No device access, PCM retention, per-frame trace, transcript, voice identity,
recognition, network, or permission. Never changes the original energy/VAD,
ADC/FIR/clock, utterance length or Stop policies.
"""
from array import array
from math import isqrt
import sys
from threading import Lock
from .mic import ARM_FIELDS

_FRAME_SAMPLES=480
_MAX_FRAMES=400  # existing 12-second ceiling, diagnostic counter ceiling only
_PHASES=frozenset(('opening','arming','listening','sealing','releasing','decoding','publishing'))
_RESULTS=frozenset(('draft_ready','withdrawn','deadline','no_onset','utterance_limit','timed_window_expired',
    'driver_unavailable','device_open_failed','timed_arm_rejected','timed_frame_rejected',
    'seal_rejected','release_unknown','asr_failed','asr_empty','draft_refused','draft_publish_failed',
    'unexpected_failure'))


class DictationDiagnostics:
    """Immutable-at-read aggregate snapshots; no device or decision API."""
    def __init__(self):
        self._lock=Lock()
        self._reset()
        self._phase='idle'

    def _reset(self):
        self._phase='opening'
        self._result=None
        self._level=self._min_voiced=self._tail=None
        self._configured_rate=self._timed_rate=self._released=None
        self._arm={k:None for k in ARM_FIELDS}
        self._frames=self._polls=self._voiced=self._high=self._quiet=self._max_high=self._max_quiet=0
        self._squares=self._samples=self._clips=self._dc_abs=self._peak=0
        self._rms_min=self._rms_max=None
        self._truncated=False

    def begin(self,*,level,min_voiced,tail_frames):
        with self._lock:
            self._reset()
            if not all(type(n) is int and n>0 for n in (level,min_voiced,tail_frames)):
                self._phase='unavailable'
                return
            self._level,self._min_voiced,self._tail=level,min_voiced,tail_frames

    def phase(self,value):
        with self._lock:
            if self._result is None and self._level is not None and value in _PHASES:self._phase=value

    def configured_rate(self,rate):
        # Existing chosen stream format only. No querying device or stream again.
        with self._lock:
            if type(rate) is int and 16000<=rate<=96000:self._configured_rate=rate

    def timed_rate(self,rate):
        # Only the original successful arm_timed result reaches this method.
        with self._lock:
            if type(rate) is int and rate in (16000,44100,48000):self._timed_rate=rate

    def arm_observation(self,value):
        # Exact fixed labels from Capture, independent of its actual value or errors.
        if type(value) is not dict:return
        known={}
        for key,allowed in ARM_FIELDS.items():
            v=value.get(key)
            if type(v) is not str or v not in allowed:return
            known[key]=v
        with self._lock:
            if self._result is None and self._level is not None:self._arm=known

    def missing_poll(self):
        with self._lock:
            if self._result is None and self._level is not None:self._polls=min(1000,self._polls+1)

    def observe(self,pcm):
        if type(pcm) is not bytes or len(pcm)!=2*_FRAME_SAMPLES:return
        # Only local temporaries, not retained across calls. Exact same energy
        # calculation as the original voiced_pcm(), never a second decision.
        a=array('h');a.frombytes(pcm)
        if sys.byteorder!='little':a.byteswap()
        ss=sum(x*x for x in a)
        peak=max(abs(x) for x in a)
        clips=sum(abs(x)>=32767 for x in a)
        dc=abs(sum(a))
        rms=isqrt(ss//_FRAME_SAMPLES)
        with self._lock:
            if self._result is not None or self._level is None:return
            if self._frames>=_MAX_FRAMES:self._truncated=True;return
            self._frames+=1
            loud=ss>=_FRAME_SAMPLES*self._level*self._level
            self._voiced+=int(loud)
            self._high=self._high+1 if loud else 0
            self._quiet=0 if loud else self._quiet+1
            self._max_high=max(self._max_high,self._high)
            self._max_quiet=max(self._max_quiet,self._quiet)
            self._rms_min=rms if self._rms_min is None else min(self._rms_min,rms)
            self._rms_max=rms if self._rms_max is None else max(self._rms_max,rms)
            self._squares+=ss
            self._samples+=_FRAME_SAMPLES
            self._clips+=clips
            self._peak=max(self._peak,peak)
            self._dc_abs+=dc

    def finish(self,reason,*,release_known):
        with self._lock:
            if self._result is not None:return
            if reason not in _RESULTS:reason='unexpected_failure'
            self._result=reason
            self._phase='done'
            # None means no actual Capture was obtained, NOT device release.
            self._released=release_known if type(release_known) is bool else None

    def snapshot(self):
        with self._lock:
            n,loud=self._frames,self._voiced
            steady=(n>=10 and self._rms_min is not None and self._rms_min>0
                    and self._rms_max<=2*self._rms_min)
            if not n:signal='no_valid_pcm'
            elif not loud:signal='below_voice_gate'
            elif self._min_voiced is not None and loud<self._min_voiced:signal='brief_above_gate'
            elif self._tail is not None and loud*100>=85*n and self._max_quiet<self._tail:
                signal='above_gate_without_pause'
            else:signal='mixed_levels'
            return dict(**self._arm,schema=1,phase=self._phase,result=self._result,configured_rate=self._configured_rate,
                timed_rate=self._timed_rate,release_known=self._released,valid_frames=n,empty_polls=self._polls,
                voiced_frames=loud,quiet_frames=n-loud,max_consecutive_quiet=self._max_quiet,
                final_consecutive_quiet=self._quiet,max_consecutive_voiced=self._max_high,
                rms_min=self._rms_min,rms_max=self._rms_max,
                rms=isqrt(self._squares//self._samples) if self._samples else None,
                peak=self._peak if n else None,clipped_samples=self._clips,
                clipping_ppm=self._clips*1000000//self._samples if self._samples else None,
                mean_abs_block_dc=self._dc_abs//self._samples if self._samples else None,
                low_variation=steady,signal=signal,truncated=self._truncated,
                voice_level=self._level,min_voiced=self._min_voiced,tail_frames=self._tail)
