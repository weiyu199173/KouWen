"""Exact owned test-canvas adapter, never a system pointer sampler.
No navigation, browser launch, screen capture or HTTP event ingestion. Optional
manual/QA host drives poll on its own browser thread, under its separate local
permission. No always-on pointer listener or trajectory queue lives in a page.
"""
from time import monotonic_ns
from desktop.dsh_visual.reference_evidence import Bounds


class OwnedWindowPointer:
    def __init__(self,element,board):
        self.board=board;self.owner=element
        self.window=element.evaluate_handle("""(el,[w,h])=>{
          if(location.href!=='about:blank'||self!==top||el.ownerDocument!==document||
             el.tagName!=='CANVAS'||el.width!==w||el.height!==h)throw Error('not owned board');
          const doc=document, rect=el.getBoundingClientRect(),until=performance.now()+15000;
          if(rect.width!==w||rect.height!==h)throw Error('unproven board geometry');
          let valid=true, finish=null;
          const live=()=>valid&&performance.now()<until&&el.isConnected&&el.ownerDocument===doc&&
            doc.visibilityState==='visible'&&el.width===w&&el.height===h&&
            el.getBoundingClientRect().left===rect.left&&el.getBoundingClientRect().top===rect.top&&
            el.getBoundingClientRect().width===w&&el.getBoundingClientRect().height===h;
          const stop=()=>{valid=false;if(finish)finish(null);
            el.removeEventListener('pointerleave',stop);self.removeEventListener('blur',stop);
            self.removeEventListener('pagehide',stop);doc.removeEventListener('visibilitychange',visible)};
          const visible=()=>{if(doc.hidden)stop()};
          el.addEventListener('pointerleave',stop);self.addEventListener('blur',stop);
          self.addEventListener('pagehide',stop);doc.addEventListener('visibilitychange',visible);
          setTimeout(stop,15000);
          return {clock:()=>live()?performance.now()/1000:null,close:stop,
            once:()=>new Promise(resolve=>{
              if(!live()||finish){resolve(null);return}
              const start=performance.now(),end=Math.min(start+65,until);
              const done=v=>{clearTimeout(timer);el.removeEventListener('pointermove',move);finish=null;resolve(v)};
              const move=e=>{if(!live()){done(null);return}
                if(performance.now()>=end){done([]);return}
                if(e.timeStamp>=start&&e.timeStamp<end&&e.isTrusted&&e.target===el&&e.view===self&&e.pointerType==='mouse'&&e.isPrimary)
                  done([e.timeStamp/1000,Math.floor(e.clientX-rect.left),Math.floor(e.clientY-rect.top)])};
              const timer=setTimeout(()=>done([]),Math.max(0,end-performance.now()));finish=done;
              el.addEventListener('pointermove',move);
            })};
        }""",[board.surface.width,board.surface.height])
        self.closed=False

    @classmethod
    def attach(cls,element,board):
        if board.port is None or not board.port.available() or not board.claim_pointer(element):return None
        return cls(element,board)

    def mark(self):
        lo=monotonic_ns()
        stamp=self.window.evaluate('(w)=>w.clock()')
        hi=monotonic_ns()
        return stamp is not None and self.board.clock_sample(self.owner,stamp,Bounds(lo,hi))

    def poll(self):
        if self.closed or self.board.port is None or not self.board.port.available():
            self.close();return False
        try:
            if not self.mark():raise ValueError
            row=self.window.evaluate('(w)=>w.once()')
            if row is None or not self.mark():raise ValueError
            if self.board.port is None or not self.board.port.available():
                self.close();return False
            if row:self.board.pointer(self.owner,*row)
            return True
        except Exception:
            self.close();return False

    def close(self):
        if self.closed:return
        self.closed=True
        self.board.retire()
        try:self.window.evaluate('(w)=>w.close()')
        except Exception:pass
        self.window.dispose()
