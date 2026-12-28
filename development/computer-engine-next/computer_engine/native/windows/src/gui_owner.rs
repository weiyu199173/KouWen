//! Persistent app-owned native session. The GUI calls this after the user
//! selected scope/mode. One Client carries frames, commands and typed speech.
//! No microphone listener, second transport or task history is created here.
use freefall_client_core::{Client,ClientConfig,backend::Backends,consent::Gate,disclosure,privacy::CaptureScope,protocol::{BrainEvent,Mode},session::{NativeEffects,SpeechEvent,SpeechScope,UserMonitor},transport::Transport};
#[cfg(windows)]use serde::Deserialize;
pub use freefall_client_core::app_wire::{UiInput,CancelScope,UiEvent,Start};
use serde_json::json;
#[cfg(test)]use serde_json::Value;
use std::{sync::{Arc,atomic::{AtomicBool,Ordering}},time::{Duration,Instant}};
#[derive(Clone,Default)]pub struct StopSignal(Arc<AtomicBool>);
impl StopSignal{pub fn from_atomic(signal:Arc<AtomicBool>)->Self{Self(signal)}pub fn request(&self){self.0.store(true,Ordering::Release)}pub fn requested(&self)->bool{self.0.load(Ordering::Acquire)} #[cfg(windows)]pub fn atomic(&self)->Arc<AtomicBool>{self.0.clone()}}
/// The app has already selected the native scope. Drive selection must be
/// the actual GUI selection, never an inferred, default or command-line grant.
pub struct Selection{pub scope:CaptureScope,pub mode:Mode,pub drive_selected:bool}
impl Selection{
 pub fn config(self,token:String)->Result<ClientConfig,String>{
  if token.trim().is_empty(){return Err("existing owner token required".into())}
  if self.mode==Mode::Drive&&!self.drive_selected{return Err("Drive not selected in the app".into())}
  if self.mode==Mode::Background&&!matches!(self.scope,CaptureScope::Private{..}){return Err("background needs bound app".into())}
  let mut cfg=ClientConfig::new("freefall-windows/kouwen-0.1");cfg.owner_token=Some(token);cfg.mode=self.mode;cfg.scope=self.scope;cfg.drive_consent=self.mode==Mode::Drive&&self.drive_selected;Ok(cfg)
 }
}
pub struct GuiOwner<T:Transport>{client:Client<T>,stop:StopSignal,ready:bool,next_frame:Instant,last_frame:Option<Instant>,burst:freefall_client_core::app_wire::CaptureBurst}
impl<T:Transport> GuiOwner<T>{
 pub fn connect(cfg:ClientConfig,transport:T,backends:Backends,monitor:UserMonitor,effects:Box<dyn NativeEffects>,mut gate:Gate,brain_url:&str,stop:StopSignal,emit:&mut dyn FnMut(UiEvent))->Result<Self,String>{
  if cfg.owner_token.as_ref().is_none_or(|t|t.trim().is_empty()){return Err("existing owner token required".into())}
  if stop.requested(){return Err("owner start stopped".into())}
  let mut client=Client::new(cfg,transport,backends);client.set_native_draw_capability(effects.as_ref());client.set_user_monitor(monitor);let local=stop.clone();client.set_local_stop(Box::new(move||local.requested()));
  let created=client.start(Duration::from_secs(5))?;
  if created.kouwen_direct_receiver.is_some(){let _=client.stop_owner();return Err("typed direct receiver/OS review unavailable on this native platform".into())}
  let mut recipients=disclosure::recipients(&created,&disclosure::env_base_url);recipients.extend(disclosure::brain_recipient(brain_url));
  gate.check(&recipients,&mut|message|emit(UiEvent::Notice{message}),&mut||client.keep_alive(Duration::from_millis(100)))?;
  if stop.requested(){let _=client.stop_owner();return Err("owner start stopped".into())}
  client.set_native_effects(effects);client.enable_gui_confirmations();
  emit(UiEvent::Ready{session:created.session});
  let mut owner=Self{client,stop,ready:true,next_frame:Instant::now(),last_frame:None,burst:Default::default()};
  owner.capture(emit)?;Ok(owner)
 }
 pub fn input(&mut self,event:UiInput)->Result<(),String>{
  if !self.ready||self.stop.requested()||self.client.stopped(){return Err("owner session stopped".into())}
  match event{
   UiInput::Text{text}=>if text.trim().is_empty(){Err("empty request".into())}else{self.client.send_text(&text)},
   UiInput::FirstDecision{request}=>self.client.send_kouwen_first(&request),
   UiInput::FirstProvider{data}=>self.client.send_kouwen_first_provider(&data),
   UiInput::CaptureHint{generation,ordinal,active}=>{
    self.client.poll_user()?;if self.client.stopped(){return Err("owner stopped".into())}
    let now=Instant::now();
    if self.burst.update(generation,ordinal,active,now)&&active{
      self.next_frame=self.next_frame.min(self.last_frame.unwrap_or(now)+Duration::from_millis(250));
    }
    Ok(())
   },
   UiInput::SpeechStart{id}=>self.client.send_kouwen_speech(SpeechEvent::Start{id:&id}),
   UiInput::SpeechEnd{id}=>self.client.send_kouwen_speech(SpeechEvent::End{id:&id}),
   UiInput::Transcript{id,revision,text,final_,correction_of}=>self.client.send_kouwen_speech(SpeechEvent::Transcript{id:&id,revision,text:&text,final_,correction_of:correction_of.as_deref()}),
   UiInput::ClearDrawings=>self.client.user_clear_native_drawings(),
   UiInput::DismissDrawing{id}=>self.client.user_dismiss_native_drawing(&id),
   UiInput::ScrollDrawing{id,delta}=>self.client.scroll_native_drawing(&id,delta),
   UiInput::PauseDrawings{paused}=>self.client.set_native_draw_paused(paused),
   UiInput::Confirmation{id,approved}=>self.client.send_gui_confirmation(&id,approved),
   UiInput::Cancel{id:None,scope:CancelScope::Task}=>self.client.interrupt_owner_actions(),
   UiInput::Cancel{id,scope}=>self.client.send_kouwen_speech(SpeechEvent::Cancel{id:id.as_deref(),scope:match scope{CancelScope::Speech=>SpeechScope::Speech,CancelScope::Playback=>SpeechScope::Playback,CancelScope::Task=>SpeechScope::Task}}),
  }
 }
 fn capture(&mut self,emit:&mut dyn FnMut(UiEvent))->Result<(),String>{
  if self.stop.requested()||self.client.stopped(){return Ok(())}
  let now=Instant::now();let sent=self.client.capture_once()?;self.last_frame=Some(now);self.next_frame=now+if self.burst.active(now){Duration::from_millis(250)}else{Duration::from_secs(1)};let frame_seq=if sent{self.client.native_frame_seq()}else{None};emit(UiEvent::Frame{sent,frame_seq});Ok(())
 }
 /// Called on exactly the native owner thread. GUI input goes through the same
 /// Client; when a task completes the session remains open. No local history.
 pub fn tick(&mut self,emit:&mut dyn FnMut(UiEvent))->Result<bool,String>{
  if !self.ready{return Ok(false)}
  if self.stop.requested(){self.stop(emit)?;return Ok(false)}
  self.client.poll_user()?;
  if self.client.stopped(){self.stop(emit)?;return Ok(false)}
  let timeout=self.next_frame.saturating_duration_since(Instant::now()).min(Duration::from_millis(40));
  let event=self.client.pump(timeout)?;
  if self.stop.requested()||self.client.stopped(){self.stop(emit)?;return Ok(false)}
  match event{
   Some(BrainEvent::TaskUpdated(t))=>emit(UiEvent::Task{data:json!(t)}),
   Some(BrainEvent::FirstDecision(data))=>emit(UiEvent::FirstDecision{data}),
   Some(BrainEvent::FirstProvider(data))=>emit(UiEvent::FirstProvider{data}),
   Some(BrainEvent::ConfirmRequest(r)) if self.client.has_gui_confirmation(&r.confirm_id)=>emit(UiEvent::ConfirmationRequest{id:r.confirm_id,summary:r.summary,countdown_s:r.countdown_s}),
   Some(BrainEvent::Say(s))=>emit(UiEvent::Say{text:s.text}),
   Some(BrainEvent::Label(l))=>emit(UiEvent::Label{label:l.label}),
   Some(BrainEvent::Error(e))=>emit(UiEvent::Error{message:freefall_client_core::typed::without_typed_text(&format!("{}: {}",e.code,e.message))}),
   Some(BrainEvent::Commands(_))=>{let now=Instant::now();let due=now+Duration::from_millis(250);self.next_frame=self.next_frame.min(due).max(self.last_frame.unwrap_or(now)+Duration::from_millis(250));},
   _=>{}
  }
  for target in self.client.take_guide_targets(){if !self.stop.requested()&&self.client.native_frame_seq()==Some(target.frame_seq){emit(UiEvent::GuideTarget{x:target.x,y:target.y,frame_seq:target.frame_seq,label:target.label});}}
  for r in self.client.results.drain(..){emit(UiEvent::Result{data:json!(r)})}
  // The GUI has already received task/label/say. These are upstream terminal
  // buffers, not a second product history or unbounded memory store.
  for message in self.client.take_refusal_hints(){emit(UiEvent::Notice{message})}
  self.release_hint(emit);self.client.said.clear();self.client.labels.clear();self.client.log.clear();
  if Instant::now()>=self.next_frame{self.capture(emit)?;}
  Ok(true)
 }
 fn release_hint(&mut self,emit:&mut dyn FnMut(UiEvent))->bool{
  // Upstream WinInput reports OS-blocked release in the local core log.
  // It forgets the held list rather than blindly replaying an unknown effect.
  // Make this observable, never turn a Stopped event into a release receipt.
  if self.client.log.iter().any(|s|s.starts_with("release failed:")){
   self.client.log.retain(|s|!s.starts_with("release failed:"));
   emit(UiEvent::Error{message:"Windows could not confirm releasing all held input; no further interrupted actions will be posted.".into()});return true
  }false
 }
 pub fn stop(&mut self,emit:&mut dyn FnMut(UiEvent))->Result<(),String>{
  if !self.ready{return Ok(())}self.ready=false;self.stop.request();let result=self.client.stop_owner();if !self.release_hint(emit){emit(UiEvent::Stopped);}result
 }
}
impl<T:Transport> Drop for GuiOwner<T>{fn drop(&mut self){if self.ready{self.ready=false;let _=self.client.stop_owner();}}}

/// One native worker in this process. The JoinHandle remains retained even
/// if its GUI handle is destroyed while stopping. Only actual thread exit
/// permits another worker; no historical task data or second permission.
#[cfg(any(windows,test))]
#[derive(Default)]
struct WorkerSlot{next:u64,active:Option<(u64,std::thread::JoinHandle<()>)>}
#[cfg(any(windows,test))]
impl WorkerSlot{
 fn start<F:FnOnce()+Send+'static>(&mut self,run:F)->Result<u64,String>{
  if self.active.as_ref().is_some_and(|(_,h)|!h.is_finished()){return Err("previous native Windows owner is still ending".into())}
  if let Some((_,h))=self.active.take(){let _=h.join();}
  self.next=self.next.checked_add(1).ok_or("native owner generation exhausted")?;
  let id=self.next;let thread=std::thread::Builder::new().name("kouwen-windows-owner".into()).spawn(run).map_err(|e|e.to_string())?;
  self.active=Some((id,thread));Ok(id)
 }
 fn finished(&self,id:u64)->bool{self.active.as_ref().is_none_or(|(key,h)|*key!=id||h.is_finished())}
 fn reap(&mut self,id:u64){if self.active.as_ref().is_some_and(|(key,h)|*key==id&&h.is_finished()){if let Some((_,h))=self.active.take(){let _=h.join();}}}
}
#[cfg(windows)]pub mod windows_owner{
 use super::*;
 use freefall_client_core::{consent,owner,privacy,transport::WsTransport};
 use freefall_windows::win;
 use crate::{application::win::WindowsApps,session_effects::{Effects,LazyOverlay}};
 use std::sync::mpsc::{self,Receiver,SyncSender,TryRecvError};
 use std::sync::{Mutex,OnceLock};
 static OWNER_SLOT:OnceLock<Mutex<WorkerSlot>>=OnceLock::new();
 fn owner_slot()->&'static Mutex<WorkerSlot>{OWNER_SLOT.get_or_init(||Mutex::new(WorkerSlot::default()))}
 #[derive(Debug,Deserialize)]#[serde(tag="kind",rename_all="snake_case")]
 pub enum Control{Input{event:UiInput},Consent{id:u64,accepted:bool}}
 pub struct Worker{pub input:SyncSender<Control>,pub output:Receiver<UiEvent>,pub stop:StopSignal,id:u64}
 impl Worker{
  pub fn start(s:Start)->Result<Self,String>{Self::start_with_stop(s,StopSignal::default())}
  pub fn start_with_stop(s:Start,stop:StopSignal)->Result<Self,String>{
   let (tx,rx)=mpsc::sync_channel(128);let (events,output)=mpsc::sync_channel(256);let signal=stop.clone();
   let id=owner_slot().lock().map_err(|_|"native owner lifecycle unavailable")?.start(move||{
    let report=|event|{if events.try_send(event).is_err(){signal.request();}};
    if let Err(message)=run(s,rx,signal.clone(),events.clone()){report(UiEvent::Error{message});}
   })?;
   Ok(Self{input:tx,output,stop,id})
  }
  pub fn finished(&self)->bool{owner_slot().lock().ok().is_some_and(|slot|slot.finished(self.id))}
 }
 impl Drop for Worker{fn drop(&mut self){self.stop.request();let deadline=Instant::now()+Duration::from_secs(3);while !self.finished()&&Instant::now()<deadline{std::thread::sleep(Duration::from_millis(10))}if let Ok(mut slot)=owner_slot().lock(){slot.reap(self.id);}}}
 fn run(s:Start,rx:Receiver<Control>,stop:StopSignal,events:SyncSender<UiEvent>)->Result<(),String>{
  let mut emit=|event|{if events.try_send(event).is_err(){stop.request();}};
  let token=owner::from_env(&s.brain_url).ok_or("same existing owner brain required")?;
  let mode=Mode::parse(&s.mode).ok_or("unknown mode")?;
  if mode==Mode::Drive&&!s.drive_selected{return Err("app did not select Drive".into())}
  if mode==Mode::Background&&s.private.is_none(){return Err("background needs one app".into())}
  if stop.requested(){return Ok(())}
  win::init()?;win::monitor::set_local_stop(Some(stop.atomic()));
  // Native hook owner stays reserved until worker exits, even when UI calls Stop.
  struct LocalStop;impl Drop for LocalStop{fn drop(&mut self){win::monitor::set_local_stop(None)}}let _local=LocalStop;
  let target=s.private.as_deref().map(win::find_target).transpose()?;
  let backends=win::backends(target,mode==Mode::Background)?;
  let displays=backends.capture.displays();
  let display=match(s.display,target){
   (Some(id),_) if displays.iter().any(|d|d.id==id)=>id,
   (Some(_),_)=>return Err("selected display not available".into()),
   (None,Some(t))=>privacy::private_display(t,&displays,&backends.capture.windows()).ok_or("no visible selected app")?,
   (None,None)=>displays.first().ok_or("no display")?.id,
  };
  let scope=match(target,s.private){(Some(binding),Some(name))=>CaptureScope::Private{display,binding,name},_=>CaptureScope::FullScreen{display}};
  let cfg=Selection{scope,mode,drive_selected:s.drive_selected}.config(token)?;
  let monitor=win::monitor::Monitor::start()?;
  let cancel=stop.clone();let effects=Effects::new(WindowsApps,LazyOverlay::with_native_renderer(),Box::new(move||if cancel.requested(){u64::MAX}else{win::monitor::user_input_count()})).with_desktop_source().with_native_clipboard();
  let t=WsTransport::connect(&s.brain_url,Duration::from_secs(5))?;
  let id=1u64;let rx=std::rc::Rc::new(rx);let consent_rx=rx.clone();let consent_stop=stop.clone();
  // Gate's Ask is the established once-per-recipient decision. A positive
  // reply comes from the real GUI, not from the transport or a timer. While
  // it is open, never process ordinary commands, and continue keepalive.
  let consent_events=events.clone();
  let gate=Gate::new(consent::default_path(),false,Box::new(move|question,idle|{
   if consent_stop.requested()||consent_events.try_send(UiEvent::ConsentRequest{id,question:question.to_owned()}).is_err(){return None}
   loop{
    if consent_stop.requested(){return None}
    match consent_rx.recv_timeout(Duration::from_millis(50)){
     Ok(Control::Consent{id:reply,accepted}) if reply==id=>return Some(if accepted{"yes"}else{"n"}.into()),
     Ok(_)=>{},
     Err(mpsc::RecvTimeoutError::Disconnected)=>return None,
     Err(mpsc::RecvTimeoutError::Timeout)=>{},
    }
    idle();
   }
  }));
  let mut actor=GuiOwner::connect(cfg,t,backends,Box::new(move||monitor.drain()),Box::new(effects),gate,&s.brain_url,stop.clone(),&mut emit)?;
  loop{
   if stop.requested(){actor.stop(&mut emit)?;break}
   // Bounded ingress; no unbounded backlog or delayed effect after Stop.
   for _ in 0..16{match rx.try_recv(){
    Ok(Control::Input{event})=>if let Err(message)=actor.input(event){emit(UiEvent::Error{message})},
    Ok(Control::Consent{..})=>{},
    Err(TryRecvError::Empty)=>break,
    Err(TryRecvError::Disconnected)=>{stop.request();break},
   }}
   match actor.tick(&mut emit){Ok(true)=>{},Ok(false)=>break,Err(e)=>{let _=actor.stop(&mut emit);return Err(e)}}
  }
  Ok(())
 }
}

