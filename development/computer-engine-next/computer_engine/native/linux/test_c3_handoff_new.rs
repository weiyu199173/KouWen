//! Original authenticated Client, no physical screen or input backend.
use std::{cell::Cell,rc::Rc,thread,time::Duration};
use freefall_client_core::{Client,ClientConfig,backend::{Capture,CaptureGeometry,Frame,Input,NativeCommandClock,
    OwnerC3PointerKind,OwnerC3PointerReceipt},fakes::{self,FakeHandles},media,owner::{self,Role},
    plan::PlannedEvent,privacy::{CapturePlan,TargetBinding,WindowInfo},protocol::{DisplayInfo,Mode,WireCommand},
    handoff_wire::{HandoffEnvelope,KIND,C3_NEW_CAPABILITY},transport::{mem_pair,Incoming,Transport,MemTransport}};
use serde_json::{json,Value};
use freefall_client_core::{session::{NativeEffects,C3MarkReceipt},c3_annotation::Annotation};
const T:Duration=Duration::from_secs(2);
const TOKEN:&str="synthetic-checked-c3-handoff-owner-token";
const S:&str="c3-goal-fixture";
fn clock()->String{format!("linux-monotonic:{}","a".repeat(64))}
fn sig()->String{"b".repeat(64)}
struct Screen{inner:Box<dyn Capture>,meta:Option<CaptureGeometry>,stamp:Rc<Cell<u64>>,target:Rc<Cell<bool>>}
impl Capture for Screen{
 fn displays(&self)->Vec<DisplayInfo>{self.inner.displays()}
 fn display_bounds(&self,id:u32)->Option<[f64;4]>{self.inner.display_bounds(id)}
 fn windows(&self)->Vec<WindowInfo>{self.inner.windows()}
 fn owner_geometry_supported(&self)->bool{true}
 fn owner_selected_display_witness(&self,id:u32)->Option<String>{(id==1&&self.target.get()).then(sig)}
 fn owner_command_clock(&self)->Option<NativeCommandClock>{Some(NativeCommandClock{clock_ref:clock(),mono_ns:self.stamp.get()})}
 fn take_owner_geometry(&mut self)->Option<CaptureGeometry>{self.meta.take()}
 fn grab(&mut self,id:u32,p:&CapturePlan)->Result<Frame,String>{
    let f=self.inner.grab(id,p)?;let ns=self.stamp.get()+1_000_000;self.stamp.set(ns);
    self.meta=Some(CaptureGeometry{source_size:[1280,800],frame_size:[f.width,f.height],region:p.region,
        source_kind:"x11_sync",clock_ref:Some(clock()),captured_mono_ns:Some(ns),
        buffer_observed_ns:None,buffer_seq:None,width_cap:1280,portal_diagnostic:None});
    Ok(f)
 }
}
struct Native{inner:Box<dyn Input>,release_fail:Rc<Cell<bool>>,receipt:Option<OwnerC3PointerReceipt>}
impl Input for Native{
 fn name(&self)->&'static str{"synthetic-native"}
 fn post(&mut self,e:&[PlannedEvent],m:Mode,t:Option<TargetBinding>)->Result<&'static str,String>{
    let r=self.inner.post(e,m,t);self.receipt=None;
    if r.is_ok(){
        self.receipt=Some(OwnerC3PointerReceipt{v:1,kind:OwnerC3PointerKind::Click,motion_count:1,
            button_pairs:1,wheel_pairs:0,pointer_reached:true,release_known:true})
    }
    r
 }
 fn held(&self)->Vec<String>{self.inner.held()}
 fn release_receipt_supported(&self)->bool{true}
 fn owner_c3_pointer_supported(&self)->bool{true}
 fn take_owner_c3_pointer_receipt(&mut self)->Option<OwnerC3PointerReceipt>{self.receipt.take()}
 fn release_all(&mut self)->Result<Vec<String>,String>{self.inner.release_all()}
 fn let_go(&mut self)->Result<Vec<String>,String>{
    let r=self.inner.let_go();if self.release_fail.replace(false){Err("fixture release failed".into())}else{r}
 }
}
struct Ink{calls:Rc<Cell<u32>>,active:bool}
impl NativeEffects for Ink{
 fn c3_mark_available(&self)->bool{self.active}
 fn c3_annotation_available(&self)->bool{self.active}
 fn c3_annotation_text_available(&self)->bool{self.active}
 fn c3_annotation(&mut self,seq:u32,a:&Annotation)->Result<C3MarkReceipt,String>{
    self.calls.set(self.calls.get()+1);
    Ok(C3MarkReceipt{v:2,kind:a.kind(),mapped:true,input_passthrough:true,frame_seq:seq,ttl_ms:a.ttl_ms(),geometry:None})
 }
 fn frame(&mut self,_:u32,_:&CapturePlan,_:[u32;2]){}
 fn frame_lost(&mut self){}
 fn open(&mut self,_:&str,_:Option<TargetBinding>,_:bool)->Result<Value,String>{panic!("ink never opens")}
 fn supports_draw(&self,_:&WireCommand)->bool{false}
 fn draw(&mut self,_:&WireCommand)->Option<Result<Value,String>>{panic!("no generic adapter")}
 fn clear(&mut self){}
 fn stop(&mut self){self.active=false;}
}
fn send_to(t:&mut MemTransport,session:&str,kind:&str,data:Value){
 t.send_text(json!({"type":kind,"id":"evt_fixture","session":session,"ts":1.0,"data":data}).to_string()).unwrap()
}
fn recv(t:&mut MemTransport)->Value{loop{match t.recv(T).unwrap().unwrap(){
 Incoming::Text(x)=>return serde_json::from_str(&x).unwrap(),Incoming::Binary(_)=>{},Incoming::Closed=>panic!("closed")}}}
