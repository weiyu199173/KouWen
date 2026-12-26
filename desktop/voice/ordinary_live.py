"""Explicit revocable normal-chat input. Not a time/physical wake proof.

An explicit native grant is for direct listening while the mic is on,
including possible driver buffering. The original Capture and reader own
all device I/O; the normal owner cannot silently reopen a released device.
"""
import threading


class OrdinaryMicLease:
    __slots__=("generation","_owner","_event","_lock","_source","_claimed","transcribe","authority_current")
    def __init__(self,owner,generation,transcribe,authority_current):
        if type(owner) is not object or type(generation) is not int or not 1<=generation<2**32 or not callable(transcribe) or not callable(authority_current):
            raise ValueError("ordinary microphone owner required")
        self.generation,self._owner,self.transcribe=generation,owner,transcribe
        self.authority_current=authority_current
        self._event=threading.Event();self._lock=threading.Lock()
        self._source=None;self._claimed=False

    def bind(self,owner,source):
        from .continuous import ContinuousSpeechSource
        with self._lock:
            if (owner is not self._owner or self._source is not None or self._event.is_set()
                    or type(source) is not ContinuousSpeechSource or source._ordinary_live is not self):return False
            self._source=source;return True

    def is_set(self):return self._event.is_set()

    def revoke(self,owner):
        if owner is not self._owner:return False
        self._event.set();return True


class _OrdinaryCaptureCancel:
    """Exact reader-only device start gate. Device callback is Event-only."""
    def __init__(self,lease,source):
        self._lease,self._source=lease,source

    def _claim(self):
        from .continuous import ContinuousSpeechSource
        s,a=self._source,self._lease
        if type(s) is not ContinuousSpeechSource or type(a) is not OrdinaryMicLease:return False
        with s._cond,a._lock:
            if (s._reader is not threading.current_thread() or s._ordinary_live is not a
                    or a._source is not s or a._claimed or s._capture is not None
                    or s._token is None or self.is_set()):return False
            a._claimed=True;return True

    def is_set(self):return self._source._cancel.is_set() or self._lease.is_set()