#[cfg(windows)]mod abi{
 use super::{Start,windows_owner::{Control,Worker}};
 use std::{ffi::c_void,panic::{catch_unwind,AssertUnwindSafe},slice,sync::Mutex};
 struct Handle{worker:Worker,pending:Mutex<Option<Vec<u8>>>}
 unsafe fn input<'a>(p:*const u8,n:usize)->Option<&'a[u8]>{if p.is_null()||n==0||n>1024*1024{return None}Some(unsafe{slice::from_raw_parts(p,n)})}
 unsafe fn handle<'a>(ptr:*mut c_void)->Option<&'a Handle>{unsafe{(ptr as *mut Handle).as_ref()}}
 #[unsafe(no_mangle)]pub unsafe extern "C" fn kw_windows_owner_start(p:*const u8,n:usize)->*mut c_void{
  catch_unwind(AssertUnwindSafe(||{
   let Some(start)=(unsafe{input(p,n)}).and_then(|b|serde_json::from_slice::<Start>(b).ok())else{return std::ptr::null_mut()};
   match Worker::start(start){Ok(worker)=>Box::into_raw(Box::new(Handle{worker,pending:Mutex::new(None)})).cast(),Err(_)=>std::ptr::null_mut()}
  })).unwrap_or(std::ptr::null_mut())
 }
 #[unsafe(no_mangle)]pub unsafe extern "C" fn kw_windows_owner_send(h:*mut c_void,p:*const u8,n:usize)->i32{
  catch_unwind(AssertUnwindSafe(||{let Some(handle)= (unsafe{handle(h)})else{return -1};let Some(c)=(unsafe{input(p,n)}).and_then(|b|serde_json::from_slice::<Control>(b).ok())else{return -1};if handle.worker.stop.requested(){return 0}i32::from(handle.worker.input.try_send(c).is_ok())})).unwrap_or(-1)
 }
 #[unsafe(no_mangle)]pub unsafe extern "C" fn kw_windows_owner_stop(h:*mut c_void)->i32{unsafe{handle(h)}.map(|h|{h.worker.stop.request();1}).unwrap_or(-1)}
 #[unsafe(no_mangle)]pub unsafe extern "C" fn kw_windows_owner_finished(h:*mut c_void)->i32{unsafe{handle(h)}.map(|h|i32::from(h.worker.finished())).unwrap_or(-1)}
 /// Positive=event bytes consumed; negative=-required size; zero=no event;
 /// isize::MIN=finished or invalid handle. The buffer is provided by GUI.
 #[unsafe(no_mangle)]pub unsafe extern "C" fn kw_windows_owner_poll(h:*mut c_void,out:*mut u8,n:usize)->isize{
  catch_unwind(AssertUnwindSafe(||{let Some(h)=(unsafe{handle(h)})else{return isize::MIN};let Ok(mut pending)=h.pending.lock()else{return isize::MIN};if pending.is_none(){match h.worker.output.try_recv(){Ok(event)=>*pending=serde_json::to_vec(&event).ok(),Err(_)=>return if h.worker.finished(){isize::MIN}else{0}}}
   let Some(bytes)=pending.as_ref()else{return 0};if out.is_null()||n<bytes.len(){return -(bytes.len() as isize)}
   let count=bytes.len();unsafe{std::ptr::copy_nonoverlapping(bytes.as_ptr(),out,count)};*pending=None;count as isize
  })).unwrap_or(isize::MIN)
 }
 /// Host must serialize destroy with all other handle calls. A timed-out
 /// worker remains locally stopped and still owns its original monitor.
 #[unsafe(no_mangle)]pub unsafe extern "C" fn kw_windows_owner_destroy(h:*mut c_void){if !h.is_null(){let _=catch_unwind(AssertUnwindSafe(||drop(unsafe{Box::from_raw(h as *mut Handle)})));}}
 #[unsafe(no_mangle)]pub extern "C" fn kw_windows_microphone_allowed()->i32{i32::from(freefall_windows::win::consent_allows("microphone"))}
}

