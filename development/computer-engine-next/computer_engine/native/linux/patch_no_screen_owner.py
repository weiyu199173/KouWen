"""Actual explicit no-device owner in the prepared original Linux Client (no fixture/display)."""
from pathlib import Path
def noscreen_backend(s):
 anchor="pub trait Capture {"
 assert s.count(anchor)==1
 return s.replace(anchor,anchor+"\n    /// Explicit actual no-device owner, not an unavailable selected screen.\n    fn owner_no_screen(&self)->bool {false}",1)
def noscreen_client(s):
 anchor="        let mut displays = self.b.capture.displays();"
 assert s.count(anchor)==1
 s=s.replace(anchor,anchor+'''
        if self.b.capture.owner_no_screen(){
            if self.cfg.mode!=Mode::DryRun||target_app.is_some()||!displays.is_empty()||self.native_draw_capable
                ||!self.cfg.owner_token.as_ref().is_some_and(|t|t.len()>=32){return Err("invalid no-screen native owner".into())}
            // This binding has no actual device and does not emit a fake
            // display. Reuse the original SessionCreate and owner proof.
            capabilities=vec!["kouwen.no-screen.v1".into()];
        }''',1)
 anchor="    fn capture_once_inner(&mut self) -> Result<bool, String> {"
 assert s.count(anchor)==1
 s=s.replace(anchor,anchor+"\n        if self.b.capture.owner_no_screen(){return Ok(false)}",1)
 return s
