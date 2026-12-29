//! Original native Client queue and real authenticated frame protocol with
//! synthetic OS seams. No actual screen, browser, accessibility or input.
use std::{cell::Cell,rc::Rc,thread,time::Duration};
use freefall_client_core::{Client,ClientConfig,backend::{Capture,CaptureGeometry,Frame,Input,NativeCommandClock,OwnerFocusSample},
 fakes::{self,FakeHandles},owner::{self,Role},privacy::{CapturePlan,TargetBinding,WindowInfo},
 plan::PlannedEvent,protocol::{DisplayInfo,Mode,NativeC2Focus},transport::{mem_pair,Incoming,Transport,MemTransport}};
use serde_json::{json,Value};
const T:Duration=Duration::from_secs(2);
const TOKEN:&str="synthetic-c2-focus-owner-secret-at-least-32";
fn clock()->String{format!("linux-monotonic:{}","a".repeat(64))}
fn sig()->String{"c".repeat(64)}
fn digest()->String{"b".repeat(64)}
struct Screen{inner:Box<dyn Capture>,meta:Option<CaptureGeometry>,clock:Rc<Cell<u64>>,screen:Rc<Cell<bool>>}
impl Capture for Screen{
 fn displays(&self)->Vec<DisplayInfo>{self.inner.displays()}
 fn display_bounds(&self,id:u32)->Option<[f64;4]>{if self.screen.get(){self.inner.display_bounds(id)}else{None}}
 fn windows(&self)->Vec<WindowInfo>{self.inner.windows()}
 fn owner_geometry_supported(&self)->bool{true}
 fn owner_selected_display_witness(&self,id:u32)->Option<String>{(id==1&&self.screen.get()).then(sig)}
 fn owner_command_clock(&self)->Option<NativeCommandClock>{Some(NativeCommandClock{clock_ref:clock(),mono_ns:self.clock.get()})}
 fn take_owner_geometry(&mut self)->Option<CaptureGeometry>{self.meta.take()}
 fn grab(&mut self,id:u32,p:&CapturePlan)->Result<Frame,String>{
    let f=self.inner.grab(id,p)?;let n=self.clock.get()+10;self.clock.set(n);
    self.meta=Some(CaptureGeometry{source_size:[1280,800],frame_size:[f.width,f.height],region:p.region,
       source_kind:"x11_sync",clock_ref:Some(clock()),captured_mono_ns:Some(n),
       buffer_seq:None,buffer_observed_ns:None,width_cap:1280,portal_diagnostic:None});
    Ok(f)
 }
}
struct FocusInput{inner:Box<dyn Input>,available:bool,focus:Rc<Cell<bool>>,nav:bool,
 clock:Rc<Cell<u64>>,arms:Rc<Cell<u32>>,marker_reads:Rc<Cell<u32>>,racing:Rc<Cell<bool>>}