#[cfg(test)]mod tests{
 use super::*;use freefall_client_core::{fakes,owner,protocol::{Envelope,ev,encode},transport::{mem_pair,Incoming,MemTransport}};use std::{cell::Cell,rc::Rc};
 use crate::{application::{RegisteredApps,Window},ink::{InkSurface,Mark},session_effects::Effects};
 struct NoApps;impl RegisteredApps for NoApps{type App=();fn resolve(&self,_:&str)->Option<()>{None}fn windows(&self,_:&())->Vec<Window>{vec![]}fn foreground(&self)->Option<Window>{None}fn activate(&mut self,_:&(),_:&Window)->bool{panic!()}fn launch(&mut self,_:&())->bool{panic!()}}
 struct Ink(Rc<Cell<u32>>);impl InkSurface for Ink{fn render_mark(&self,_:Mark)->bool{true}fn clear_marks(&self)->bool{self.0.set(self.0.get()+1);true}}
 const TOKEN:&str="fixture-existing-owner";const D:Duration=Duration::from_secs(3);
 fn next(brain:&mut MemTransport,kind:&str)->Envelope{loop{match brain.recv(D).unwrap().expect("message"){
  Incoming::Text(t)=>{let e:Envelope=serde_json::from_str(&t).unwrap();if e.kind==kind{return e}},Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed")
 }}}
 fn reply(brain:&mut MemTransport,kind:&str,data:Value){brain.send_text(encode(kind,Some("one-session"),0.1,1,&data)).unwrap()}
 fn proof(brain:&mut MemTransport){let e=next(brain,ev::SESSION_CREATE);let n=e.data["owner_nonce"].as_str().unwrap();assert_eq!(e.data["owner_proof"],owner::proof(TOKEN,owner::Role::App,n));reply(brain,ev::SESSION_CREATED,json!({"session":"one-session","brain":"fixture","owner_proof":owner::proof(TOKEN,owner::Role::Brain,n)}))}
 #[test]fn native_worker_slot_restarts_only_after_actual_joinhandle_exit(){
  let mut slot=WorkerSlot::default();let(tx,rx)=std::sync::mpsc::sync_channel(1);let id=slot.start(move||{rx.recv().unwrap();}).unwrap();
  assert!(!slot.finished(id));assert!(slot.start(||panic!("must not create overlap")).is_err());slot.reap(id);assert!(!slot.finished(id));
  tx.send(()).unwrap();let due=Instant::now()+Duration::from_secs(2);while !slot.finished(id)&&Instant::now()<due{std::thread::sleep(Duration::from_millis(2))}
  assert!(slot.finished(id));let next=slot.start(||{}).unwrap();assert_ne!(id,next);assert!(slot.finished(id));let due=Instant::now()+Duration::from_secs(2);while !slot.finished(next)&&Instant::now()<due{std::thread::sleep(Duration::from_millis(2))}
  assert!(slot.finished(next));slot.reap(next);assert!(slot.active.is_none());
 }
 #[test]fn rejects_default_drive_and_blank_owner(){let cfg=|mode,drive_selected,token:&str|Selection{scope:CaptureScope::FullScreen{display:1},mode,drive_selected}.config(token.into());assert!(cfg(Mode::Drive,false,TOKEN).is_err());assert!(cfg(Mode::Guide,false,"").is_err());assert!(cfg(Mode::Background,false,TOKEN).is_err());assert!(cfg(Mode::Drive,true,TOKEN).unwrap().drive_consent);}
 #[test]fn persistent_session_uses_same_owner_across_task_done_speech_and_stop(){
  let(t,mut brain)=mem_pair();let worker=std::thread::spawn(move||{proof(&mut brain);next(&mut brain,ev::FRAME_META);let first=next(&mut brain,ev::INPUT_TEXT_APPEND);assert_eq!(first.session.as_deref(),Some("one-session"));reply(&mut brain,ev::TASK_UPDATED,json!({"task_id":"1","state":"done","title":"first"}));
   let begin=next(&mut brain,"kouwen.speech.start");assert_eq!(begin.session.as_deref(),Some("one-session"));let final_=next(&mut brain,"kouwen.speech.transcript");assert_eq!(final_.data["text"],"第二件事");let text=next(&mut brain,ev::INPUT_TEXT_APPEND);assert_eq!(text.data["text"],"third");let nack=next(&mut brain,ev::INPUT_NACK);assert_eq!(nack.data["scope"],"escape");});
  let cfg=Selection{scope:CaptureScope::FullScreen{display:1},mode:Mode::Guide,drive_selected:false}.config(TOKEN.into()).unwrap();let stop=StopSignal::default();let clears=Rc::new(Cell::new(0));let effects=Effects::new(NoApps,Ink(clears.clone()),Box::new(||0));let gate=Gate::new(None,false,Box::new(|_,_|Some("yes".into())));let mut seen=vec![];
  let mut actor=GuiOwner::connect(cfg,t,fakes::backends(None).0,Box::new(Vec::new),Box::new(effects),gate,"ws://127.0.0.1:8765/v1/session",stop.clone(),&mut|e|seen.push(e)).unwrap();
  actor.input(UiInput::Text{text:"first".into()}).unwrap();assert!(actor.tick(&mut|e|seen.push(e)).unwrap());assert!(seen.iter().any(|e|matches!(e,UiEvent::Task{data} if data["state"]=="done")));
  actor.input(UiInput::SpeechStart{id:"s".into()}).unwrap();actor.input(UiInput::Transcript{id:"s".into(),revision:1,text:"第二件事".into(),final_:true,correction_of:None}).unwrap();actor.input(UiInput::Text{text:"third".into()}).unwrap();
  stop.request();assert!(!actor.tick(&mut|e|seen.push(e)).unwrap());assert!(actor.input(UiInput::Text{text:"late".into()}).is_err());assert_eq!(clears.get(),2);assert!(seen.iter().any(|e|matches!(e,UiEvent::Stopped)));worker.join().unwrap();
 }
 #[test]fn gui_guide_precedes_hold_and_resumes_only_fresh_native_frame(){
  use freefall_client_core::{backend::{Capture,Frame},privacy::{CapturePlan,TargetBinding,WindowInfo},protocol::DisplayInfo};
  struct ToggleCapture{inner:fakes::FakeCapture,visible:Rc<Cell<bool>>}
  impl Capture for ToggleCapture{
   fn displays(&self)->Vec<DisplayInfo>{self.inner.displays()}
   fn display_bounds(&self,display:u32)->Option<[f64;4]>{self.inner.display_bounds(display)}
   fn windows(&self)->Vec<WindowInfo>{if self.visible.get(){self.inner.windows()}else{vec![]}}
   fn grab(&mut self,display:u32,plan:&CapturePlan)->Result<Frame,String>{self.inner.grab(display,plan)}
  }
  let binding=TargetBinding{pid:22,start_time:99};let visible=Rc::new(Cell::new(true));
  let(mut backs,handles)=fakes::backends(Some(binding));let mut fake=fakes::FakeCapture::new();fake.owner=Some(binding);fake.windows.push(WindowInfo{owner:binding,rect:[100.,100.,800.,500.],on_screen:true});backs.capture=Box::new(ToggleCapture{inner:fake,visible:visible.clone()});
  let(t,mut brain)=mem_pair();let(tx,rx)=std::sync::mpsc::sync_channel(1);
  let worker=std::thread::spawn(move||{
   proof(&mut brain);let first=next(&mut brain,ev::FRAME_META);assert_eq!(first.data["seq"],1);
   reply(&mut brain,ev::COMMANDS,json!({"cmds":[{"cmd_id":"point1","line":"point 25 35 \"here\"","frame_seq":1,"mode":"guide"}]}));tx.send(1).unwrap();
   let res=next(&mut brain,ev::COMMAND_RESULTS);assert_eq!(res.data["results"][0]["observed"]["via"],"native-guide");
   let hold=next(&mut brain,ev::CLIENT_STATE);assert!(hold.data["frames_held"].is_string());
   reply(&mut brain,ev::COMMANDS,json!({"cmds":[{"cmd_id":"held","line":"point 25 35","frame_seq":1,"mode":"guide"}]}));tx.send(2).unwrap();
   let res=next(&mut brain,ev::COMMAND_RESULTS);assert_eq!(res.data["results"][0]["ok"],false);
   let second=next(&mut brain,ev::FRAME_META);assert_eq!(second.data["seq"],2);
   reply(&mut brain,ev::COMMANDS,json!({"cmds":[{"cmd_id":"fresh","line":"point 25 35","frame_seq":2,"mode":"guide"}]}));tx.send(3).unwrap();
   let res=next(&mut brain,ev::COMMAND_RESULTS);assert_eq!(res.data["results"][0]["observed"]["via"],"native-guide");
   let nack=next(&mut brain,ev::INPUT_NACK);assert_eq!(nack.data["scope"],"escape");
  });
  let cfg=Selection{scope:CaptureScope::Private{display:1,binding,name:"fixture".into()},mode:Mode::Guide,drive_selected:false}.config(TOKEN.into()).unwrap();let stop=StopSignal::default();let effects=Effects::new(NoApps,Ink(Rc::new(Cell::new(0))),Box::new(||0));let gate=Gate::new(None,false,Box::new(|_,_|Some("yes".into())));let mut seen=vec![];
  let mut actor=GuiOwner::connect(cfg,t,backs,Box::new(Vec::new),Box::new(effects),gate,"ws://127.0.0.1:8765/v1/session",stop.clone(),&mut|e|seen.push(e)).unwrap();
  assert!(matches!(seen.last(),Some(UiEvent::Frame{sent:true,frame_seq:Some(1)})));
  assert_eq!(rx.recv_timeout(D).unwrap(),1);visible.set(false);actor.last_frame=Some(Instant::now()-Duration::from_secs(1));actor.next_frame=Instant::now();
  actor.tick(&mut|e|seen.push(e)).unwrap();
  let guide=seen.iter().position(|e|matches!(e,UiEvent::GuideTarget{frame_seq:1,label:Some(s),..} if s=="here")).unwrap();
  let hold=seen.iter().position(|e|matches!(e,UiEvent::Frame{sent:false,frame_seq:None})).unwrap();assert!(guide<hold);
  assert_eq!(rx.recv_timeout(D).unwrap(),2);let old=seen.len();actor.tick(&mut|e|seen.push(e)).unwrap();assert!(!seen[old..].iter().any(|e|matches!(e,UiEvent::GuideTarget{..})));
  visible.set(true);actor.capture(&mut|e|seen.push(e)).unwrap();assert!(matches!(seen.last(),Some(UiEvent::Frame{sent:true,frame_seq:Some(2)})));
  assert_eq!(rx.recv_timeout(D).unwrap(),3);actor.tick(&mut|e|seen.push(e)).unwrap();assert!(seen.iter().any(|e|matches!(e,UiEvent::GuideTarget{frame_seq:2,..})));
  assert!(handles.posted.borrow().is_empty());stop.request();assert!(!actor.tick(&mut|e|seen.push(e)).unwrap());assert!(matches!(seen.last(),Some(UiEvent::Stopped)));worker.join().unwrap();
 }
 #[test]fn draw_capability_requires_local_renderer_and_non_dry_mode(){
  struct PreflightInk(bool);impl InkSurface for PreflightInk{
   fn drawing_available(&self)->bool{self.0}
   fn render_mark(&self,_:Mark)->bool{panic!("no draw before original Gate")}
   fn clear_marks(&self)->bool{true}
  }
  for (available,mode,wanted) in [(true,Mode::Guide,true),(false,Mode::Guide,false),(true,Mode::DryRun,false)]{
   let(t,mut brain)=mem_pair();let worker=std::thread::spawn(move||{
    let create=next(&mut brain,ev::SESSION_CREATE);let caps=create.data["capabilities"].as_array().unwrap();
    assert_eq!(caps.iter().any(|v|v=="draw"),wanted);assert!(!caps.iter().any(|v|v=="draw.visible"));
    let nonce=create.data["owner_nonce"].as_str().unwrap();assert_eq!(create.data["owner_proof"],owner::proof(TOKEN,owner::Role::App,nonce));reply(&mut brain,ev::SESSION_CREATED,json!({"session":"one-session","brain":"fixture","owner_proof":owner::proof(TOKEN,owner::Role::Brain,nonce)}));
    assert!(matches!(brain.recv(Duration::from_millis(200)),Ok(None|Some(Incoming::Closed))));
   });
   let cfg=Selection{scope:CaptureScope::FullScreen{display:1},mode,drive_selected:false}.config(TOKEN.into()).unwrap();let gate=Gate::new(None,false,Box::new(|_,_|Some("n".into())));
   let result=GuiOwner::connect(cfg,t,fakes::backends(None).0,Box::new(Vec::new),Box::new(Effects::new(NoApps,PreflightInk(available),Box::new(||0))),gate,"ws://127.0.0.1:8765/v1/session",StopSignal::default(),&mut|_|{});
   assert!(result.is_err());worker.join().unwrap();
  }
 }
 #[test]fn stop_distinguishes_local_blocked_release_from_end_of_session(){
  use freefall_client_core::{backend::Input,plan::PlannedEvent,privacy::TargetBinding};
  struct ReleaseFails(Rc<Cell<bool>>);impl Input for ReleaseFails{
   fn name(&self)->&'static str{"fixture-drive"}fn post(&mut self,_:&[PlannedEvent],_:Mode,_:Option<TargetBinding>)->Result<&'static str,String>{panic!("no new input needed")}
   fn held(&self)->Vec<String>{if self.0.get(){vec!["shift".into()]}else{vec![]}}
   fn let_go(&mut self)->Result<Vec<String>,String>{if self.0.replace(false){Err("input: Windows blocked releasing shift".into())}else{Ok(vec![])}}
   fn release_all(&mut self)->Result<Vec<String>,String>{self.let_go()}
  }
  let(t,mut brain)=mem_pair();let worker=std::thread::spawn(move||{proof(&mut brain);next(&mut brain,ev::FRAME_META);let nack=next(&mut brain,ev::INPUT_NACK);assert_eq!(nack.data["scope"],"escape");assert_eq!(nack.data["released"],json!([]));});
  let held=Rc::new(Cell::new(true));let(mut backend,_)=fakes::backends(None);backend.input=Box::new(ReleaseFails(held.clone()));
  let cfg=Selection{scope:CaptureScope::FullScreen{display:1},mode:Mode::Drive,drive_selected:true}.config(TOKEN.into()).unwrap();let stop=StopSignal::default();let effects=Effects::new(NoApps,Ink(Rc::new(Cell::new(0))),Box::new(||0));let gate=Gate::new(None,false,Box::new(|_,_|Some("yes".into())));let mut seen=vec![];
  let mut actor=GuiOwner::connect(cfg,t,backend,Box::new(Vec::new),Box::new(effects),gate,"ws://127.0.0.1:8765/v1/session",stop.clone(),&mut|e|seen.push(e)).unwrap();
  stop.request();assert!(!actor.tick(&mut|e|seen.push(e)).unwrap());assert!(matches!(seen.last(),Some(UiEvent::Error{message}) if message.contains("could not confirm releasing")));assert!(!seen.iter().any(|e|matches!(e,UiEvent::Stopped)));assert!(!held.get());assert!(actor.input(UiInput::Text{text:"late".into()}).is_err());worker.join().unwrap();
 }
 #[test]fn native_confirmation_exact_id_no_blanket_approve_and_stop(){
  let(t,mut brain)=mem_pair();let worker=std::thread::spawn(move||{proof(&mut brain);next(&mut brain,ev::FRAME_META);reply(&mut brain,ev::CONFIRM_REQUEST,json!({"confirm_id":"r1","summary":"original upstream request","countdown_s":30.0}));
   let result=next(&mut brain,ev::CONFIRM_REPLY);assert_eq!(result.data,json!({"confirm_id":"r1","approved":false}));
   reply(&mut brain,ev::CONFIRM_REQUEST,json!({"confirm_id":"r2","summary":"next upstream request","countdown_s":30.0}));
   let nack=next(&mut brain,ev::INPUT_NACK);assert_eq!(nack.data["scope"],"escape");});
  let cfg=Selection{scope:CaptureScope::FullScreen{display:1},mode:Mode::Guide,drive_selected:false}.config(TOKEN.into()).unwrap();let stop=StopSignal::default();let effects=Effects::new(NoApps,Ink(Rc::new(Cell::new(0))),Box::new(||0));let gate=Gate::new(None,false,Box::new(|_,_|Some("yes".into())));let mut seen=vec![];
  let mut actor=GuiOwner::connect(cfg,t,fakes::backends(None).0,Box::new(Vec::new),Box::new(effects),gate,"ws://127.0.0.1:8765/v1/session",stop.clone(),&mut|e|seen.push(e)).unwrap();
  for _ in 0..20{actor.tick(&mut|e|seen.push(e)).unwrap();if seen.iter().any(|e|matches!(e,UiEvent::ConfirmationRequest{id,..} if id=="r1")){break}}
  assert!(seen.iter().any(|e|matches!(e,UiEvent::ConfirmationRequest{id,summary,..} if id=="r1"&&summary=="original upstream request")));
  assert!(actor.input(UiInput::Confirmation{id:"wrong".into(),approved:true}).is_err());actor.input(UiInput::Confirmation{id:"r1".into(),approved:false}).unwrap();assert!(actor.input(UiInput::Confirmation{id:"r1".into(),approved:true}).is_err());
  for _ in 0..20{actor.tick(&mut|e|seen.push(e)).unwrap();if seen.iter().any(|e|matches!(e,UiEvent::ConfirmationRequest{id,..} if id=="r2")){break}}
  assert!(seen.iter().any(|e|matches!(e,UiEvent::ConfirmationRequest{id,..} if id=="r2")));stop.request();assert!(!actor.tick(&mut|e|seen.push(e)).unwrap());assert!(actor.input(UiInput::Confirmation{id:"r2".into(),approved:true}).is_err());worker.join().unwrap();
 }
 #[test]fn refused_recipients_send_no_frame(){let(t,mut brain)=mem_pair();let worker=std::thread::spawn(move||{proof(&mut brain);assert!(matches!(brain.recv(Duration::from_millis(100)),Ok(None|Some(Incoming::Closed))));});let cfg=Selection{scope:CaptureScope::FullScreen{display:1},mode:Mode::Guide,drive_selected:false}.config(TOKEN.into()).unwrap();let gate=Gate::new(None,false,Box::new(|_,_|Some("n".into())));let result=GuiOwner::connect(cfg,t,fakes::backends(None).0,Box::new(Vec::new),Box::new(Effects::new(NoApps,Ink(Rc::new(Cell::new(0))),Box::new(||0))),gate,"ws://127.0.0.1:8765/v1/session",StopSignal::default(),&mut|_|{});assert!(result.is_err());worker.join().unwrap();}
}
