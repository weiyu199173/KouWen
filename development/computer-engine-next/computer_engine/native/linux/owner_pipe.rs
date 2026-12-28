//! App's inherited pipe to the original persistent LinuxOwner.
//! No second brain connection, microphone or task executor.
use std::{cell::Cell,io::{self,BufReader,BufWriter},rc::Rc,sync::{Arc,atomic::{AtomicBool,Ordering},mpsc::{self,Receiver,SyncSender,TryRecvError,RecvTimeoutError}},time::{Duration,Instant}};
use freefall_client_core::{app_wire::{self,Control,UiInput,UiEvent,CancelScope},consent::{self,Gate},owner,protocol::{BrainEvent,Mode},session::{NativeEffects,SpeechEvent,SpeechScope},typed::without_typed_text};
use serde_json::json;
use crate::owner_runtime::LinuxOwner;

fn stopped(stop:&AtomicBool)->bool{stop.load(Ordering::Acquire)}
fn emit(events:&SyncSender<UiEvent>,stop:&AtomicBool,event:UiEvent)->bool{
 if events.try_send(event).is_ok(){true}else{stop.store(true,Ordering::Release);false}
}
/// A separate writer owns only the inherited stdout pipe. A GUI that stops
/// reading must not block the native owner's actual input release.
pub fn run_inherited(effects:Option<Box<dyn NativeEffects>>)->Result<(),String>{
 let stop=Arc::new(AtomicBool::new(false));
 let rx=app_wire::spawn_reader(BufReader::new(io::stdin()),stop.clone()).map_err(|e|e.to_string())?;
 let(events,out)=mpsc::sync_channel::<UiEvent>(256);let writer_stop=stop.clone();
 let writer=std::thread::Builder::new().name("kouwen-app-output".into()).spawn(move||{
  let mut stdout=BufWriter::new(io::stdout());
  for e in out{if app_wire::write_event(&mut stdout,&e).is_err(){writer_stop.store(true,Ordering::Release);break}}
 }).map_err(|e|e.to_string())?;
 let result=run_owner(rx,events.clone(),stop.clone(),effects);
 if let Err(message)=&result{emit(&events,&stop,UiEvent::Error{message:without_typed_text(message)});}
 drop(events);
 // Give actively-read stdout a chance to flush its final real result. Never
 // keep a device/owner alive waiting on presentation or a dead pipe.
 let end=Instant::now()+Duration::from_millis(250);
 while !writer.is_finished()&&Instant::now()<end{std::thread::sleep(Duration::from_millis(5))}
 if writer.is_finished(){let _=writer.join();}
 result
}
fn run_owner(rx:Receiver<Control>,events:SyncSender<UiEvent>,stop:Arc<AtomicBool>,effects:Option<Box<dyn NativeEffects>>)->Result<(),String>{
 let selection=match rx.recv(){
  Ok(Control::Open{selection})=>selection,
  Err(_) if stopped(&stop)=>{emit(&events,&stop,UiEvent::Stopped);return Ok(())},
  _=>return Err("expected the App's initial open selection".into()),
 };
 if stopped(&stop){emit(&events,&stop,UiEvent::Stopped);return Ok(())}
 let mode=Mode::parse(&selection.mode).ok_or("unknown mode")?;
 if mode==Mode::Drive&&!selection.drive_selected{return Err("Drive not selected in the App".into())}
 if mode==Mode::Background&&selection.private.is_none(){return Err("background needs one selected app".into())}
 // Linux's original backend chooses the selected Portal stream, or its
 // existing display selection. Never silently apply a different monitor ID.
 if selection.display.is_some(){return Err("Linux display selection is in the system capture chooser".into())}
 let token=owner::from_env(&selection.brain_url).ok_or("same existing owner brain required")?;
 let rx=Rc::new(rx);let consent_rx=rx.clone();let consent_stop=stop.clone();let consent_events=events.clone();
 let next_consent=Cell::new(1u64);
 // Upstream disclosure Gate only. Actual UI answer for the exact request;
 // while waiting, continue the original keepalive and honor local Stop.
 let gate=Gate::new(consent::default_path(),false,Box::new(move|question,idle|{
  let id=next_consent.get();next_consent.set(id+1);
  if stopped(&consent_stop)||!emit(&consent_events,&consent_stop,UiEvent::ConsentRequest{id,question:question.into()}){return None}
  loop{
   if stopped(&consent_stop){return None}
   match consent_rx.recv_timeout(Duration::from_millis(50)){
    Ok(Control::Consent{id:reply,accepted}) if reply==id=>return Some(if accepted{"yes"}else{"n"}.into()),
    Ok(_)=>{},
    Err(RecvTimeoutError::Disconnected)=>return None,
    Err(RecvTimeoutError::Timeout)=>{},
   }
   idle();
  }
 }));
 let notices=events.clone();let notice_stop=stop.clone();
 let mut owner=LinuxOwner::open_with_stop(&selection.brain_url,token,mode,selection.private.as_deref(),gate,effects,
  &mut|message|{emit(&notices,&notice_stop,UiEvent::Notice{message:without_typed_text(&message)});},stop.clone())?;
 if !stopped(&stop){
  let session=owner.session_id().ok_or("native owner not connected")?.to_owned();
  emit(&events,&stop,UiEvent::Ready{session});
 }
 loop{
  if stopped(&stop)||owner.stopped(){break}
  for _ in 0..16{
   if stopped(&stop){break}
   match rx.try_recv(){
    Ok(Control::Input{event})=>{
     let result=match event{
      UiInput::Text{text}=>owner.text(&text),
      UiInput::FirstDecision{request}=>owner.first_decision(&request),
      UiInput::FirstProvider{data}=>owner.first_provider(&data),
      UiInput::CaptureHint{generation,ordinal,active}=>owner.capture_hint(generation,ordinal,active),
      UiInput::SpeechStart{id}=>owner.speech(SpeechEvent::Start{id:&id}),
      UiInput::SpeechEnd{id}=>owner.speech(SpeechEvent::End{id:&id}),
      UiInput::Transcript{id,revision,text,final_,correction_of}=>owner.speech(SpeechEvent::Transcript{id:&id,revision,text:&text,final_,correction_of:correction_of.as_deref()}),
      UiInput::Cancel{id:None,scope:CancelScope::Task}=>owner.interrupt(),
      UiInput::Cancel{id,scope}=>owner.speech(SpeechEvent::Cancel{id:id.as_deref(),scope:match scope{CancelScope::Speech=>SpeechScope::Speech,CancelScope::Playback=>SpeechScope::Playback,CancelScope::Task=>SpeechScope::Task}}),
      UiInput::Confirmation{id,approved}=>owner.confirmation(&id,approved),
      UiInput::ClearDrawings|UiInput::DismissDrawing{..}|UiInput::PauseDrawings{..}|UiInput::ScrollDrawing{..}=>Err("native drawing controls not yet available on this backend".into()),
     };
     if let Some(f)=owner.take_frame_receipt(){emit(&events,&stop,UiEvent::Frame{sent:f.sent,frame_seq:f.frame_seq});}
     if let Err(message)=result{emit(&events,&stop,UiEvent::Error{message:without_typed_text(&message)});}
    }
    Ok(Control::Consent{..})=>{},
    Ok(Control::Open{..})=>{emit(&events,&stop,UiEvent::Error{message:"owner already open".into()});},
    Ok(Control::Stop|Control::Close)|Err(TryRecvError::Disconnected)=>{stop.store(true,Ordering::Release);break}
    Err(TryRecvError::Empty)=>break,
   }
  }
  if stopped(&stop){break}
  let update=owner.tick()?;
  for target in update.guide_targets {emit(&events,&stop,UiEvent::GuideTarget{x:target.x,y:target.y,frame_seq:target.frame_seq,label:target.label});}
  if let Some(f)=update.frame{emit(&events,&stop,UiEvent::Frame{sent:f.sent,frame_seq:f.frame_seq});}
  if let Some(event)=update.event{
   match event{
    BrainEvent::TaskUpdated(t)=>{emit(&events,&stop,UiEvent::Task{data:json!(t)});}
    BrainEvent::FirstDecision(data)=>{emit(&events,&stop,UiEvent::FirstDecision{data});}
    BrainEvent::FirstProvider(data)=>{emit(&events,&stop,UiEvent::FirstProvider{data});}
    BrainEvent::ConfirmRequest(r) if owner.has_confirmation(&r.confirm_id)=>{emit(&events,&stop,UiEvent::ConfirmationRequest{id:r.confirm_id,summary:r.summary,countdown_s:r.countdown_s});}
    BrainEvent::Say(s)=>{emit(&events,&stop,UiEvent::Say{text:s.text});}
    BrainEvent::Label(l)=>{emit(&events,&stop,UiEvent::Label{label:l.label});}
    BrainEvent::Error(e)=>{emit(&events,&stop,UiEvent::Error{message:without_typed_text(&e.message)});}
    _=>{},
   }
  }
  // Report actual command result, not raw screen/AX value/owner debug logs.
  for r in update.results{
   emit(&events,&stop,UiEvent::Result{data:json!({"cmd_id":r.cmd_id,"ok":r.ok,"at":r.at,"error":r.error.as_deref().map(without_typed_text)})});
  }
 }
 // Consumes owner; Client stops and drops the actual Portal/backend.
 // If this errors, return error/EOF instead of fabricating success.
 owner.stop()?;
 emit(&events,&stop,UiEvent::Stopped);Ok(())
}

