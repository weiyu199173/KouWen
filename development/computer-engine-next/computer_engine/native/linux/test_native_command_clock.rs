use std::{cell::Cell,rc::Rc,thread,time::Duration};
use freefall_client_core::{Client,ClientConfig,backend::{Capture,Frame,Input,NativeCommandClock},fakes::{self,FakeHandles},
 owner::{self,Role},privacy::{CapturePlan,TargetBinding,WindowInfo},plan::PlannedEvent,protocol::{DisplayInfo,Mode},
 transport::{mem_pair,Incoming,Transport,MemTransport}};
use serde_json::{json,Value};
const T:Duration=Duration::from_secs(2);
const TOKEN:&str="synthetic-ack-clock-owner-token-0001";
fn clock()->String{format!("linux-monotonic:{}","a".repeat(64))}
struct ClockCapture{inner:Box<dyn Capture>,stamp:Rc<Cell<Option<u64>>>}
impl Capture for ClockCapture{
 fn displays(&self)->Vec<DisplayInfo>{self.inner.displays()}
 fn display_bounds(&self,id:u32)->Option<[f64;4]>{self.inner.display_bounds(id)}
 fn windows(&self)->Vec<WindowInfo>{self.inner.windows()}
 fn owner_geometry_supported(&self)->bool{true}
 fn owner_command_clock(&self)->Option<NativeCommandClock>{
    self.stamp.get().map(|mono_ns|NativeCommandClock{clock_ref:clock(),mono_ns})
 }
 fn grab(&mut self,id:u32,plan:&CapturePlan)->Result<Frame,String>{self.inner.grab(id,plan)}
}
struct AdvancingInput{inner:Box<dyn Input>,stamp:Rc<Cell<Option<u64>>>,lost:Rc<Cell<bool>>}
impl Input for AdvancingInput{
 fn name(&self)->&'static str{"clock-fixture"}
 fn post(&mut self,e:&[PlannedEvent],m:Mode,t:Option<TargetBinding>)->Result<&'static str,String>{
    let result=self.inner.post(e,m,t);
    // Simulated actual native post returns before completion sample; no
    // device. Shared test clock advances only inside actual post callback.
    self.stamp.set(if self.lost.get(){None}else{self.stamp.get().map(|n|n+100)});
    result
 }
 fn held(&self)->Vec<String>{self.inner.held()}
 fn release_all(&mut self)->Result<Vec<String>,String>{self.inner.release_all()}
 fn let_go(&mut self)->Result<Vec<String>,String>{self.inner.let_go()}
}
fn recv(t:&mut MemTransport)->Value{loop{match t.recv(T).unwrap().unwrap(){
 Incoming::Text(x)=>return serde_json::from_str(&x).unwrap(),Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed")}}}
fn reply(t:&mut MemTransport,kind:&str,data:Value){
 t.send_text(json!({"type":kind,"id":"evt_clock","session":"clock-owner","ts":1.0,"data":data}).to_string()).unwrap()
}
fn fixture(initial:Option<u64>)->(Client<MemTransport>,MemTransport,FakeHandles,Rc<Cell<bool>>){
 let(a,mut b)=mem_pair();let(mut backends,h)=fakes::backends(None);
 let stamp=Rc::new(Cell::new(initial));let lost=Rc::new(Cell::new(false));
 backends.capture=Box::new(ClockCapture{inner:backends.capture,stamp:stamp.clone()});
 backends.input=Box::new(AdvancingInput{inner:backends.input,stamp,lost:lost.clone()});
 let mut cfg=ClientConfig::new("freefall-linux/fixture");cfg.platform=Some("linux".into());
 cfg.mode=Mode::Drive;cfg.drive_consent=true;cfg.owner_token=Some(TOKEN.into());let mut c=Client::new(cfg,a,backends);
 let t=thread::spawn(move||{
    let m=recv(&mut b);let caps=m["data"]["capabilities"].as_array().unwrap();
    assert_eq!(caps.iter().any(|v|v=="kouwen.command-clock.v1"),initial.is_some());
    let n=m["data"]["owner_nonce"].as_str().unwrap();
    reply(&mut b,"session.created",json!({"session":"clock-owner","brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,n)}));b
 });
 c.start(T).unwrap();let mut b=t.join().unwrap();
 assert!(c.capture_once().unwrap());while b.recv(Duration::from_millis(5)).unwrap().is_some(){}
 (c,b,h,lost)
}
fn command(c:&mut Client<MemTransport>,b:&mut MemTransport,id:&str)->Value{
 reply(b,"computer.commands",json!({"cmds":[{"cmd_id":id,"line":"click 100 100 left","mode":"drive","frame_seq":1}]}));
 c.pump(T).unwrap();
 loop{let r=recv(b);if r["type"]=="computer.command.results"{return r["data"]["results"][0].clone()}}
}
#[test]
fn exact_actual_command_result_has_clock_after_original_post_not_capture_or_arrival(){
 let(mut c,mut b,h,_)=fixture(Some(1000));
 let r=command(&mut c,&mut b,"exact-id");assert_eq!(r["cmd_id"],"exact-id");assert_eq!(r["ok"],true);
 assert_eq!(r["kouwen_command_clock"],json!({"clock_ref":clock(),"mono_ns":1100}));
 assert!(!h.posted.borrow().is_empty());assert_eq!(*h.grabs.borrow(),1);
}
#[test]
fn clock_loss_after_capability_is_explicit_null_success_not_fake_stamp(){
 let(mut c,mut b,h,lost)=fixture(Some(1000));lost.set(true);
 let r=command(&mut c,&mut b,"missing-clock");assert_eq!(r["ok"],true);
 assert!(r.as_object().unwrap().contains_key("kouwen_command_clock"));assert!(r["kouwen_command_clock"].is_null());
 assert!(!h.posted.borrow().is_empty());
}
#[test]
fn legacy_owner_without_actual_clock_keeps_original_wire(){
 let(mut c,mut b,_,_)=fixture(None);
 let r=command(&mut c,&mut b,"legacy");assert_eq!(r["ok"],true);
 assert!(r.get("kouwen_command_clock").is_none());
}
