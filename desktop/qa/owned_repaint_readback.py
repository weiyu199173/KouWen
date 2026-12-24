"""Bounded delayed repaint measurement, not a real input or model trial.

The original synchronous control loop receives a synthetic app trigger in
place of apply. The *owned app itself* schedules a harmless marker repaint.
The original ForegroundScreen/OwnedBoundary supply independent new frames.
Private mode may only open an authenticated new xvfb-run display, never the
user display. Synthetic mode does not connect to any display. No XTEST, calls
to a model/API, screenshot export, or real task/dispatch receipt.
"""
from argparse import ArgumentParser
from io import BytesIO
import json
import os
from threading import Event, RLock, Timer
import time

from PIL import Image, ImageDraw

from desktop.control.loop import run
from desktop.control.readback import scope_issue, shows_after_dispatch
from desktop.dsh_visual.native import Surface
from .owned_window_readback import OwnedBoundary, Witness
from .owned_xvfb_window import AFTER, BEFORE, BUTTON, HEIGHT, MARK, ORIGIN, WIDTH, Window
from .private_fixture_x11 import require_private_xvfb

DELAYS = (0, 150, 350, 550, 800, None)
FAULTS = (None, 'stop', 'expiry', 'focus')
CHOICE = {'action':'click','x':BUTTON[0]+1,'y':BUTTON[1]+1,
          'evidence':'synthetic fixture trigger only','expected':'owned marker changes'}


class NativeRepaintWindow(Window):
    def __init__(self):
        super().__init__(observation_only=True)

    def paint_result(self):
        with self.lock:
            self.sample()
            self.color = AFTER
            self._paint()
            self._sync()  # server acknowledges painting; not an observed pixel result


class MemoryRepaintWindow:
    """Explicit substitute for environments without a private Xvfb."""
    def __init__(self):
        self.lock=RLock()
        self.identity=Witness(Surface(321,WIDTH,HEIGHT,1,os.getpid(),time.monotonic_ns()),ORIGIN)
        self.color=BEFORE
        self.retired=False
        self.grabs=self.posts=self.clicks=0

    def sample(self):
        with self.lock:
            if self.retired:
                raise PermissionError('fictional source retired')
            return self.identity

    def pixels(self):
        with self.lock:
            self.sample()
            image=Image.new('RGB',(WIDTH,HEIGHT),(24,43,60))
            draw=ImageDraw.Draw(image)
            x,y,w,h=MARK
            draw.rectangle((x,y,x+w-1,y+h-1),fill=tuple(self.color.to_bytes(3,'big')))
            self.grabs+=1
            return image

    def paint_result(self):
        with self.lock:
            self.sample()
            self.color=AFTER

    def switch_away_and_back(self):
        with self.lock:
            self.retired=True

    def click(self,*_):
        raise AssertionError('no native input in a repaint observation trial')

    def __enter__(self):
        return self

    def __exit__(self,*_):
        with self.lock:
            self.retired=True


