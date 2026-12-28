"""Deadline pacing of the existing persistent native Linux capture loop.

No new source, capture thread, model or wait per action. Successful actual
visual mutation may move the *next current stream deadline* earlier, within
bounded frame gap/load; failed/unknown/release/move/no-op do not.
"""
from pathlib import Path
def once(s,a,b):
    if s.count(a)!=1:raise ValueError("capture pacing anchor "+a[:100])
    return s.replace(a,b,1)

def core(s):
    s=once(s,"    background_actions: u8,","    background_actions: u8,\n    owner_visual_mutation:bool,")
    s=once(s,"            background_actions: 0,","            background_actions: 0,owner_visual_mutation:false,")
    s=once(s,'''    fn record_action(&mut self) {
        if self.cfg.mode == Mode::Background {
            self.background_actions = self.background_actions.saturating_add(1);
        }
    }''','''    fn record_action(&mut self) {
        if self.cfg.mode == Mode::Background {
            self.background_actions = self.background_actions.saturating_add(1);
        }
        self.mark_owner_visual_mutation();
    }
    fn mark_owner_visual_mutation(&mut self){
        // The real successfully completed original Drive input path, not
        // a model command proposal or a queued/failed/unknown action.
        if self.owner_verified&&self.cfg.mode==Mode::Drive
            &&self.cfg.platform.as_deref()==Some("linux")
            &&self.b.capture.owner_geometry_supported(){
            self.owner_visual_mutation=true;
        }
    }
    pub fn take_owner_visual_mutation(&mut self)->bool{
        std::mem::take(&mut self.owner_visual_mutation)
    }''')
    return once(s,'''        if let Line::Open { target } = &line {
            return self.open(target,c.activate==Some(true));
        }''','''        if let Line::Open { target } = &line {
            let result=self.open(target,c.activate==Some(true));
            // A submitted native open is only an early visual-observation
            // hint, never a claim that the app/page is actually visible.
            if result.is_ok(){self.mark_owner_visual_mutation();}
            return result;
        }''')