def noscreen_owner(s):
 anchor="fn verified_direct_evidence("
 assert s.count(anchor)==1
 s=s.replace(anchor,'''/// The explicit no-screen owner has no device, OS capture/input handle,
/// clipboard, accessibility or process discovery and no synthetic display.
struct NoScreen;
impl freefall_client_core::backend::Capture for NoScreen{
 fn owner_no_screen(&self)->bool{true}
 fn displays(&self)->Vec<freefall_client_core::protocol::DisplayInfo>{Vec::new()}
 fn display_bounds(&self,_:u32)->Option<[f64;4]>{None}
 fn windows(&self)->Vec<freefall_client_core::privacy::WindowInfo>{Vec::new()}
 fn grab(&mut self,_:u32,_:&freefall_client_core::privacy::CapturePlan)->Result<freefall_client_core::backend::Frame,String>{Err("no-screen scope".into())}
}
impl freefall_client_core::backend::Input for NoScreen{
 fn name(&self)->&'static str{"no-screen"}
 fn post(&mut self,_:&[freefall_client_core::plan::PlannedEvent],_:Mode,_:Option<freefall_client_core::privacy::TargetBinding>)->Result<&'static str,String>{Err("no-screen input denied".into())}
}
impl freefall_client_core::backend::Accessibility for NoScreen{
 fn tree(&mut self,_:freefall_client_core::privacy::TargetBinding,_:[f64;4],_:[u32;2])->Result<Vec<freefall_client_core::privacy::AxNode>,String>{Err("no-screen accessibility denied".into())}
 fn act(&mut self,_:freefall_client_core::privacy::TargetBinding,_:&freefall_client_core::protocol::AxElement,_:&freefall_client_core::backend::AxAction)->Result<&'static str,String>{Err("no-screen accessibility denied".into())}
}
impl freefall_client_core::privacy::ProcessProbe for NoScreen{fn start_time(&self,_:u32)->Option<u64>{None}}
fn no_screen_real()->Real{
 use freefall_client_core::backend::Backends;
 Real{backends:Backends{capture:Box::new(NoScreen),input:Box::new(NoScreen),ax:Box::new(NoScreen),probe:Box::new(NoScreen)},
  target:None,monitor:None,monitor_error:None,stops:crate::monitor::StopMethods::default()}
}
'''+anchor,1)
 s=s.replace('display:u32,source:&str,recipients:&[String])->Result<DirectConsentEvidence,String>{','display:Option<u32>,source:&str,recipients:&[String])->Result<DirectConsentEvidence,String>{',1)
 s=s.replace('''        ||created.stt.as_deref()!=Some("off")||created.missing_key_env.is_some()''','''        ||created.stt.as_deref()!=Some("off")||created.missing_key_env.is_some()
        ||created.kouwen_direct_no_screen!=Some(r.screen=="none")''',1)
 s=s.replace('''active:Vec<Value>,pending_frame:Option<FrameReceipt>,burst:freefall_client_core::app_wire::CaptureBurst}''','''active:Vec<Value>,pending_frame:Option<FrameReceipt>,burst:freefall_client_core::app_wire::CaptureBurst,no_screen:bool}''',1)
 s=s.replace('''    if let Some(r)=review{
        use crate::display::DisplayServer;
        let source=crate::display::detect(&|k|std::env::var(k).ok());
        if !r.matches_mode(mode,private)||(match source{
            DisplayServer::X11=>selected_display.is_none(),DisplayServer::Wayland=>selected_display.is_some(),_=>true}){
            return Err("direct review needs actual selected display and independent native OS permission".into());
        }
    }''','''    let no_screen=review.is_some_and(|r|r.screen=="none");
    if let Some(r)=review{
        use crate::display::DisplayServer;
        let invalid_target=if no_screen{selected_display.is_some()}else{
            match crate::display::detect(&|k|std::env::var(k).ok()){
                DisplayServer::X11=>selected_display.is_none(),DisplayServer::Wayland=>selected_display.is_some(),_=>true}
        };
        if !r.matches_mode(mode,private)||invalid_target{
            return Err("direct review needs actual selected range and native OS permission where applicable".into());
        }
    }''',1)
 s=s.replace('''    let real=real_owner_backends(mode,private,crate::owner_pixels::OwnerFrameProfile::Light)?;''','''    // Only an explicit typed no-screen review can avoid opening OS
    // devices. Capture unavailable on a selected-screen review is an
    // error, never a text-only fallback.
    let real=if no_screen{no_screen_real()}else{real_owner_backends(mode,private,crate::owner_pixels::OwnerFrameProfile::Light)?};''',1)
 s=s.replace('''  let displays=real.backends.capture.displays();let first=displays.first().ok_or("no display")?.id;
  if private.is_some()&&selected_display.is_some(){return Err("display cannot override the selected Private target".into())}
  cfg.scope=if let Some(name)=private{let binding=real.target.ok_or("no_target_app")?;let display=private_display(binding,&displays,&real.backends.capture.windows()).unwrap_or(first);CaptureScope::Private{display,binding,name:name.into()}}
      else{CaptureScope::FullScreen{display:selected_full_display(&displays,selected_display,real.backends.capture.owner_geometry_supported())?}};''','''  let displays=real.backends.capture.displays();
  let no_screen=review.is_some_and(|r|r.screen=="none");
  if real.backends.capture.owner_no_screen()!=no_screen{return Err("actual capture backend/range mismatch".into())}
  if no_screen{
      if !displays.is_empty()||private.is_some()||selected_display.is_some()||mode!=Mode::DryRun||real.target.is_some(){
          return Err("invalid actual no-screen owner".into())
      }
      // Internal non-display sentinel only. SessionCreate advertises an
      // empty display list, capture_once is inert, and no JPEG exists.
      cfg.scope=CaptureScope::FullScreen{display:0};
  }else{
    let first=displays.first().ok_or("no display")?.id;
    if private.is_some()&&selected_display.is_some(){return Err("display cannot override the selected Private target".into())}
    cfg.scope=if let Some(name)=private{let binding=real.target.ok_or("no_target_app")?;let display=private_display(binding,&displays,&real.backends.capture.windows()).unwrap_or(first);CaptureScope::Private{display,binding,name:name.into()}}
        else{CaptureScope::FullScreen{display:selected_full_display(&displays,selected_display,real.backends.capture.owner_geometry_supported())?}};
  }''',1)
 s=s.replace('''    let source=crate::display::detect(&|k|std::env::var(k).ok());
    if !r.matches_mode(mode,private){return Err("direct range changed before capture".into())}
    let CaptureScope::FullScreen{display}=&cfg.scope else{return Err("direct target not selected full display".into())};
    let source=match source{
      DisplayServer::X11 if selected_display==Some(*display)&&real.backends.capture.owner_geometry_supported()=>"x11",
      DisplayServer::Wayland if selected_display.is_none()=>"wayland",
      _=>return Err("direct actual native target unavailable".into()),
    };
    Some((*display,source))''','''    if !r.matches_mode(mode,private){return Err("direct range changed before capture".into())}
    if no_screen{Some((None,"none"))}else{
      let source=crate::display::detect(&|k|std::env::var(k).ok());
      let CaptureScope::FullScreen{display}=&cfg.scope else{return Err("direct target not selected full display".into())};
      let source=match source{
        DisplayServer::X11 if selected_display==Some(*display)&&real.backends.capture.owner_geometry_supported()=>"x11",
        DisplayServer::Wayland if selected_display.is_none()=>"wayland",
        _=>return Err("direct actual native target unavailable".into()),
      };
      Some((Some(*display),source))
    }''',1)
 s=s.replace('''  #[cfg(all(target_os="linux",feature="gio-apps"))]
  let effects=effects.or_else(||{
   if !native_effects_allowed{return None}''','''  let effects=if no_screen{None}else{effects};
  #[cfg(all(target_os="linux",feature="gio-apps"))]
  let effects=effects.or_else(||{
   if !native_effects_allowed||no_screen{return None}''',1)
 s=s.replace('''  client.enable_gui_confirmations();
''','''  if !no_screen{client.enable_gui_confirmations();}
''',1)
 s=s.replace('''pending_frame:None,burst:Default::default()})''','''pending_frame:None,burst:Default::default(),no_screen})''',1)
 s=s.replace(''' pub fn text(&mut self,text:&str)->Result<(),String>{
  self.client.poll_user()?;''',''' pub fn text(&mut self,text:&str)->Result<(),String>{
  if self.no_screen{return Err("no-screen owner requires typed first-decision ingress".into())}
  self.client.poll_user()?;''',1)
 s=s.replace(''' fn capture_receipt(&mut self)->Result<(),String>{
  self.last_frame''',''' fn capture_receipt(&mut self)->Result<(),String>{
  if self.no_screen{return Ok(())}
  self.last_frame''',1)
 s=s.replace('''  self.burst.update(generation,ordinal,active,Instant::now());Ok(())''','''  if !self.no_screen{self.burst.update(generation,ordinal,active,Instant::now());}Ok(())''',1)
 s=s.replace('''  if !self.client.stopped()&&self.last_frame.elapsed()>=period{self.capture_receipt()?;}''','''  if !self.no_screen&&!self.client.stopped()&&self.last_frame.elapsed()>=period{self.capture_receipt()?;}''',1)
 # Existing typed visible-target fixture now requires actual child capture
 # acknowledgement and option display ID, no changed old scope semantics.
 s=s.replace('''"stt":"off","kouwen_direct_receiver":recipient}''','''"stt":"off","kouwen_direct_receiver":recipient,"kouwen_direct_no_screen":false}''',1)
 s=s.replace('verified_direct_evidence(&r,&c,2,"x11",&recipients).unwrap().display,2','verified_direct_evidence(&r,&c,Some(2),"x11",&recipients).unwrap().display,Some(2)',1)
 s=s.replace('verified_direct_evidence(&r,&c,0,"x11",&recipients)','verified_direct_evidence(&r,&c,Some(0),"x11",&recipients)',1)
 s=s.replace('verified_direct_evidence(&r,&c,2,"x11",&["Other".into()])','verified_direct_evidence(&r,&c,Some(2),"x11",&["Other".into()])',1)
 s=s.replace('verified_direct_evidence(&r,&wrong,2,"x11",&recipients)','verified_direct_evidence(&r,&wrong,Some(2),"x11",&recipients)')
 return s+'''
#[cfg(test)]
mod real_no_screen_tests{
 use super::*;
 use freefall_client_core::{owner::{self,Role},protocol::{encode,ev,Envelope},transport::{mem_pair,Incoming,MemTransport}};
 use serde_json::json;
 const TOKEN:&str="fixture-no-screen-owner-not-account-secret";
 fn recv(t:&mut MemTransport)->Envelope{
  match t.recv(Duration::from_secs(3)).unwrap().expect("timeout"){Incoming::Text(s)=>serde_json::from_str(&s).unwrap(),Incoming::Binary(_)=>panic!("no-screen owner sent image/audio"),Incoming::Closed=>panic!("close")}
 }
 #[test]fn original_authenticated_native_no_device_owner_advertises_no_displays_and_never_captures(){
  let recipient=json!({"provider":"deepseek-direct","provider_name":"deepseek:deepseek-flash",
    "endpoint":"https://api.deepseek.com/chat/completions","configuration":"0af210d5c57c5ecff42fe5c5cc3bf9eb48040623351d58cda654de17479c44f3","owner_generation":4});
  let r:DirectReview=serde_json::from_value(json!({"receiver":recipient.clone(),"scope_revision":2,"screen":"none","input":"none"})).unwrap();
  assert!(r.matches_mode(Mode::DryRun,None));assert!(!r.matches_mode(Mode::Drive,None));
  let(a,mut b)=mem_pair();let real=no_screen_real();
  assert!(real.backends.capture.owner_no_screen());assert!(real.backends.capture.displays().is_empty());
  let brain=std::thread::spawn(move||{
    let create=recv(&mut b);assert_eq!(create.kind,ev::SESSION_CREATE);
    assert_eq!(create.data["displays"],json!([]));assert_eq!(create.data["mode"],"dry-run");
    assert_eq!(create.data["capabilities"],json!(["kouwen.no-screen.v1"]));
    let nonce=create.data["owner_nonce"].as_str().unwrap();
    b.send_text(encode(ev::SESSION_CREATED,Some("s-none"),0.,1,&json!({"session":"s-none","brain":"fixture",
       "owner_proof":owner::proof(TOKEN,Role::Brain,nonce),"provider":"deepseek:deepseek-flash","decider":"local",
       "stt":"off","kouwen_direct_receiver":recipient,"kouwen_direct_no_screen":true}))).unwrap();
    loop{let e=recv(&mut b);assert_ne!(e.kind,ev::FRAME_META);assert_ne!(e.kind,ev::INPUT_TEXT_APPEND);if e.kind==ev::INPUT_NACK{break}}
  });
  let gate=Gate::new(None,false,Box::new(|_,_|Some("yes".into())));
  let mut proof=None;
  let mut c=LinuxOwner::attach_with_stop("ws://127.0.0.1:8765/v1/session",TOKEN.into(),Mode::DryRun,None,a,real,gate,None,
      &mut |_|{},Arc::new(AtomicBool::new(false)),false,None,Some(&r),&mut|p|proof=Some(p)).unwrap();
  let proof=proof.unwrap();assert_eq!(proof.source,"none");assert_eq!(proof.display,None);assert_eq!(proof.review,r);
  c.last_frame=Instant::now()-Duration::from_secs(2);c.capture_hint(1,1,true).unwrap();
  assert!(c.tick().unwrap().frame.is_none());
  // Even forced legacy capture and text routes cannot create a fake frame.
  assert_eq!(c.client.capture_once().unwrap(),false);assert!(c.text("legacy").is_err());
  c.stop().unwrap();brain.join().unwrap();
 }
}
'''

def prepare_no_screen_owner(stage):
 stage=Path(stage).resolve()
 paths={"clients/core/src/backend.rs":noscreen_backend,"clients/core/src/session.rs":noscreen_client,"clients/linux/src/owner_runtime.rs":noscreen_owner}
 result={stage/p:fn((stage/p).read_text()) for p,fn in paths.items()}
 owner=result[stage/"clients/linux/src/owner_runtime.rs"]
 if "if no_screen{no_screen_real()}" not in owner or "original_authenticated_native_no_device_owner" not in owner:
  raise ValueError("exact no-screen native owner anchors unavailable")
 for p,source in result.items():p.write_text(source)
