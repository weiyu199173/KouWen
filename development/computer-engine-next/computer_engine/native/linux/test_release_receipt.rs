use std::{cell::Cell,rc::Rc,thread,time::Duration};
use freefall_client_core::{Client,ClientConfig,backend::Input,fakes::{self,FakeHandles},owner::{self,Role},
    plan::PlannedEvent,privacy::TargetBinding,protocol::Mode,
    session::NativeReleaseStatus,transport::{mem_pair,Incoming,Transport,MemTransport}};
use serde_json::{json,Value};
const T:Duration=Duration::from_secs(2);
const TOKEN:&str="fixture-release-token-0123456789abcdef";
const ID:&str="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
const OTHER:&str="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";

struct ReleaseInput{
    inner:Box<dyn Input>, fail:Rc<Cell<bool>>, uncertain:Rc<Cell<bool>>, supported:bool,
}
impl ReleaseInput{
    fn finish(&self,result:Result<Vec<String>,String>)->Result<Vec<String>,String>{
        if self.fail.replace(false) {
            // Native Held may already have become empty even when the backend
            // returns an error. This fixture uses no real hardware.
            Err("fixture OS refused release; bookkeeping already empty".into())
        } else {result}
    }
}
impl Input for ReleaseInput{
    fn name(&self)->&'static str{"fixture-release"}
    fn post(&mut self,events:&[PlannedEvent],mode:Mode,target:Option<TargetBinding>)->Result<&'static str,String>{
        self.inner.post(events,mode,target)
    }
    fn held(&self)->Vec<String>{self.inner.held()}
    fn release_receipt_supported(&self)->bool{self.supported}
    fn release_is_unknown(&self)->bool{self.uncertain.get()}
    fn release_all(&mut self)->Result<Vec<String>,String>{let r=self.inner.release_all();self.finish(r)}
    fn let_go(&mut self)->Result<Vec<String>,String>{let r=self.inner.let_go();self.finish(r)}
}
fn recv(t:&mut MemTransport)->Value{loop{match t.recv(T).unwrap().unwrap(){
    Incoming::Text(x)=>return serde_json::from_str(&x).unwrap(),Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed"),
}}}
fn reply(t:&mut MemTransport,kind:&str,data:Value){
    t.send_text(json!({"type":kind,"id":"evt_b","session":"s_release","ts":1.0,"data":data}).to_string()).unwrap();
}
fn drain(t:&mut MemTransport){while t.recv(Duration::from_millis(5)).unwrap().is_some(){}}
fn fixture(supported:bool)->(Client<MemTransport>,MemTransport,FakeHandles,Rc<Cell<bool>>,Rc<Cell<bool>>){
    let(a,mut b)=mem_pair();
    let(mut backends,h)=fakes::backends(None);
    let fail=Rc::new(Cell::new(false));
    let uncertain=Rc::new(Cell::new(false));
    backends.input=Box::new(ReleaseInput{inner:backends.input,fail:fail.clone(),uncertain:uncertain.clone(),supported});
    let mut cfg=ClientConfig::new("freefall-test/kouwen");
    cfg.mode=Mode::Drive;cfg.drive_consent=true;cfg.owner_token=Some(TOKEN.into());
    let mut c=Client::new(cfg,a,backends);
    let brain=thread::spawn(move||{
        let create=recv(&mut b);assert_eq!(create["type"],"session.create");
        let n=create["data"]["owner_nonce"].as_str().unwrap();
        assert_eq!(create["data"]["owner_proof"],json!(owner::proof(TOKEN,Role::App,n)));
        reply(&mut b,"session.created",json!({"session":"s_release","brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,n)}));
        b
    });
    c.start(T).unwrap();let mut b=brain.join().unwrap();
    assert!(c.capture_once().unwrap());drain(&mut b);
    (c,b,h,fail,uncertain)
}
fn command(id:&str,line:&str,frame:u32)->Value{json!({"cmd_id":id,"line":line,"frame_seq":frame,"mode":"drive"})}
fn run(c:&mut Client<MemTransport>,b:&mut MemTransport,cmds:Value)->Value{
    reply(b,"computer.commands",json!({"cmds":cmds}));
    c.pump(T).unwrap();let v=recv(b);assert_eq!(v["type"],"computer.command.results");v["data"]["results"].clone()
}
#[test]
fn checked_release_preserves_nack_and_uses_same_post_release_frame(){
    let(mut c,mut b,h,_,_)=fixture(true);
    let r=run(&mut c,&mut b,json!([command("held","hold shift",1),command("wait","wait 6000",1),command("old","press a",1)]));
    assert_eq!(r.as_array().unwrap().len(),1);assert_eq!(r[0]["ok"],true);
    let rec=c.interrupt_owner_actions_checked(1,ID).unwrap();
    assert_eq!(rec.session,"s_release");assert_eq!(rec.handoff_seq,1);assert_eq!(rec.handoff_id,ID);
    assert_eq!(rec.status,NativeReleaseStatus::Released);assert_eq!(rec.frame_floor,1);
    assert_eq!(rec.cancelled_cmd_ids,["wait","old"]);assert_eq!(rec.released,["shift"]);
    assert_eq!(recv(&mut b)["data"],json!({"scope":"user-input","cmd_ids":["wait","old"],"released":["shift"]}));
    let rejected=recv(&mut b);assert_eq!(rejected["type"],"computer.command.results");assert_eq!(rejected["data"]["results"][0]["ok"],false);
    assert!(h.held.borrow().is_empty());assert!(!c.stopped());
    let posts=h.posted.borrow().len();assert_eq!(posts,2);
    assert!(c.interrupt_owner_actions_checked(1,ID).is_err());
    assert!(c.resume_owner_actions_checked(1,ID,1).is_err());
    let r=run(&mut c,&mut b,json!([command("late","press b",1),command("late_wait","wait 6000",1)]));
    assert_eq!(r[0]["error"],"input_handoff_pending");assert_eq!(r[1]["error"],"input_handoff_pending");assert_eq!(h.posted.borrow().len(),posts);
    assert!(c.capture_once().unwrap());let mut after=None;
    loop {let m=recv(&mut b);if m["type"]=="computer.frame.meta"||m["data"]["captured"].is_number(){after=Some(m["data"].clone());break;}}
    let m=after.unwrap();let frame=m["seq"].as_u64().unwrap() as u32;
    assert_eq!(frame,2);assert!(m["captured"].as_f64().unwrap()>=rec.at);
    drain(&mut b);
    assert!(c.resume_owner_actions_checked(1,OTHER,frame).is_err());
    // No second capture on handoff: the independently verified retained frame
    // can go straight into the existing owner lane.
    let grabs=*h.grabs.borrow();
    c.resume_owner_actions_checked(1,ID,frame).unwrap();assert_eq!(*h.grabs.borrow(),grabs);
    assert!(c.resume_owner_actions_checked(1,ID,frame).is_err());
    assert!(c.interrupt_owner_actions_checked(1,ID).is_err());
    let r=run(&mut c,&mut b,json!([command("new","press b",frame)]));assert_eq!(r[0]["ok"],true);
    assert_eq!(h.posted.borrow().len(),posts+2);assert!(!c.stopped());
}
#[test]
fn os_release_error_is_unknown_even_after_empty_success_and_stop(){
    let(mut c,mut b,h,fail,_)=fixture(true);
    assert_eq!(run(&mut c,&mut b,json!([command("old","hold shift",1)]))[0]["ok"],true);
    fail.set(true);
    let rec=c.interrupt_owner_actions_checked(1,ID).unwrap();
    assert_eq!(rec.status,NativeReleaseStatus::Unknown);assert!(rec.released.is_empty());assert!(h.held.borrow().is_empty());
    // Legacy NACK is preserved, but cannot certify the release.
    assert_eq!(recv(&mut b)["data"],json!({"scope":"user-input","cmd_ids":[],"released":[]}));
    assert!(c.release_is_unknown());
    assert!(c.release_input().is_empty());assert!(c.release_is_unknown());
    assert!(c.capture_once().unwrap());drain(&mut b);
    assert!(c.resume_owner_actions_checked(1,ID,2).is_err());
    let posted=h.posted.borrow().len();let r=run(&mut c,&mut b,json!([command("blocked","press a",2)]));
    assert_eq!(r[0]["error"],"input_release_unknown");assert_eq!(h.posted.borrow().len(),posted);
    c.stop_owner().unwrap();assert!(c.stopped());assert_eq!(recv(&mut b)["data"]["scope"],"escape");
}
#[test]
fn legacy_release_all_failure_is_not_an_ok_command(){
    let(mut c,mut b,h,fail,_)=fixture(true);
    assert_eq!(run(&mut c,&mut b,json!([command("held","hold shift",1)]))[0]["ok"],true);
    fail.set(true);
    let r=run(&mut c,&mut b,json!([command("release","release all",1),command("other","press b",1)]));
    assert_eq!(r[0]["ok"],false);assert_eq!(r[0]["error"],"input_release_unknown");
    assert_eq!(r[1]["error"],"input_release_unknown");assert!(h.held.borrow().is_empty());
    assert!(c.release_is_unknown());
    let rec=c.interrupt_owner_actions_checked(1,ID).unwrap();assert_eq!(rec.status,NativeReleaseStatus::Unknown);
}
#[test]
fn backend_hidden_partial_failure_vetoes_even_successful_empty_release(){
    let(mut c,mut b,h,_,uncertain)=fixture(true);
    uncertain.set(true);
    let rec=c.interrupt_owner_actions_checked(1,ID).unwrap();
    assert_eq!(rec.status,NativeReleaseStatus::Unknown);assert!(c.release_is_unknown());assert!(h.held.borrow().is_empty());
    assert_eq!(recv(&mut b)["type"],"computer.input.nack");
    assert_eq!(run(&mut c,&mut b,json!([command("blocked","press b",1)]))[0]["error"],"input_release_unknown");
    assert!(h.posted.borrow().is_empty());
}
#[test]
fn unsupported_backend_cannot_certify_or_resume(){
    let(mut c,mut b,h,_,_)=fixture(false);
    let rec=c.interrupt_owner_actions_checked(1,ID).unwrap();assert_eq!(rec.status,NativeReleaseStatus::Unknown);
    assert_eq!(recv(&mut b)["type"],"computer.input.nack");assert!(c.capture_once().unwrap());drain(&mut b);
    assert!(c.resume_owner_actions_checked(1,ID,2).is_err());
    assert_eq!(run(&mut c,&mut b,json!([command("blocked","press a",2)]))[0]["error"],"input_handoff_pending");
    assert!(h.posted.borrow().is_empty());
}
#[test]
fn disconnected_receipt_does_not_reopen_the_lane(){
    let(mut c,b,_,_,_)=fixture(true);drop(b);
    assert!(c.interrupt_owner_actions_checked(1,ID).is_err());
    assert!(c.resume_owner_actions_checked(1,ID,1).is_err());
    assert!(c.interrupt_owner_actions_checked(2,OTHER).is_err());
}


#[test]
fn explicit_final_native_owner_stop_proves_actual_release_not_merely_eof_or_empty_held(){
    let(mut c,mut b,h,fail,_)=fixture(true);
    assert_eq!(run(&mut c,&mut b,json!([command("old","hold shift",1)]))[0]["ok"],true);
    assert!(!c.native_final_release_known());
    c.stop_owner().unwrap();assert!(c.stopped());assert!(h.held.borrow().is_empty());
    assert!(c.native_final_release_known());drain(&mut b);

    let(mut c,mut b,h,fail,_)=fixture(true);
    assert_eq!(run(&mut c,&mut b,json!([command("old","hold shift",1)]))[0]["ok"],true);
    fail.set(true);
    // Legacy Stop may return OK for its NACK even though the backend
    // failed release; the actual direct checked final discriminator cannot.
    c.stop_owner().unwrap();assert!(c.stopped());assert!(h.held.borrow().is_empty());
    assert!(!c.native_final_release_known());drain(&mut b);

    let(mut c,mut b,_,_,_)=fixture(false);
    c.stop_owner().unwrap();assert!(c.stopped());assert!(!c.native_final_release_known());drain(&mut b);
}
