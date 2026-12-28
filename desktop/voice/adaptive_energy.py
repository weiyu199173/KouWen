"""Optional local energy classifier for the original ordered listening lane.

Derived from the reviewed Freefall adaptive VAD principle (MIT): quietest
post-arm frame, relative noise margin and active/idle hysteresis. This is
only a per-frame classifier. The existing source owns pre-roll, endpoint,
capture generation, ASR, cancellation and all authority. A sustained energy
signal is not proof of a human voice or acoustic echo cancellation.
"""
from array import array
from math import log10, sqrt
import sys

STARTUP_FRAMES = 4


def rms_dbfs(pcm: bytes) -> float:
    if type(pcm) is not bytes or len(pcm) != 960:
        raise ValueError("ordered PCM16 frame required")
    samples = array("h")
    samples.frombytes(pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    squares = sum(v*v for v in samples)
    return 20*log10(sqrt(squares/len(samples))/32768.0) if squares else -120.0


class AdaptiveEnergy:
    """One source-generation noise floor; no audio storage or extra capture."""

    def __init__(self):
        self.noise_db = -60.0
        self._calibration = []
        self._peak = -120.0
        self._steady = 0
        self._lo = self._hi = -120.0

    def reset_utterance(self):
        self._peak = -120.0
        self._steady = 0

    def voiced(self, pcm: bytes, *, active: bool, waiting_quiet: bool) -> bool | None:
        db = rms_dbfs(pcm)
        # Calibration only in the original post-arm quiet gate. No ordinal
        # can be issued in that gate. Never suppress an admitted utterance.
        if waiting_quiet and len(self._calibration) < STARTUP_FRAMES:
            self._calibration.append(db)
            self.noise_db = min(-28.0, max(-95.0, min(self._calibration)))
            return None  # calibration is not proven quiet or voiced
        threshold = max(-57.0 if active else -54.0,
                        self.noise_db + (8.0 if active else 12.0))
        loud = db > threshold
        if not active:
            self.reset_utterance()
            if not loud:
                self.noise_db = min(-28.0, max(-95.0, .95*self.noise_db + .05*db))
            else:
                self._peak = db
            return loud
        if not loud:
            self._steady = 0
            return False
        self._peak = max(self._peak, db)
        if db > self._peak - 10.0:
            self._steady = 0
            return True
        lo, hi = min(self._lo, db), max(self._hi, db)
        if self._steady and hi - lo <= 6.0:
            self._steady += 1
            self._lo, self._hi = lo, hi
        else:
            self._lo = self._hi = db
            self._steady = 1
        # Only classify a long, substantially quieter stable run as noise.
        # The original 19/26-frame quiet tail still owns the actual seal.
        if self._steady >= 25:
            self.noise_db = min(-28.0, max(self.noise_db, self._hi))
            return False
        return True
