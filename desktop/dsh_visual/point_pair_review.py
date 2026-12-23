"""Same-turn local review component; no recipient, send, acquisition, or input.

Only PointTurn's existing, source-bound, limited rendered thumbnails enter this
seam. A Host must still route the original private page and confirmed user gesture;
this object is not a public command handler, device permit or network approval.
"""
import base64
from dataclasses import dataclass,field
from hashlib import sha256
from hmac import compare_digest
import io
import math
import secrets
from threading import RLock
import time

from PIL import Image

ROLE = ('speaking','current')
LABEL = ('讲话时（仅用于理解指代）','当前画面')
LOCAL_ONLY = '仅在本机核对这两幅画面。没有发送、模型调用或操作电脑。'


@dataclass(frozen=True)
class _Preview:
    role: str
    ordinal: int
    width: int
    height: int
    sha256: str
    png: bytes = field(repr=False)
    def public(self,i):
        return dict(role=self.role,ordinal=self.ordinal,label=LABEL[i],width=self.width,
                    height=self.height,sha256=self.sha256,
                    image='data:image/png;base64,'+base64.b64encode(self.png).decode('ascii'))
    def witness(self):
        return (self.role,self.ordinal,self.sha256)


@dataclass(frozen=True)
class LocalPairConfirmation:
    """In-process receipt of local review only, never a transport capability."""
    task_id: str
    revision: int
    origin: object = field(repr=False)
    roles: tuple
    status: str = 'confirmed_local_only'


def _preview(role,ordinal,image):
    if (type(ordinal) is not int or ordinal<=0 or image.mode!='RGB' or
            not 0<image.width<=240 or not 0<image.height<=160):
        raise ValueError('not an existing bounded preview')
    # New pixels-only serialization of exactly the shown limited image.
    # The historical pointer is already on the historic thumbnail only.
    clean=Image.frombytes('RGB',image.size,image.tobytes())
    out=io.BytesIO();clean.save(out,'PNG')
    data=out.getvalue()
    return _Preview(role,ordinal,*clean.size,sha256(data).hexdigest(),data)


class PointPairReview:
    def __init__(self,turn,task,page,deadline,owns,*,clock=time.monotonic):
        from .point_sources import PointTurn
        if (type(turn) is not PointTurn or turn.feed.task is not task or page is None
                or not callable(owns) or type(deadline) is not float or not math.isfinite(deadline)
                or not 0<deadline-clock()<=15.):
            raise ValueError('original point scope and unextended deadline required')
        self.turn,self.task,self.page,self.owns=turn,task,page,owns
        self.origin=turn.window.origin
        self.task_id,self.revision=task.task_id,task.revision
        self.deadline,self.clock=deadline,clock
        self.lock=RLock()
        self._status='offered'
        self._issued=False
        self._publishing=False
        self._proof=secrets.token_hex(16)
        self._images=self._sample()
        if self._images is None:
            self.close()
            raise PermissionError('original pair unavailable')
        self._witness=tuple(p.witness() for p in self._images)
        self.current_ordinal=self._images[1].ordinal

    def _live(self):
        # Never call Host/source while holding the review's own lock.
        try:
            return (self.clock()<self.deadline and self.turn.feed.task is self.task and
                    self.task.task_id==self.task_id and self.task.revision==self.revision and
                    self.turn.window.origin is self.origin and self.turn.available() and
                    self.owns(self.turn,self.task,self.page) is True and
                    self.turn.available() and self.clock()<self.deadline)
        except Exception:
            return False

    def _challenge(self):
        # Only the original point worker calls this; it must be outside
        # h.lock and the polling HTTP handler so the page can answer.
        if self._live():
            try:
                if self.turn.present() is True and self._live():return True
            except Exception:pass
        self.close()
        return False

    def projection_live(self):
        """Cheap lock-only veto for a previously prepared private DTO.
        No source callbacks, waits or authority. Host must STILL check its
        exact original task/scope/page and own expiry when reading the DTO.
        """
        with self.lock:
            return (self._status=='offered' and self._images is not None and
                    self._issued and self.clock()<self.deadline)

    def _sample(self):
        if not self._live():return None
        pair=self.turn._point_pair()
        if pair is None:return None
        association,older,current=pair
        try:images=(_preview(ROLE[0],association.candidates[0],older),
                    _preview(ROLE[1],association.current,current))
        except (OSError,ValueError,IndexError):return None
        return images if self._live() else None

    def _verify(self,task,page):
        if task is not self.task or page is not self.page:return False
        with self.lock:
            if self._status not in ('offered','deciding','confirmed_local_only'):return False
        images=self._sample()
        if images is None or tuple(p.witness() for p in images)!=self._witness:
            self.close();return False
        if self.clock()>=self.deadline:
            self.close();return False
        return True

    def close(self):
        with self.lock:
            self._status='retired';self._images=None;self._proof=None;self._issued=False;self._witness=None;self._publishing=False

    def view(self,task,page):
        # The worker prepares a card before publishing it; HTTP polls read
        # that card, never invoke this challenge-waiting helper themselves.
        if not self._verify(task,page):return None
        with self.lock:
            if self._status not in ('offered','confirmed_local_only') or self._publishing:return None
            fresh=self._status=='offered' and not self._issued
            if fresh:self._publishing=True
        if fresh and (not self._challenge() or not self._verify(task,page)):
            self.close();return None
        with self.lock:
            self._publishing=False
            if self._status not in ('offered','confirmed_local_only') or self.clock()>=self.deadline:return None
            self._issued=self._status=='offered'
            card=dict(taskId=self.task_id,revision=self.revision,status=self._status,
                      reviewId=self._proof,notice=LOCAL_ONLY,
                      images=[p.public(i) for i,p in enumerate(self._images)])
        return card if self._verify(task,page) else None

    def decide(self,task,page,review_id,choice,selection=()):
        """Private owner passes an actual explicit choice, not an HTTP grant.
        Accepted selection identifies two EXACT role/ordinal/digest triples.
        """
        if not self._verify(task,page):return False
        with self.lock:
            if (self._status!='offered' or not self._issued or type(review_id) is not str
                    or len(review_id)!=32 or not review_id.isascii()
                    or not compare_digest(review_id,self._proof)):
                return False
            if self.clock()>=self.deadline:
                self.close();return False
            if type(choice) is str and choice=='reject':
                self._status='declined';self._images=None;self._proof=None;self._issued=False;self._witness=None
                return True

            strict=(type(selection) is tuple and len(selection)==2 and all(
                type(row) is tuple and len(row)==3 and type(row[0]) is str and
                type(row[1]) is int and type(row[2]) is str for row in selection))
            if type(choice) is not str or choice!='confirm_both' or not strict or selection!=self._witness:
                self.close();return False
            # Consume the choice before the one blocking fresh challenge.
            # Concurrent/replayed choices and read projections cannot use it.
            self._status='deciding';self._proof=None;self._issued=False
        if not self._challenge() or not self._verify(task,page):return False
        with self.lock:
            if self._status!='deciding' or self.clock()>=self.deadline:
                self.close();return False
            self._status='confirmed_local_only'
        # Pure exact-source validation after the local decision; no more
        # fresh challenge or any authority to send.
        return self._verify(task,page)

    def confirmation(self,task,page):
        if not self._verify(task,page):return None
        with self.lock:
            if self._status!='confirmed_local_only' or self.clock()>=self.deadline:return None
            # No image bytes, request token, new deadline, destination or action.
            receipt=LocalPairConfirmation(self.task_id,self.revision,self.origin,self._witness)
        return receipt if self._verify(task,page) else None
