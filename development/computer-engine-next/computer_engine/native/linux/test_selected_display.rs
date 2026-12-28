use std::{cell::Cell,rc::Rc,thread,time::Duration};
use freefall_client_core::{Client,ClientConfig,backend::{Capture,Frame},fakes::{self,FakeHandles},
 owner::{self,Role},privacy::{CapturePlan,CaptureScope,WindowInfo},protocol::{DisplayInfo,Mode},
 transport::{mem_pair,Incoming,Transport,MemTransport}};
use serde_json::{json,Value};
const T:Duration=Duration::from_secs(2);
const TOKEN:&str="synthetic-selected-display-owner-token";
struct SelectedCapture{inner:Box<dyn Capture>,current:Rc<Cell<bool>>}
fn display(id:u32,x:f64)->DisplayInfo{DisplayInfo{id,width_pt:1280.,height_pt:800.,scale:1.,origin:[x,0.]}}
impl Capture for SelectedCapture{
 fn displays(&self)->Vec<DisplayInfo>{if self.current.get(){vec![display(1,0.),display(2,1280.)]}else{vec![]}}
 fn display_bounds(&self,id:u32)->Option<[f64;4]>{
    if !self.current.get(){return None}
    match id{1=>Some([0.,0.,1280.,800.]),2=>Some([1280.,0.,1280.,800.]),_=>None}
 }
 fn windows(&self)->Vec<WindowInfo>{self.inner.windows()}
 fn owner_geometry_supported(&self)->bool{true}
 fn grab(&mut self,id:u32,plan:&CapturePlan)->Result<Frame,String>{
    assert_eq!(id,2);assert_eq!(plan.region,[1280.,0.,1280.,800.]);
    self.inner.grab(id,plan)
 }
}
fn recv(t:&mut MemTransport)->Value{loop{match t.recv(T).unwrap().unwrap(){
    Incoming::Text(x)=>return serde_json::from_str(&x).unwrap(),Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed"),
}}}
fn reply(t:&mut MemTransport,kind:&str,data:Value){
 t.send_text(json!({"type":kind,"id":"evt_owner","session":"display-owner","ts":1.0,"data":data}).to_string()).unwrap()
}
fn fixture(display:u32)->(Client<MemTransport>,MemTransport,FakeHandles,Rc<Cell<bool>>){
 let(a,b)=mem_pair();let(mut backends,h)=fakes::backends(None);
 let current=Rc::new(Cell::new(true));backends.capture=Box::new(SelectedCapture{inner:backends.capture,current:current.clone()});
 let mut cfg=ClientConfig::new("freefall-linux/fixture");cfg.platform=Some("linux".into());cfg.mode=Mode::Drive;
 cfg.drive_consent=true;cfg.owner_token=Some(TOKEN.into());cfg.scope=CaptureScope::FullScreen{display};
 (Client::new(cfg,a,backends),b,h,current)
}
fn command(c:&mut Client<MemTransport>,b:&mut MemTransport,line:&str,id:&str)->Value{
 reply(b,"computer.commands",json!({"cmds":[{"cmd_id":id,"line":line,"mode":"drive","frame_seq":1}]}));
 c.pump(T).unwrap();
 loop{let r=recv(b);if r["type"]=="computer.command.results"{return r["data"]["results"][0].clone()}}
}
#[test]
fn selected_original_monitor_is_first_and_no_post_on_topology_loss(){
 let(mut c,mut b,h,current)=fixture(2);
 let thread=thread::spawn(move||{let m=recv(&mut b);assert_eq!(m["type"],"session.create");
   assert_eq!(m["data"]["displays"][0]["id"],2);assert_eq!(m["data"]["displays"][1]["id"],1);
   let n=m["data"]["owner_nonce"].as_str().unwrap();
   reply(&mut b,"session.created",json!({"session":"display-owner","brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,n)}));b
 });
 c.start(T).unwrap();let mut b=thread.join().unwrap();
 assert!(c.capture_once().unwrap());while b.recv(Duration::from_millis(5)).unwrap().is_some(){}
 assert_eq!(*h.grabs.borrow(),1);assert_eq!(h.plans.borrow()[0].region,[1280.,0.,1280.,800.]);
 let r=command(&mut c,&mut b,"hold shift","held");assert_eq!(r["ok"],true);
 let before=h.posted.borrow().len();assert!(!h.held.borrow().is_empty());
 current.set(false);
 let r=command(&mut c,&mut b,"click 100 100 left","wrong-display");
 assert_eq!(r["ok"],false);assert_eq!(r["error"],"selected display changed; no native input posted");
 assert_eq!(h.posted.borrow().len(),before);
 assert_eq!(command(&mut c,&mut b,"release all","cleanup")["ok"],true);
 assert!(h.held.borrow().is_empty());assert!(c.capture_once().is_err());assert_eq!(*h.grabs.borrow(),1);
}
#[test]
fn missing_explicit_display_stops_before_session_create_or_grab(){
 let(mut c,mut b,h,_)=fixture(3);
 assert!(c.start(T).is_err());
 assert!(b.recv(Duration::from_millis(5)).unwrap().is_none());assert_eq!(*h.grabs.borrow(),0);
}
