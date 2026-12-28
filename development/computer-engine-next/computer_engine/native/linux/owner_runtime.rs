//! Persistent native Linux client using the original Client and Portal.
use std::{time::{Duration,Instant},sync::{Arc,atomic::{AtomicBool,Ordering}}};
use freefall_client_core::{Client,ClientConfig,consent::Gate,disclosure,privacy::{CaptureScope,private_display},protocol::{BrainEvent,Mode,CommandResult,FirstRequest,FirstProviderToBrain},session::{NativeEffects,SpeechEvent,GuideTarget},transport::{Transport,WsTransport}};
use serde_json::Value;
use crate::{Real,CLIENT_NAME,real_backends,require_monitor,user_monitor,with_cause};
const TICK:Duration=Duration::from_millis(50);
const FRAME_INTERVAL:Duration=Duration::from_millis(250);
const IDLE_FRAME:Duration=Duration::from_secs(1);
pub struct FrameReceipt{pub sent:bool,pub frame_seq:Option<u32>}
pub struct Update{pub event:Option<BrainEvent>,pub frame:Option<FrameReceipt>,pub guide_targets:Vec<GuideTarget>,pub said:Vec<String>,pub labels:Vec<String>,pub results:Vec<CommandResult>,pub log:Vec<String>}
pub struct LinuxOwner<T:Transport>{client:Client<T>,last_frame:Instant,preparing:bool,active:Vec<Value>,pending_frame:Option<FrameReceipt>,burst:freefall_client_core::app_wire::CaptureBurst}
impl LinuxOwner<WsTransport>{
 pub fn open(brain:&str,token:String,mode:Mode,private:Option<&str>,gate:Gate,effects:Option<Box<dyn NativeEffects>>,output:&mut dyn FnMut(String))->Result<Self,String>{
    Self::open_with_stop(brain,token,mode,private,gate,effects,output,Arc::new(AtomicBool::new(false)))
 }
 pub fn open_with_stop(brain:&str,token:String,mode:Mode,private:Option<&str>,gate:Gate,effects:Option<Box<dyn NativeEffects>>,output:&mut dyn FnMut(String),stop:Arc<AtomicBool>)->Result<Self,String>{
    if stop.load(Ordering::Acquire){return Err("owner stopped before open".into())}

    if token.len()<32{return Err("owner proof token missing".into())}
    if mode==Mode::Background&&private.is_none(){return Err("Background needs an app".into())}
    // Explicit user mode selection; Wayland compositor grant comes from real_backends.
    let real=real_backends(mode,private)?;
    if stop.load(Ordering::Acquire){return Err("owner stopped after native open".into())}
    let t=WsTransport::connect(brain,Duration::from_secs(5))?;
    Self::attach_with_stop(brain,token,mode,private,t,real,gate,effects,output,stop,true)
 }
}
impl<T:Transport> LinuxOwner<T>{
 #[cfg(test)]
 fn attach(brain:&str,token:String,mode:Mode,private:Option<&str>,t:T,real:Real,gate:Gate,effects:Option<Box<dyn NativeEffects>>,output:&mut dyn FnMut(String))->Result<Self,String>{
    Self::attach_with_stop(brain,token,mode,private,t,real,gate,effects,output,Arc::new(AtomicBool::new(false)),false)
 }
 fn attach_with_stop(brain:&str,token:String,mode:Mode,private:Option<&str>,t:T,real:Real,mut gate:Gate,effects:Option<Box<dyn NativeEffects>>,output:&mut dyn FnMut(String),stop:Arc<AtomicBool>,native_effects_allowed:bool)->Result<Self,String>{
  if stop.load(Ordering::Acquire){return Err("owner stopped before attach".into())}

  if token.len()<32{return Err("owner proof token missing".into())}
  let mut cfg=ClientConfig::new(CLIENT_NAME);cfg.mode=mode;cfg.owner_token=Some(token);cfg.drive_consent=mode==Mode::Drive;
  let displays=real.backends.capture.displays();let first=displays.first().ok_or("no display")?.id;
  cfg.scope=if let Some(name)=private{let binding=real.target.ok_or("no_target_app")?;let display=private_display(binding,&displays,&real.backends.capture.windows()).unwrap_or(first);CaptureScope::Private{display,binding,name:name.into()}}else{CaptureScope::FullScreen{display:first}};
  for line in real.stops.lines(){output(line)}
  let monitor=require_monitor(mode,real.monitor).map_err(|why|with_cause(why,real.monitor_error))?;
  let mut client=Client::new(cfg,t,real.backends);client.set_user_monitor(user_monitor(monitor));
  let stop_signal=stop.clone();client.set_local_stop(Box::new(move||stop_signal.load(Ordering::Acquire)));
  #[cfg(all(target_os="linux",feature="gio-apps"))]
  let effects=effects.or_else(||{
   if !native_effects_allowed{return None}
   use crate::registered_app::{LinuxEffects,DesktopInk};
   // The existing presentation-only renderer is optional. The real Portal
   // has selected the full-monitor Wayland session; this is only capability
   // preflight, no drawing, frame or input is sent before the original Gate.
   let ink:Option<Box<dyn DesktopInk>>=if cfg!(feature="pipewire")&&private.is_none()
       &&crate::display::detect(&|k|std::env::var(k).ok())==crate::display::DisplayServer::Wayland{
      match crate::gnome_ink::GnomeInk::connect(){Ok(x)=>Some(Box::new(x)),Err(e)=>{output(e);None}}
   }else{None};
   Some(Box::new(LinuxEffects::new(ink)) as Box<dyn NativeEffects>)
  });
  #[cfg(not(all(target_os="linux",feature="gio-apps")))]
  let _=native_effects_allowed;
  if let Some(e)=effects.as_ref(){client.set_native_draw_capability(e.as_ref());}
  if stop.load(Ordering::Acquire){let _=client.stop_owner();return Err("owner stopped during presentation initialization".into())}
  let created=client.start(Duration::from_secs(5))?;
  let mut recipients=disclosure::recipients(&created,&disclosure::env_base_url);recipients.extend(disclosure::brain_recipient(brain));
  gate.check(&recipients,output,&mut ||client.keep_alive(TICK))?;
  if stop.load(Ordering::Acquire){let _=client.stop_owner();return Err("owner stopped during recipient selection".into())}
  client.enable_gui_confirmations();
  if stop.load(Ordering::Acquire){let _=client.stop_owner();return Err("owner stopped during presentation initialization".into())}
  if let Some(e)=effects{client.set_native_effects(e);}
  Ok(Self{client,last_frame:Instant::now()-IDLE_FRAME,preparing:false,active:Vec::new(),pending_frame:None,burst:Default::default()})
 }
 pub fn text(&mut self,text:&str)->Result<(),String>{
  self.client.poll_user()?;if self.client.stopped(){return Err("owner stopped".into())}if text.trim().is_empty(){return Ok(())}
  self.preparing=true;
  self.capture_receipt()?;
  self.client.send_text(text)
 }
 fn capture_receipt(&mut self)->Result<(),String>{
  self.last_frame=Instant::now();let sent=self.client.capture_once()?;
  let frame_seq=if sent{self.client.native_frame_seq()}else{None};
  self.pending_frame=Some(FrameReceipt{sent,frame_seq});Ok(())
 }
 pub fn take_frame_receipt(&mut self)->Option<FrameReceipt>{self.pending_frame.take()}
 pub fn speech(&mut self,e:SpeechEvent<'_>)->Result<(),String>{
  self.client.poll_user()?;if self.client.stopped(){return Err("owner stopped".into())}
  if matches!(&e,SpeechEvent::Start{..}){self.preparing=true;}
  if matches!(&e,SpeechEvent::End{..}|SpeechEvent::Cancel{..}){self.preparing=false;}
  self.client.send_kouwen_speech(e)
 }
 pub fn capture_hint(&mut self,generation:u64,ordinal:u64,active:bool)->Result<(),String>{
  self.client.poll_user()?;if self.client.stopped(){return Err("owner stopped".into())}
  self.burst.update(generation,ordinal,active,Instant::now());Ok(())
 }
 pub fn first_decision(&mut self,request:&FirstRequest)->Result<(),String>{
  self.client.poll_user()?;if self.client.stopped(){return Err("owner stopped".into())}
  self.client.send_kouwen_first(request)
 }
 pub fn first_provider(&mut self,data:&FirstProviderToBrain)->Result<(),String>{
  self.client.poll_user()?;if self.client.stopped(){return Err("owner stopped".into())}
  self.client.send_kouwen_first_provider(data)
 }
 pub fn tick(&mut self)->Result<Update,String>{let r=self.tick_inner();if r.is_err(){let _=self.client.stop_owner();}r}
 fn tick_inner(&mut self)->Result<Update,String>{
  self.client.poll_user()?;let event=if self.client.stopped(){None}else{self.client.pump(TICK)?};self.client.poll_user()?;
  if let Some(BrainEvent::TaskUpdated(t))=&event{self.preparing=false;if matches!(t.state.as_str(),"done"|"stopped"|"failed"){self.active.retain(|id|id!=&t.task_id);}else if !self.active.contains(&t.task_id){self.active.push(t.task_id.clone());}}
  if matches!(&event,Some(BrainEvent::Error(_))){self.preparing=false;}
  let period=if self.preparing||!self.active.is_empty()||self.burst.active(Instant::now()){FRAME_INTERVAL}else{IDLE_FRAME};
  // The target belongs to the actual frame before the next capture attempt.
  let guide_targets=self.client.take_guide_targets();
  if !self.client.stopped()&&self.last_frame.elapsed()>=period{self.capture_receipt()?;}
  let frame=self.take_frame_receipt();
  Ok(Update{event,frame,guide_targets,said:std::mem::take(&mut self.client.said),labels:std::mem::take(&mut self.client.labels),results:std::mem::take(&mut self.client.results),log:std::mem::take(&mut self.client.log)})
 }
 pub fn session_id(&self)->Option<&str>{self.client.session.as_deref()}
 pub fn has_confirmation(&self,id:&str)->bool{self.client.has_gui_confirmation(id)}
 pub fn confirmation(&mut self,id:&str,approved:bool)->Result<(),String>{self.client.send_gui_confirmation(id,approved)}
 pub fn interrupt(&mut self)->Result<(),String>{self.client.interrupt_owner_actions()}
 pub fn stopped(&self)->bool{self.client.stopped()}
 pub fn stop(mut self)->Result<(),String>{self.client.stop_owner()}
}
#[cfg(test)]mod tests{
 use super::*;use crate::monitor::{ChannelMonitor,StopMethods};
 use freefall_client_core::{fakes,owner::{self,Role},protocol::{encode,ev,Envelope},transport::{mem_pair,Incoming,MemTransport}};
 use serde_json::json;
 const TOKEN:&str="fixture-owned-token-not-a-real-secret";
 fn read(t:&mut MemTransport)->Envelope{loop{match t.recv(Duration::from_secs(2)).unwrap().expect("timeout"){Incoming::Text(s)=>return serde_json::from_str(&s).unwrap(),Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed early")}}}
 #[test]fn voice_hint_only_accelerates_the_original_capture_then_returns_idle(){
 let(a,mut b)=mem_pair();let(backends,h)=fakes::backends(None);
 let real=Real{backends,target:None,monitor:Some(ChannelMonitor::idle()),monitor_error:None,stops:StopMethods::default()};
 let brain=std::thread::spawn(move||{
  let create=read(&mut b);let nonce=create.data["owner_nonce"].as_str().unwrap();
  b.send_text(encode(ev::SESSION_CREATED,Some("s1"),0.,1,&json!({"session":"s1","brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,nonce),"provider":"fake","decider":"local","stt":"off"}))).unwrap();
  loop{let e=read(&mut b);assert!(!e.kind.starts_with("kouwen.speech.")&&e.kind!=ev::INPUT_TEXT_APPEND&&e.kind!="kouwen.first.v1");if e.kind==ev::INPUT_NACK{break}}
 });
 let gate=Gate::new(None,false,Box::new(|_,_|Some("yes".into())));
 let mut c=LinuxOwner::attach("ws://127.0.0.1:8765/v1/session",TOKEN.into(),Mode::Guide,None,a,real,gate,None,&mut |_|{}).unwrap();
 c.last_frame=Instant::now()-Duration::from_millis(300);
 assert!(c.tick().unwrap().frame.is_none());
 let grabs=*h.grabs.borrow();
 c.capture_hint(1,1,true).unwrap();
 assert!(c.tick().unwrap().frame.is_some());assert_eq!(*h.grabs.borrow(),grabs+1);
 c.capture_hint(1,1,false).unwrap();
 c.last_frame=Instant::now()-Duration::from_millis(300);
 assert!(c.tick().unwrap().frame.is_none());assert_eq!(*h.grabs.borrow(),grabs+1);
 c.stop().unwrap();brain.join().unwrap();
 }
 #[test]fn two_requests_keep_the_same_verified_session_after_done(){
 let(a,mut b)=mem_pair();let(backends,h)=fakes::backends(None);
 let real=Real{backends,target:None,monitor:Some(ChannelMonitor::idle()),monitor_error:None,stops:StopMethods::default()};
 let brain=std::thread::spawn(move||{let create=read(&mut b);let nonce=create.data["owner_nonce"].as_str().unwrap();b.send_text(encode(ev::SESSION_CREATED,Some("s1"),0.,1,&json!({"session":"s1","brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,nonce),"provider":"fake","decider":"local","stt":"off"}))).unwrap();
 for(i,wanted)in ["one","two"].into_iter().enumerate(){loop{let e=read(&mut b);assert_ne!(e.kind,ev::SESSION_CREATE);if e.kind==ev::INPUT_TEXT_APPEND{assert_eq!(e.data["text"],wanted);break;}}b.send_text(encode(ev::TASK_UPDATED,Some("s1"),0.,(i+2)as u64,&json!({"task_id":i+1,"state":"done","title":wanted}))).unwrap();}
 loop{if read(&mut b).kind==ev::INPUT_NACK{break}}
 });
 let gate=Gate::new(None,false,Box::new(|_,_|Some("yes".into())));let mut c=LinuxOwner::attach("ws://127.0.0.1:8765/v1/session",TOKEN.into(),Mode::Guide,None,a,real,gate,None,&mut |_|{}).unwrap();
 for wanted in ["one","two"]{c.text(wanted).unwrap();let end=Instant::now()+Duration::from_secs(2);loop{let t=c.tick().unwrap();if matches!(t.event,Some(BrainEvent::TaskUpdated(ref task)) if task.state=="done"){break}assert!(Instant::now()<end);}}
 assert!(!c.stopped());assert!(*h.grabs.borrow()>=2);c.stop().unwrap();brain.join().unwrap();
 }
}