def _marker(frame):
    with Image.open(BytesIO(frame.png),formats=('PNG',)) as image:
        x,y,w,h=MARK
        pixel=image.convert('RGB').getpixel((x+w//2,y+h//2))
    value=int.from_bytes(bytes(pixel),'big')
    return 'before' if value==BEFORE else ('after' if value==AFTER else 'other')


class FixtureScreen:
    """Original observation seam, one synthetic app event instead of apply."""
    requires_target_scope=True

    def __init__(self,native,delay,fault):
        self.native=native
        self.screen=OwnedBoundary(native).open()
        self.delay,self.fault=delay,fault
        self.before=None
        self.triggered=None
        self.dispatch_bound=None
        self.paint_done=None
        self.app_events=0
        self.samples=[]
        self.timers=[]
        self.errors=[]
        self.decisions=[]
        self.stop_event=Event()

    def _schedule(self,seconds,action):
        def guarded():
            try:action()
            except Exception:self.errors.append('owned_fixture_event_failed')
        if seconds==0:
            guarded()
            return
        timer=Timer(seconds,guarded)
        timer.daemon=True
        self.timers.append(timer)
        timer.start()

    def _paint(self):
        self.native.paint_result()
        self.paint_done=time.monotonic()

    def stopped(self):
        # Separate explicit withdrawal/deadline fixtures. Neither confirms
        # nor retracts an application effect previously triggered.
        return (self.stop_event.is_set() or
                self.fault=='expiry' and self.triggered is not None
                and time.monotonic()>=self.triggered+.15)

    def capture(self):
        frame=self.screen.capture()
        self.samples.append((frame.captured,_marker(frame)))
        return frame

    def review_target_is_current(self,frame):
        return self.screen.review_target_is_current(frame)

    def apply(self,frame,choice,stopped):
        # This is NOT ForegroundScreen.apply and not a device dispatch.
        # It merely tells the owned fictional program to repaint once.
        if (self.app_events or choice!=CHOICE or stopped()
                or not self.screen.review_target_is_current(frame)):
            return False
        self.before=frame
        self.screen.close()
        self.app_events+=1
        self.triggered=time.monotonic()
        if self.fault=='stop':
            self._schedule(.15,self.stop_event.set)
        if self.fault=='focus':
            self._schedule(.15,self.native.switch_away_and_back)
        if self.delay is not None:
            self._schedule(self.delay/1000,self._paint)
        return True

    def choose(self,goal,frame,history):
        # Static local decisions, not DSH or a model. Never issue a new
        # action in the second turn or declare the fictional goal verified.
        self.decisions.append({'history':len(history),'marker':_marker(frame)})
        if len(self.decisions)==1:
            return json.dumps(CHOICE)
        if len(self.decisions)!=2 or len(history)!=1 or history[0].get('verified') is not False:
            raise AssertionError('unexpected readback decision')
        return json.dumps({'action':'ask','evidence':'new pixels only','expected':'independent verification remains'})

    def progress(self,stage):
        if stage=='reading_back':
            self.dispatch_bound=time.monotonic()  # conservative later than loop's dispatch bound

    def late_read(self):
        # ONE additional local measurement, not a model request or a new
        # permission. Not run after revocation, expiry or lost foreground.
        if self.fault is not None or self.before is None or self.dispatch_bound is None:
            return None
        deadline=self.triggered+1.35
        active=lambda:not self.stopped() and time.monotonic()<deadline
        remaining=self.triggered+.95-time.monotonic()
        if remaining>0:
            time.sleep(remaining)
        if not active():
            return None
        started=time.monotonic()
        current=self.screen.capture_for_review(self.before,active)
        if (current is None or current is self.before or not active()
                or not self.before.captured<self.dispatch_bound<current.captured
                or current.captured<started
                or not shows_after_dispatch(current,self.dispatch_bound,time.monotonic())
                or scope_issue(self.before,current,required=True)
                or self.screen.review_capture_is_current(current) is not True or not active()):
            return None
        return {'marker':_marker(current),'capture_ms':round((current.captured-self.triggered)*1000,1)}

    def cleanup(self):
        for timer in self.timers:timer.cancel()
        for timer in self.timers:
            timer.join(timeout=2.)
            if timer.is_alive():
                raise RuntimeError('owned fixture timer did not exit')
        self.screen.close()


def measure(delay,*,native_factory,fault=None):
    if (delay is not None and type(delay) is not int) or delay not in DELAYS or fault not in FAULTS:
        raise ValueError('unsupported fictional scenario')
    with native_factory() as native:
        fixture=FixtureScreen(native,delay,fault)
        try:
            outcome=run('Owned marker repaint experiment',fixture,fixture.choose,lambda _:True,
                        fixture.stopped,steps=2,progress=fixture.progress)
            late=fixture.late_read()
        finally:
            fixture.cleanup()
        # Joined timers, before reporting any evidence. This fixture never
        # acquires, attempts or reissues real input.
        if native.posts or native.clicks or fixture.app_events!=1 or outcome=='user_verified':
            raise AssertionError('unexpected authority or falsely verified result')
        post=fixture.samples[1] if len(fixture.samples)>1 else None
        return {'delay_ms':delay,'fault':fault,'outcome':outcome,
                'first_readback':None if post is None else post[1],
                'first_capture_ms':None if post is None else round((post[0]-fixture.triggered)*1000,1),
                'paint_done_ms':None if fixture.paint_done is None else round((fixture.paint_done-fixture.triggered)*1000,1),
                'late_readback':late,'app_events':fixture.app_events,
                'fixture_decisions':fixture.decisions,'owned_grabs':native.grabs,
                'real_input':0,'model_requests':0,'fixture_errors':list(fixture.errors)}


def main():
    parser=ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--private-xvfb',action='store_true')
    mode.add_argument('--synthetic',action='store_true')
    args=parser.parse_args()
    if args.private_xvfb:
        require_private_xvfb()  # before anything can open a display
    factory=NativeRepaintWindow if args.private_xvfb else MemoryRepaintWindow
    measurements=[measure(d,native_factory=factory) for d in DELAYS]
    measurements.extend(measure(800,native_factory=factory,fault=f) for f in FAULTS[1:])
    print(json.dumps({'source':'private_xvfb' if args.private_xvfb else 'memory_fixture',
                      'results':measurements,'verified_effects':0},ensure_ascii=False))


if __name__=='__main__':
    main()
