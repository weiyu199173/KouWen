//! Original native C3 document Client queue and authenticated frame protocol with
//! synthetic OS seams. No actual screen, browser, accessibility or input.
use std::{cell::Cell,rc::Rc,thread,time::Duration};
use freefall_client_core::{Client,ClientConfig,backend::{Capture,CaptureGeometry,Frame,Input,NativeCommandClock,OwnerFocusSample,OwnerC3FieldSample,OwnerC3PointerKind,OwnerC3PointerReceipt},
 fakes::{self,FakeHandles},owner::{self,Role},privacy::{CapturePlan,TargetBinding,WindowInfo},
 plan::PlannedEvent,protocol::{DisplayInfo,Mode,NativeC3DocumentFocus,NativeC2Focus},transport::{mem_pair,Incoming,Transport,MemTransport}};
use serde_json::{json,Value};
const T:Duration=Duration::from_secs(2);
const TOKEN:&str="synthetic-c3-document-owner-secret-at-least-32";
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
struct FocusInput{
 inner:Box<dyn Input>,doc_cap:bool,ordinary:bool,doc:Rc<Cell<bool>>,focus:Rc<Cell<bool>>,
 clock:Rc<Cell<u64>>,arms:Rc<Cell<u32>>,marker_reads:Rc<Cell<u32>>,racing:Rc<Cell<bool>>,
 receipt:Option<OwnerC3PointerReceipt>,
}
impl FocusInput{
 fn sample(&mut self,b:[f64;4],p:[i32;2])->Option<OwnerFocusSample>{
    if !self.focus.get()||b!=[0.,0.,1280.,800.]||p[0]<0||p[1]<0{return None}
    let n=self.clock.get()+1;self.clock.set(n);
    Some(OwnerFocusSample{token:digest(),rect:[p[0]-1,p[1]-1,10,10],navigation:false,observed_mono_ns:n})
 }
}
impl Input for FocusInput{
 fn name(&self)->&'static str{"doc-fixture"}
 fn post(&mut self,e:&[PlannedEvent],m:Mode,t:Option<TargetBinding>)->Result<&'static str,String>{
    self.receipt=None;let r=self.inner.post(e,m,t);
    if r.is_ok()&&matches!(e.first(),Some(PlannedEvent::MouseMove{..})){
        self.receipt=Some(OwnerC3PointerReceipt{v:1,kind:OwnerC3PointerKind::Click,motion_count:1,
            button_pairs:1,wheel_pairs:0,pointer_reached:true,release_known:true});
    }r
 }
 fn held(&self)->Vec<String>{self.inner.held()}
 fn release_receipt_supported(&self)->bool{true}
 fn owner_c3_pointer_supported(&self)->bool{true}
 fn take_owner_c3_pointer_receipt(&mut self)->Option<OwnerC3PointerReceipt>{self.receipt.take()}
 fn release_all(&mut self)->Result<Vec<String>,String>{self.inner.release_all()}
 fn let_go(&mut self)->Result<Vec<String>,String>{self.inner.let_go()}
 fn owner_c2_focus_supported(&self)->bool{self.ordinary}
 fn owner_c3_document_supported(&self)->bool{self.doc_cap}
 fn owner_c2_focus_marker(&self,_:[f64;4],_:[i32;2])->Option<String>{
   self.marker_reads.set(self.marker_reads.get()+1);
   self.focus.get().then(||if self.racing.get()&&self.marker_reads.get()%2==0{"d".repeat(64)}else{digest()})
 }
 fn owner_c2_focus(&mut self,b:[f64;4],p:[i32;2])->Option<OwnerFocusSample>{
    if self.ordinary{self.sample(b,p)}else{None}
 }
 fn owner_c3_field_sample(&mut self,b:[f64;4],p:[i32;2])->OwnerC3FieldSample{
    let s=self.sample(b,p);
    OwnerC3FieldSample{ordinary:if self.ordinary{s.clone()}else{None},document:if self.doc_cap&&self.doc.get(){s}else{None}}
 }
 fn owner_c3_arm_document(&mut self,b:[f64;4],p:[i32;2],r:&NativeC3DocumentFocus)->bool{
    let Some(s)=self.owner_c3_field_sample(b,p).document else{return false};
    if s.token!=r.token||s.rect!=r.rect||s.observed_mono_ns<r.observed_mono_ns{return false}
    self.arms.set(self.arms.get()+1);true
 }
 fn owner_c2_arm_focus(&mut self,b:[f64;4],p:[i32;2],r:&NativeC2Focus)->bool{
    self.owner_c2_focus(b,p).is_some_and(|s|s.token==r.token&&s.rect==r.rect&&s.navigation==r.navigation)
 }
}
fn recv(t:&mut MemTransport)->Value{loop{match t.recv(T).unwrap().unwrap(){
 Incoming::Text(x)=>return serde_json::from_str(&x).unwrap(),Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed")}}}
fn send(t:&mut MemTransport,kind:&str,data:Value){
 t.send_text(json!({"type":kind,"id":"evt","session":"document-fixture","ts":1.0,"data":data}).to_string()).unwrap()
}
struct Fixture{c:Client<MemTransport>,b:MemTransport,h:FakeHandles,doc:Rc<Cell<bool>>,focus:Rc<Cell<bool>>,
 screen:Rc<Cell<bool>>,arms:Rc<Cell<u32>>,racing:Rc<Cell<bool>>,clock:Rc<Cell<u64>>,meta:Value}
impl Fixture{
 fn new(c3:bool,doc_cap:bool,ordinary:bool)->Self{
   let(a,mut b)=mem_pair();let(mut backs,h)=fakes::backends(None);let clock=Rc::new(Cell::new(1000));
   let screen=Rc::new(Cell::new(true));let focus=Rc::new(Cell::new(true));let doc=Rc::new(Cell::new(true));
   let arms=Rc::new(Cell::new(0));let racing=Rc::new(Cell::new(false));
   backs.capture=Box::new(Screen{inner:backs.capture,meta:None,clock:clock.clone(),screen:screen.clone()});
   backs.input=Box::new(FocusInput{inner:backs.input,doc_cap,ordinary,doc:doc.clone(),clock:clock.clone(),focus:focus.clone(),
      arms:arms.clone(),marker_reads:Rc::new(Cell::new(0)),racing:racing.clone(),receipt:None});
   let mut cfg=ClientConfig::new("freefall-linux/fixture");cfg.platform=Some("linux".into());cfg.mode=Mode::Drive;
   cfg.drive_consent=true;cfg.owner_token=Some(TOKEN.into());cfg.c2_focus=true;cfg.c3_goal=c3;
   let mut c=Client::new(cfg,a,backs);
   let t=thread::spawn(move||{let m=recv(&mut b);let caps=m["data"]["capabilities"].as_array().unwrap();
      assert_eq!(caps.iter().any(|x|x=="kouwen.c3.document.v1"),c3&&doc_cap);
      assert_eq!(caps.iter().any(|x|x=="kouwen.c2.focus.v1"),ordinary);
      let nonce=m["data"]["owner_nonce"].as_str().unwrap();
      send(&mut b,"session.created",json!({"session":"document-fixture","brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,nonce)}));b});
   c.start(T).unwrap();let b=t.join().unwrap();
   let mut f=Self{c,b,h,doc,focus,screen,arms,racing,clock,meta:Value::Null};
   f.capture();assert!(f.proof().is_null());
   send(&mut f.b,"task.updated",json!({"task_id":4,"state":"active","title":"fixture"}));f.c.pump(T).unwrap();f
 }
 fn capture(&mut self){
   assert!(self.c.capture_once().unwrap());
   loop{let r=recv(&mut self.b);if r["type"]=="media.frame.meta"{self.meta=r["data"].clone();break}}
 }
 fn command(&mut self,line:&str,doc:Option<Value>,old:Option<Value>,confirmed:bool)->Value{
   let seq=doc.as_ref().or(old.as_ref()).map_or_else(||self.meta["seq"].clone(),|p|p["frame_seq"].clone());
   let mut item=json!({"cmd_id":"fixture-command","line":line,"seq":seq,"frame_seq":seq,"mode":"drive"});
   if let Some(p)=doc{item["kouwen_document_focus"]=p;}
   if let Some(p)=old{item["kouwen_focus"]=p;}
   if confirmed{item["confirmed"]=json!(true);}
   send(&mut self.b,"computer.commands",json!({"cmds":[item]}));self.c.pump(T).unwrap();
   loop{let r=recv(&mut self.b);if r["type"]=="computer.command.results"{return r["data"]["results"][0].clone()}}
 }
 fn click(&mut self){assert_eq!(self.command("click 100 100 left",None,None,false)["ok"],true);self.capture()}
 fn proof(&self)->Value{self.meta["kouwen_document_focus"].clone()}
 fn old(&self)->Value{self.meta["kouwen_focus"].clone()}
 fn denied(&mut self,line:&str,p:Option<Value>,old:Option<Value>,confirmed:bool){
   let n=self.h.posted.borrow().len();let r=self.command(line,p,old,confirmed);
   assert_eq!(r["ok"],false,"{r:?}");assert_eq!(self.h.posted.borrow().len(),n)
 }
}
#[test]fn genuine_document_only_type_newline_fresh_field_can_continue_no_ordinary_receipt(){
 let mut f=Fixture::new(true,true,false);f.denied("press return",None,None,false);
 f.click();let p=f.proof();assert!(f.old().is_null());assert_eq!(p["kind"],"document_editable");assert_eq!(p["multiline"],true);
 assert_eq!(p["frame_seq"],f.meta["seq"]);
 assert_eq!(f.command("type \"abc\"",Some(p.clone()),None,false)["ok"],true);
 f.denied("press return",Some(p),None,false); // consumed even while frame retained
 f.capture();assert_eq!(f.command("press return",Some(f.proof()),None,false)["ok"],true);
 f.capture();assert_eq!(f.command("type \"def\"",Some(f.proof()),None,false)["ok"],true);
 assert_eq!(f.arms.get(),3);
 assert!(f.h.posted.borrow().iter().any(|(_,e)|matches!(e,PlannedEvent::Unicode{text} if text=="def")));
}
#[test]fn no_forged_generic_submit_controls_confirmed_or_dual_receipts(){
 let mut f=Fixture::new(true,true,true);f.click();let p=f.proof();let old=f.old();
 assert_eq!(old["navigation"],false);f.denied("press return",None,Some(old.clone()),false);
 f.denied("press return",Some(p.clone()),Some(old),false);
 for line in ["press ctrl+l","press shift+return","press tab","type \"a\nb\""]{
    f.denied(line,Some(p.clone()),None,false);
 }
 f.denied("press return",Some(p.clone()),None,true);
 for (key,value) in [("kind",json!("other")),("multiline",json!(false)),("token",json!("e".repeat(64))),
   ("rect",json!([1,2,3,4])),("frame_seq",json!(1)),("layout_revision",json!(2))]{
   let mut bad=p.clone();bad[key]=value;f.denied("press return",Some(bad),None,false)
 }
 assert_eq!(f.arms.get(),0)
}
#[test]fn actual_focus_document_or_selected_target_changes_and_expiry_veto(){
 let mut f=Fixture::new(true,true,true);f.click();let p=f.proof();
 f.doc.set(false);f.denied("press return",Some(p.clone()),None,false);
 f.doc.set(true);f.focus.set(false);f.denied("type \"x\"",Some(p.clone()),None,false);
 f.focus.set(true);f.screen.set(false);f.denied("press return",Some(p.clone()),None,false);
 f.screen.set(true);f.clock.set(f.clock.get()+3_000_000_001);f.denied("press return",Some(p),None,false);
 f.racing.set(true);f.capture();assert!(f.proof().is_null());assert_eq!(f.arms.get(),0)
}
#[test]fn old_c2_no_doc_cap_unavailable_doc_positive_state_and_stop_keep_floor(){
 let mut f=Fixture::new(false,true,true);f.click();assert!(f.proof().is_null());
 let mut c3=Fixture::new(true,false,true);c3.click();assert!(c3.proof().is_null());
 let mut active=Fixture::new(true,true,true);active.doc.set(false);active.click();assert!(active.proof().is_null());
 active.doc.set(true);active.capture();let p=active.proof();f.denied("press return",Some(p.clone()),None,false);
 active.c.stop_owner().unwrap();active.denied("press return",Some(p),None,false);assert_eq!(active.arms.get(),0)
}
