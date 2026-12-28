//! Actual native Client queue/Frame receipt + simulated capture backend.
//! No physical input or compositor; real Linux owner_pixels tests cover encoder.
use std::{cell::Cell,rc::Rc,thread,time::Duration};
use freefall_client_core::{Client,ClientConfig,backend::{Capture,CaptureGeometry,Frame,CaptureDetailRequest,CaptureDetailImage,NativeCommandClock},
    fakes,owner::{self,Role},privacy::{CapturePlan,WindowInfo},protocol::{DisplayInfo,Mode,DirectRecipient},
    transport::{mem_pair,Incoming,Transport,MemTransport}};
use serde_json::{json,Value};
const T:Duration=Duration::from_secs(2);const TOKEN:&str="synthetic-native-detail-proof-token";
fn clock()->String{format!("linux-monotonic:{}","a".repeat(64))}
fn sig()->String{"b".repeat(64)}
struct Scoped{inner:Box<dyn Capture>,profile:Option<CaptureDetailRequest>,ready:Option<CaptureDetailImage>,
    meta:Option<CaptureGeometry>,arms:Rc<Cell<u32>>,bad_geometry:Rc<Cell<bool>>,n:u64}
impl Capture for Scoped{
 fn displays(&self)->Vec<DisplayInfo>{self.inner.displays()}
 fn display_bounds(&self,id:u32)->Option<[f64;4]>{self.inner.display_bounds(id)}
 fn windows(&self)->Vec<WindowInfo>{self.inner.windows()}
 fn owner_geometry_supported(&self)->bool{true}
 fn owner_raw_detail_supported(&self)->bool{true}
 fn owner_selected_display_witness(&self,id:u32)->Option<String>{(id==1).then(sig)}
 fn owner_command_clock(&self)->Option<NativeCommandClock>{Some(NativeCommandClock{clock_ref:clock(),mono_ns:1000+self.n})}
 fn take_owner_geometry(&mut self)->Option<CaptureGeometry>{self.meta.take()}
 fn arm_detail(&mut self,r:CaptureDetailRequest)->bool{if self.profile.is_some(){return false}self.profile=Some(r);self.arms.set(self.arms.get()+1);true}
 fn take_detail(&mut self)->Option<CaptureDetailImage>{self.ready.take()}
 fn retire_detail(&mut self){self.profile=None;self.ready=None}
 fn grab(&mut self,id:u32,plan:&CapturePlan)->Result<Frame,String>{
    self.n+=1;let f=self.inner.grab(id,plan)?;let source=[f.width*2,f.height*2];
    self.meta=Some(CaptureGeometry{source_size:if self.bad_geometry.get(){[1,1]}else{source},frame_size:[f.width,f.height],region:plan.region,
      source_kind:"x11_sync",clock_ref:Some(clock()),captured_mono_ns:Some(1000+self.n),
      buffer_observed_ns:None,buffer_seq:None,width_cap:1280,portal_diagnostic:None});
    self.ready=self.profile.take().and_then(|r|{
       let raw_rect=r.raw_rect(source)?;let size=[raw_rect[2],raw_rect[3]];
       // Marker-only synthetic bytes: this tests native queue association, not JPEG decode.
       Some(CaptureDetailImage{request:r,source_size:source,raw_rect,size,jpeg:vec![0xff,0xd8,0xff,0xd9]})
    });
    Ok(f)
 }
}
fn receive(t:&mut MemTransport)->Value{loop{match t.recv(T).unwrap().unwrap(){
 Incoming::Text(x)=>return serde_json::from_str(&x).unwrap(),Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed")}}}
fn send(t:&mut MemTransport,kind:&str,data:Value){
 t.send_text(json!({"type":kind,"id":"evt","session":"detail-fixture","ts":1.0,"data":data}).to_string()).unwrap()
}
fn fixture()->(Client<MemTransport>,MemTransport,fakes::FakeHandles,Rc<Cell<u32>>,Rc<Cell<bool>>,Value){
 let(a,mut b)=mem_pair();let(mut backs,h)=fakes::backends(None);let arms=Rc::new(Cell::new(0));let bad=Rc::new(Cell::new(false));
 backs.capture=Box::new(Scoped{inner:backs.capture,profile:None,ready:None,meta:None,arms:arms.clone(),bad_geometry:bad.clone(),n:0});
 let mut cfg=ClientConfig::new("freefall-linux/fixture");cfg.platform=Some("linux".into());cfg.mode=Mode::Drive;
 cfg.drive_consent=true;cfg.owner_token=Some(TOKEN.into());let mut c=Client::new(cfg,a,backs);
 let t=thread::spawn(move||{
   let m=receive(&mut b);assert!(m["data"]["capabilities"].as_array().unwrap().iter().any(|x|x=="kouwen.native-detail.v1"));
   let nonce=m["data"]["owner_nonce"].as_str().unwrap();
   let r=DirectRecipient{provider:"deepseek-direct".into(),provider_name:"deepseek:deepseek-flash".into(),
     endpoint:"https://api.deepseek.com/chat/completions".into(),
     configuration:"0af210d5c57c5ecff42fe5c5cc3bf9eb48040623351d58cda654de17479c44f3".into(),owner_generation:3};
   send(&mut b,"session.created",json!({"session":"detail-fixture","brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,nonce),"kouwen_direct_receiver":r}));b
 });
 c.start(T).unwrap();let mut b=t.join().unwrap();
 assert!(c.capture_once().unwrap());let meta=receive(&mut b);
 send(&mut b,"task.updated",json!({"task_id":4,"state":"active","title":"test"}));c.pump(T).unwrap();
 (c,b,h,arms,bad,meta["data"]["kouwen_geometry"].clone())
}
fn request(g:&Value)->Value{
 json!({"v":1,"owner_generation":3,"native_task_id":4,"execution_revision":5,"from_seq":g["seq"],
    "capture_epoch":g["capture_epoch"],"layout_revision":g["layout_revision"],"target_signature":sig(),
    "clock_ref":clock(),"source_size":g["source_size"],"frame_size":g["frame_size"],"region":g["region"],
    "rect":[100,100,100,80]})
}
fn command(b:&mut MemTransport,r:&Value){
 send(b,"computer.commands",json!({"cmds":[{"cmd_id":"inspect-fixture","line":"inspect 100 100 100 80",
     "mode":"drive","seq":r["from_seq"],"frame_seq":r["from_seq"],"kouwen_detail":r}]}))
}
fn result(b:&mut MemTransport)->Value{loop{let v=receive(b);if v["type"]=="computer.command.results"{return v["data"]["results"][0].clone()}}}
#[test]fn current_native_inspect_waits_only_existing_next_frame_and_carries_exact_same_receipt(){
 let(mut c,mut b,h,arms,_bad,g)=fixture();let r=request(&g);command(&mut b,&r);c.pump(T).unwrap();
 assert_eq!(arms.get(),1);assert_eq!(*h.grabs.borrow(),1);assert!(h.posted.borrow().is_empty());
 assert!(b.recv(Duration::from_millis(5)).unwrap().is_none());
 assert!(c.capture_once().unwrap());let post=receive(&mut b);assert_eq!(post["type"],"media.frame.meta");
 // Same original capture returned the detail on the existing result wire;
 // no extra pump, frame or OS action was needed.
 let x=result(&mut b);assert_eq!(x["ok"],true);
 assert_eq!(x["observed"]["request"],r);
 assert_eq!(x["observed"]["main_seq"],post["data"]["seq"]);assert_eq!(x["observed"]["raw_rect"],json!([200,200,200,160]));
 assert_eq!(x["observed"]["jpeg"],"/9j/2Q==");assert!(x["kouwen_command_clock"].is_null());
 assert!(c.results.last().unwrap().observed.is_none());assert_eq!(*h.grabs.borrow(),2);assert!(h.posted.borrow().is_empty());
}
#[test]fn wrong_native_task_or_source_refuses_without_grab_or_input(){
 let(mut c,mut b,h,arms,_bad,g)=fixture();let mut r=request(&g);r["native_task_id"]=json!(99);
 command(&mut b,&r);c.pump(T).unwrap();assert_eq!(result(&mut b)["ok"],false);
 assert_eq!(arms.get(),0);assert_eq!(*h.grabs.borrow(),1);assert!(h.posted.borrow().is_empty());
}
#[test]fn stop_before_pending_detail_never_emits_roi(){
 let(mut c,mut b,h,arms,_bad,g)=fixture();command(&mut b,&request(&g));c.pump(T).unwrap();
 c.stop_owner().unwrap();assert!(!c.capture_once().unwrap());assert_eq!(arms.get(),1);
 assert_eq!(*h.grabs.borrow(),1);assert!(h.posted.borrow().is_empty());
 while let Some(x)=b.recv(Duration::from_millis(5)).unwrap(){
     if let Incoming::Text(s)=x{assert!(!s.contains("native-detail"));assert!(!s.contains("/9j/2Q=="))}
 }
}

#[test]fn privacy_scope_change_before_same_round_return_refuses_and_does_not_retry(){
 let(mut c,mut b,h,arms,_bad,g)=fixture();command(&mut b,&request(&g));c.pump(T).unwrap();
 assert_eq!(arms.get(),1);c.cfg.hide_password_managers=false;
 assert!(c.capture_once().unwrap());let post=receive(&mut b);assert_eq!(post["type"],"media.frame.meta");
 let x=result(&mut b);assert_eq!(x["ok"],false);assert!(x.get("observed").is_none());
 assert_eq!(*h.grabs.borrow(),2);assert_eq!(arms.get(),1);assert!(h.posted.borrow().is_empty());
}

#[test]fn next_jpeg_without_strict_main_geometry_never_delivers_detail(){
 let(mut c,mut b,h,arms,bad,g)=fixture();command(&mut b,&request(&g));c.pump(T).unwrap();
 assert_eq!(arms.get(),1);bad.set(true);
 assert!(c.capture_once().unwrap());let post=receive(&mut b);
 assert!(post["data"].get("kouwen_geometry").is_none());
 let answer=result(&mut b);assert_eq!(answer["ok"],false);assert!(answer.get("observed").is_none());
 assert_eq!(*h.grabs.borrow(),2);assert!(h.posted.borrow().is_empty());
}
