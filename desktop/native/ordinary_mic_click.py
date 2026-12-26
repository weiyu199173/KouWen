"""One original-own-window physical event witness for microphone activation.

No global mouse/key listener, new device path, or renderer-supplied permission.
A current GTK gesture plus the exact same validated visible control and
current capture revision are needed. This does not identify physical persons
or claim XTEST resistance. The original private source lease owns capture.
"""
import math
import time
from .macos_overlay import hits


class NativeMicClick:
    def __init__(self,open_action,*,clock=time.monotonic):
        if not callable(open_action):raise ValueError("exact native activation required")
        self.open_action,self.clock=open_action,clock
        self._press=None
        self._last_serial=0

    def retire(self,*,document=False):
        self._press=None
        if document:self._last_serial=0

    def observe(self,kind,area,placement,revision,x=None,y=None):
        self.retire()
        if (kind not in ("pointer","key") or area is None or type(placement) is not int
                or type(revision) is not int or revision<1):return False
        if kind=="pointer" and (not all(type(n) in (float,int) and math.isfinite(n) for n in (x,y))
                or not hits(x,y,(area,))):return False
        self._press=(kind,area,placement,revision,x,y,self.clock())
        return True

    def consume(self,row,area,placement):
        old=self._press;self.retire()
        if (type(row) is not list or len(row)!=5 or type(row[0]) is not int
                or not self._last_serial<row[0]<2**53 or type(row[1]) is not int or row[1]<1):return False
        serial,revision,kind,x,y=row
        self._last_serial=serial
        if old is None:return False
        pk,rect,epoch,expected_revision,px,py,when=old
        if (kind!=pk or area is None or area!=rect or placement!=epoch or revision!=expected_revision
                or not 0<=self.clock()-when<=3):return False
        if kind=="pointer":
            if (not all(type(n) in (int,float) and math.isfinite(n) for n in (x,y))
                    or not hits(x,y,(area,)) or math.hypot(px-x,py-y)>12):return False
        elif kind!="key" or x is not None or y is not None:return False
        # The existing controller atomically admits this exact current
        # revision only once. No replay or synthesized permission.
        try:return self.open_action(revision) is True
        except Exception:return False
