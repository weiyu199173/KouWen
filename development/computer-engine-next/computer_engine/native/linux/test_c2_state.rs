//! Authenticated original native queue held/pointer publication, synthetic
//! capture/input seams only. No actual user input, display or D-Bus.
use std::{cell::Cell,rc::Rc,thread,time::Duration};
use freefall_client_core::{Client,ClientConfig,backend::{Capture,Frame,Input,NativeCommandClock},
 fakes::{self,FakeHandles},owner::{self,Role},privacy::{CapturePlan,TargetBinding,WindowInfo},
 plan::PlannedEvent,protocol::{DisplayInfo,Mode,Point},transport::{mem_pair,Incoming,Transport,MemTransport}};
use serde_json::{json,Value};
const T:Duration=Duration::from_secs(2);
const TOKEN:&str="synthetic-actual-c2-state-owner-token-long";
fn clock()->String{format!("linux-monotonic:{}","a".repeat(64))}
fn sig()->String{"c".repeat(64)}
struct Screen{inner:Box<dyn Capture>,clock:Rc<Cell<u64>>}
impl Capture for Screen{
 fn displays(&self)->Vec<DisplayInfo>{self.inner.displays()}
 fn display_bounds(&self,id:u32)->Option<[f64;4]>{self.inner.display_bounds(id)}
 fn windows(&self)->Vec<WindowInfo>{self.inner.windows()}
 fn owner_geometry_supported(&self)->bool{true}
 fn owner_selected_display_witness(&self,id:u32)->Option<String>{(id==1).then(sig)}
 fn owner_command_clock(&self)->Option<NativeCommandClock>{Some(NativeCommandClock{clock_ref:clock(),mono_ns:self.clock.get()})}
 fn grab(&mut self,id:u32,p:&CapturePlan)->Result<Frame,String>{self.inner.grab(id,p)}
}
struct Actual{inner:Box<dyn Input>,pointer:Rc<Cell<Option<Point>>>,unknown:Rc<Cell<bool>>,checked:bool,
 stamp:Rc<Cell<u64>>,probes:Rc<Cell<u32>>}
