use std::{cell::Cell,rc::Rc,thread,time::Duration};
use freefall_client_core::{Client,ClientConfig,backend::Input,fakes::{self,FakeHandles},owner::{self,Role},
    plan::PlannedEvent,privacy::{CaptureScope,TargetBinding},protocol::Mode,
    handoff_wire::{HandoffEnvelope,KIND},transport::{mem_pair,Incoming,Transport,MemTransport}};
use serde_json::{json,Value};
const T:Duration=Duration::from_secs(2);
const TOKEN:&str="fixture-owner-handoff-wire-token012345";
struct InputFixture{inner:Box<dyn Input>,fail:Rc<Cell<bool>>}
impl Input for InputFixture{
 fn name(&self)->&'static str{"fixture"}
 fn post(&mut self,e:&[PlannedEvent],m:Mode,t:Option<TargetBinding>)->Result<&'static str,String>{self.inner.post(e,m,t)}
 fn held(&self)->Vec<String>{self.inner.held()}
 fn release_receipt_supported(&self)->bool{true}
 fn release_all(&mut self)->Result<Vec<String>,String>{self.inner.release_all()}
 fn let_go(&mut self)->Result<Vec<String>,String>{let r=self.inner.let_go();if self.fail.replace(false){Err("fixture OS release error".into())}else{r}}
}
fn recv(t:&mut MemTransport)->Value{loop{match t.recv(T).unwrap().unwrap(){
    Incoming::Text(x)=>return serde_json::from_str(&x).unwrap(),Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed"),
}}}
fn reply(t:&mut MemTransport,session:&str,kind:&str,data:Value){
 t.send_text(json!({"type":kind,"id":"evt_owner","session":session,"ts":1.0,"data":data}).to_string()).unwrap()
}
fn drain(t:&mut MemTransport){while t.recv(Duration::from_millis(5)).unwrap().is_some(){}}
fn fixture()->(Client<MemTransport>,MemTransport,FakeHandles,Rc<Cell<bool>>){
 let(a,mut b)=mem_pair();let(mut backends,h)=fakes::backends(None);
 let fail=Rc::new(Cell::new(false));backends.input=Box::new(InputFixture{inner:backends.input,fail:fail.clone()});
 let mut cfg=ClientConfig::new("freefall-linux/fixture");cfg.platform=Some("linux".into());
 cfg.mode=Mode::Drive;cfg.drive_consent=true;cfg.owner_token=Some(TOKEN.into());let mut c=Client::new(cfg,a,backends);
 let t=thread::spawn(move||{
  let m=recv(&mut b);assert_eq!(m["type"],"session.create");
  assert!(m["data"]["capabilities"].as_array().unwrap().iter().any(|v|v==KIND));
  let n=m["data"]["owner_nonce"].as_str().unwrap();
  reply(&mut b,"s1","session.created",json!({"session":"s1","brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,n)}));b
 });
 c.start(T).unwrap();let mut b=t.join().unwrap();
 assert!(c.capture_once().unwrap());drain(&mut b);(c,b,h,fail)
}
fn task(c:&mut Client<MemTransport>,b:&mut MemTransport,id:u64,state:&str){
 reply(b,"s1","task.updated",json!({"task_id":id,"title":"fixture","state":state}));c.pump(T).unwrap();
}
fn binding(id:u64)->Value{json!({"owner_generation":4,"native_task_id":id,"old_revision":1,"authority_epoch":7,
 "handoff_seq":1,"handoff_id":"a".repeat(64),"task_ref_hash":"b".repeat(64),"old_request_hash":"c".repeat(64),"scope_hash":"d".repeat(64)})}
fn release(b:&Value)->Value{json!({"op":"release","v":1,"binding":b})}
fn resume(b:&Value,seq:u32)->Value{json!({"op":"resume","v":1,"binding":b,"next_revision":2,"authority_epoch":7,
 "request_hash":"e".repeat(64),"scope_hash":"d".repeat(64),"frame_seq":seq,"frame_hash":"f".repeat(64)})}
fn send(c:&mut Client<MemTransport>,b:&mut MemTransport,d:Value){reply(b,"s1",KIND,d);assert!(c.pump(T).unwrap().is_none());}
fn held(c:&mut Client<MemTransport>,b:&mut MemTransport){
 reply(b,"s1","computer.commands",json!({"cmds":[{"cmd_id":"hold","line":"hold shift","mode":"drive","frame_seq":1}]}));
 c.pump(T).unwrap();assert_eq!(recv(b)["data"]["results"][0]["ok"],true);
}
fn actual_release(c:&mut Client<MemTransport>,b:&mut MemTransport,key:&Value)->Value{
 send(c,b,release(key));let n=recv(b);assert_eq!(n["type"],"computer.input.nack");
 assert_eq!(n["data"]["kouwen_handoff"],*key);assert_eq!(n["data"]["scope"],"user-input");
 let r=recv(b);assert_eq!(r["type"],KIND);assert_eq!(r["data"]["op"],"release_receipt");assert_eq!(r["data"]["binding"],*key);
 r["data"]["receipt"].clone()
}
#[test]
fn same_auth_wire_old_task_release_retained_frame_resume_and_no_replay(){
 let(mut c,mut b,h,_)=fixture();task(&mut c,&mut b,9,"active");held(&mut c,&mut b);task(&mut c,&mut b,9,"stopped");
 send(&mut c,&mut b,release(&binding(8)));assert_eq!(recv(&mut b)["data"]["op"],"rejected");assert_eq!(h.held.borrow().names(),["shift"]);
 let key=binding(9);let r=actual_release(&mut c,&mut b,&key);
 assert_eq!(r["status"],"released");assert_eq!(r["session"],"s1");assert_eq!(r["released"],json!(["shift"]));assert_eq!(r["frame_floor"],1);assert!(h.held.borrow().is_empty());
 send(&mut c,&mut b,resume(&key,1));assert_eq!(recv(&mut b)["data"]["op"],"rejected");
 assert!(c.capture_once().unwrap());drain(&mut b);
 let n=resume(&key,2);let grabs=*h.grabs.borrow();send(&mut c,&mut b,n.clone());
 let r=recv(&mut b);assert_eq!(r["data"]["op"],"resume_receipt");assert_eq!(r["data"]["binding"],key);assert_eq!(r["data"]["frame_seq"],2);assert_eq!(r["data"]["request_hash"],n["request_hash"]);assert_eq!(*h.grabs.borrow(),grabs);
 send(&mut c,&mut b,n);assert_eq!(recv(&mut b)["data"]["op"],"rejected");
 send(&mut c,&mut b,release(&key));assert_eq!(recv(&mut b)["data"]["op"],"rejected");
}
#[test]
fn actual_os_release_error_unknown_sticky_and_wrong_scope_never_resume(){
 let(mut c,mut b,h,fail)=fixture();task(&mut c,&mut b,9,"active");held(&mut c,&mut b);task(&mut c,&mut b,9,"stopped");
 fail.set(true);let key=binding(9);let r=actual_release(&mut c,&mut b,&key);
 assert_eq!(r["status"],"unknown");assert!(c.release_is_unknown());assert!(h.held.borrow().is_empty());
 assert!(c.capture_once().unwrap());drain(&mut b);send(&mut c,&mut b,resume(&key,2));assert_eq!(recv(&mut b)["data"]["op"],"rejected");
}
#[test]
fn real_stop_while_handoff_paused_is_not_tagged_and_vetoes_resume(){
 let(mut c,mut b,_,_)=fixture();task(&mut c,&mut b,9,"active");task(&mut c,&mut b,9,"stopped");
 let key=binding(9);actual_release(&mut c,&mut b,&key);
 c.interrupt_owner_actions().unwrap();let nack=recv(&mut b);assert_eq!(nack["type"],"computer.input.nack");assert!(nack["data"].get("kouwen_handoff").is_none());
 assert!(c.capture_once().unwrap());drain(&mut b);send(&mut c,&mut b,resume(&key,2));assert_eq!(recv(&mut b)["data"]["op"],"rejected");
}
#[test]
fn scope_change_and_other_active_task_block_same_nonce_resume(){
 let(mut c,mut b,_,_)=fixture();task(&mut c,&mut b,9,"active");task(&mut c,&mut b,9,"stopped");
 let key=binding(9);actual_release(&mut c,&mut b,&key);assert!(c.capture_once().unwrap());drain(&mut b);
 c.cfg.scope=CaptureScope::FullScreen{display:2};
 send(&mut c,&mut b,resume(&key,2));assert_eq!(recv(&mut b)["data"]["op"],"rejected");
 c.cfg.scope=CaptureScope::FullScreen{display:1};task(&mut c,&mut b,10,"active");
 send(&mut c,&mut b,resume(&key,2));assert_eq!(recv(&mut b)["data"]["op"],"rejected");
}
#[test]
fn wrong_envelope_session_and_duplicate_fields_do_not_release(){
 let(mut c,mut b,h,_)=fixture();task(&mut c,&mut b,9,"active");held(&mut c,&mut b);
 let raw=json!({"type":KIND,"id":"evt_owner","session":"s1","ts":1.0,"data":release(&binding(9))}).to_string();
 let dup=raw.replacen("\"v\":1","\"v\":1,\"v\":1",1);
 assert!(HandoffEnvelope::parse(&dup).is_err());assert!(HandoffEnvelope::parse(&raw).is_ok());
 reply(&mut b,"other-session",KIND,release(&binding(9)));assert!(c.pump(T).is_err());assert_eq!(h.held.borrow().names(),["shift"]);
}
