"""Explicit read-only own-window hit diagnostics. No event coordinates/content."""
import json
import time

WEB_EVENTS=frozenset((
    'web_orb_enter','web_orb_leave','web_orb_down','web_orb_up','web_orb_lost',
    'web_orb_cancel','web_orb_click','web_orb_click_bubble',
    'web_other_down','web_other_up','web_other_click','web_untrusted',
))
GTK_EVENTS=frozenset(f'gtk_{owner}_{event}' for owner in ('view','window')
                     for event in ('enter','leave','down','up'))
NATIVE_EVENTS=frozenset((
    'layout_current','layout_old','layout_invalid','layout_size_mismatch','layout_pin_mismatch',
    'native_message_rejected','native_begin_old_serial','native_begin_not_revealed',
    'native_begin_layout_unknown','native_begin_pin_unknown','native_begin_waiting',
    'native_begin_outside_orb','native_begin_accepted','native_begin_deferred',
    'native_move_accepted','native_move_no_gesture','native_move_unavailable',
    'native_end_accepted','native_end_no_gesture','shape_set','shape_changed','shape_empty_set','shape_nonempty_set',
    'own_redraw_requested','own_redraw_unavailable','own_after_paint',
))
EVENTS=WEB_EVENTS|GTK_EVENTS|NATIVE_EVENTS

# Executed only as a second scope-checked native injected listener. Read
# event type and target ownership; do not read coordinates, keys, text,
# paths, other windows, pointer identities or pointer movement.
WEB_SCRIPT=r"""
(() => {
  const orb=document.getElementById('summon');
  if(!orb)return;
  let active=true,timer=0;
  const listeners=[];
  const send=kind=>{
    if(!active)return;
    try{webkit.messageHandlers.xukongOrbHitDiagnostic.postMessage(JSON.stringify(kind))}catch{}
  };
  const trusted=(event,kind)=>{
    if(!active)return;
    if(event.isTrusted)send(kind);else send('web_untrusted');
  };
  function attach(node,name,fn,capture=false){
    node.addEventListener(name,fn,{capture,passive:true});
    listeners.push([node,name,fn,capture]);
  }
  function stop(){
    if(!active)return;
    active=false;
    if(timer)clearTimeout(timer);
    for(const [node,name,fn,capture] of listeners)node.removeEventListener(name,fn,capture);
    listeners.length=0;
  }
  window.__kwStopOrbHitDiagnostic=stop;
  timer=setTimeout(stop,90000); // independent local fail-safe
  for(const [name,kind] of [['pointerenter','enter'],['pointerleave','leave'],
    ['lostpointercapture','lost'],['pointercancel','cancel']]){
    attach(orb,name,e=>trusted(e,'web_orb_'+kind));
  }
  for(const [name,kind] of [['pointerdown','down'],['pointerup','up'],['click','click']]){
    // Own document capture observes even a drag-click later suppressed
    // by the original summon listener; never consumes the event.
    attach(document,name,e=>{
      if(active)trusted(e,(orb===e.target||orb.contains(e.target)?'web_orb_':'web_other_')+kind);
    },true);
  }
  attach(orb,'click',e=>trusted(e,'web_orb_click_bubble'));
})();
"""

class HitDiagnostics:
    """Fixed count-only output for at most 90 seconds; no persistence here."""
    def __init__(self,redraw=False,*,clock=time.monotonic,emit=None):
        if type(redraw) is not bool:raise ValueError('Expected diagnostic mode')
        self.redraw=redraw;self.clock=clock;self.start=clock()
        self.emit=emit or (lambda row:print(json.dumps(row,sort_keys=True,separators=(',',':')),flush=True))
        self.counts={name:0 for name in sorted(EVENTS)}
        self.closed=False;self.gtk_connections=[];self.last_signature=None;self.reported_regions=0;self.reported_scale=None;self.paint_at_shape=None
    def active(self):
        return not self.closed and self.clock()-self.start<90
    def record(self,name):
        if self.active() and type(name) is str and name in self.counts:
            self.counts[name]=min(10000,self.counts[name]+1)
    def web_message(self,raw):
        if type(raw) is not str or len(raw)>64:return
        try:name=json.loads(raw)
        except (ValueError,TypeError):return
        if type(name) is str and name in WEB_EVENTS:self.record(name)
    def shape_set(self,signature,region_count,scale):
        """Signature is an ephemeral local raster equality check, not logged."""
        if not self.active():return False
        self.record('shape_set');self.reported_regions=max(0,min(10,region_count))
        self.record('shape_nonempty_set' if self.reported_regions else 'shape_empty_set')
        self.reported_scale=scale if type(scale) is int and 1<=scale<=4 else None
        changed=signature!=self.last_signature
        self.last_signature=signature
        if changed:
            self.record('shape_changed');self.paint_at_shape=self.counts['own_after_paint']
        return changed and self.redraw
    def sample(self,*,rectangles=None,scale=None,revealed=False,layout_ready=False,
               pin_verified=False,waiting=False,retained=False,drag=False,above=None,final=False):
        if self.closed:return False
        elapsed=max(0,min(90000,round((self.clock()-self.start)*1000)))
        end=final or not self.active()
        row={'kind':'orb_hit_diagnostics','schema':1,'stage':'final' if end else 'sample',
             'elapsedMs':elapsed,'redrawTrial':self.redraw,'counts':dict(self.counts),
             'ownInputRectangles':rectangles if type(rectangles) is int and 0<=rectangles<=65535 else None,
             'requestedRegions':self.reported_regions,'requestedScale':self.reported_scale,
             'afterPaintSinceShapeChange':None if self.paint_at_shape is None else self.counts['own_after_paint']-self.paint_at_shape,
             'gtkScale':scale if type(scale) is int and 1<=scale<=4 else None,
             'revealed':bool(revealed),'layoutReady':bool(layout_ready),'pinVerified':bool(pin_verified),
             'placementWaiting':bool(waiting),'retainedOrb':bool(retained),'dragActive':bool(drag),
             'above':above if type(above) is bool else None}
        try:self.emit(row)
        except Exception:pass
        if end:
            self.closed=True;self.detach_gtk()
        return not end
    def bind_gtk(self,widget,owner,Gdk):
        if owner not in ('window','view'):return
        try:
            # Extra passive subscriptions only, never grab/focus/consume.
            m=Gdk.EventMask
            # WebKit already subscribes to its own button input. Add
            # only crossing events, never compete for ButtonPressMask.
            widget.add_events(m.ENTER_NOTIFY_MASK|m.LEAVE_NOTIFY_MASK)
        except (AttributeError,TypeError,RuntimeError):pass
        for signal,event in (('enter-notify-event','enter'),('leave-notify-event','leave'),
                             ('button-press-event','down'),('button-release-event','up')):
            kind=f'gtk_{owner}_{event}'
            def observed(*_args,name=kind):
                self.record(name);return False
            handle=widget.connect(signal,observed)
            if type(handle) is int and handle>0:self.gtk_connections.append((widget,handle))
    def detach_gtk(self):
        old=self.gtk_connections;self.gtk_connections=[]
        for widget,handle in old:
            try:widget.disconnect(handle)
            except (RuntimeError,AttributeError,TypeError):pass
