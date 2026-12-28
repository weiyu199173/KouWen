"""Typed direct review on the real prepared Linux owner, after exact X11 selection."""
from pathlib import Path
def linux_owner(s):
 s=s.replace('use std::{time::{Duration,Instant},sync::{Arc,atomic::{AtomicBool,Ordering}}};','use std::{time::{Duration,Instant},sync::{Arc,atomic::{AtomicBool,Ordering}}};\nuse freefall_client_core::app_wire::{DirectReview,DirectConsentEvidence};',1)
 anchor=''' pub fn open_selected_with_stop(brain:&str,token:String,mode:Mode,private:Option<&str>,selected_display:Option<u32>,gate:Gate,effects:Option<Box<dyn NativeEffects>>,output:&mut dyn FnMut(String),stop:Arc<AtomicBool>)->Result<Self,String>{
    if stop.load(Ordering::Acquire){return Err("owner stopped before open".into())}'''
 new=''' pub fn open_selected_with_stop(brain:&str,token:String,mode:Mode,private:Option<&str>,selected_display:Option<u32>,gate:Gate,effects:Option<Box<dyn NativeEffects>>,output:&mut dyn FnMut(String),stop:Arc<AtomicBool>)->Result<Self,String>{
    Self::open_with_review(brain,token,mode,private,selected_display,gate,effects,output,stop,None,&mut |_|{})
 }
 pub(crate) fn open_with_review(brain:&str,token:String,mode:Mode,private:Option<&str>,selected_display:Option<u32>,gate:Gate,effects:Option<Box<dyn NativeEffects>>,output:&mut dyn FnMut(String),stop:Arc<AtomicBool>,review:Option<&DirectReview>,evidence:&mut dyn FnMut(DirectConsentEvidence))->Result<Self,String>{
    if stop.load(Ordering::Acquire){return Err("owner stopped before open".into())}
    if let Some(r)=review{
        use crate::display::DisplayServer;
        let source=crate::display::detect(&|k|std::env::var(k).ok());
        if !r.matches_mode(mode,private)||(match source{
            DisplayServer::X11=>selected_display.is_none(),DisplayServer::Wayland=>selected_display.is_some(),_=>true}){
            return Err("direct review needs actual selected display and independent native OS permission".into());
        }
    }'''
 assert s.count(anchor)==1
 s=s.replace(anchor,new,1)
 s=s.replace('Self::attach_with_stop(brain,token,mode,private,t,real,gate,effects,output,stop,true,selected_display)','Self::attach_with_stop(brain,token,mode,private,t,real,gate,effects,output,stop,true,selected_display,review,evidence)',1)
 s=s.replace('Self::attach_with_stop(brain,token,mode,private,t,real,gate,effects,output,Arc::new(AtomicBool::new(false)),false,None)','Self::attach_with_stop(brain,token,mode,private,t,real,gate,effects,output,Arc::new(AtomicBool::new(false)),false,None,None,&mut |_|{})',1)
 s=s.replace('native_effects_allowed:bool,selected_display:Option<u32>)->Result<Self,String>{','native_effects_allowed:bool,selected_display:Option<u32>,review:Option<&DirectReview>,evidence:&mut dyn FnMut(DirectConsentEvidence))->Result<Self,String>{',1)
 s=s.replace("pub struct FrameReceipt{",'''fn verified_direct_evidence(r:&DirectReview,created:&freefall_client_core::protocol::SessionCreated,
    display:u32,source:&str,recipients:&[String])->Result<DirectConsentEvidence,String>{
    if created.kouwen_direct_receiver.as_ref()!=Some(&r.receiver)||!r.receiver.valid()
        ||created.provider.as_deref()!=Some("deepseek:deepseek-flash")||created.decider.as_deref()!=Some("local")
        ||created.stt.as_deref()!=Some("off")||created.missing_key_env.is_some()
        ||recipients.len()!=1||recipients[0]!="DeepSeek"{
        return Err("direct actual configured receiver mismatch".into())
    }
    let proof=DirectConsentEvidence{review:r.clone(),session:created.session.clone(),display,source:source.into()};
    if !proof.valid(){return Err("invalid direct recipient/target evidence".into())}
    Ok(proof)
}
pub struct FrameReceipt{''',1)
 s=s.replace('  for line in real.stops.lines(){output(line)}','''  let reviewed_target=if let Some(r)=review{
    use crate::display::DisplayServer;
    let source=crate::display::detect(&|k|std::env::var(k).ok());
    if !r.matches_mode(mode,private){return Err("direct range changed before capture".into())}
    let CaptureScope::FullScreen{display}=cfg.scope else{return Err("direct target not selected full display".into())};
    let source=match source{
      DisplayServer::X11 if selected_display==Some(display)&&real.backends.capture.owner_geometry_supported()=>"x11",
      DisplayServer::Wayland if selected_display.is_none()=>"wayland",
      _=>return Err("direct actual native target unavailable".into()),
    };
    Some((display,source))
  }else{None};
  for line in real.stops.lines(){output(line)}''',1)
 # CaptureScope is non-Copy. Match against reference to keep cfg intact.
 s=s.replace('let CaptureScope::FullScreen{display}=cfg.scope else','let CaptureScope::FullScreen{display}=&cfg.scope else',1).replace('selected_display==Some(display)&&real.backends.capture.owner_geometry_supported()','selected_display==Some(*display)&&real.backends.capture.owner_geometry_supported()',1).replace('    Some((display,source))','    Some((*display,source))',1)
 anchor='''  let mut recipients=disclosure::recipients(&created,&disclosure::env_base_url);recipients.extend(disclosure::brain_recipient(brain));
  gate.check(&recipients,output,&mut ||client.keep_alive(TICK))?;'''
 new='''  let mut recipients=disclosure::recipients(&created,&disclosure::env_base_url);recipients.extend(disclosure::brain_recipient(brain));
  // Match the authenticated child's actual configured receiver, not the
  // display string from a legacy company's cached consent.
  if let Some(r)=review{
    let Some((display,source))=reviewed_target else{return Err("actual direct selected target unavailable".into())};
    match verified_direct_evidence(r,&created,display,source,&recipients){
      Ok(proof)=>evidence(proof),
      Err(error)=>{let _=client.stop_owner();return Err(error)}
    }
  }else if created.kouwen_direct_receiver.is_some(){
    let _=client.stop_owner();return Err("direct owner needs actual typed reviewed scope".into());
  }
  gate.check(&recipients,output,&mut ||client.keep_alive(TICK))?;'''
 assert s.count(anchor)==1
 s=s.replace(anchor,new,1)
 return s+'''
#[cfg(test)]
mod direct_receiver_review_tests{
 use super::*;
 use serde_json::json;
 #[test]fn exact_child_receipt_and_scope_only(){
  let recipient=json!({"provider":"deepseek-direct","provider_name":"deepseek:deepseek-flash",
    "endpoint":"https://api.deepseek.com/chat/completions","configuration":"0af210d5c57c5ecff42fe5c5cc3bf9eb48040623351d58cda654de17479c44f3","owner_generation":4});
  let r:DirectReview=serde_json::from_value(json!({"receiver":recipient.clone(),"scope_revision":2,"screen":"selected-display","input":"selected-display"})).unwrap();
  let c:freefall_client_core::protocol::SessionCreated=serde_json::from_value(json!({"session":"s4","brain":"fixture","provider":"deepseek:deepseek-flash","decider":"local","stt":"off","kouwen_direct_receiver":recipient})).unwrap();
  assert!(r.matches_mode(Mode::Drive,None));assert!(!r.matches_mode(Mode::Guide,None));
  let recipients=vec!["DeepSeek".into()];
  assert_eq!(verified_direct_evidence(&r,&c,2,"x11",&recipients).unwrap().display,2);
  assert!(verified_direct_evidence(&r,&c,0,"x11",&recipients).is_err());
  assert!(verified_direct_evidence(&r,&c,2,"x11",&["Other".into()]).is_err());
  let mut wrong=c.clone();wrong.kouwen_direct_receiver.as_mut().unwrap().owner_generation=5;
  assert!(verified_direct_evidence(&r,&wrong,2,"x11",&recipients).is_err());
  wrong=c.clone();wrong.decider=Some("anthropic:other".into());
  assert!(verified_direct_evidence(&r,&wrong,2,"x11",&recipients).is_err());
  wrong=c;wrong.kouwen_direct_receiver=None;
  assert!(verified_direct_evidence(&r,&wrong,2,"x11",&recipients).is_err());
 }
}
'''
def linux_pipe(s):
 s=s.replace('cell::Cell,','cell::{Cell,RefCell},',1)
 s=s.replace('app_wire::{self,Control,UiInput,UiEvent,CancelScope}','app_wire::{self,Control,UiInput,UiEvent,CancelScope,DirectConsentEvidence}',1)
 s=s.replace(''' let gate=Gate::new(consent::default_path(),false,Box::new(move|question,idle|{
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
 }));''',''' let direct=selection.direct_review.is_some();
 let evidence=Rc::new(RefCell::new(None::<DirectConsentEvidence>));
 let ask_evidence=evidence.clone();
 // Direct consent is persisted only in the original App's reviewed scope.
 // Never read or write the legacy company-only client consent file.
 let gate=Gate::new(if direct{None}else{consent::default_path()},false,Box::new(move|question,idle|{
  let id=next_consent.get();next_consent.set(id+1);
  let exact=ask_evidence.borrow().clone();
  let event=if direct{
    UiEvent::DirectConsentRequest{id,evidence:exact.clone()?}
  }else{UiEvent::ConsentRequest{id,question:question.into()}};
  if stopped(&consent_stop)||!emit(&consent_events,&consent_stop,event){return None}
  loop{
   if stopped(&consent_stop){return None}
   match consent_rx.recv_timeout(Duration::from_millis(50)){
    Ok(Control::DirectConsent{id:reply,accepted,evidence}) if direct&&reply==id=>{
      if exact.as_ref()!=Some(&evidence){return None}
      return Some(if accepted{"yes"}else{"n"}.into())
    },
    Ok(Control::Consent{id:reply,accepted}) if !direct&&reply==id=>return Some(if accepted{"yes"}else{"n"}.into()),
    Ok(Control::Consent{..}) if direct=>return None, // naked legacy yes/deny cannot authorize
    Ok(_)=>{},
    Err(RecvTimeoutError::Disconnected)=>return None,
    Err(RecvTimeoutError::Timeout)=>{},
   }
   idle();
  }
 }));''',1)
 s=s.replace(''' let mut owner=LinuxOwner::open_selected_with_stop(&selection.brain_url,token,mode,selection.private.as_deref(),selection.display,gate,effects,
  &mut|message|{emit(&notices,&notice_stop,UiEvent::Notice{message:without_typed_text(&message)});},stop.clone())?;''',''' let mut owner=LinuxOwner::open_with_review(&selection.brain_url,token,mode,selection.private.as_deref(),selection.display,gate,effects,
  &mut|message|{emit(&notices,&notice_stop,UiEvent::Notice{message:without_typed_text(&message)});},stop.clone(),
  selection.direct_review.as_ref(),&mut|receipt|{*evidence.borrow_mut()=Some(receipt);})?;''',1)
 s=s.replace('    Ok(Control::Consent{..})=>{},','    Ok(Control::Consent{..}|Control::DirectConsent{..})=>{},',1)
 return s

def prepare_direct_review(stage):
 stage=Path(stage).resolve()
 owner=stage/"clients/linux/src/owner_runtime.rs"
 pipe=stage/"clients/linux/src/owner_pipe.rs"
 o=linux_owner(owner.read_text());p=linux_pipe(pipe.read_text())
 if "verified_direct_evidence(r,&created" not in o or "selection.direct_review.as_ref()" not in p:
  raise ValueError("exact prepared direct review anchors unavailable")
 owner.write_text(o);pipe.write_text(p)
