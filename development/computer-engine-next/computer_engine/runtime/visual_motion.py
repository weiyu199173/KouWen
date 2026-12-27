"""Horizon render-only motion adapter. No UI command or native input action.

Each callback below is an actual view/native event supplied by the existing
owner. It may select a clip, never change the underlying task state or infer
an effect from animation or speech text. Real session clients attach later.
"""
from dataclasses import dataclass

CLIPS=frozenset('flip barrel tumble arrive idle near tap rest wake listen speak rethink unsure mute think act verify approve done notice stop hold fail lift land yield hide'.split())
_DURATIONS={'arrive':1.2,'tap':.86,'wake':1.15,'mute':.8,'rethink':.95,'notice':2.1,'done':1.55,'land':.93,'hide':.95,'flip':2.9,'barrel':2.55,'tumble':3.8}
_CRITICAL={'stop','approve','hold','fail','verify','act','think'}


@dataclass(frozen=True)
class Motion:
    clip:str
    until:float|None=None


class VisualMotion:
    """For the view thread, generation-scoped. No timers, jobs or history."""
    def __init__(self):
        self.generation=None;self.transient=None;self.dragging=False;self.near=False
        self.sleeping=False;self.hidden=False;self.yielding=False;self.stop_pending=False;self.reviewing=False;self.clarifying=False

    def begin(self,generation,now):
        self.__init__();self.generation=generation
        self.transient=Motion('arrive',now+_DURATIONS['arrive'])

    def _pulse(self,clip,now):self.transient=Motion(clip,now+_DURATIONS[clip])

    def signal(self,generation,event,now,*,base='idle'):
        """Only trusted original/native UI callbacks, not model text."""
        if generation!=self.generation or generation is None:return False
        if event=='pressed':self._pulse('tap',now)
        elif event=='hover_enter':self.near=True
        elif event=='hover_leave':self.near=False
        elif event=='drag_begin':self.dragging=True
        elif event=='drag_end':
            if not self.dragging:return False
            self.dragging=False;self._pulse('land',now)
        elif event=='mic_opened':self._pulse('wake',now)
        elif event=='mic_closed':self._pulse('mute',now)
        elif event=='correction_accepted':self._pulse('rethink',now)
        elif event=='reminder_new':self._pulse('notice',now)
        elif event=='sleep_started':self.sleeping=True
        elif event=='sleep_ended':self.sleeping=False;self._pulse('wake',now)
        elif event=='yield_started':self.yielding=True
        elif event=='yield_ended':self.yielding=False
        elif event=='hide_started':self._pulse('hide',now)
        elif event=='hidden':self.hidden=True
        elif event=='shown':self.hidden=False;self._pulse('arrive',now)
        elif event=='stop_started':self.stop_pending=True;self.transient=None
        elif event=='stop_released':self.stop_pending=False
        elif event=='review_started':self.reviewing=True
        elif event=='review_ended':self.reviewing=False
        elif event=='clarification_needed':self.clarifying=True
        elif event=='clarification_resolved':self.clarifying=False
        elif event=='effect_verified':self._pulse('done',now)
        elif event.startswith('idle_accent:'):
            clip=event.partition(':')[2]
            if clip not in ('flip','barrel','tumble') or base!='idle' or self.dragging or self.near or self.hidden or self.sleeping or self.transient:return False
            self._pulse(clip,now)
        else:return False
        return True

    def pose(self,generation,base,now,*,reduced_motion=False):
        if generation!=self.generation:return Motion('hold')
        if base not in CLIPS:return Motion('hold')
        if self.transient and now>=self.transient.until:self.transient=None
        if self.stop_pending:return Motion('stop')
        if base in ('hold','approve','fail'):return Motion(base)
        if self.reviewing:return Motion('verify')
        if self.clarifying:return Motion('unsure')
        if self.transient and not reduced_motion:
            if self.transient.clip=='rethink' and base in ('idle','listen','think','act'):return self.transient
            if base=='idle':return self.transient
        if base in _CRITICAL or base in ('listen','speak'):return Motion(base)
        if self.hidden or self.sleeping:return Motion('rest')
        if self.yielding:return Motion('yield')
        if self.dragging:return Motion('lift')
        if self.near and not reduced_motion:return Motion('near')
        return Motion('idle')