impl Input for Actual{
 fn name(&self)->&'static str{"synthetic-state"}
 fn post(&mut self,e:&[PlannedEvent],m:Mode,t:Option<TargetBinding>)->Result<&'static str,String>{
    let r=self.inner.post(e,m,t);
    self.stamp.set(self.stamp.get()+100);
    self.checked=r.is_ok()&&e.iter().any(|v|matches!(v,PlannedEvent::Scroll{..}));
    r
 }
 fn held(&self)->Vec<String>{self.inner.held()}
 fn release_is_unknown(&self)->bool{self.unknown.get()}
 fn owner_c3_pointer_supported(&self)->bool{true}
 fn release_receipt_supported(&self)->bool{true}
 fn owner_c2_pointer(&self,_:[f64;4])->Option<Point>{
    // Actual backend fixture value: not a hardcoded state emitted by Client.
    self.probes.set(self.probes.get()+1);self.pointer.get()
 }
 fn take_owner_c2_scroll_checked(&mut self)->bool{std::mem::take(&mut self.checked)}
 fn release_all(&mut self)->Result<Vec<String>,String>{self.inner.release_all()}
 fn let_go(&mut self)->Result<Vec<String>,String>{self.inner.let_go()}
}
fn recv(t:&mut MemTransport)->Value{loop{match t.recv(T).unwrap().unwrap(){
 Incoming::Text(x)=>return serde_json::from_str(&x).unwrap(),Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed")}}}
fn send(t:&mut MemTransport,kind:&str,data:Value){
 t.send_text(json!({"type":kind,"id":"evt","session":"state-fixture","ts":1.0,"data":data}).to_string()).unwrap()
}
struct Fixture{c:Client<MemTransport>,b:MemTransport,h:FakeHandles,pointer:Rc<Cell<Option<Point>>>,unknown:Rc<Cell<bool>>,probes:Rc<Cell<u32>>,stamp:Rc<Cell<u64>>}
impl Fixture{
 fn new(c2:bool)->Self{Self::profile(c2,false)}
 fn profile(c2:bool,c3:bool)->Self{
   let(a,mut b)=mem_pair();let(mut backs,h)=fakes::backends(None);let stamp=Rc::new(Cell::new(1000));let pointer=Rc::new(Cell::new(Some(Point{x:10.,y:20.})));
   let unknown=Rc::new(Cell::new(false));let probes=Rc::new(Cell::new(0));
   backs.capture=Box::new(Screen{inner:backs.capture,clock:stamp.clone()});backs.input=Box::new(Actual{inner:backs.input,
      pointer:pointer.clone(),unknown:unknown.clone(),checked:false,stamp:stamp.clone(),probes:probes.clone()});
   let mut cfg=ClientConfig::new("freefall-linux/fixture");cfg.platform=Some("linux".into());cfg.mode=Mode::Drive;cfg.drive_consent=true;cfg.owner_token=Some(TOKEN.into());cfg.c2_focus=c2;cfg.c3_goal=c3;cfg.c3_key_nav=c3;
   let mut c=Client::new(cfg,a,backs);
   let t=thread::spawn(move||{let m=recv(&mut b);let nonce=m["data"]["owner_nonce"].as_str().unwrap();
      send(&mut b,"session.created",json!({"session":"state-fixture","brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,nonce)}));b});
   c.start(T).unwrap();let b=t.join().unwrap();
   Self{c,b,h,pointer,unknown,probes,stamp}
 }
 fn state(&mut self)->Value{let m=recv(&mut self.b);assert_eq!(m["type"],"client.state");m["data"].clone()}
 fn empty(&mut self){assert!(self.b.recv(Duration::from_millis(10)).unwrap().is_none())}
 fn capture(&mut self){assert!(self.c.capture_once().unwrap());loop{if recv(&mut self.b)["type"]=="media.frame.meta"{break}}}
 fn scroll(&mut self){send(&mut self.b,"computer.commands",json!({"cmds":[{"cmd_id":"wheel","line":"scroll 100 150 0 120","seq":1,"frame_seq":1,"mode":"drive"}]}));self.c.pump(T).unwrap();}
}
#[test]fn original_initial_positive_actual_state_and_idle_rate_limit(){
 let mut f=Fixture::new(true);
 // Existing Client.start only authenticates; no state before actual reviewed Gate.
 f.empty();assert!(f.c.report_owner_c2_state(true).unwrap());let s=f.state();
 assert_eq!(s["held"],json!([]));assert_eq!(s["pointer"],json!({"x":10.0,"y":20.0}));
 assert!(s["frontmost_app"].is_null());assert!(s.get("ax_focus").is_none());
 assert!(!f.c.report_owner_c2_state(false).unwrap());assert_eq!(f.probes.get(),1);f.empty();
 // Positive held values come from actual native event tracker; no forced [].
 f.h.held.borrow_mut().apply(&PlannedEvent::KeyDown{key:"shift".into()});
 f.pointer.set(Some(Point{x:215.,y:30.}));
 assert!(f.c.report_owner_c2_state(true).unwrap());let s=f.state();
 assert_eq!(s["held"],json!(["shift"]));assert_eq!(s["pointer"],json!({"x":215.0,"y":30.0}));
}
#[test]fn real_original_post_state_precedes_correlated_native_ack(){
 let mut f=Fixture::new(true);f.capture();f.empty();
 f.pointer.set(Some(Point{x:100.,y:150.}));
 f.scroll();let s=f.state();assert_eq!(s["held"],json!([]));assert_eq!(s["pointer"],json!({"x":100.0,"y":150.0}));
 assert_eq!(f.stamp.get(),1100);
 let m=recv(&mut f.b);assert_eq!(m["type"],"computer.command.results");let r=&m["data"]["results"][0];
 assert_eq!(r["cmd_id"],"wheel");assert_eq!(r["ok"],true);
 assert_eq!(r["kouwen_command_clock"],json!({"clock_ref":clock(),"mono_ns":1100}));
 assert_eq!(r["observed"]["kouwen_c2_scroll"],json!({"motion_checked":true,"pointer_reached":true,"target_child_present":true,"wheel_pair_checked":true}));
 assert_eq!(f.h.posted.borrow().len(),2);
}
#[test]fn unknown_outside_or_stopped_does_not_fabricate_state(){
 let mut f=Fixture::new(true);
 f.pointer.set(None);assert!(!f.c.report_owner_c2_state(true).unwrap());f.empty();
 f.pointer.set(Some(Point{x:1280.,y:10.}));assert!(!f.c.report_owner_c2_state(true).unwrap());f.empty();
 f.pointer.set(Some(Point{x:100.,y:10.}));f.unknown.set(true);assert!(!f.c.report_owner_c2_state(true).unwrap());f.empty();
 f.unknown.set(false);assert!(f.c.report_owner_c2_state(true).unwrap());let _=f.state();
 f.c.stop_owner().unwrap();assert!(!f.c.report_owner_c2_state(true).unwrap());
}
#[test]fn legacy_original_state_and_ack_wire_unchanged(){
 let mut f=Fixture::new(false);
 assert!(!f.c.report_owner_c2_state(true).unwrap());assert_eq!(f.probes.get(),0);
 f.capture();f.scroll();let m=recv(&mut f.b);assert_eq!(m["type"],"computer.command.results");
 let r=&m["data"]["results"][0];assert_eq!(r["ok"],true);assert!(r["observed"].get("kouwen_c2_scroll").is_none());assert_eq!(f.probes.get(),0);
}

#[test]fn c3_scope_keyboard_startup_and_idle_actual_held_state_without_c2_focus(){
 let mut f=Fixture::profile(false,true);
 f.empty();assert!(f.c.report_owner_c2_state(true).unwrap());let s=f.state();
 assert_eq!(s["held"],json!([]));assert_eq!(s["pointer"],json!({"x":10.0,"y":20.0}));
 assert!(!f.c.report_owner_c2_state(false).unwrap());f.empty();
 // Genuine backend tracker values and repeated idle state, not invented [].
 f.h.held.borrow_mut().apply(&PlannedEvent::KeyDown{key:"shift".into()});
 f.pointer.set(Some(Point{x:200.,y:40.}));
 std::thread::sleep(Duration::from_millis(510));
 assert!(f.c.report_owner_c2_state(false).unwrap());let s=f.state();
 assert_eq!(s["held"],json!(["shift"]));assert_eq!(s["pointer"],json!({"x":200.0,"y":40.0}));
 // Unconfirmed physical release and unavailable pointer still veto state.
 f.unknown.set(true);assert!(!f.c.report_owner_c2_state(true).unwrap());f.empty();
 f.unknown.set(false);f.pointer.set(None);assert!(!f.c.report_owner_c2_state(true).unwrap());f.empty();
}