def linux_owner(s):
    s=once(s,"const IDLE_FRAME:Duration=Duration::from_secs(1);",'''const IDLE_FRAME:Duration=Duration::from_secs(1);
const MIN_READBACK_GAP:Duration=Duration::from_millis(125);
const ACTION_READBACK_DELAY:Duration=Duration::from_millis(75);
// DirectOwnerBootstrap.MAX_FRAME_AGE_NS is 3 s. This is only a best-effort
// scheduling budget, never an extension of the actual FrameIdentity age.
const ACTIVE_FRESHNESS_BUDGET:Duration=Duration::from_millis(2900);

fn capture_deadline(last:Instant,cost:Duration,active:bool,readback:Option<Instant>)->Instant{
    let base=if active{FRAME_INTERVAL}else{IDLE_FRAME};
    // Wall cost of the previous real capture+encode+send, not an invented
    // CPU benchmark. A slow source never catches up a queue of frames.
    // The previous frame's capture lower bound is at/before its start.
    // While active, do not deliberately schedule its estimated replacement
    // completion beyond the 3 s strict frame lease: interval + last_cost.
    // Very slow actual capture may still miss that window; no catch-up
    // queue/false freshness or parallel source is created. Idle retains
    // its bounded low-load floor until speech/task activity resumes.
    let max_floor=if active||readback.is_some(){
        ACTIVE_FRESHNESS_BUDGET.saturating_sub(cost).max(MIN_READBACK_GAP)
    }else{Duration::from_secs(8)};
    let load_floor=cost.saturating_mul(2).min(max_floor);
    let regular=last+base.max(load_floor);
    if let Some(readback)=readback{
        let earliest=last+MIN_READBACK_GAP.max(load_floor);
        regular.min(readback.max(earliest))
    }else{regular}
}''')
    s=once(s,"last_frame:Instant,preparing:bool,","last_frame:Instant,last_capture_cost:Duration,readback_due:Option<Instant>,preparing:bool,")
    s=once(s,"last_frame:Instant::now()-IDLE_FRAME,preparing:false,","last_frame:Instant::now()-IDLE_FRAME,last_capture_cost:Duration::ZERO,readback_due:None,preparing:false,")
    s=once(s,'''  self.last_frame=Instant::now();let sent=self.client.capture_once()?;
  let frame_seq''','''  self.last_frame=Instant::now();self.readback_due=None;
  let sent=self.client.capture_once()?;
  self.last_capture_cost=self.last_frame.elapsed();
  let frame_seq''')
    s=once(s,'''  self.client.poll_user()?;let event=if self.client.stopped(){None}else{self.client.pump(TICK)?};self.client.poll_user()?;''',
        '''  self.client.poll_user()?;
  let now=Instant::now();
  let active=self.preparing||!self.active.is_empty()||self.burst.active(now);
  let wait=if self.no_screen{TICK}else{
      TICK.min(capture_deadline(self.last_frame,self.last_capture_cost,active,self.readback_due).saturating_duration_since(now))
  };
  let event=if self.client.stopped(){None}else{self.client.pump(wait)?};
  self.client.poll_user()?;''')
    s=once(s,'''  let period=if self.preparing||!self.active.is_empty()||self.burst.active(Instant::now()){FRAME_INTERVAL}else{IDLE_FRAME};
  // The target belongs to the actual frame before the next capture attempt.
  let guide_targets=self.client.take_guide_targets();
  if !self.no_screen&&!self.client.stopped()&&self.last_frame.elapsed()>=period{self.capture_receipt()?;}''',
        '''  let now=Instant::now();
  if self.client.take_owner_visual_mutation()&&!self.no_screen&&!self.client.stopped(){
      // Coalesce success burst; normal periodic deadline still bounds
      // delay even if several actual commands finish before the next frame.
      self.readback_due=Some(now+ACTION_READBACK_DELAY);
  }
  let active=self.preparing||!self.active.is_empty()||self.burst.active(now);
  // The target belongs to the actual frame before the next capture attempt.
  let guide_targets=self.client.take_guide_targets();
  if !self.no_screen&&!self.client.stopped()
      &&now>=capture_deadline(self.last_frame,self.last_capture_cost,active,self.readback_due){
      self.capture_receipt()?;
  }''')
    return s+'''
#[cfg(test)]
mod owner_readback_pacing_tests{
 use super::*;
 use freefall_client_core::{backend::{Capture,Frame},fakes,owner::{self,Role},privacy::{CapturePlan,WindowInfo},
     protocol::DisplayInfo,transport::{mem_pair,Incoming,MemTransport}};
 use crate::monitor::{ChannelMonitor,StopMethods};
 use serde_json::json;
 const TOKEN:&str="synthetic-pacing-owner-token-not-real";
 struct ScopedCapture(Box<dyn Capture>);
 impl Capture for ScopedCapture{
    fn displays(&self)->Vec<DisplayInfo>{self.0.displays()}
    fn display_bounds(&self,id:u32)->Option<[f64;4]>{self.0.display_bounds(id)}
    fn windows(&self)->Vec<WindowInfo>{self.0.windows()}
    fn owner_geometry_supported(&self)->bool{true}
    fn grab(&mut self,id:u32,plan:&CapturePlan)->Result<Frame,String>{self.0.grab(id,plan)}
 }
 fn receive(t:&mut MemTransport)->Value{loop{match t.recv(Duration::from_secs(2)).unwrap().unwrap(){
   Incoming::Text(s)=>return serde_json::from_str(&s).unwrap(),Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed")}}}
 fn send(t:&mut MemTransport,kind:&str,data:Value){
   t.send_text(json!({"type":kind,"id":"fixture","session":"pacing","ts":1.,"data":data}).to_string()).unwrap();
 }
 fn drain(t:&mut MemTransport){while t.recv(Duration::from_millis(5)).unwrap().is_some(){}}
 #[test]fn normal_period_and_bounded_action_and_slow_capture_gap(){
    let t=Instant::now();let fast=Duration::from_millis(20);
    assert_eq!(capture_deadline(t,fast,true,None),t+FRAME_INTERVAL);
    assert_eq!(capture_deadline(t,fast,false,None),t+IDLE_FRAME);
    assert_eq!(capture_deadline(t,fast,true,Some(t+Duration::from_millis(70))),t+MIN_READBACK_GAP);
    assert_eq!(capture_deadline(t,fast,true,Some(t+Duration::from_millis(280))),t+FRAME_INTERVAL);
    let slow=Duration::from_millis(180);
    assert_eq!(capture_deadline(t,slow,true,Some(t+Duration::from_millis(80))),t+Duration::from_millis(360));
    // The prior 2× floor would postpone a 1.2 s capture until 2.4 s
    // and make its estimated next completion 3.6 s, past the strict lease.
    let costly=Duration::from_millis(1200);
    assert_eq!(capture_deadline(t,costly,true,None),t+Duration::from_millis(1700));
    assert_eq!(capture_deadline(t,costly,false,None),t+Duration::from_millis(2400));
    // If capture itself is too slow, this only avoids extra intentional
    // idle time; actual native time/FrameFactory still decides freshness.
    let very_slow=Duration::from_millis(1600);
    assert_eq!(capture_deadline(t,very_slow,true,None),t+Duration::from_millis(1300));
 }
 #[test]fn actual_original_command_success_coalesces_one_early_frame_no_release_or_failed_hint(){
    let(a,mut b)=mem_pair();let(mut backends,h)=fakes::backends(None);
    backends.capture=Box::new(ScopedCapture(backends.capture));
    let real=Real{backends,target:None,monitor:Some(ChannelMonitor::idle()),monitor_error:None,stops:StopMethods::default()};
    let brain=std::thread::spawn(move||{
        let c=receive(&mut b);let n=c["data"]["owner_nonce"].as_str().unwrap();
        send(&mut b,"session.created",json!({"session":"pacing","brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,n),
            "provider":"fake","decider":"local","stt":"off"}));b
    });
    let gate=Gate::new(None,false,Box::new(|_,_|Some("yes".into())));
    let mut c=LinuxOwner::attach("ws://127.0.0.1:8765/v1/session",TOKEN.into(),Mode::Drive,None,a,real,gate,None,&mut |_|{}).unwrap();
    let mut b=brain.join().unwrap();c.capture_receipt().unwrap();c.take_frame_receipt();drain(&mut b);
    let grabs=*h.grabs.borrow();
    c.last_frame=Instant::now()-Duration::from_millis(150);
    send(&mut b,"computer.commands",json!({"cmds":[{"cmd_id":"c1","line":"click 100 100 left","mode":"drive","frame_seq":1}]}));
    let update=c.tick().unwrap();assert!(update.results[0].ok);assert!(update.frame.is_none());
    assert!(c.readback_due.is_some());assert_eq!(*h.grabs.borrow(),grabs);
    // Exercise scheduling deadline without real sleep or changing any
    // capture origin time/FrameIdentity.
    c.readback_due=Some(Instant::now()-Duration::from_millis(1));
    let update=c.tick().unwrap();assert!(update.frame.is_some());
    assert_eq!(*h.grabs.borrow(),grabs+1);assert!(c.readback_due.is_none());drain(&mut b);
    send(&mut b,"computer.commands",json!({"cmds":[{"cmd_id":"release","line":"release all","mode":"drive","frame_seq":2}]}));
    let update=c.tick().unwrap();assert!(update.results[0].ok);assert!(c.readback_due.is_none());
    *h.fail_after.borrow_mut()=Some(0);
    send(&mut b,"computer.commands",json!({"cmds":[{"cmd_id":"failed","line":"click 100 100 left","mode":"drive","frame_seq":2}]}));
    let update=c.tick().unwrap();assert!(!update.results[0].ok);assert!(c.readback_due.is_none());
    assert_eq!(*h.grabs.borrow(),grabs+1);
    c.stop().unwrap();
 }
}
'''

def prepare_native_capture_pacing(stage):
    stage=Path(stage).resolve()
    changes={"clients/core/src/session.rs":core,"clients/linux/src/owner_runtime.rs":linux_owner}
    output={stage/p:fn((stage/p).read_text()) for p,fn in changes.items()}
    for p,s in output.items():p.write_text(s)