fn recv_kind(t:&mut MemTransport,kind:&str)->Value{loop{let m=recv(t);if m["type"]==kind{return m["data"].clone()}}}
fn digest(v:&Value)->String{owner::sha256_hex(v.to_string().as_bytes())}
#[derive(Clone)]
struct Witness{seq:u32,image_sha:String,scope_sha:String}
struct Fixture{
 c:Client<MemTransport>,b:MemTransport,h:FakeHandles,release_fail:Rc<Cell<bool>>,target:Rc<Cell<bool>>,
 stamp:Rc<Cell<u64>>,first:Witness,ink:Rc<Cell<u32>>,
}
impl Fixture{
 fn new(c3:bool)->Self{
    let(a,mut b)=mem_pair();let(mut back,h)=fakes::backends(None);
    let target=Rc::new(Cell::new(true));let stamp=Rc::new(Cell::new(1_000_000));
    let release_fail=Rc::new(Cell::new(false));
    back.capture=Box::new(Screen{inner:back.capture,meta:None,stamp:stamp.clone(),target:target.clone()});
    back.input=Box::new(Native{inner:back.input,release_fail:release_fail.clone(),receipt:None});
    let mut cfg=ClientConfig::new("freefall-linux/fixture");cfg.platform=Some("linux".into());
    cfg.mode=Mode::Drive;cfg.drive_consent=true;cfg.owner_token=Some(TOKEN.into());
    cfg.c2_focus=true;cfg.c3_goal=c3;let mut c=Client::new(cfg,a,back);
    let ink=Rc::new(Cell::new(0));let effects=Ink{calls:ink.clone(),active:true};
    c.set_native_draw_capability(&effects);
    let th=thread::spawn(move||{
        let m=recv(&mut b);let caps=m["data"]["capabilities"].as_array().unwrap();
        assert!(caps.iter().any(|v|v==KIND));assert_eq!(caps.iter().any(|v|v==C3_NEW_CAPABILITY),c3);
        let n=m["data"]["owner_nonce"].as_str().unwrap();
        send_to(&mut b,S,"session.created",json!({"session":S,"brain":"fixture","owner_proof":owner::proof(TOKEN,Role::Brain,n)}));b
    });c.start(T).unwrap();let b=th.join().unwrap();c.set_native_effects(Box::new(effects));
    let mut f=Self{c,b,h,release_fail,target,stamp,first:Witness{seq:0,image_sha:String::new(),scope_sha:String::new()},ink};
    f.first=f.capture();f.task(9,"active");f.task(9,"stopped");f
 }
 fn capture(&mut self)->Witness{
    assert!(self.c.capture_once().unwrap());let mut bytes=None;
    loop{match self.b.recv(T).unwrap().unwrap(){
      Incoming::Binary(data)=>{let(k,_,seq,payload)=media::decode(&data).unwrap();assert_eq!(k,media::MediaKind::ScreenFrame);
        bytes=Some((seq,owner::sha256_hex(payload)));},
      Incoming::Text(raw)=>{let m:Value=serde_json::from_str(&raw).unwrap();if m["type"]=="media.frame.meta"{
        let (seq,image_sha)=bytes.take().unwrap();let g=&m["data"]["kouwen_geometry"];assert_eq!(g["seq"],seq);
        let scope_sha=digest(&json!({"capture_epoch":g["capture_epoch"],"clock_ref":g["clock_ref"],
          "owner_generation":4,"scope_ref":g["scope_ref"],"source_ref":g["source_ref"]}));
        return Witness{seq,image_sha,scope_sha}
      }},Incoming::Closed=>panic!("closed")
    }}
 }
 fn task(&mut self,id:u64,state:&str){send_to(&mut self.b,S,"task.updated",json!({"task_id":id,"title":"fixture","state":state}));self.c.pump(T).unwrap();}
 fn emit(&mut self,d:Value){send_to(&mut self.b,S,KIND,d);assert!(self.c.pump(T).unwrap().is_none());}
 fn binding(&self)->Value{json!({"owner_generation":4,"native_task_id":9,"old_revision":2,"authority_epoch":7,"handoff_seq":1,
     "handoff_id":"a".repeat(64),"task_ref_hash":"b".repeat(64),"old_request_hash":"c".repeat(64),"scope_hash":self.first.scope_sha})}
 fn release(&mut self)->Value{
     let b=self.binding();self.emit(json!({"v":1,"op":"release","binding":b}));
     let nack=recv_kind(&mut self.b,"computer.input.nack");assert_eq!(nack["kouwen_handoff"],b);
     let r=recv_kind(&mut self.b,KIND);assert_eq!(r["op"],"release_receipt");r["receipt"].clone()
 }
 fn request(&self,w:&Witness)->Value{json!({"v":1,"op":"resume_new","binding":self.binding(),"new_native_task_id":10,
     "new_task_ref_hash":"e".repeat(64),"new_revision":1,"authority_epoch":7,"request_hash":"f".repeat(64),
     "scope_hash":w.scope_sha,"frame_seq":w.seq,"frame_hash":w.image_sha})}
 fn require_reply(&mut self,request:&Value,op:&str){
    let r=recv_kind(&mut self.b,KIND);let mut expected=request.clone();expected["op"]=json!(op);assert_eq!(r,expected)
 }
 fn prepare(&mut self)->Value{
    assert_eq!(self.release()["status"],"released");let frame=self.capture();let request=self.request(&frame);
    self.emit(request.clone());self.require_reply(&request,"resume_new_prepared");request
 }
 fn click(&mut self,seq:u32)->Value{
    send_to(&mut self.b,S,"computer.commands",json!({"cmds":[{"cmd_id":"click","line":"click 100 100 left",
        "mode":"drive","frame_seq":seq,"seq":seq}]}));self.c.pump(T).unwrap();
    recv_kind(&mut self.b,"computer.command.results")["results"][0].clone()
 }
 fn answer(&mut self,seq:u32)->Value{
    let line=format!("answer_overlay {}",json!(["text18 100 100 \"7 × 8 = 56\""]));
    send_to(&mut self.b,S,"computer.commands",json!({"cmds":[{
       "cmd_id":format!("answer_{}","1".repeat(32)),"line":line,"mode":"drive","frame_seq":seq,"seq":seq}]}));
    self.c.pump(T).unwrap();
    recv_kind(&mut self.b,"computer.command.results")["results"][0].clone()
 }
 fn blocked(&mut self,seq:u32){let n=self.h.posted.borrow().len();let r=self.click(seq);assert_eq!(r["ok"],false,"{r:?}");assert_eq!(self.h.posted.borrow().len(),n);}
}
#[test]fn prepared_is_not_resume_exact_actual_new_active_unlocks_only_then(){
 let mut f=Fixture::new(true);let request=f.prepare();let seq=request["frame_seq"].as_u64().unwrap() as u32;
 // Even the trusted local old same-goal helper cannot clear the prepared
 // replacement early. No physical commands during the exchange.
 assert!(f.c.resume_owner_actions_checked(1,&"a".repeat(64),seq).is_err());
 assert!(f.h.posted.borrow().is_empty());
 f.task(9,"stopped");f.task(10,"active");f.require_reply(&request,"resume_new_activated");
 let r=f.click(seq);assert_eq!(r["ok"],true,"{r:?}");assert!(!f.h.posted.borrow().is_empty());
 f.emit(request);assert_eq!(recv_kind(&mut f.b,KIND)["op"],"rejected");
}
#[test]fn unexpected_task_active_or_late_input_never_unlocks(){
 for unexpected in [9,11]{
    let mut f=Fixture::new(true);let r=f.prepare();let seq=r["frame_seq"].as_u64().unwrap() as u32;
    f.task(unexpected,"active");assert_eq!(recv_kind(&mut f.b,KIND)["op"],"rejected");
    f.task(10,"active");f.blocked(seq);
 }
 let mut f=Fixture::new(true);let r=f.prepare();let seq=r["frame_seq"].as_u64().unwrap() as u32;
 f.blocked(seq);f.task(10,"active");f.blocked(seq);
}
#[test]fn release_unknown_wrong_native_frame_scope_and_expired_epoch_fail_closed(){
 let mut f=Fixture::new(true);f.release_fail.set(true);assert_eq!(f.release()["status"],"unknown");
 let w=f.capture();let request=f.request(&w);f.emit(request);assert_eq!(recv_kind(&mut f.b,KIND)["op"],"rejected");f.blocked(w.seq);
 for invalid in ["content","floor","expired","target","hide"]{
    let mut f=Fixture::new(true);assert_eq!(f.release()["status"],"released");let w=f.capture();let mut request=f.request(&w);
    match invalid{"content"=>request["frame_hash"]=json!("9".repeat(64)), "floor"=>request["frame_seq"]=json!(1),
      "expired"=>f.stamp.set(f.stamp.get()+3_000_000_001),"target"=>f.target.set(false),
      "hide"=>f.c.cfg.hide_password_managers=!f.c.cfg.hide_password_managers,_=>unreachable!()}
    f.emit(request);assert_eq!(recv_kind(&mut f.b,KIND)["op"],"rejected", "{invalid}");f.blocked(w.seq);
 }
}
#[test]fn stop_display_eviction_and_old_resume_during_prepared_replacement_never_unlock(){
 for invalid in ["stop","display","evict","old-resume"]{
    let mut f=Fixture::new(true);let request=f.prepare();let seq=request["frame_seq"].as_u64().unwrap() as u32;
    match invalid{
        "stop"=>{f.c.interrupt_owner_actions().unwrap();let _=recv_kind(&mut f.b,"computer.input.nack");},
        "display"=>{f.target.set(false);},
        "evict"=>{for _ in 0..17{f.capture();}},
        "old-resume"=>{let mut old=json!({"v":1,"op":"resume","binding":f.binding(),"next_revision":3,
             "authority_epoch":7,"request_hash":"d".repeat(64),"scope_hash":f.first.scope_sha,
             "frame_seq":seq,"frame_hash":request["frame_hash"]});
             f.emit(old.take());assert_eq!(recv_kind(&mut f.b,KIND)["op"],"rejected");
             assert_eq!(recv_kind(&mut f.b,KIND)["op"],"rejected");},
        _=>unreachable!()
    }
    f.task(10,"active");f.blocked(seq);
 }
}
#[test]fn legacy_c2_capability_cannot_prepare_new_goal_and_strict_wire_rejects_tampering(){
 let mut f=Fixture::new(false);assert_eq!(f.release()["status"],"released");let w=f.capture();let request=f.request(&w);
 f.emit(request.clone());assert_eq!(recv_kind(&mut f.b,KIND)["op"],"rejected");
 let raw=|r:Value|json!({"type":KIND,"id":"evt","session":S,"ts":1.0,"data":r}).to_string();
 assert!(HandoffEnvelope::parse(&raw(request.clone())).is_ok());
 for (field,value) in [("new_native_task_id",json!(9)),("new_revision",json!(2)),("new_task_ref_hash",json!("b".repeat(64))),
   ("authority_epoch",json!(8)),("scope_hash",json!("2".repeat(64))),("request_hash",json!("c".repeat(64))),("extra",json!(1))]{
    let mut bad=request.clone();bad[field]=value;assert!(HandoffEnvelope::parse(&raw(bad)).is_err(),"{field}")
 }
 let dup=raw(request).replacen("\"new_revision\":1","\"new_revision\":1,\"new_revision\":1",1);
 assert!(HandoffEnvelope::parse(&dup).is_err());
}
#[test]fn genuine_activation_must_share_same_owner_session_and_unambiguous_task_id(){
 for wrong in ["session","duplicate"]{
    let mut f=Fixture::new(true);f.prepare();
    let mut raw=json!({"type":"task.updated","id":"evt","session":if wrong=="session"{"wrong"}else{S},
         "ts":1.0,"data":{"task_id":10,"title":"fixture","state":"active"}}).to_string();
    if wrong=="duplicate"{raw=raw.replacen("\"task_id\":10","\"task_id\":9,\"task_id\":10",1);}
    f.b.send_text(raw).unwrap();assert!(f.c.pump(T).is_err());
    assert_eq!(recv_kind(&mut f.b,KIND)["op"],"rejected");
    f.blocked(2);
 }
}

