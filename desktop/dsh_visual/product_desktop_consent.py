"""Same live product consent, separate from physical Portal/device authority.

Only the original already-approved GNOME policy peer may be parked after an
actual known physical release. No reusable bearer, persisted OS token,
permission-store editing, new peer, model, input, or silent OS chooser.
"""
import threading


def _yes(callback):
    try:return callback() is True
    except Exception:return False


class ProductDesktopConsent:
    def __init__(self,owner_current):
        if not callable(owner_current):raise ValueError('trusted desktop owner required')
        self._owner=owner_current;self._lock=threading.RLock()
        self._generation=0;self._policy=None;self._retiring=False;self._broken=False

    def generation(self):
        with self._lock:return self._generation

    def current(self,generation):
        with self._lock:
            return (generation==self._generation and not self._broken and not self._retiring and _yes(self._owner))

    def remembered(self):
        # Cheap local presentation only: never an OS-sharing or capture claim.
        with self._lock:
            return (self._policy is not None and self.current(self._generation) and
                _yes(lambda:self._policy.withdrawn() is False))

    def _finish_close(self,policy):
        known=_yes(policy.close)
        with self._lock:self._retiring=False;self._broken|=not known
        return known

    def _remove(self,policy,generation):
        with self._lock:
            if self._policy is not policy or self._generation!=generation:return False
            self._policy=None;self._retiring=True;return True

    def _watch(self,policy,generation):
        # No devices, no pixel sampling. Keep a parked peer only while the
        # original profile+process+configured scope and Shell signal survive.
        wake=threading.Event()
        while not wake.wait(.5):
            with self._lock:
                if self._policy is not policy or self._generation!=generation:return
            if self.current(generation) and _yes(lambda:policy.withdrawn() is False) and _yes(policy.retained_consent_current):continue
            if self._remove(policy,generation):self._finish_close(policy)
            return

    def park(self,generation,policy):
        # Only caller's original successful worker/Portal close invokes this.
        # Re-read the actual approved same peer, never trust its cached flag.
        if not self.current(generation) or not _yes(policy.retained_consent_current):return False
        with self._lock:
            if self._policy is not None or not self.current(generation):return False
            self._policy=policy
        threading.Thread(target=self._watch,args=(policy,generation),daemon=True).start()
        return True

    def checkout(self,generation):
        with self._lock:
            if not self.current(generation) or self._policy is None:return None
            policy=self._policy;self._policy=None
        if self.current(generation) and _yes(policy.retained_consent_current):return policy
        # No fresh grant while an old peer has unconfirmed retirement.
        with self._lock:self._retiring=True
        self._finish_close(policy)
        return None

    def discard(self,generation,policy):
        if self._remove(policy,generation):return self._finish_close(policy)
        return False

    def revoke(self):
        # User Stop/close on the native UI must not wait on Shell IPC. Any
        # racing old native release generation can no longer park a policy.
        with self._lock:
            self._generation+=1;policy=self._policy;self._policy=None
            if policy is None:return
            self._retiring=True
        threading.Thread(target=self._finish_close,args=(policy,),daemon=True).start()
