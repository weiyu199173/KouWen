//! Original authenticated native Client with synthetic native capture/input
//! seam; no actual user desktop, pointer, or accessibility.
use std::{cell::Cell,rc::Rc,thread,time::Duration};
use freefall_client_core::{Client,ClientConfig,backend::{Capture,Frame,Input,NativeCommandClock,
 OwnerC3PointerKind as Kind,OwnerC3PointerReceipt as Receipt,OwnerC3PointerFailure as Failure},
 fakes::{self,FakeHandles},lines::Button,owner::{self,Role},privacy::{CapturePlan,TargetBinding,WindowInfo},
 plan::PlannedEvent as Event,protocol::{DisplayInfo,Mode,Point},transport::{mem_pair,Incoming,Transport,MemTransport}};
use serde_json::{json,Value};
const T:Duration=Duration::from_secs(2);
const TOKEN:&str="synthetic-c3-reviewed-owner-token-more-than32";
fn clock()->String{format!("linux-monotonic:{}","a".repeat(64))}
fn sig()->String{"c".repeat(64)}
struct Screen{inner:Box<dyn Capture>,stamp:Rc<Cell<u64>>,changed:Rc<Cell<bool>>}
impl Capture for Screen{
 fn displays(&self)->Vec<DisplayInfo>{self.inner.displays()}
 fn display_bounds(&self,id:u32)->Option<[f64;4]>{
    if self.changed.get()&&id==1{Some([0.,0.,1200.,800.])}else{self.inner.display_bounds(id)}
 }
 fn windows(&self)->Vec<WindowInfo>{self.inner.windows()}
 fn owner_geometry_supported(&self)->bool{true}
 fn owner_selected_display_witness(&self,id:u32)->Option<String>{(id==1).then(sig)}
 fn owner_command_clock(&self)->Option<NativeCommandClock>{Some(NativeCommandClock{clock_ref:clock(),mono_ns:self.stamp.get()})}
 fn grab(&mut self,id:u32,p:&CapturePlan)->Result<Frame,String>{self.inner.grab(id,p)}
}
struct Actual{
 inner:Box<dyn Input>,stamp:Rc<Cell<u64>>,mode:Rc<Cell<u8>>,uncertain:Rc<Cell<bool>>,failure:Option<Failure>
}
impl Input for Actual{
 fn name(&self)->&'static str{"synthetic-settled-failure"}
 fn post(&mut self,e:&[Event],m:Mode,t:Option<TargetBinding>)->Result<&'static str,String>{
    self.failure=None;let mode=self.mode.get();self.stamp.set(self.stamp.get()+100);
    if mode==2{return Err("generic synthetic failure, no native evidence".into())}
    // One genuinely attempted original checked motion, but no click/down
    // thereafter. The native seam, not Client or an error string, certifies.
    assert!(matches!(e.first(),Some(Event::MouseMove{..})));self.inner.post(&e[..1],m,t)?;
    if mode==4{self.uncertain.set(true);}
    self.failure=Some(Failure{v:1,kind:if mode==3{Kind::Drag}else{Kind::Click},motion_count:1,button_down_count:0,
      button_pairs:0,wheel_pairs:0,rollback_released:false,release_known:true,settled:true});
    Err("synthetic checked motion but target changed".into())
 }
 fn owner_c3_pointer_supported(&self)->bool{true}
 fn owner_c3_pointer_failure_supported(&self)->bool{true}
 fn take_owner_c3_pointer_failure(&mut self)->Option<Failure>{self.failure.take()}
 fn owner_c2_pointer(&self,_:[f64;4])->Option<Point>{Some(Point{x:100.,y:100.})}
 fn release_receipt_supported(&self)->bool{true}
 fn release_is_unknown(&self)->bool{self.uncertain.get()}
 fn held(&self)->Vec<String>{self.inner.held()}
 fn release_all(&mut self)->Result<Vec<String>,String>{self.inner.release_all()}
 fn let_go(&mut self)->Result<Vec<String>,String>{self.inner.let_go()}
}
fn recv(t:&mut MemTransport)->Value{loop{match t.recv(T).unwrap().unwrap(){
 Incoming::Text(x)=>return serde_json::from_str(&x).unwrap(),Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed")}}}
fn send(t:&mut MemTransport,kind:&str,data:Value){
 t.send_text(json!({"type":kind,"id":"evt","session":"c3-failure-fixture","ts":1.0,"data":data}).to_string()).unwrap()
}
struct Fixture{c:Client<MemTransport>,b:MemTransport,h:FakeHandles,mode:Rc<Cell<u8>>,stamp:Rc<Cell<u64>>}
impl Fixture{
 fn new(c3:bool)->Self{
   let(a,mut b)=mem_pair();let(mut backs,h)=fakes::backends(None);let stamp=Rc::new(Cell::new(1000));
   let mode=Rc::new(Cell::new(1));let uncertain=Rc::new(Cell::new(false));
   backs.capture=Box::new(Screen{inner:backs.capture,stamp:stamp.clone(),changed:Rc::new(Cell::new(false))});
   backs.input=Box::new(Actual{inner:backs.input,stamp:stamp.clone(),mode:mode.clone(),uncertain,failure:None});
   let mut cfg=ClientConfig::new("freefall-linux/fixture");cfg.platform=Some("linux".into());cfg.mode=Mode::Drive;
   cfg.drive_consent=true;cfg.owner_token=Some(TOKEN.into());cfg.c2_focus=true;cfg.c3_goal=c3;
   let mut c=Client::new(cfg,a,backs);
   let t=thread::spawn(move||{let m=recv(&mut b);let caps=m["data"]["capabilities"].as_array().unwrap();
      assert_eq!(caps.iter().any(|v|v=="kouwen.c3.pointer-failure.v1"),c3);
      let nonce=m["data"]["owner_nonce"].as_str().unwrap();send(&mut b,"session.created",json!({"session":"c3-failure-fixture",
        "brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,nonce)}));b});
   c.start(T).unwrap();let mut b=t.join().unwrap();assert!(c.capture_once().unwrap());
   while b.recv(Duration::from_millis(1)).unwrap().is_some(){}
   send(&mut b,"task.updated",json!({"task_id":4,"state":"active","title":"fixture"}));c.pump(T).unwrap();
   Self{c,b,h,mode,stamp}
 }
 fn run(&mut self,line:&str)->(Value,Option<Value>){
   send(&mut self.b,"computer.commands",json!({"cmds":[{"cmd_id":"fixture","line":line,"seq":1,"frame_seq":1,"mode":"drive"}]}));
   self.c.pump(T).unwrap();let mut state=None;
   loop{let r=recv(&mut self.b);
    if r["type"]=="client.state"{state=Some(r["data"].clone())}
    if r["type"]=="computer.command.results"{return(r["data"]["results"][0].clone(),state)}
   }
 }
}
#[test]fn actual_failure_evidence_ack_false_same_clock_and_positive_state_before_ack(){
 let mut f=Fixture::new(true);let (r,state)=f.run("click 100 100 left");assert_eq!(r["ok"],false);
 assert_eq!(r["observed"]["kouwen_c3_pointer_failure"],json!({"v":1,"kind":"click","motion_count":1,
    "button_down_count":0,"button_pairs":0,"wheel_pairs":0,"rollback_released":false,"release_known":true,"settled":true}));
 assert!(r["observed"].get("kouwen_c3_pointer").is_none());
 assert_eq!(r["kouwen_command_clock"]["clock_ref"],clock());
 assert_eq!(r["kouwen_command_clock"]["mono_ns"],f.stamp.get());
 assert_eq!(state.unwrap()["held"],json!([]));
 assert_eq!(f.h.posted.borrow().len(),1);assert!(f.h.held.borrow().is_empty());
 // Next command rejected before actual post cannot inherit the proof.
 let (r,_)=f.run("press ctrl+l");assert_eq!(r["ok"],false);assert!(r["observed"].is_null());
 assert_eq!(f.h.posted.borrow().len(),1)
}
#[test]fn generic_or_mismatched_or_release_unknown_ack_false_never_proved_settled(){
 for mode in [2,3,4]{
    let mut f=Fixture::new(true);f.mode.set(mode);
    let(r,state)=f.run("click 100 100 left");assert_eq!(r["ok"],false);
    assert!(r["observed"].is_null(),"{mode}: {r:?}");
    if mode==4{assert!(state.is_none());assert!(f.c.release_is_unknown());}
 }
 let mut f=Fixture::new(false);let(r,_)=f.run("click 100 100 left");
 assert_eq!(r["ok"],false);assert!(r["observed"].is_null())
}
#[test]fn only_exact_internally_consistent_failure_counts_match_intended_line(){
 use freefall_client_core::lines::parse;
 let mut f=Failure{v:1,kind:Kind::Click,motion_count:1,button_down_count:1,button_pairs:0,wheel_pairs:0,
    rollback_released:true,release_known:true,settled:true};
 assert!(f.matches_line(&parse("click 100 100 left").unwrap()));
 assert!(!f.matches_line(&parse("drag 100 100 200 200").unwrap()));
 f.rollback_released=false;assert!(!f.matches_line(&parse("click 100 100 left").unwrap()));
 f.button_pairs=1;f.motion_count=0;assert!(!f.matches_line(&parse("click 100 100 left").unwrap()));
 f.motion_count=1;f.release_known=false;assert!(!f.matches_line(&parse("click 100 100 left").unwrap()));
}