#[test]fn released_park_allows_a_ink_but_never_releases_c_lane(){
    let mut f=Fixture::new(true);
    assert_eq!(f.release()["status"],"released");
    let w=f.capture();let r=f.answer(w.seq);
    assert_eq!(r["ok"],true,"{r:?}");
    assert_eq!(r["observed"]["kouwen_c3_answer_overlay"],json!([{
      "v":2,"kind":"text","mapped":true,"input_passthrough":true,"frame_seq":w.seq,"ttl_ms":60000}]));
    assert_eq!(f.ink.get(),1);assert!(f.h.posted.borrow().is_empty());
    f.blocked(w.seq);assert!(f.h.posted.borrow().is_empty());
    // The original checked wire, not the display, still owns the pause.
    let fresh=f.capture();let request=f.request(&fresh);
    f.emit(request.clone());f.require_reply(&request,"resume_new_prepared");
    f.task(10,"active");f.require_reply(&request,"resume_new_activated");
    assert_eq!(f.click(fresh.seq)["ok"],true);
}
#[test]fn rolling_signed_captures_keep_a_observation_but_not_physical_history(){
    let mut f=Fixture::new(true);
    assert_eq!(f.release()["status"],"released");
    let original=f.capture();
    for _ in 0..17{f.stamp.set(f.stamp.get()+249_000_000);f.capture();}
    let r=f.answer(original.seq);
    assert_eq!(r["ok"],true,"{r:?}");
    assert_eq!(r["observed"]["kouwen_c3_answer_overlay"][0]["frame_seq"],original.seq);
    assert_eq!(f.ink.get(),1);assert!(f.h.posted.borrow().is_empty());
    // A must not resume parked physical input, regardless of ring capacity.
    f.blocked(original.seq);
    // Fresh latest frame cannot revive a source older than the original 8s.
    f.stamp.set(f.stamp.get()+4_000_000_000);f.capture();
    assert_eq!(f.answer(original.seq)["ok"],false);
    assert_eq!(f.ink.get(),1);assert!(f.h.posted.borrow().is_empty());
}
#[test]fn unproved_or_stopped_or_held_or_revoked_park_never_draws(){
    for invalid in ["unknown","stop","held","revoked","display"]{
        let mut f=Fixture::new(true);
        if invalid=="unknown"{f.release_fail.set(true);assert_eq!(f.release()["status"],"unknown");}
        else{assert_eq!(f.release()["status"],"released");}
        let w=f.capture();
        match invalid{
            "stop"=>{f.c.stop_owner().unwrap();},
            "held"=>{f.h.held.borrow_mut().apply(&PlannedEvent::KeyDown{key:"a".into()});},
            "revoked"=>{f.c.cfg.drive_consent=false;},
            "display"=>{f.target.set(false);},
            _=>{}
        }
        let r=f.answer(w.seq);assert_eq!(r["ok"],false,"{invalid}: {r:?}");
        assert_eq!(f.ink.get(),0);assert!(f.h.posted.borrow().is_empty());
    }
}
#[test]fn a_batch_during_prepared_c_replacement_is_denied_without_cancelling_it(){
    let mut f=Fixture::new(true);let request=f.prepare();
    let seq=request["frame_seq"].as_u64().unwrap() as u32;
    assert_eq!(f.answer(seq)["ok"],false);assert_eq!(f.ink.get(),0);
    assert!(f.h.posted.borrow().is_empty());
    f.task(10,"active");f.require_reply(&request,"resume_new_activated");
    assert_eq!(f.click(seq)["ok"],true);
}
