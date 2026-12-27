"""A GIO submission is not the opened window. Reuse its original frame lane."""
from dataclasses import dataclass
import math

def _name(s):
    return ' '.join(s.casefold().split()) if isinstance(s,str) else ''

@dataclass(frozen=True)
class GioReceipt:
    name: str
    display: str
    registered_id: str
    seq: int
    posted_t: float
    client_t: float|None
    def matches(self,text):
        n=_name(text)
        return bool(n and n in {_name(self.name),_name(self.display),_name(self.registered_id)})

def record_gio(sink,cmd,frame,result,observed):
    """Only the authenticated native Linux GIO receipt has this meaning."""
    s=sink.s
    if not getattr(s,'owner',False) or getattr(s,'platform',None)!='linux' or cmd.verb!='open' or not isinstance(observed,dict):
        return
    if observed.get('via')!='gio-submitted' or observed.get('submission_only') is not True or observed.get('open')!='app':
        return
    # A badly localized registry string must not make an actual submission
    # disappear into the old instant-success path. Fall back to the exact
    # requested name for visual checking, never to an invented foreground.
    display,registered_id=observed.get('opened_app'),observed.get('registered_id')
    clean=lambda v: v if isinstance(v,str) and 0<len(v)<=256 and v.isprintable() else ''
    display,registered_id=clean(display),clean(registered_id)
    display=display or registered_id or cmd.args['text']
    r=GioReceipt(cmd.args['text'],display,registered_id,frame.seq,result.posted_t,result.posted_client_t)
    rows=getattr(sink,'gio_receipts',None)
    if rows is None:rows=[];sink.gio_receipts=rows
    rows.append(r)
    sink.gio_receipt=r

def previous_gio(sink,name):
    return next((r for r in reversed(getattr(sink,'gio_receipts',())) if r.matches(name)),None)

def has_visual_decider(brain):
    # The original LocalDecider answers step_done with a fixed 0.5 and
    # never consumes screenshot pixels. That is not visual verification.
    d=getattr(brain,'decider',None)
    return d is not None and getattr(d,'name','')!='local'

async def fresh_gio_frame(brain):
    receipt=getattr(brain.executor,'gio_receipt',None)
    if receipt is None:return True
    if brain.killswitch.stopped or brain._frames_held_now():return False
    frame=await brain.ring.wait_next_after(receipt.seq,receipt.posted_t,
        brain.cfg.app_response_timeout_s,receipt.client_t)
    if frame is None or frame.seq<=receipt.seq or brain.killswitch.stopped or brain._frames_held_now():return False
    if receipt.client_t is not None:
        captured=frame.meta.get('captured')
        if not isinstance(captured,(float,int)) or isinstance(captured,bool) or not math.isfinite(captured) or captured<receipt.client_t:return False
    return frame

async def verify_instant_gio(brain):
    receipt=getattr(brain.executor,'gio_receipt',None)
    if receipt is None:raise ValueError('GIO receipt required')
    label=receipt.display or receipt.name
    why=f'“{label[:80]}” launch submitted, but no fresh screen confirmed the requested window'
    if not has_visual_decider(brain):return why
    frame=await fresh_gio_frame(brain)
    if frame is False:return why
    # Obtain the original decision model's step_done verdict. A new frame or
    # a changed frame alone is not proof; even unchanged new frames can
    # establish that an existing window is already visibly in front.
    from freefall.decide import base as dq
    answers=await brain._decide([dq.step_done()],
        text=f'Task: open {label}\nExpected effect: the actual application {label} is visibly open in front on this new screenshot. A launch submission, loading icon, or other application is not enough.',
        images=[frame])
    p=answers[0].probability if answers and getattr(answers[0],'backend','')!='local' else None
    if brain.killswitch.stopped or brain._frames_held_now():return why
    return None if isinstance(p,(float,int)) and not isinstance(p,bool) and math.isfinite(p) and brain.cfg.done_threshold<=p<=1 else why
