//! Original native C3 document Client queue and authenticated frame protocol with
//! synthetic OS seams. No actual screen, browser, accessibility or input.
use std::{cell::{Cell,RefCell},rc::Rc,thread,time::Duration};
use freefall_client_core::{Client,ClientConfig,backend::{Capture,CaptureGeometry,Frame,Input,NativeCommandClock,OwnerC3PointerKind,OwnerC3PointerReceipt},
 fakes::{self,FakeHandles},owner::{self,Role},privacy::{CapturePlan,TargetBinding,WindowInfo},
 plan::PlannedEvent,protocol::{DisplayInfo,Mode,WireCommand},transport::{mem_pair,Incoming,Transport,MemTransport}};
use serde_json::{json,Value};
const T:Duration=Duration::from_secs(2);
const TOKEN:&str="synthetic-c3-mark-owner-secret-at-least-32";
fn clock()->String{format!("linux-monotonic:{}","a".repeat(64))}
fn sig()->String{"c".repeat(64)}
fn digest()->String{"b".repeat(64)}
struct Screen{inner:Box<dyn Capture>,meta:Option<CaptureGeometry>,clock:Rc<Cell<u64>>,screen:Rc<Cell<bool>>}
impl Capture for Screen{
 fn displays(&self)->Vec<DisplayInfo>{self.inner.displays()}
 fn display_bounds(&self,id:u32)->Option<[f64;4]>{if self.screen.get(){self.inner.display_bounds(id)}else{None}}
 fn windows(&self)->Vec<WindowInfo>{self.inner.windows()}
 fn password_manager_windows(&self)->Vec<[f64;4]>{self.inner.password_manager_windows()}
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
use freefall_client_core::{session::{NativeEffects,C3MarkReceipt},c3_annotation::Annotation};
struct Native{inner:Box<dyn Input>}
impl Input for Native{
 fn name(&self)->&'static str{"synthetic-no-display-input"}
 fn post(&mut self,e:&[PlannedEvent],m:Mode,t:Option<TargetBinding>)->Result<&'static str,String>{self.inner.post(e,m,t)}
 fn held(&self)->Vec<String>{self.inner.held()}
 fn release_receipt_supported(&self)->bool{true}
 fn owner_c3_pointer_supported(&self)->bool{true}
 fn release_all(&mut self)->Result<Vec<String>,String>{self.inner.release_all()}
 fn let_go(&mut self)->Result<Vec<String>,String>{self.inner.let_go()}
}
type MarkCalls=Rc<RefCell<Vec<(u32,[i64;2],i64)>>>;
struct Mark{available:bool,calls:MarkCalls,clears:Rc<Cell<u32>>,bad:Rc<Cell<u8>>,annotations:Rc<RefCell<Vec<Annotation>>>}
impl NativeEffects for Mark{
 fn c3_mark_available(&self)->bool{self.available}
 fn c3_annotation_available(&self)->bool{self.available}
 fn c3_annotation_text_available(&self)->bool{self.available}
 fn c3_annotation(&mut self,seq:u32,a:&Annotation)->Result<C3MarkReceipt,String>{
    self.annotations.borrow_mut().push(a.clone());
    Ok(C3MarkReceipt{v:2,kind:a.kind(),mapped:self.bad.get()!=1,input_passthrough:true,
                     frame_seq:seq,ttl_ms:if self.bad.get()==2{10}else{a.ttl_ms()}})
 }
 fn c3_circle(&mut self,seq:u32,center:[i64;2],radius:i64)->Result<C3MarkReceipt,String>{
    self.calls.borrow_mut().push((seq,center,radius));
    Ok(C3MarkReceipt{v:1,kind:"circle",mapped:self.bad.get()!=1,input_passthrough:true,frame_seq:seq,ttl_ms:if self.bad.get()==2{2500}else{10000}})
 }
 fn frame(&mut self,_:u32,_:&CapturePlan,_:[u32;2]){}
 fn frame_lost(&mut self){self.clear()}
 fn open(&mut self,_:&str,_:Option<TargetBinding>,_:bool)->Result<Value,String>{panic!("marker must never open")}
 fn supports_draw(&self,_:&WireCommand)->bool{false}
 fn draw(&mut self,_:&WireCommand)->Option<Result<Value,String>>{panic!("marker must not inherit generic draw")}
 fn clear(&mut self){self.clears.set(self.clears.get()+1);}
 fn stop(&mut self){self.available=false;self.clear();}
}
fn recv(t:&mut MemTransport)->Value{loop{match t.recv(T).unwrap().unwrap(){
 Incoming::Text(x)=>return serde_json::from_str(&x).unwrap(),Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed")}}}
fn send(t:&mut MemTransport,kind:&str,data:Value){
 t.send_text(json!({"type":kind,"id":"evt","session":"mark-fixture","ts":1.0,"data":data}).to_string()).unwrap()
}
struct Fixture{c:Client<MemTransport>,b:MemTransport,h:FakeHandles,calls:MarkCalls,screen:Rc<Cell<bool>>,clears:Rc<Cell<u32>>,bad:Rc<Cell<u8>>,annotations:Rc<RefCell<Vec<Annotation>>>}
impl Fixture{
 fn new(c3:bool,available:bool)->Self{
    let(a,mut b)=mem_pair();let(mut backs,h)=fakes::backends(None);let stamp=Rc::new(Cell::new(1000));let screen=Rc::new(Cell::new(true));
    let calls=Rc::new(RefCell::new(vec![]));let clears=Rc::new(Cell::new(0));let bad=Rc::new(Cell::new(0));
    backs.capture=Box::new(Screen{inner:backs.capture,meta:None,clock:stamp,screen:screen.clone()});
    backs.input=Box::new(Native{inner:backs.input});
    let mut cfg=ClientConfig::new("freefall-linux/fixture");cfg.platform=Some("linux".into());cfg.mode=Mode::Drive;
    cfg.drive_consent=true;cfg.owner_token=Some(TOKEN.into());cfg.c2_focus=true;cfg.c3_goal=c3;
    let mut c=Client::new(cfg,a,backs);
    let annotations=Rc::new(RefCell::new(vec![]));
    let mark=Mark{available,calls:calls.clone(),clears:clears.clone(),bad:bad.clone(),annotations:annotations.clone()};
    c.set_native_draw_capability(&mark);
    let t=thread::spawn(move||{let m=recv(&mut b);let caps=m["data"]["capabilities"].as_array().unwrap();
        assert_eq!(caps.iter().any(|x|x=="kouwen.c3.mark.v1"),c3&&available);
        assert_eq!(caps.iter().any(|x|x=="kouwen.c3.annotation.v1"),c3&&available);
        assert_eq!(caps.iter().any(|x|x=="kouwen.c3.annotation-text.v1"),c3&&available);
        assert_eq!(caps.iter().any(|x|x=="kouwen.c3.answer-overlay.v1"),c3&&available);
        assert!(!caps.iter().any(|x|x=="draw"));
        let nonce=m["data"]["owner_nonce"].as_str().unwrap();
        send(&mut b,"session.created",json!({"session":"mark-fixture","brain":"fixture",
            "owner_proof":owner::proof(TOKEN,Role::Brain,nonce)}));b});
    c.start(T).unwrap();let mut b=t.join().unwrap();c.set_native_effects(Box::new(mark));
    assert!(c.capture_once().unwrap());while b.recv(Duration::from_millis(1)).unwrap().is_some(){}
    send(&mut b,"task.updated",json!({"task_id":1,"state":"active","title":"fixture"}));c.pump(T).unwrap();
    Self{c,b,h,calls,screen,clears,bad,annotations}
 }
 fn run(&mut self,line:&str)->Value{self.run_id("mark",line)}
 fn run_id(&mut self,id:&str,line:&str)->Value{
    send(&mut self.b,"computer.commands",json!({"cmds":[{"cmd_id":id,"line":line,"seq":1,"frame_seq":1,"mode":"drive"}]}));
    self.c.pump(T).unwrap();loop{let m=recv(&mut self.b);if m["type"]=="computer.command.results"{return m["data"]["results"][0].clone()}}
 }
 fn denied(&mut self,line:&str){let n=self.calls.borrow().len();let r=self.run(line);assert_eq!(r["ok"],false,"{r:?}");assert_eq!(self.calls.borrow().len(),n);assert!(self.h.posted.borrow().is_empty());}
}
#[test]fn actual_renderer_receipt_marks_visual_not_pointer_and_stop_clears(){
 let mut f=Fixture::new(true,true);let r=f.run("circle 100 100 15");
 assert_eq!(r["ok"],true,"{r:?}");assert_eq!(r["observed"]["kouwen_c3_mark"],json!({
   "v":1,"kind":"circle","mapped":true,"input_passthrough":true,"frame_seq":1,"ttl_ms":10000}));
 assert!(r["observed"].get("kouwen_c3_pointer").is_none());assert!(f.h.posted.borrow().is_empty());
 assert_eq!(f.calls.borrow().as_slice(),&[(1,[100,100],15)]);assert!(f.c.take_owner_visual_mutation());
 f.c.interrupt_owner_actions().unwrap();assert!(f.clears.get()>0);
 f.c.stop_owner().unwrap();f.denied("circle 100 100 15")
}
#[test]fn exact_scope_circle_bounds_staleness_and_no_generic_adapter(){
 let mut f=Fixture::new(true,true);
 for line in ["circle 100 100 3","circle 100 100 257","circle 1 100 8","circle 100 100 15 label",
   "circle -1 100 15","circle 100 100 15;","box 100 100 15 15"]{f.denied(line)}
 f.screen.set(false);f.denied("circle 100 100 15");
 let mut unavailable=Fixture::new(true,false);unavailable.denied("circle 100 100 15");
 let mut legacy=Fixture::new(false,true);legacy.denied("circle 100 100 15")
}
#[test]fn unproved_renderer_receipt_is_not_success_and_clears(){
 for bad in [1,2]{ // missing map proof OR old 2.5s receipt
    let mut f=Fixture::new(true,true);f.bad.set(bad);let r=f.run("circle 100 100 15");
    assert_eq!(r["ok"],false);assert!(r["observed"].is_null());assert_eq!(f.calls.borrow().len(),1);
    assert!(f.clears.get()>0);assert!(!f.c.take_owner_visual_mutation());assert!(f.h.posted.borrow().is_empty())
 }
}

#[test]fn annotation_original_native_core_positive_non_input_receipt_and_exact_gate(){
    for (line,kind,ttl) in [
        ("line 20 30 90 160","line",60000),("arrow 10 10 80 90","arrow",60000),
        ("stroke 10 10 80 90 50 10","stroke",60000),("highlight 80 90 80 60","highlight",60000),
        ("text 100 100 \"解：x² + √2 = 3\"","text",60000),("erase 80 90 80 60","erase",0),
        ("erase @last","erase",0),("clear","clear",0)]{
        let mut f=Fixture::new(true,true);
        let r=f.run(line);
        assert_eq!(r["ok"],true,"{line} {r:?}");
        assert_eq!(r["observed"]["kouwen_c3_mark"],json!({"v":2,"kind":kind,"mapped":true,"input_passthrough":true,"frame_seq":1,"ttl_ms":ttl}));
        assert_eq!(f.annotations.borrow().len(),1);assert!(f.h.posted.borrow().is_empty());
        assert_eq!(f.annotations.borrow()[0].kind(),kind);
        assert!(f.c.take_owner_visual_mutation());
    }
}
#[test]fn native_annotation_negative_no_false_ack_or_input(){
    let mut f=Fixture::new(true,true);
    for line in ["line 10 10 0 40000","stroke 10 10 10 10","erase @foreign","arrow 10 10 90 90 keep","text 10 10 \"Type the password\""]{
        f.denied(line);assert!(f.annotations.borrow().is_empty());
    }
    f.bad.set(1);let r=f.run("arrow 10 10 80 90");assert_eq!(r["ok"],false);
    assert!(f.clears.get()>0);assert!(f.h.posted.borrow().is_empty());
    let mut unavailable=Fixture::new(true,false);unavailable.denied("arrow 10 10 80 90");
    assert!(unavailable.annotations.borrow().is_empty());
}