impl Input for FocusInput{
 fn name(&self)->&'static str{"focus-fixture"}
 fn post(&mut self,e:&[PlannedEvent],m:Mode,t:Option<TargetBinding>)->Result<&'static str,String>{
    self.inner.post(e,m,t)
 }
 fn held(&self)->Vec<String>{self.inner.held()}
 fn release_all(&mut self)->Result<Vec<String>,String>{self.inner.release_all()}
 fn let_go(&mut self)->Result<Vec<String>,String>{self.inner.let_go()}
 fn owner_c2_focus_supported(&self)->bool{self.available}
 fn owner_c2_focus_marker(&self,_:[f64;4],_:[i32;2])->Option<String>{
   self.marker_reads.set(self.marker_reads.get()+1);
   self.focus.get().then(||if self.racing.get()&&self.marker_reads.get()%2==0{"d".repeat(64)}else{digest()})
 }
 fn owner_c2_focus(&mut self,b:[f64;4],p:[i32;2])->Option<OwnerFocusSample>{
    if !self.focus.get()||b!=[0.,0.,1280.,800.]||p[0]<0||p[1]<0{return None}
    let n=self.clock.get()+1;self.clock.set(n);
    Some(OwnerFocusSample{token:digest(),rect:[p[0]-1,p[1]-1,10,10],navigation:self.nav,observed_mono_ns:n})
 }
 fn owner_c2_arm_focus(&mut self,b:[f64;4],p:[i32;2],r:&NativeC2Focus)->bool{
    let Some(s)=self.owner_c2_focus(b,p)else{return false};
    if s.token!=r.token||s.rect!=r.rect||s.navigation!=r.navigation{return false}
    self.arms.set(self.arms.get()+1);true
 }
}
fn recv(t:&mut MemTransport)->Value{loop{match t.recv(T).unwrap().unwrap(){
 Incoming::Text(x)=>return serde_json::from_str(&x).unwrap(),Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed")}}}
fn send(t:&mut MemTransport,kind:&str,data:Value){
 t.send_text(json!({"type":kind,"id":"evt","session":"focus-fixture","ts":1.0,"data":data}).to_string()).unwrap()
}
struct Fixture{c:Client<MemTransport>,b:MemTransport,h:FakeHandles,focus:Rc<Cell<bool>>,screen:Rc<Cell<bool>>,arms:Rc<Cell<u32>>,racing:Rc<Cell<bool>>,clock:Rc<Cell<u64>>,meta:Value}
impl Fixture{
 fn new(reviewed:bool,available:bool,nav:bool)->Self{
   let(a,mut b)=mem_pair();let(mut backs,h)=fakes::backends(None);let clock=Rc::new(Cell::new(1000));let screen=Rc::new(Cell::new(true));let focus=Rc::new(Cell::new(true));let arms=Rc::new(Cell::new(0));let racing=Rc::new(Cell::new(false));
   backs.capture=Box::new(Screen{inner:backs.capture,meta:None,clock:clock.clone(),screen:screen.clone()});
   backs.input=Box::new(FocusInput{inner:backs.input,available,nav,clock:clock.clone(),focus:focus.clone(),arms:arms.clone(),marker_reads:Rc::new(Cell::new(0)),racing:racing.clone()});
   let mut cfg=ClientConfig::new("freefall-linux/fixture");cfg.platform=Some("linux".into());cfg.mode=Mode::Drive;cfg.drive_consent=true;cfg.owner_token=Some(TOKEN.into());cfg.c2_focus=reviewed;
   let mut c=Client::new(cfg,a,backs);
   let t=thread::spawn(move||{let m=recv(&mut b);let caps=m["data"]["capabilities"].as_array().unwrap();
      assert_eq!(caps.iter().any(|x|x=="kouwen.c2.focus.v1"),reviewed&&available);
      let nonce=m["data"]["owner_nonce"].as_str().unwrap();
      send(&mut b,"session.created",json!({"session":"focus-fixture","brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,nonce)}));b});
   c.start(T).unwrap();let b=t.join().unwrap();
   let mut f=Self{c,b,h,focus,screen,arms,racing,clock,meta:Value::Null};
   f.capture();assert!(f.meta.get("kouwen_focus").is_none());
   send(&mut f.b,"task.updated",json!({"task_id":4,"state":"active","title":"fixture"}));f.c.pump(T).unwrap();
   f
 }
 fn capture(&mut self){
   assert!(self.c.capture_once().unwrap());
   loop{let r=recv(&mut self.b);if r["type"]=="media.frame.meta"{self.meta=r["data"].clone();break}}
 }
 fn command(&mut self,line:&str,proof:Option<Value>,confirmed:bool)->Value{
   let seq=proof.as_ref().map_or_else(||self.meta["seq"].clone(),|p|p["frame_seq"].clone());
   let mut item=json!({"cmd_id":"fixture-command","line":line,"seq":seq,"frame_seq":seq,"mode":"drive"});
   if let Some(p)=proof{item["kouwen_focus"]=p;}
   if confirmed{item["confirmed"]=json!(true);}
   send(&mut self.b,"computer.commands",json!({"cmds":[item]}));self.c.pump(T).unwrap();
   loop{let r=recv(&mut self.b);if r["type"]=="computer.command.results"{return r["data"]["results"][0].clone()}}
 }
 fn click(&mut self){
   assert_eq!(self.command("click 100 100 left",None,false)["ok"],true);
   self.capture()
 }
 fn proof(&self)->Value{self.meta["kouwen_focus"].clone()}
 fn denied(&mut self,line:&str,p:Option<Value>,confirmed:bool){
   let n=self.h.posted.borrow().len();let r=self.command(line,p,confirmed);
   assert_eq!(r["ok"],false,"{r:?}");assert_eq!(self.h.posted.borrow().len(),n)
 }
}
#[test]fn only_exact_real_click_then_fresh_positive_focus_on_same_native_task(){
 let mut f=Fixture::new(true,true,true);
 f.denied("type \"abc\"",None,true);
 f.click();let p=f.proof();assert_eq!(p["editable"],true);assert_eq!(p["navigation"],true);
 assert_eq!(p["frame_seq"],f.meta["seq"]);assert!(p["observed_mono_ns"].as_u64().unwrap()>=f.meta["kouwen_geometry"]["captured_mono_ns"].as_u64().unwrap());
 assert_eq!(f.command("type \"abc\"",Some(p.clone()),false)["ok"],true);assert_eq!(f.arms.get(),1);
 // Even if the old frame is retained, a physical type is never retried
 // with its consumed witness. Return gets a new post-typing observation.
 f.denied("type \"abc\"",Some(p),false);
 f.capture();assert_eq!(f.command("press return",Some(f.proof()),false)["ok"],true);
 assert_eq!(f.arms.get(),2);f.capture();assert!(f.proof().is_null());
 assert!(f.h.posted.borrow().iter().any(|(_,e)|matches!(e,PlannedEvent::Unicode{text} if text=="abc")));
}
#[test]fn no_false_focus_on_legacy_or_unavailable_probe(){
 for (reviewed,available) in [(false,true),(true,false)]{
   let mut f=Fixture::new(reviewed,available,true);f.click();assert!(f.proof().is_null());
   f.denied("type \"abc\"",None,false);f.denied("press return",None,false);assert_eq!(f.arms.get(),0);
 }
}
#[test]fn reject_forged_stale_focus_change_unsupported_submit_and_shortcuts(){
 let mut f=Fixture::new(true,true,false);f.click();let p=f.proof();assert_eq!(p["navigation"],false);
 f.denied("press return",Some(p.clone()),false);
 f.denied("press ctrl+l",Some(p.clone()),false);
 f.denied("type \"abc\"",Some(p.clone()),true);
 let mut bad=p.clone();bad["token"]=json!("f".repeat(64));f.denied("type \"abc\"",Some(bad),false);
 let mut bad=p.clone();bad["navigation"]=json!(true);f.denied("press return",Some(bad),false);
 f.focus.set(false);f.denied("type \"abc\"",Some(p.clone()),false);
 f.focus.set(true);f.screen.set(false);f.denied("type \"abc\"",Some(p.clone()),false);
 f.screen.set(true);f.clock.set(f.clock.get()+3_000_000_001);f.denied("type \"abc\"",Some(p),false);assert_eq!(f.arms.get(),0)
}
#[test]fn no_witness_if_focus_changes_during_grab_or_task_retires(){
 let mut f=Fixture::new(true,true,true);f.racing.set(true);f.click();assert!(f.proof().is_null());
 f.racing.set(false);f.capture();let p=f.proof();assert_eq!(p["editable"],true);
 send(&mut f.b,"task.updated",json!({"task_id":4,"state":"done","title":"fixture"}));f.c.pump(T).unwrap();
 f.denied("type \"abc\"",Some(p),false);f.capture();assert!(f.proof().is_null());
}
#[test]fn stop_no_later_keys_or_retry_even_with_old_receipt(){
 let mut f=Fixture::new(true,true,true);f.click();let p=f.proof();f.c.stop_owner().unwrap();
 f.denied("type \"abc\"",Some(p),false);assert_eq!(f.arms.get(),0);
 assert!(!f.c.capture_once().unwrap());
}
#[test]fn review_wire_old_unchanged_and_only_explicit_c2_true(){
 use freefall_client_core::app_wire::DirectReview;
 let old=json!({"receiver":{"provider":"deepseek-direct","provider_name":"deepseek:deepseek-flash",
  "endpoint":"https://api.deepseek.com/chat/completions","configuration":"0af210d5c57c5ecff42fe5c5cc3bf9eb48040623351d58cda654de17479c44f3","owner_generation":2},
  "scope_revision":3,"screen":"selected-display","input":"selected-display","target_signature":sig()});
 let r:DirectReview=serde_json::from_value(old.clone()).unwrap();assert!(r.valid());assert_eq!(serde_json::to_value(r).unwrap(),old);
 let mut newer=old.clone();newer["c2_focus"]=json!(true);let r:DirectReview=serde_json::from_value(newer.clone()).unwrap();assert!(r.valid());assert_eq!(serde_json::to_value(r).unwrap(),newer);
 for invalid in [json!(false),json!(null),json!(1),json!("true")]{let mut x=newer.clone();x["c2_focus"]=invalid;assert!(serde_json::from_value::<DirectReview>(x).is_err());}
 newer["input"]=json!("none");let r:DirectReview=serde_json::from_value(newer).unwrap();assert!(!r.valid());
}