#[test]fn direct_answer_overlay_without_c_task_is_actual_renderer_only(){
    let mut f=Fixture::new(true,true);
    send(&mut f.b,"task.updated",json!({"task_id":1,"state":"done","title":"fixture"}));f.c.pump(T).unwrap();
    f.denied("circle 100 100 15");
    let id=format!("answer_{}","1".repeat(32));
    let line=format!("answer_overlay {}",json!(["clear","text 100 100 \"解：x² = 4\"","text 100 130 \"x = ±2\""]));
    let r=f.run_id(&id,&line);
    assert_eq!(r["ok"],true,"{r:?}");
    let rows=r["observed"]["kouwen_c3_answer_overlay"].as_array().unwrap();
    assert_eq!(rows.len(),3);assert_eq!(rows[2]["kind"],"text");
    assert!(rows.iter().all(|r|r["mapped"]==true&&r["input_passthrough"]==true&&r["frame_seq"]==1));
    assert_eq!(f.annotations.borrow().len(),3);assert!(f.h.posted.borrow().is_empty());
    assert!(f.c.take_owner_visual_mutation());
    f.c.stop_owner().unwrap();assert_eq!(f.run_id(&id,&line)["ok"],false);
}
#[test]fn direct_answer_rejects_physical_and_forged_ack_scope(){
    let id=format!("answer_{}","2".repeat(32));
    for lines in [json!(["click 40 40","text 100 100 \"x\""]),json!(["text 100 40000 \"x\""]),json!(["clear"])]{
        let mut f=Fixture::new(true,true);let line=format!("answer_overlay {lines}");
        assert_eq!(f.run_id(&id,&line)["ok"],false);
        assert!(f.annotations.borrow().is_empty());assert!(f.h.posted.borrow().is_empty())
    }
    let line=format!("answer_overlay {}",json!(["text 100 100 \"x\""]));
    let mut f=Fixture::new(true,true);assert_eq!(f.run_id("mark",&line)["ok"],false);
    f.bad.set(1);assert_eq!(f.run_id(&id,&line)["ok"],false);
    assert!(f.h.posted.borrow().is_empty());
    let mut f=Fixture::new(true,true);f.screen.set(false);
    assert_eq!(f.run_id(&id,&line)["ok"],false);assert!(f.annotations.borrow().is_empty());
}
